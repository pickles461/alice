"""Run Alice from a source checkout."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alice.client import LlamaServer, ServerError, Settings
from alice.session import Session


def display(text):
    # A model response must never be able to run terminal escape sequences.
    return "".join(c for c in text if c.isprintable() or c in "\n\t")


def main():
    # Redirected output on Windows can default to a legacy code page.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="Chat with Alice on a local llama-server.")
    parser.add_argument("--config", type=Path, help="Read settings from a JSON file.")
    parser.add_argument("--check", action="store_true", help="Run one live generation and exit.")
    args = parser.parse_args()
    try:
        settings = Settings.load(args.config) if args.config else Settings()
    except (OSError, ValueError):
        parser.error("Cannot read settings. Check the file against configs/alice.example.json.")
    session = Session(LlamaServer(settings))
    if args.check:
        try:
            print(display(session.reply("Say hello in one short sentence.")))
            return 0
        except (ServerError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 1

    print("Alice   |   /clear resets the session   |   /quit exits")
    while True:
        try:
            text = input("You: ").strip()
            if not text:
                continue
            if text == "/quit":
                break
            if text == "/clear":
                session.clear()
                print("Session cleared.")
            elif text.startswith("/"):
                print("Available commands are /clear and /quit.")
            else:
                print("Alice: " + display(session.reply(text)))
        except (EOFError, KeyboardInterrupt):
            print()
            break
        except (ServerError, ValueError) as exc:
            print(exc, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
