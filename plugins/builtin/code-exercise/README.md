# code-exercise: code item with an editor

The built-in item type `code-exercise@1`, on the contract `item-type@1`.
The learner writes code in an editor, runs it against the visible tests and submits it.

| Part | Detail |
|---|---|
| Editor | CodeMirror 6 with Python highlight, one file per item (the `entry` file). The bundle is `frame/vendor/codemirror.bundle.js`. Make it again with `tools/vendor/build-codemirror.sh`; the script pins each version and writes `frame/vendor/BUNDLE.txt` |
| Run | The frame sends `run_request`. The host (`attachRunBridge` in `frame-host.js`) gets the visible tests with `get_item_tests`, runs them in the `python-wasm` runner frame and sends `run_result` |
| Submit | The frame sends `submit`. The host gets all tests with `get_item_tests`, runs them, sends the visible part of the result to the frame and calls `submit_input` with `{"files", "result"}` |
| Grade | The server grades with the `tests` recipe: passed tests divided by all tests. The feedback ends with `Hidden tests: <passed> of <all> passed.` |
| Hidden tests | `get_item_tests` returns hidden tests only for `scope: "all"` in an open session that holds the item. `submit_input` returns only the visible tests in `correct_answer` |

Check the plugin with `organon plugin check plugins/builtin/code-exercise`.
CodeMirror is licensed under MIT (`frame/vendor/LICENSE-codemirror.txt`).
