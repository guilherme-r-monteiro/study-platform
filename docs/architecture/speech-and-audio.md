# Speech and audio

The platform turns narration texts into speech, and recordings into text, on the computer of the learner.
No audio and no text leaves the computer.

Satisfies: `SYS_STUDY_NarrationText`, `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_VoiceSettings`, `SYS_STUDY_AudioRecall`, `SYS_STUDY_TextExtraction`.
Components: `CMP_Speech`, `CMP_Transcriber`, `CMP_StudyViews`.
Decision: [0018](../decisions/0018-local-text-to-speech.md).

## 1. Text to speech

```mermaid
flowchart TB
    agent[Agent: put_narration for an item or a unit] --> store[Narration text stored with its item and its source unit]
    store --> key[Key: hash of text, voice, language and model version]
    key --> cached{Speech file with this key exists?}
    cached -->|yes| ready[Ready]
    cached -->|no| job[Speech job, low priority]
    job --> engine[Text-to-speech engine on the CPU]
    engine --> file[Audio file: AAC in M4A]
    file --> ready
    ready --> listen[Listen section: audio, text, source link, speed]
```

| Part | Choice |
|---|---|
| Default engine | Kokoro-82M (Apache-2.0), run with ONNX Runtime on the CPU. It has natural voices for English, Spanish, French, Italian, Portuguese, Hindi, Japanese and Mandarin |
| Other languages | A second engine slot. Piper is the candidate; check its license first, because the maintained fork is GPL-3.0. It runs as a separate process, so its license does not reach the platform code |
| Engine interface | `synthesize(text, voice, language) -> audio`. A new engine is one class on this interface; it is not a plugin kind, because the platform needs at most two |
| Text preparation | Markdown is turned into plain text; math is read as its text form where it has one, else left out; code blocks are left out |
| Output | AAC in M4A through PyAV (installed), which plays on iPhone and Android browsers |
| Cache | One file per key at `files/speech/<key>.m4a`. The same text with the same voice is made once |
| Ahead of time | The session builder asks for the speech of each narration in the next prepared sessions. The job runs at low priority and ends before the session starts (`SYS_STUDY_SpeechAhead`) |
| Settings | Voice and language per path (`SYS_STUDY_VoiceSettings`), changed in the Path setup section |

The model files download once at install. After that, speech needs no network.

## 2. Speech to text

| Use | Rule |
|---|---|
| Audio and video sources | The `media` ingestor transcribes with faster-whisper (installed, 1.2.1), with segment times, in the language of the source (`SYS_STUDY_TextExtraction`) |
| Spoken recall | The recall recording uploads after it ends. A high-priority job transcribes it. The recall view shows the transcript when it is ready; the learner can mark idea units before that (`SYS_STUDY_AudioRecall`) |
| Model | `small` with int8 on the CPU by default; a larger model is a setting. The existing installation measured about 4 times real time on the CPU |
| Priority | Recall transcripts first, then sources. Background work uses about a third of the CPU cores, as the existing transcriber does |

A transcript is made by the algorithm, never by the agent. The agent can read it through the API.

## 3. Reuse from the existing installation

| Existing part | Use | Change |
|---|---|---|
| `pscpp/audio.py`, `pscpp/transcritor.py`: faster-whisper, background batches, low priority, pause and resume | Transcriber | Language from the source or the path; queue by session need |
| `av==16.0.1` pin | Kept | The pin protects faster-whisper |
| Playback bar of the current interface: speed, ±15 s, position per recording, lock-screen controls | Listen and Watch sections | Moved into the new modules |
