"""Reset everything: DB schema, property master, sources, messy corpus, ground truth.

Usage (from the repository root):  python -m propdocs_engine.cli.seed_all
"""

import shutil
from pathlib import Path

from propdocs_core.config import SETTINGS
from propdocs_core.constants import SourceKind
from propdocs_core.db import init_db, session_scope
from propdocs_core.models import Property, Source
from propdocs_engine.seed.build_corpus import GDRIVE_DIR, SHAREPOINT_DIR, CorpusBuilder, write_demo_state, write_truth
from propdocs_engine.seed.load_properties import load_properties


def _empty(folder: Path) -> None:
    # Not the folder itself: it may be a mounted volume.
    for entry in folder.iterdir() if folder.exists() else ():
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def main() -> None:
    """Rebuild the demo. Properties are saved last, so a start that was cut short begins again."""
    init_db(drop=True)
    props = load_properties(SETTINGS.KC_DATA_PATH, SETTINGS.PROPERTY_COUNT, SETTINGS.SEED)
    with session_scope() as session:
        rows = [Property(**vars(p), state="WA") for p in props]
        session.add_all(rows)
        session.flush()
        ids = [r.id for r in rows]
        for name, folder, kind in (
            ("SharePoint - Leasing & Legal", SHAREPOINT_DIR, SourceKind.LOCAL_FOLDER),
            ("Google Drive - Marketing", GDRIVE_DIR, SourceKind.LOCAL_FOLDER),
        ):
            session.add(Source(name=name, kind=kind, root=str(SETTINGS.SHARED_DRIVES_ROOT / folder)))

        _empty(SETTINGS.SHARED_DRIVES_ROOT)
        builder = CorpusBuilder(SETTINGS.SHARED_DRIVES_ROOT, props, ids, SETTINGS.SEED)
        truth = builder.build()
        write_truth(truth, SETTINGS.GROUND_TRUTH_PATH)
        write_demo_state(SETTINGS.DEMO_STATE_PATH, builder)

    buckets: dict[str, int] = {}
    for row in truth:
        buckets[row.bucket] = buckets.get(row.bucket, 0) + 1
    print(f"properties: {len(props)}  files: {len(truth)}  buckets: {buckets}")
    print(f"demo property id: {builder.demo_property_id}  conflict ids: {builder.conflict_ids}")


if __name__ == "__main__":
    main()
