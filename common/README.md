# common

Shared Python helpers for the SARA analysis workflows, installed as the
`sara-workflows` package.

## Installation

Add it as a git dependency in the workflow's `pyproject.toml`:

```toml
dependencies = [
  "sara-workflows @ git+https://github.com/equinor/sara-workflows.git@<ref>#subdirectory=common",
]
```

`<ref>` is a branch, tag or commit; `uv.lock` pins the resolved commit. Run
`uv lock --upgrade-package sara-workflows` to pick up a newer one. The image
build needs `git` to install it.

## Helpers

### `run_workflow`

The entrypoint for a workflow. It parses the SARA arguments with argparse,
sets up logging and OpenTelemetry, runs the handler inside a `cli.run` span
and `report_failure`, and writes the mapping the handler returns with
`write_result` (`--result-output-file`, default `/tmp/result.json`). Install
the `telemetry` extra.

```python
from sara_workflows.workflow import WorkflowArguments, run_workflow


def handle(arguments: WorkflowArguments[MyExtras]) -> dict[str, object]:
    ...
    return {"outputBlobStorageLocation": arguments.output_location}


if __name__ == "__main__":
    run_workflow(
        handle,
        description="My analyzer",
        settings=settings,
        extras_model=MyExtras,
        single_image_analyzer="my-analyzer",
    )
```

Set workflow-specific span attributes from the handler with
`trace.get_current_span().set_attributes(...)`.

### `report_failure`

Wrap a workflow's entrypoint so an escaping exception is written to
`/dev/termination-log` as `ExceptionType: message` before it is re-raised:

```python
from sara_workflows import report_failure

if __name__ == "__main__":
    with report_failure():
        app()
```

Kubernetes copies that file into the container's termination message, Argo
appends it to the step's message, and SARA shows it on the failed workflow
instead of only `Error (exit code 1)`. Outside Kubernetes the file does not
exist and nothing is written.

Exceptions raised before the wrapper is entered, such as settings or telemetry
set up at import time, are not reported. Neither are missing or unknown
command-line options, which exit with code 2 instead of raising.

### `BlobStorageLocation`

The blob reference SARA passes to a workflow, parsed from `storageAccount`,
`blobContainer` and `blobName`. It prints as `account/container/blob`.

### `cli_inputs`

Parsers for the JSON arguments SARA passes to every workflow. Invalid input
raises `ValueError`, so `report_failure` reports it.

```python
from sara_workflows.blob_storage_location import BlobStorageLocation
from sara_workflows.cli_inputs import (
    parse_extras,
    parse_input_blob_storage_locations,
    parse_output_blob_storage_location,
)

inputs = parse_input_blob_storage_locations(
    value, BlobStorageLocation, single_image_analyzer="my-analyzer"
)
output = parse_output_blob_storage_location(value, BlobStorageLocation)
extras = parse_extras(value, MyExtras)
```

`single_image_analyzer` rejects anything but exactly one input location.

### `blob_io`

`build_blob_service_client(storage_account, connection_string)` uses the
connection string when set and otherwise `DefaultAzureCredential` against the
account. `download_blob_to_bytes`/`upload_bytes_to_blob` and
`download_blob_to_file`/`upload_file_to_blob` read and write a
`BlobStorageLocation` in memory or through a local file; uploads overwrite.
`validate_storage_account` raises `ValueError` when a location's storage account
is not the one the workflow is configured for, and `validate_locations` checks
every input against the source account and every output against the
destination account. `resolve_expected_account` takes the configured account,
or the `AccountName` from the connection string. Install the `blob` extra.

### `image_blob_io`

`download_blob_to_image` returns a blob decoded as a numpy array and
`upload_image_to_blob` stores an array as a JPEG, dropping any alpha channel.
The workflow must also depend on `numpy` and `pillow`.

### `WorkflowSettings`

A `pydantic-settings` base class with the source and destination storage
accounts and connection strings, `OTEL_SERVICE_NAME` and
`OTEL_EXPORTER_OTLP_ENDPOINT`. Subclass it to add workflow-specific settings or
to override the service name default.

### `write_result`

`write_result(path, result)` writes the workflow result as JSON, serialising
pydantic models such as `BlobStorageLocation` by their camelCase aliases.

### `setup_logger` and `setup_open_telemetry`

`setup_logger()` configures console logging at INFO and the Azure SDK at
WARNING. `setup_open_telemetry(service_name, endpoint)` exports logs and traces
over OTLP/HTTP, so the endpoint is the collector's HTTP port (4318).

## Development

```bash
cd common
uv sync --extra dev
uv run pytest
uv run black --check . && uv run isort --check-only . && uv run mypy
```
