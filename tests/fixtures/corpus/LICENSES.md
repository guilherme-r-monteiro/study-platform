# Fixture corpus: origins and licenses

All text and audio of this corpus are in the public domain.

Origin files:

- Gutenberg text: https://www.gutenberg.org/cache/epub/2000/pg2000.txt (SHA-256 of the file used: 8a3738c61aa507f2319fad526a886c2de74c17c7ba1d64726c53d3591fa62321)
- LibriVox recording: https://archive.org/download/don_quijote_vol1_0706_librivox/quijote_vol1_01_cervantes_64kb.mp3 (SHA-256 checked by the builder: a8ea0f202fad4fbcb41353d3ab334c9680b56474598c068b1cdac88d06a53cc4)

Rebuild command, from the repository root (needs network and the packages of `tools/verify/requirements.txt`, `ebooklib==0.21` and `python-pptx==1.0.2`):

```bash
python tools/fixtures/build_corpus.py --origin-dir <folder for the two origin files> --out tests/fixtures/corpus
```

The committed files are the reference. The verifier checks them with `sha256sum -c MANIFEST.sha256` and never builds them again.

| File | Origin URL | Author | License | Build command |
|---|---|---|---|---|
| es-quijote.md | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Gutenberg text, chapters 1 to 3 of part 1, as Markdown |
| es-quijote-toc.pdf | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote.md with PyMuPDF, with outline |
| es-quijote-headings.pdf | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote.md with PyMuPDF, without outline |
| es-quijote-scanned.pdf | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote-toc.pdf with PyMuPDF: page 2 is an image |
| es-quijote.epub | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote.md with EbookLib |
| es-quijote.html | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote.md, chapter 1 |
| es-quijote.pptx | https://www.gutenberg.org/cache/epub/2000/pg2000.txt | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; Built from es-quijote.md with python-pptx, chapter 1 |
| es-quijote-90s.m4a | https://archive.org/download/don_quijote_vol1_0706_librivox/quijote_vol1_01_cervantes_64kb.mp3 | Miguel de Cervantes Saavedra; read by LibriVox volunteers | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; LibriVox recording, seconds 0 to 90, mono AAC 64 kbit/s, built with PyAV |
| es-quijote-20s.mp4 | https://archive.org/download/don_quijote_vol1_0706_librivox/quijote_vol1_01_cervantes_64kb.mp3 | Miguel de Cervantes Saavedra; read by LibriVox volunteers | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; LibriVox recording, seconds 0 to 20, with one still frame, H.264 and AAC, built with PyAV |
| es-recall-6s.wav | https://archive.org/download/don_quijote_vol1_0706_librivox/quijote_vol1_01_cervantes_64kb.mp3 | Miguel de Cervantes Saavedra; read by LibriVox volunteers | Public domain | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; LibriVox recording, seconds 10 to 16, PCM s16le 48 kHz mono, built with PyAV |
| drawing.png | none (drawn by the builder) | Organon project | Apache-2.0 | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`; three boxes and two arrows with PyMuPDF |
| expected/*.json | none (written by the builder from the section plan) | Organon project | Apache-2.0 | `python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus` |
