import json
from pathlib import Path

import pytest
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk.trace import TracerProvider
from pydantic import BaseModel

from sara_workflows import workflow
from sara_workflows.settings import WorkflowSettings
from sara_workflows.workflow import WorkflowArguments, run_workflow

LOCATION = {"storageAccount": "acct", "blobContainer": "container", "blobName": "a.jpg"}


class _Extras(BaseModel):
    threshold: float


@pytest.fixture(autouse=True)
def _no_exporters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        workflow,
        "setup_open_telemetry",
        lambda *_: (TracerProvider(), LoggerProvider()),
    )


def _argv(result_file: Path) -> list[str]:
    return [
        "--input-blob-storage-locations",
        json.dumps([LOCATION]),
        "--output-blob-storage-location",
        json.dumps(LOCATION),
        "--extras",
        json.dumps({"threshold": 0.5}),
        "--result-output-file",
        str(result_file),
    ]


def test_run_workflow_passes_parsed_arguments_and_writes_result(
    tmp_path: Path,
) -> None:
    result_file = tmp_path / "result.json"

    def handler(arguments: WorkflowArguments[_Extras]) -> dict[str, object]:
        return {
            "threshold": arguments.extras.threshold,
            "outputBlobStorageLocation": arguments.output_location,
        }

    run_workflow(
        handler,
        description="test",
        settings=WorkflowSettings(),
        extras_model=_Extras,
        argv=_argv(result_file),
    )

    assert json.loads(result_file.read_text()) == {
        "threshold": 0.5,
        "outputBlobStorageLocation": LOCATION,
    }


def test_run_workflow_does_not_write_result_when_handler_fails(
    tmp_path: Path,
) -> None:
    result_file = tmp_path / "result.json"

    def handler(arguments: WorkflowArguments[_Extras]) -> dict[str, object]:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        run_workflow(
            handler,
            description="test",
            settings=WorkflowSettings(),
            extras_model=_Extras,
            argv=_argv(result_file),
        )

    assert not result_file.exists()
