# fixture-audio-grader: pause grader

Worked example of an audio grader (`audio-grader@1`). It was made with `organon plugin new --kind audio-grader --id fixture-audio-grader`.
It has a server part, so its install needs the confirmation of the learner.

## Rule

1. Decode the recording with PyAV to mono 16 kHz.
2. Compute the RMS of each 50 ms window. A window below 1% of full scale is silent.
3. A run of silent windows of 1.0 s or more is one error `{"label": "pause", "message": "Pause of <n> s", "start_s", "end_s"}`. The times are the start of the first and the end of the last silent window, rounded to 0.05 s.
4. `score = 1 - silent seconds / duration`, rounded to 0.001.

The reference kind is `text`. The rule does not read the text.

## Fixtures

`build_fixtures.py` makes the fixtures from `tests/fixtures/corpus/es-recall-6s.wav`.
It resamples the clip to 16 kHz and adds a fixed room tone (seed 16, RMS 2% of full scale). The natural pauses of the clip stay above the silence limit, so the only silent run is the cut.

| File | Content | Expected |
|---|---|---|
| `fixtures/recordings/recording-gap.wav` | The 6 s clip with the samples from 2.0 s to 3.5 s set to 0 | One error from 2.0 s to 3.5 s, score 0.75 within 0.02 |
| `fixtures/recordings/recording-clean.wav` | The 6 s clip with the room tone | No error, score 1.0 |
| `fixtures/recording-gap.wav` | A copy of the gap recording, for the file inputs of the browser checks | Same as the gap recording |

Each `fixtures/recordings/<name>.json` holds the reference and the expected result. Check the plugin with `organon plugin check plugin-kit/examples/fixture-audio-grader`.
