# Alice

Alice (formerly Nova) is a local AI companion for text conversations in your terminal.
A small Python client talks to a [llama.cpp](https://github.com/ggml-org/llama.cpp)
server on the same computer. This public edition uses the December conversation
code and a new text-only prompt.

## What came from Nova

The starting point was the December 2026 chat work on Nova's v1.2b branch.
Alice keeps the topic selection, conversation limits and reply checks in
[`conversation.py`](src/alice/conversation.py), along with arithmetic and
pronoun checks in [`reasoning.py`](src/alice/reasoning.py).

The public client connects to a server you start yourself. It needs no old
profile, private prompt or memory database. Each launch starts a new session.
If you already run Nova, you can try Alice from a separate checkout without
copying any of your personal data into it.

## What works today

- Chat with a local model. Alice keeps up to 12 exchanges in memory and drops
  older pairs from a request when the prompt would exceed the token budget.
- Say “new topic” to focus the next response. Ask about something “earlier” to
  bring prior turns back into consideration while they still fit.
- Alice can give the model exact arithmetic hints for simple expressions and
  the current local time for clock questions. It checks drafts for some repeated
  replies, unsupported memories and claims of seeing or hearing things.
- Use `/clear` to reset the client session and `/quit` to leave.

These checks are English-language heuristics. The model can still make mistakes.
This edition has no camera, microphone, speech playback, device controls or
persistent memory.

## Planned features

Possible next steps include opt-in, user-reviewed memory and local speech
output. Neither feature ships here. See the [starter issues](docs/starter-issues.md)
for smaller contributions.

## Try the code without a model

Use Python 3.10 or newer. From the repository root, run the commands below.
The client and tests use only the standard library. There is no package installation step.

```sh
python -B -m unittest discover -s tests -v
python -B scripts/chat.py --help
```

The tests use a temporary loopback HTTP server with synthetic responses.
They require no model, Internet connection or GPU.

## Run a real conversation

If you already have a compatible local llama-server running with Gemma on
the default port, skip to step 3.

1. Install [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) for your
   platform. Choose a build with Gemma 4 support and put `llama-server` on your
   command search path.
2. Download [Gemma 4 E4B IT, Q4_K_M GGUF](https://huggingface.co/bartowski/google_gemma-4-E4B-it-GGUF/blob/main/google_gemma-4-E4B-it-Q4_K_M.gguf)
   (about 5.41 GB). The [original model](https://huggingface.co/google/gemma-4-E4B-it)
   and [quantization](https://huggingface.co/bartowski/google_gemma-4-E4B-it-GGUF)
   list Apache-2.0. Keep the file outside the checkout. From the directory
   containing the download, start the server and leave it running.

   ```sh
   llama-server -m google_gemma-4-E4B-it-Q4_K_M.gguf --port 8080 -c 2048 -np 1 -ngl 0 --no-mmproj --reasoning off
   ```

   The tested GGUF file has SHA-256 digest
   `d35a3aa7a6d47de237fd488bb6f7f3efd62908d828f85a63da0ee93acdbefe9f`.

   This example uses CPU inference and the server's default IPv4 loopback binding.
   Check the [server options](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
   before changing device settings. Keep the listener local.
3. In another terminal at the repository root, run a live check and then start chat.

   ```sh
   python -B scripts/chat.py --check
   python -B scripts/chat.py
   ```

   The first command sends a short greeting request. A successful check prints
   the model's response and exits. At the chat prompt, try `What is 27 / 4?`.

### Settings and troubleshooting

[The example config](configs/alice.example.json) contains the defaults. Copy it
to the ignored file `configs/alice.local.json` for private changes. The only
settings are the server port, context tokens per slot and reply token limit.

```sh
python -B scripts/chat.py --config configs/alice.local.json
```

If Alice cannot connect, check the server port and wait for model loading to finish.
The server must support `/apply-template`, `/tokenize` and `/v1/chat/completions`.
Keep `context_tokens` at or below the server's per-slot context. For truncated
responses, request a shorter reply or increase `reply_tokens` up to half the context.

### Hardware used

Live chat was checked on Windows with an AMD Ryzen 7 7435HS, 16 GB of RAM
and an NVIDIA GeForce RTX 3050 Laptop GPU with 4 GB of VRAM. The existing
llama.cpp server (build b11954) used partial GPU offload. The client used a
2,048-token budget. This describes the test machine. The offline checks run
independently of that hardware.

## Privacy

Alice sends text, selected history and prompt hints to the configured local
port. Use a server you trust. Alice writes no conversation files. Clearing the
session removes history from future client requests. Your terminal scrollback,
server logs and server caches can still contain text. Avoid sharing real prompts
or raw logs in issues.

## License

The Alice code is [MIT licensed](LICENSE). [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)
is separately distributed under MIT. Model weights are a separate download
under [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0).
See [CONTRIBUTING.md](CONTRIBUTING.md) before sending changes.
