# read-aloud: read a text and get an audio grade

Worked example of an item type (`item-type@1`) that uses an audio grader. It was made with `organon plugin new --kind item-type --id read-aloud`.

| Part | Detail |
|---|---|
| Body | `{"prompt": Markdown, "text": string}`. The frame shows both |
| Answer | `{}` |
| Input | `{"files": [file_id]}`. The host page records or picks the audio and sends the file id |
| Grader | `kind_fields.audio_grader` is `fixture-audio-grader@1`. The grade service sends the recording and the reference `{"kind": "text", "text": body.text}` to it |
| Thresholds | Below 0.5 the rating is 1; from 0.9 it is 3 |
| `grade` | The manifest schema needs a `grade` field. `{"recipe": "self"}` is a placeholder, and the grade fixture holds a `rating` for it. The audio grader replaces it at run time |

Enable the grader for the path first. `enable_plugin` refuses `read-aloud` with `schema_violation` on the field `audio_grader` until then.

Check the plugin with `organon plugin check plugin-kit/examples/read-aloud`.
