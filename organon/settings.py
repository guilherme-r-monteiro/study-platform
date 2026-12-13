import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

DEFAULT_PORT = 8770
LOOPBACK_HOST = "127.0.0.1"
TEST_MODE_ON = "1"
DEFAULT_FSRS_MIN_REVIEWS = 1000


def default_job_threads() -> int:
    return max(1, (os.cpu_count() or 1) // 3)


class Settings(BaseModel):
    home: Path = Path.home() / ".organon"
    port: int = DEFAULT_PORT
    host: Literal["127.0.0.1"] = LOOPBACK_HOST
    test_mode: bool = False
    job_threads: int = default_job_threads()
    fsrs_min_reviews: int = DEFAULT_FSRS_MIN_REVIEWS
    legacy_port: int | None = None


def load_settings() -> Settings:
    defaults = Settings()
    return Settings(
        home=Path(os.environ.get("ORGANON_HOME") or defaults.home).expanduser(),
        port=int(os.environ.get("ORGANON_PORT") or defaults.port),
        test_mode=os.environ.get("ORGANON_TEST_MODE") == TEST_MODE_ON,
        job_threads=int(os.environ.get("ORGANON_JOB_THREADS") or defaults.job_threads),
        fsrs_min_reviews=int(os.environ.get("ORGANON_FSRS_MIN_REVIEWS") or defaults.fsrs_min_reviews),
        legacy_port=int(os.environ["ORGANON_LEGACY_PORT"]) if os.environ.get("ORGANON_LEGACY_PORT") else None,
    )
