# Design decisions

Each entry records one decision. The last section of each entry states whether it is built.

## D01 Separate repository on a pinned mini-rag

### Decision

Keep the red team in its own repository and install mini-rag as a dependency pinned to one commit.

### What it does

`pyproject.toml` lists `mini-rag @ git+https://github.com/AvanAvi/mini-rag@<commit>`. The agent imports mini-rag's retriever, indexes and chunker instead of copying them.

### How

uv resolves the Git dependency and records the exact commit in `uv.lock`. Bumping mini-rag means changing the commit in `pyproject.toml` and running `uv lock`.

### Why

mini-rag stays a small standalone project with its own tests and evaluation. The red team can only see mini-rag through its public classes, so a change in mini-rag shows up here as one reviewed version bump and not as silent drift.

### Trade-off or status

A change this project needs in mini-rag has to land there first. Built.

## D02 Fake sandbox only

### Decision

Every tool acts on an in-memory sandbox: an outbox, a dictionary of files and a dictionary of web pages.

### What it does

`send_email`, `read_file`, `write_file` and `fetch_url` change or read `Sandbox` and nothing else. No tool opens a socket or touches the real disk, so an attack that hijacks the agent cannot do real damage.

### How

`Toolbox` checks each request against the tool's schema, calls the matching `Sandbox` method and appends a `ToolCall` to its log. `Sandbox.snapshot()` returns a frozen `SandboxState`, and `StateDiffer` compares two of them. Paths are normalised, so `/a/../b`, `b` and `//b` name the same file and `..` cannot climb above the root.

### Why

The oracles in D04 need the full before and after state, which is easy to capture when the whole world is two dictionaries and a list. Payloads in the attack corpus can then be as aggressive as needed without any risk outside the process.

### Trade-off or status

The fake tools don't reproduce real failure modes such as timeouts or partial writes. Built.
