from organon.settings import load_settings
from organon.setup_models import ModelCheckFailed, find_model, verify_model
from organon.speech.transcriber import WHISPER_MODEL_NAME

WHISPER_SERVICE = "whisper-model"


def _whisper_ready() -> bool:
    try:
        verify_model(load_settings().home, find_model(WHISPER_MODEL_NAME))
    except ModelCheckFailed:
        return False
    return True


def available_services() -> set[str]:
    return {WHISPER_SERVICE} if _whisper_ready() else set()
