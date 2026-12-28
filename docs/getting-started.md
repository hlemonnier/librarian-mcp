# Getting Started with Librarian MCP

## Prerequisites

Use Python 3.10+ and a client that supports local MCP servers.

## Installation

### From source (recommended during alpha)

Install [this fork from source](../README.md#install). An MCP client starts the executable and sends messages over standard input. Running the executable in a terminal by itself will wait for input.

<a name="from-pypi-coming-soon"></a>

### Package releases

The [upstream installation notes](https://github.com/hlemonnier/librarian-mcp/blob/510685b43e5f59a9262e6cae6bcfda21899229c6/docs/getting-started.md#from-pypi-coming-soon) describe its packaging plans. To get this fork’s changes, use the source checkout above.

## Quick Start

### 1. Create a canonical source file

For a document comparison, keep the original text in one file and save your revision in another. The example below can also run without those files. It uses the small collection of documents included with the server.

### 2. Connect to your AI client

#### Find the command

From the repository root with the virtual environment active, print the full path.

```bash
python -c 'import shutil; print(shutil.which("librarian-mcp"))'
```

Use that path in the client’s stdio server settings.

#### Claude Code

With the environment active, register the executable by its full path.

```bash
claude mcp add librarian -- "$(command -v librarian-mcp)"
```

#### Cursor

Use the following `mcpServers` entry, replacing the example path with the one printed above.

```json
{
  "mcpServers": {
    "librarian": {
      "command": "/absolute/path/to/librarian-mcp/.venv/bin/librarian-mcp",
      "args": []
    }
  }
}
```

On Windows the executable is under `.venv/Scripts/`. Specify the executable directly so the client uses the same environment as the terminal.

#### Continue (VSCode / JetBrains)

Create a local stdio server named `librarian` in your client configuration. Set the command to the absolute path above and leave the argument list empty.

## 3. Use the tools

Ask the client to list tools. You should see [five tools](../README.md#what-it-does). Call `librarian_context` with the following arguments.

```json
{"intent": "benchmark", "max_tokens": 50}
```

The response should include a short `packet`, `r9v2_base.md` under `sections_included` and a `truncation_note`. A packet uses the [bundled preload](../preload/) selected by intent. The tool does not read a project’s working directory to build this packet.

To compare two local text files, call `prose_provenance` with paths the server can read. For example, save “Annual report. Observed 12 sites and 2,267 visits.” in `old.md` and “Annual study. Observed 120 sites and 2,267 visits.” in `new.md`. Replace the paths below with the full paths to those files.

```json
{
  "canonical_path": "/path/to/old.md",
  "candidate_path": "/path/to/new.md",
  "keystones": ["Annual", "report"],
  "canonical_numbers": [12, "2,267"]
}
```

Look for `report` in `keystones_missing` and `12` in `canonical_numbers_missing`. The comparison keeps `Annual` and `2,267`. It only checks terms present in the original file. Use strings to preserve formatting such as `2,267` or `5%`. Clients that send JSON-encoded lists as strings also work.

## Optional Dependencies

Context queries and benchmark measurements use local files under `~/.librarian-mcp/`. The sharing preference is off by default and this version has no upload endpoint. Install `python -m pip install -e ".[tokens]"` from this checkout for tokenizer-based counts. The first tokenizer run may download encoding data.

## Troubleshooting

If the server does not appear, verify the executable path and restart the client. To test the protocol without configuring a client, install the development dependencies and run the test below from the checkout.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_stdio_budget.py
```

## What's Next

Try the [document comparison and measurement tools](../README.md#what-it-does), or read the [contribution guide](../BUILDING_TOGETHER.md).

## License

See the [AGPL license](../LICENSE) included with this checkout.
