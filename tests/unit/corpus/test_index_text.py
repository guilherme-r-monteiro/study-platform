from organon.corpus.index import index_text


def test_prefix_has_source_and_section_path() -> None:
    text = index_text("Don Quijote", ["Capítulo 1", "1.1"], "En un lugar de la Mancha")
    assert text.startswith("Don Quijote › Capítulo 1 › 1.1 › ")
    assert text.endswith("En un lugar de la Mancha")
