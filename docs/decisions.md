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
