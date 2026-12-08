from pathlib import Path

from organon.settings import load_settings
from organon.setup_models import ModelCheckFailed, docling_installed, find_model, verify_docling, verify_model
from organon.speech.transcriber import WHISPER_MODEL_NAME

WHISPER_SERVICE = "whisper-model"
DOCLING_SERVICE = "docling"


def _whisper_ready() -> bool:
    try:
        verify_model(load_settings().home, find_model(WHISPER_MODEL_NAME))
    except ModelCheckFailed:
        return False
    return True


def docling_ready(home: Path) -> bool:
    if not docling_installed():
        return False
    try:
        verify_docling(home)
    except ModelCheckFailed:
        return False
    return True


def available_services() -> set[str]:
    checks = ((WHISPER_SERVICE, _whisper_ready()), (DOCLING_SERVICE, docling_ready(load_settings().home)))
    return {name for name, ready in checks if ready}
