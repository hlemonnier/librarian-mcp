# Connect Librarian MCP

Install [this fork from source](../README.md#run-this-fork). An MCP client starts the executable and sends messages over standard input. Running the executable in a terminal by itself will wait for input.

## Find the command

From the repository root with the virtual environment active, print the full path.

```bash
python -c 'import shutil; print(shutil.which("librarian-mcp"))'
```

Use that path in the client’s stdio server settings. This is an example for clients with an `mcpServers` configuration.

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

## Try a request

Ask the client to list tools. You should see [five tools](../README.md#tools). Call `librarian_context` with the following arguments.

```json
{"intent": "benchmark", "max_tokens": 50}
```

The response should include a short `packet`, `r9v2_base.md` under `sections_included` and a `truncation_note`. A packet uses the [bundled preload](../preload/) selected by intent. The tool does not read a project’s working directory to build this packet.

For a document comparison, use `prose_provenance` with `canonical_path` and `candidate_path` pointing to two readable local text files. Set `keystones` or `canonical_numbers` to a JSON-encoded list of strings to check specific wording or figures.

## Storage and optional features

Context queries and benchmark measurements use local files under `~/.librarian-mcp/`. The sharing preference is off by default and this version has no upload endpoint. Install `python -m pip install -e ".[tokens]"` from this checkout for tokenizer-based counts. The first tokenizer run may download encoding data.

## Check the connection

If the server does not appear, verify the executable path and restart the client. To test the protocol without configuring a client, install the development dependencies and run the test below from the checkout.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_stdio_budget.py
```
