import json
from pathlib import Path

from sara_workflows.blob_storage_location import BlobStorageLocation
from sara_workflows.result import write_result


def test_write_result_serialises_locations_with_aliases(tmp_path: Path) -> None:
    path = tmp_path / "result.json"
    location = BlobStorageLocation(
        storageAccount="acct", blobContainer="container", blobName="blob.jpg"
    )

    write_result(path, {"value": 1.5, "outputBlobStorageLocation": location})

    assert json.loads(path.read_text()) == {
        "value": 1.5,
        "outputBlobStorageLocation": {
            "storageAccount": "acct",
            "blobContainer": "container",
            "blobName": "blob.jpg",
        },
    }
