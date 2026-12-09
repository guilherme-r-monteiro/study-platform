from pathlib import Path

import pytest

from organon.corpus.synonyms import expand, load_pairs
from organon.errors import ErrorCode, Invalid


def test_expansion_from_subject_file(tmp_path: Path) -> None:
    files = tmp_path / "files"
    files.mkdir()
    (files / "synonyms.csv").write_text("hidalgo,nobleman\n", encoding="utf-8")
    pairs = load_pairs(tmp_path)
    assert pairs == [("hidalgo", "nobleman")]
    assert expand("the Nobleman of La Mancha", pairs) == ["the hidalgo of La Mancha"]
    assert expand("vivía un hidalgo", pairs) == ["vivía un nobleman"]
    assert expand("a village", pairs) == []
    assert load_pairs(tmp_path / "none") == []


def test_file_not_utf8_is_unreadable(tmp_path: Path) -> None:
    files = tmp_path / "files"
    files.mkdir()
    (files / "synonyms.csv").write_bytes("hidalgo,se\xf1or\n".encode("latin-1"))
    with pytest.raises(Invalid) as raised:
        load_pairs(tmp_path)
    assert raised.value.code == ErrorCode.UNREADABLE_FILE
