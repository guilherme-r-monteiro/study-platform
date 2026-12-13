# rubric-task: open work graded with a rubric

The built-in item type `rubric-task@1`, on the contract `item-type@1`.
The learner adds a photo, drawing, file, video, audio or MIDI file, rates each criterion of the rubric, and submits.

| Part | Detail |
|---|---|
| Rubric | The `rubric` field of `add_items`: 1 to 10 criteria with a weight, and 2 to 6 levels each. Each level has a `score` from 0 to 1 in ascending order and a `description` |
| Files | The host page (`organon/web/static/js/inputs/file-input.js`) uploads each file with `upload_input_file` and sends `files_ready` with the file ids. The frame shows the rubric after that message |
| Input | `{"levels": {"<criterion_id>": <level index>}, "files": [file ids]}` |
| Grade | The `rubric` recipe: the weighted mean of the level scores. The grader is `self`, and the schedule updates in the same request. The agent grade of `put_agent_grade` never changes the schedule |
| Prompt and reference | The host shows the prompt above the frame, and the reference next to the uploaded media after the submit |

Check the plugin with `organon plugin check plugins/builtin/rubric-task`.
The grade fixtures hold the `rubric` next to the `input`, because the item, not the answer, stores the rubric.
