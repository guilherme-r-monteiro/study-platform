# media: audio and video ingestor

The built-in ingestor for audio files and the audio track of video files, on the contract `ingestor@1`.
faster-whisper transcribes on this computer. `organon setup` downloads the models once.

| Rule | Detail |
|---|---|
| Passages | Consecutive segments until at least 30 s, never more than 60 s unless one segment is longer. Locator `{"start_s", "end_s"}` |
| Chapters | The chapters of MP4 and M4A files are the units (`media_chapter`). A chapter without speech gives no unit |
| Topic cuts | Without chapters and at least 2 × `leaf_min_seconds`: a cut where neighbor windows of 45 s stop being similar (`topic_cut`) |
| Short media | One `page_range` unit. The pipeline then makes fixed time ranges |
| Language | The language of the source |
| Extra request params | `model_dir`, `threads`, `params.leaf_min_seconds` |
| Limits | The host gives this built-in worker 16 GiB of address space and 12 h for one ingest |
| Request loop | `ingest.py` calls `run()` itself: fastembed cannot start threads in the exit hook that starts the loop otherwise |

Without `model_dir`, as in the kit check, the worker reads the segments from `fixtures/stub/<file name>.json`.

Check the plugin with `organon plugin check plugins/builtin/media`.
