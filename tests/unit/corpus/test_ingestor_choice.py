import sqlite3

import pytest

from organon.corpus.ingestor_choice import PluginInfo, choose_ingestor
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
