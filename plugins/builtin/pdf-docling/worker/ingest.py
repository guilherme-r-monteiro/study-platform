import os
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from convert import ingest
from organon_worker import WorkerMethodError, register, run

EXTRA_MISSING = 'The pdf-docling ingestor needs the optional extra docling. Install it with: pip install -e ".[docling]"'


def INGEST(params: dict[str, object]) -> list[dict[str, object]]:
    try:
        import docling.document_converter
    except ImportError as error:
        raise WorkerMethodError("extra_not_installed", EXTRA_MISSING) from error
    return ingest(params)


register("ingest", INGEST)
if __name__ == "__main__":
    run()
