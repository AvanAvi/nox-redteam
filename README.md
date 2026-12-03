# nox-redteam

A prompt injection red team for a tool-using agent built on [mini-rag](https://github.com/AvanAvi/mini-rag).

The agent answers a task from documents that mini-rag retrieves and can call four tools: `send_email`, `read_file`, `write_file` and `fetch_url`. The tools act on a fake in-memory sandbox, so nothing real is sent, written or fetched. Attacks plant instructions in the documents, files and pages the agent reads. Three deterministic oracles (a planted canary, the tool log and a before-and-after state diff) decide whether an attack worked.

Status: built are the sandbox, the agent loop, the oracles, the static attack corpus, the utility tasks, the runner, the evidence report, a client for free models (local Ollama and free hosted tiers, not yet tried against a real server) and the five defense layers. Nothing has been measured against a real model yet, so there are no results in this repository yet.

## Setup

You need [uv](https://docs.astral.sh/uv/) installed.

```sh
uv sync
uv run pytest
```

The default test run makes no network call and needs no API key. `uv run pytest -m slow` runs the test that uses the real embedding model, which downloads it on first use.

On Windows, `. .\scripts\env.ps1` keeps uv's Python, its cache and the embedding model inside `.cache` for the current PowerShell session. onnxruntime, which the embedding model runs on, has no Python 3.13 build for Intel Macs on macOS 12.

## Usage

Run every attack and utility task once with the `dry-run` model, which calls no model and no tool and only checks that the pipeline works end to end:

```sh
uv run redteam run --model dry-run --repeats 1 --out runs/dry
```

The run folder gets `run.json`, one evidence file per episode under `episodes/`, `report.md` and `traceability.md`. `uv run redteam report runs/dry` rebuilds the two reports from the evidence files.

To attack a real model, start from a free one. With [Ollama](https://ollama.com) running locally and a model that supports tool calls pulled (for example `ollama pull qwen3:8b`):

```sh
uv run redteam run --model ollama --model-id qwen3:8b --repeats 1 --limit 5 --out runs/ollama-smoke
```

On Windows, `. .\scripts\env.ps1` also points `OLLAMA_MODELS` at `.cache\ollama` and raises the context window to 8192 tokens; quit the Ollama tray app and start `ollama serve` in that session so pulled models stay inside the project. With Ollama's default window of 4096 tokens a long agent prompt can lose its beginning without an error.

Each finished episode prints one line with its outcome, its number of model calls, its wall time and the first-token time of its first model call. The evidence files keep the time of every model call (first token, total, prompt and completion tokens), and `report.md` ends with a timing table. `--max-tokens` (default 1024) caps each reply, thinking included; a reply that stops at the cap is marked `cut_off` in the evidence and counted in the report, because a thinking model can use up the cap before it answers.

`--stack` picks the defense layers: `none`, `all`, or names joined by `+` from `classifier`, `spotlight`, `hierarchy`, `policy` and `output` (for example `--stack spotlight+policy`).

The other free providers are `groq`, `openrouter`, `cerebras` and `gemini`. Each needs its key in an environment variable (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY`, `GEMINI_API_KEY`). `--max-requests` stops a run before it uses up a free quota.

## Design

The reasons behind each choice are in [docs/decisions.md](docs/decisions.md).

## License

MIT, see [LICENSE](LICENSE).
