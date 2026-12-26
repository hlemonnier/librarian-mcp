# Librarian MCP

[![Checks](https://github.com/hlemonnier/librarian-mcp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hlemonnier/librarian-mcp/actions/workflows/ci.yml) · [AGPL license](LICENSE) · [Upstream project](https://github.com/liana-banyan/librarian-mcp)

A local Model Context Protocol server that selects Markdown context for a task, compares document revisions and records benchmark measurements. This is **Hugo Lemonnier’s fork** of Liana Banyan’s project. It includes a fix for small context budgets and tests the response through a real MCP client.

<a name="quick-start-local-python-310"></a>

## Install

Use Python 3.10 or later. Install from this checkout to use its changes. The packaged example corpus lives in [preload/](preload/).

```bash
git clone https://github.com/hlemonnier/librarian-mcp.git
cd librarian-mcp
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -c 'from librarian_mcp.context import build_packet; print(build_packet("benchmark", max_tokens=50)["packet"])'
```

The example prints a short excerpt from the base document. To use the server, configure the [client connection](docs/getting-started.md) with the absolute path to the virtual environment’s `librarian-mcp` executable. It reads MCP messages from standard input and waits quietly for a client.

## What it does

| Tool | What to expect |
| --- | --- |
| `librarian_context` | A task-specific packet, its source files and version, an estimated token count and any truncation note. |
| `prose_provenance` | A comparison of a canonical document and a revision, including changes to headings, phrases and numbers. |
| `record_measurement` | One benchmark observation saved locally, including model, cost, accuracy and elapsed time. |
| `metrics_summary` | Results grouped by vendor and model for the recorded observations. |
| `opt_in_share` | A local preference, off by default. This version does not upload measurements. |

## `librarian_context` — Intent API

Call `librarian_context` with these MCP arguments.

```json
{
  "intent": "benchmark",
  "max_tokens": 500
}
```

| Intent | Included material |
| --- | --- |
| Empty string | Base document |
| `canonical` | Base and canonical values |
| `outreach` | Canonical material and outreach notes |
| `architecture` | Canonical material and architecture notes |
| `founder_voice` | Base and voice examples |
| `benchmark` | Base and benchmark notes |
| `operational` | Union of outreach and canonical material |

For multiple intents, send a JSON-encoded list as the `intent` string. The server counts the separators, removes lower-priority documents first and then shortens the highest-priority document if needed. Zero requests an empty packet. Counts use the `cl100k_base` encoding when available and a four-characters-per-token estimate otherwise. A different model’s tokenizer may count differently.

## `metrics_summary` — Schema

The result includes `total_calls`, `per_vendor` and `per_model`. The cumulative fields summarize measured accuracy and estimated baseline and cost differences. `since` identifies the time window. `opt_in_share` reports the local sharing preference.

## Client setup

### Why MCP (not a Cursor extension)

The server uses the same stdio transport for every client. Use the executable from the environment where you installed this fork.

### Claude Code

See [how to register the command](docs/getting-started.md#claude-code).

### Cursor

See the [server configuration example](docs/getting-started.md#cursor).

### Continue (VSCode / JetBrains)

See the [stdio connection instructions](docs/getting-started.md#continue-vscode--jetbrains).

## Development

### With optional dependencies

```bash
python -m pip install -e ".[dev,all]"
ruff check src/ tests/
mypy --strict src/librarian_mcp/
python -m pytest -q
```

The [stdio test](tests/test_stdio_budget.py) exercises the installed server through the MCP Python SDK. Include a small request and expected response for changes to a tool. Target `hlemonnier/librarian-mcp` for changes specific to this fork.

## Contributing

Send changes for this fork to [its pull requests](https://github.com/hlemonnier/librarian-mcp/pulls). Keep example data small and document the expected output.

## Status

This fork is installed from source. The upstream project maintains its own releases and hosted offerings.

### Why we built this

The [upstream rationale](docs/why-this-matters.md) describes the original motivation and benchmark. This fork focuses on reliable local context delivery.

### Pricing

This local installation uses no hosted subscription. The [historical upstream pricing notes](https://github.com/hlemonnier/librarian-mcp/blob/510685b43e5f59a9262e6cae6bcfda21899229c6/README.md#pricing) apply to the original project.

### Contact

For issues in this fork, include reproduction steps in a pull request. Upstream project contacts are listed in the [original documentation](https://github.com/hlemonnier/librarian-mcp/blob/510685b43e5f59a9262e6cae6bcfda21899229c6/README.md#contact).

## License

The original corpus and project are by Liana Banyan Corporation. The [license](LICENSE), [upstream contribution guide](BUILDING_TOGETHER.md), [bounty notes](BOUNTIES.md) and [project background](docs/why-this-matters.md) are retained here. The upstream benchmark claims describe its own evaluation.
