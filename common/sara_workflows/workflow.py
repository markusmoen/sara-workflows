"""Entrypoint shared by the workflows: parse SARA's arguments, run the handler, write its result."""

import argparse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from opentelemetry import trace
from pydantic import BaseModel

from sara_workflows.blob_storage_location import BlobStorageLocation
from sara_workflows.cli_inputs import (
    parse_extras,
    parse_input_blob_storage_locations,
    parse_output_blob_storage_location,
)
from sara_workflows.logger import setup_logger
from sara_workflows.open_telemetry import setup_open_telemetry
from sara_workflows.result import write_result
from sara_workflows.settings import WorkflowSettings
from sara_workflows.termination_message import report_failure


@dataclass(frozen=True)
class WorkflowArguments[ExtrasT: BaseModel]:
    input_locations: list[BlobStorageLocation]
    output_location: BlobStorageLocation
    extras: ExtrasT


def run_workflow[ExtrasT: BaseModel](
    handler: Callable[[WorkflowArguments[ExtrasT]], Mapping[str, object]],
    *,
    description: str,
    settings: WorkflowSettings,
    extras_model: type[ExtrasT],
    single_image_analyzer: str | None = None,
    argv: Sequence[str] | None = None,
) -> None:
    setup_logger()
    with report_failure():
        args = _parse_args(description, argv)
        tracer_provider, log_provider = setup_open_telemetry(
            settings.OTEL_SERVICE_NAME, settings.OTEL_EXPORTER_OTLP_ENDPOINT
        )
        try:
            arguments = WorkflowArguments(
                input_locations=parse_input_blob_storage_locations(
                    args.input_blob_storage_locations,
                    BlobStorageLocation,
                    single_image_analyzer=single_image_analyzer,
                ),
                output_location=parse_output_blob_storage_location(
                    args.output_blob_storage_location, BlobStorageLocation
                ),
                extras=parse_extras(args.extras, extras_model),
            )
            tracer = trace.get_tracer(settings.OTEL_SERVICE_NAME)
            with tracer.start_as_current_span(
                "cli.run", attributes=_span_attributes(arguments)
            ):
                result = handler(arguments)
            write_result(args.result_output_file, result)
        finally:
            tracer_provider.shutdown()
            log_provider.shutdown()


def _parse_args(description: str, argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--input-blob-storage-locations",
        required=True,
        help="JSON array of blob locations to analyze.",
    )
    parser.add_argument(
        "--output-blob-storage-location",
        required=True,
        help="JSON object describing the destination blob.",
    )
    parser.add_argument(
        "--extras",
        required=True,
        help="JSON object of per-workflow custom fields.",
    )
    parser.add_argument(
        "--result-output-file",
        type=Path,
        default=Path("/tmp/result.json"),
        help="Local path to write the result JSON object to.",
    )
    return parser.parse_args(argv)


def _span_attributes[ExtrasT: BaseModel](
    arguments: WorkflowArguments[ExtrasT],
) -> dict[str, str]:
    attributes = {
        "dst.container": arguments.output_location.blob_container,
        "dst.blob": arguments.output_location.blob_name,
    }
    if arguments.input_locations:
        attributes["src.container"] = arguments.input_locations[0].blob_container
        attributes["src.blob"] = arguments.input_locations[0].blob_name
    return attributes
