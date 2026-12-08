# Retrieval test, December 2026

Date: 2026-12-08. Step: S05A. Tool: `tools/retrieval_test.py`.

## Set

- Public set: `tests/fixtures/retrieval/es-queries.json`, 12 queries on `tests/fixtures/corpus/es-quijote.md` (62 passages). Three exact quotes (Q1, Q2, Q3), three queries without diacritics and six paraphrases in Spanish or English.
- Existing set (`--legacy`): not run here. It needs the local `desempenho.sqlite` and `indice/base.sqlite` of the learner. Run it on that computer and add its numbers to this report.
- Machine: GitHub Actions `ubuntu-latest` runner, CPU only. Peak memory is the resident set size of the process that ran the variant.

## Results

| Variant | Model | Reranker | Hits in top 8 | Share | Build (s) | Peak memory (MB) | Size (GB) | Status |
|---|---|---|---|---|---|---|---|---|
| a Lexical only (current index) | - | - | 7/12 | 0.58 | 0.0 | 112.2 | 0 | ok |
| b Hybrid, prefix | sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | - | 11/12 | 0.92 | 2.21 | 906.0 | 0.22 | ok |
| c Hybrid, prefix | intfloat/multilingual-e5-large | - | 12/12 | 1.00 | 149.83 | 4982.3 | 2.24 | ok |
| d Hybrid, prefix | jinaai/jina-embeddings-v3 | - | 12/12 | 1.00 | 184.37 | 13721.0 | 2.29 | ok |
| e Best hybrid + reranker | intfloat/multilingual-e5-large | BAAI/bge-reranker-v2-m3 | 12/12 | 1.00 | 151.61 | 7969.9 | 4.51 | ok |

Misses per variant:

- a: the narrator does not want to remember the name of the village; from reading too much and sleeping too little his brain dried up and he lost his mind; el hidalgo limpia las armas viejas y oxidadas que eran de sus antepasados; he spends four days thinking of a name for his horse; he hits the muleteer on the head with his lance
- b: la razon de la sinrazon que a mi razon se hace
- c: none
- d: none
- e: none

## Choice

Rule: the smallest model (by file size) within 2 points of the best share, with an input limit larger than 400 tokens.

- chosen model: `intfloat/multilingual-e5-large`
- reranker on by default: `false`

The code uses the chosen model as `EMBEDDING_MODEL` in `organon/corpus/embedding.py`. The JSON of this run is `retrieval-test-2026-12.json`.


## Notes

- Variants c, d and e all find 12 of 12. The e5 model is smaller than jina-v3 and uses less memory (about 5 GB peak against about 14 GB), so e5 is chosen.
- The reranker gives no gain on this set (12 of 12 with and without it), so `rerank` stays off by default.
- The public set is small. Run the existing set (`--legacy`) on the computer of the learner before a change of the model.
