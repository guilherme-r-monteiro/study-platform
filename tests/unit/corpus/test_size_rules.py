from organon.corpus.size_rules import apply_size_rules
from organon.corpus.structure import CorpusParams
from corpus.corpus_helpers import leaf, leaf_titles, parent, tree

PARAMS = CorpusParams(leaf_min_words=100, leaf_max_words=6000)


def test_small_leaf_merges_with_next_sibling() -> None:
    shaped = apply_size_rules(tree(parent("Book", [leaf("A", [40]), leaf("B", [200]), leaf("C", [300]), leaf("D", [40])])), PARAMS)
    leaves = shaped.leaves()
    assert leaf_titles(shaped) == ["A", "C"]
    assert [node.words for node in leaves] == [240, 340]


def test_large_leaf_splits_at_passage_ends() -> None:
    big = leaf("Big", [1000] * 13)
    shaped = apply_size_rules(tree(big), CorpusParams(leaf_min_words=1000, leaf_max_words=6000))
    leaves = shaped.leaves()
    assert len(leaves) == 3
    assert all(node.words <= 6000 for node in leaves)
    assert sum(node.words for node in leaves) == 13000
    assert [p for node in leaves for p in node.passages] == list(big.passages)


def test_no_merge_across_parents() -> None:
    shaped = apply_size_rules(tree(parent("One", [leaf("A", [40])]), parent("Two", [leaf("B", [40])])), PARAMS)
    assert leaf_titles(shaped) == ["A", "B"]
    assert [len(root.children) for root in shaped.roots] == [1, 1]
