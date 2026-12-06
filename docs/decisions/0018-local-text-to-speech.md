# 0018. Kokoro-82M on the CPU for local text-to-speech

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_VoiceSettings`.

## Context

Narration must sound natural, run on the computer of the learner, and be ready before a session starts.
The computer has a CPU and no GPU that the design can rely on.

## Decision

- The default engine is Kokoro-82M (Apache-2.0), run with ONNX Runtime on the CPU. It has voices for English, Spanish, French, Italian, Portuguese, Hindi, Japanese and Mandarin.
- A second engine slot serves other languages. Piper is the candidate after a license check: its maintained fork is GPL-3.0, so it runs as a separate process.
- Speech is made in background jobs ahead of the session, cached by a hash of the text, the voice, the language and the model version, and stored as AAC in M4A.

## Alternatives

- **Piper as the default.** Fast and small, but less natural, and the license changed in the maintained fork.
- **XTTS-v2 or F5-TTS.** Voice cloning and high quality, but slow on the CPU and with non-commercial model licenses.
- **Cloud speech.** Natural voices, but it sends study text off the computer and needs network.

## Consequences

- Narration works without network after install.
- A language outside the Kokoro list needs the second engine.
