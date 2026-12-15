"""Point every setting at a throwaway directory BEFORE the app modules are imported."""

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="pdr-test-"))
os.environ.setdefault("PDR_DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("PDR_SHARED_DRIVES_ROOT", str(_TMP / "drives"))
os.environ.setdefault("PDR_GROUND_TRUTH_PATH", str(_TMP / "hidden" / "truth.csv"))
os.environ.setdefault("PDR_DEMO_STATE_PATH", str(_TMP / "demo_state.json"))
# Exercise the object-store path end to end; MinIO uses the same code behind the S3 backend.
os.environ.setdefault("PDR_OBJECT_STORE", "local")
os.environ.setdefault("PDR_OBJECT_STORE_DIR", str(_TMP / "objects"))
