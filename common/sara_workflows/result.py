import json
import logging
from collections.abc import Mapping
from pathlib import Path

from pydantic_core import to_jsonable_python

logger = logging.getLogger(__name__)


def write_result(path: Path, result: Mapping[str, object]) -> None:
    path.write_text(json.dumps(to_jsonable_python(result, by_alias=True)))
    logger.info(f"Result written: {result}")
