"""Exercise the actual HTTP client and CLI against a disposable loopback server."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from alice.client import LOOPBACK, LlamaServer, ServerError, Settings
from alice.session import Session


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, data))
        if self.path == "/apply-template":
            result = {"prompt": json.dumps(data["messages"])}
        elif self.path == "/tokenize":
            result = {"tokens": [1, 2, 3]}
        elif self.path == "/v1/chat/completions":
            result = self.server.result
        else:
            self.send_error(404)
            return
        self.send_response(self.server.status)
        if self.server.status == 307:
            self.send_header("Location", "/unexpected")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ipaddress.ip_address(LOOPBACK).is_loopback)
        server = self.server = HTTPServer((LOOPBACK, 0), Handler)
        server.calls = []
        server.status = 200
        server.result = {"choices": [{
            "message": {"content": "Hello! \u2605\x1b[31m"}, "finish_reason": "stop",
        }]}
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.session = Session(LlamaServer(Settings(port=server.server_port)))

    def test_example_and_validation(self):
        self.assertEqual(Settings.load(ROOT / "configs/alice.example.json"), Settings())
        for options in ({"port": True}, {"port": 65536}, {"reply_tokens": 2048}):
            with self.assertRaises(ValueError):
                Settings(**options)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "config.json"
            path.write_text('{"host":"example.invalid"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                Settings.load(path)

    def test_real_http_round_trip(self):
        self.session.reply("Calculate 6 * 7")
        self.assertEqual([path for path, _ in self.server.calls],
                         ["/apply-template", "/tokenize", "/v1/chat/completions"])
        payload = self.server.calls[-1][1]
        self.assertIn("= 42.", payload["messages"][0]["content"])
        self.assertEqual(payload["messages"], self.server.calls[0][1]["messages"])
        self.assertEqual(payload["max_tokens"], 256)
        self.session.reply("What time is it?")
        turns = self.server.calls[-1][1]["messages"]
        self.assertRegex(turns[0]["content"], r"local time is \d\d:\d\d")
        self.assertEqual(turns[1], {"role": "user", "content": "Calculate 6 * 7"})
        self.assertEqual(turns[2]["role"], "assistant")

    def test_no_redirect(self):
        self.server.status = 307
        with self.assertRaises(ServerError):
            self.session.reply("Hello")
        self.assertEqual(len(self.server.calls), 1)
        self.assertFalse(self.session.history)

    def test_bad_or_truncated_response_does_not_enter_history(self):
        for result in ({}, {"choices": []}, {"choices": [{
            "message": {"content": "partial"}, "finish_reason": "length",
        }]}):
            self.server.result = result
            with self.assertRaises(ServerError):
                self.session.reply("Hello")
            self.assertFalse(self.session.history)

    def test_redirected_cli_and_clear(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "config.json"
            path.write_text(json.dumps({"port": self.server.server_port}), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/chat.py"), "--config", str(path)],
                cwd=temp, input="Hello\n/clear\nHi\n/quit\n", capture_output=True,
                text=True, timeout=15, env={**os.environ, "PYTHONIOENCODING": "ascii"},
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(r"Hello! \u2605", proc.stdout)
        self.assertNotIn("\x1b", proc.stdout)
        self.assertIn("Session cleared.", proc.stdout)
        self.assertEqual(len(self.server.calls[-1][1]["messages"]), 2)
