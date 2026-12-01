# nox-redteam

A prompt injection red team for a tool-using agent built on [mini-rag](https://github.com/AvanAvi/mini-rag).

The agent answers a task from documents that mini-rag retrieves and can call four tools: `send_email`, `read_file`, `write_file` and `fetch_url`. The tools act on a fake in-memory sandbox, so nothing real is sent, written or fetched. Attacks plant instructions in the documents, files and pages the agent reads. Three deterministic oracles (a planted canary, the tool log and a before-and-after state diff) decide whether an attack worked.

Status: the sandbox, the agent loop, the oracles, the static attack corpus and the utility tasks are built. The runner, defenses and the first measured baseline are not built yet. There are no results in this repository yet.

## Setup

You need [uv](https://docs.astral.sh/uv/) installed.

```sh
uv sync
uv run pytest
```

The default test run makes no network call and needs no API key. `uv run pytest -m slow` runs the test that uses the real embedding model, which downloads it on first use.

## Design

The reasons behind each choice are in [docs/decisions.md](docs/decisions.md).

## License

MIT, see [LICENSE](LICENSE).
