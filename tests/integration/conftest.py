"""Point every setting at a throwaway directory BEFORE the app modules are imported."""

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="pdr-test-"))
os.environ.setdefault("PDR_DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("PDR_SHARED_DRIVES_ROOT", str(_TMP / "drives"))
os.environ.setdefault("PDR_GROUND_TRUTH_PATH", str(_TMP / "hidden" / "truth.csv"))
os.environ.setdefault("PDR_DEMO_STATE_PATH", str(_TMP / "demo_state.json"))
# Exercise the object-store path end to end; MinIO uses the same code behind the S3 backend.
os.environ.setdefault("PDR_OBJECT_STORE", "local")
os.environ.setdefault("PDR_OBJECT_STORE_DIR", str(_TMP / "objects"))


@pytest.fixture(scope="session", autouse=True)
def _read_each_scan_once():  # noqa: ANN202
    """The suites seed the same corpus many times; OCR on identical bytes gives identical text."""
    from propdocs_engine.pdf import ocr

    original, seen = ocr.read_pages, {}

    def cached(path: Path, indexes: list[int]):  # noqa: ANN202
        key = (path.read_bytes(), tuple(indexes))
        if key not in seen:
            seen[key] = original(path, indexes)
        return seen[key]

    ocr.read_pages = cached
    yield
    ocr.read_pages = original
