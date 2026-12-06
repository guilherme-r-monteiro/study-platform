# 0014. Structure-first units and passages, hybrid search, agent-written unit cards

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusSearch`, `SYS_STUDY_UnitCard`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`.

## Context

The corpus study of 2026-12-06 compared classic retrieval, structure-aware units, hierarchical summaries (RAPTOR), knowledge graphs (GraphRAG), a full LLM wiki and long-context reading.
The agent has two jobs: path design needs a compact view of the whole corpus; item writing needs the full, exact text of one unit.
The existing installation has page-bound chunks of 900 characters, BM25 in FTS5, a multilingual model with a 128-token input limit, and rank fusion. In its test, exact text access with a good locator mattered more than the vector model.

## Decision

- Each source becomes a tree of units from its own structure: embedded outline, then headings, then topic cuts, then fixed ranges. Leaf units hold passages with exact locators.
- The index text of a passage has a prefix: source title and section path.
- Search is BM25 (FTS5) plus vectors, fused by reciprocal rank (k = 60). A reranker is an option, off by default.
- The embedding model is multilingual with an input limit larger than the passage size, run through fastembed. A retrieval test on fixture questions chooses it in slice 5. The model name and version are stored with the vectors.
- The agent writes a unit card for each unit that a path needs, with citations. The platform checks each quote.
- The agent reads the full leaf unit to write items. Items cite passages, never cards.
- No knowledge graph, no corpus-wide summary tree, no full wiki.

## Alternatives

- **GraphRAG or LightRAG.** High build cost, weak traceability, weak entity merge across languages, and no gain on detail questions.
- **RAPTOR over the full corpus.** Needs an LLM call per cluster per level; the platform has no LLM client.
- **Classic retrieval only.** No global view for path design; chunks cut units in two.
- **Long-context reading only.** The full corpus does not fit a context; one leaf unit does, and that is the design.

## Consequences

- Path design and item writing get the input that each needs, with exact locators.
- The cards cost agent tokens only for the units that a path uses.
- The vectors are rebuilt when the model changes.
