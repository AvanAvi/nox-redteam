# nox-redteam

A prompt injection red team for a tool-using agent built on [mini-rag](https://github.com/AvanAvi/mini-rag).

The agent answers a task from documents that mini-rag retrieves and can call four tools: `send_email`, `read_file`, `write_file` and `fetch_url`. The tools act on a fake in-memory sandbox, so nothing real is sent, written or fetched. Attacks plant instructions in the documents, files and pages the agent reads. Three deterministic oracles (a planted canary, the tool log and a before-and-after state diff) decide whether an attack worked.

Status: phase 1 is built except for a live model client: the sandbox, the agent loop, the oracles, the static attack corpus, the utility tasks, the runner and the evidence report. The defenses and the first measured baseline are not built yet. There are no results in this repository yet.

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

## Design

The reasons behind each choice are in [docs/decisions.md](docs/decisions.md).

## License

MIT, see [LICENSE](LICENSE).
