import sqlite3
from dataclasses import replace

import pytest

from organon.corpus import ingestor_choice
from organon.corpus.ingestor_choice import PluginInfo, choose_ingestor, default_warnings
from organon.corpus.structure import CorpusParams
from organon.errors import Invalid
from organon.kit.manifest import PluginKind
from organon.plugins.index_file import PluginState


def source(raw_path: str) -> sqlite3.Row:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn.execute("SELECT ? AS raw_path, NULL AS origin_path, NULL AS origin_url", (raw_path,)).fetchone()


def ingestor(plugin_id: str, extensions: tuple[str, ...], state: PluginState = PluginState.CONFIRMED) -> PluginInfo:
    return PluginInfo(plugin_id, "1.0.0", PluginKind.INGESTOR, state, extensions, ())


PLUGINS = [
    ingestor("pending-md", (".md",), PluginState.AWAITING_CONFIRMATION),
    ingestor("text", (".md", ".txt")),
    ingestor("fancy-md", (".md",)),
    PluginInfo("notes", "1.0.0", PluginKind.TOOL, PluginState.CONFIRMED, (), ()),
]


def test_forced_then_default_then_file_type() -> None:
    markdown = source("files/raw/abc.md")
    defaults = CorpusParams(default_ingestors={"md": "fancy-md"})
    assert choose_ingestor(markdown, "forced", PLUGINS, defaults) == "forced"
    assert choose_ingestor(markdown, None, PLUGINS, defaults) == "fancy-md"
    assert choose_ingestor(markdown, None, PLUGINS, CorpusParams(default_ingestors={"md": "pending-md"})) == "text"
    assert choose_ingestor(markdown, None, PLUGINS, CorpusParams()) == "text"
    with pytest.raises(Invalid) as raised:
        choose_ingestor(source("files/raw/abc.pdf"), None, PLUGINS, CorpusParams())
    assert raised.value.code == "no_ingestor_for_type"


def test_pdf_default_then_pdf_with_a_warning_when_the_default_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    book = source("files/raw/abc.pdf")
    plugins = [ingestor("other-pdf", (".pdf",)), ingestor("pdf", (".pdf",))]
    assert choose_ingestor(book, None, plugins, CorpusParams()) == "pdf"
    assert default_warnings(book, None, "pdf", plugins, CorpusParams()) == []
    monkeypatch.setattr(ingestor_choice, "DEFAULT_PDF_INGESTOR", "pdf-docling")
    assert choose_ingestor(book, None, plugins, CorpusParams()) == "pdf"
    assert [w.code for w in default_warnings(book, None, "pdf", plugins, CorpusParams())] == ["default_ingestor_unavailable"]
    assert default_warnings(book, "pdf", "pdf", plugins, CorpusParams()) == []
    assert default_warnings(book, None, "pdf", plugins, CorpusParams(default_ingestors={"pdf": "pdf"})) == []
    assert default_warnings(source("files/raw/abc.md"), None, "text", PLUGINS, CorpusParams()) == []


def test_an_ingestor_without_its_service_is_never_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    book = source("files/raw/abc.pdf")
    missing = replace(ingestor("pdf-docling", (".pdf",)), available=False)
    plugins = [missing, ingestor("pdf", (".pdf",))]
    monkeypatch.setattr(ingestor_choice, "DEFAULT_PDF_INGESTOR", "pdf-docling")
    assert choose_ingestor(book, None, plugins, CorpusParams()) == "pdf"
    assert choose_ingestor(book, None, plugins, CorpusParams(default_ingestors={"pdf": "pdf-docling"})) == "pdf"
    assert [w.code for w in default_warnings(book, None, "pdf", plugins, CorpusParams())] == ["default_ingestor_unavailable"]
