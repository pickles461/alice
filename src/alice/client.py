"""Minimal llama.cpp transport. Never follow redirects or use environment proxies."""

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import socket


LOOPBACK = socket.inet_ntoa(socket.INADDR_LOOPBACK.to_bytes(4, "big"))
MAX_RESPONSE_BYTES = 2_000_000


@dataclass(frozen=True)
class Settings:
    port: int = 8080
    context_tokens: int = 2048
    reply_tokens: int = 256

    def __post_init__(self):
        if any(type(n) is not int for n in vars(self).values()):
            raise ValueError("Settings must be integers.")
        if not 1 <= self.port <= 65535:
            raise ValueError("Invalid port.")
        if not 512 <= self.context_tokens <= 32768:
            raise ValueError("Context must be between 512 and 32768 tokens.")
        if not 1 <= self.reply_tokens <= self.context_tokens // 2:
            raise ValueError("Reserve at least half the context for the prompt.")

    @classmethod
    def load(cls, path: Path):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or set(data) - set(vars(cls())):
            raise ValueError("Unexpected configuration format or setting.")
        return cls(**data)


class ServerError(RuntimeError):
    """A local server failure safe to report without revealing the prompt."""


class LlamaServer:
    def __init__(self, settings):
        self.settings = settings

    def _post(self, route, data):
        connection = HTTPConnection(LOOPBACK, self.settings.port, timeout=180)
        try:
            connection.request("POST", route, json.dumps(data).encode(),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise ServerError(f"llama-server returned HTTP {response.status} for {route}.")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise ServerError("Server response too large.")
            result = json.loads(body)
            if not isinstance(result, dict):
                raise ServerError("Unexpected server response.")
            return result
        except (OSError, HTTPException) as exc:
            raise ServerError("Check that llama-server is running on the configured port.") from exc
        except (ValueError, RecursionError) as exc:
            raise ServerError("Invalid JSON from llama-server.") from exc
        finally:
            connection.close()

    def count(self, messages):
        template = self._post("/apply-template", {
            "messages": messages, "chat_template_kwargs": {"enable_thinking": False},
        })
        if not isinstance(template.get("prompt"), str):
            raise ServerError("Expected a llama.cpp chat template.")
        result = self._post("/tokenize", {
            "content": template["prompt"], "parse_special": True, "add_special": True,
        })
        if not isinstance(result.get("tokens"), list) or not result["tokens"]:
            raise ServerError("Expected a token list.")
        return len(result["tokens"])

    def complete(self, messages):
        result = self._post("/v1/chat/completions", {
            "messages": messages, "max_tokens": self.settings.reply_tokens,
            "temperature": 0.3, "top_p": 0.88, "top_k": 32, "repeat_penalty": 1.08,
            "repeat_last_n": 96, "seed": 42, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        })
        try:
            choice = result["choices"][0]
            text = choice["message"]["content"]
            finish = choice["finish_reason"]
        except (IndexError, KeyError, TypeError) as exc:
            raise ServerError("Unexpected chat completion format.") from exc
        if finish == "length":
            raise ServerError("Reply too long. Ask for a shorter answer or raise reply_tokens.")
        if finish != "stop" or not isinstance(text, str) or not text.strip():
            raise ServerError("No complete reply from llama-server.")
        return text.strip()
