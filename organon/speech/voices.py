from organon.errors import ErrorCode, Invalid

DEFAULT_VOICES: dict[str, str] = {
    "es": "ef_dora",
    "en": "af_heart",
    "pt": "pf_dora",
    "fr": "ff_siwis",
    "it": "if_sara",
    "hi": "hf_alpha",
    "ja": "jf_alpha",
    "zh": "zf_xiaobei",
}


def primary_language(language: str) -> str:
    return language.split("-")[0].lower()


def resolve_voice(path_voice: str | None, language: str) -> str:
    if path_voice is not None:
        return path_voice
    voice = DEFAULT_VOICES.get(primary_language(language))
    if voice is None:
        raise Invalid(ErrorCode.VOICE_NOT_AVAILABLE, f"no voice for the language {language}", "language")
    return voice
