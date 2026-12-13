# Image regions

Shows an image and a list of labels. The learner chooses a label and taps the image. A mark is correct when it is inside a reference box of its label. The score is the number of correct marks divided by the number of reference regions. A second mark for the same label does not count.

`body.image.file` is a path under the subject `files/` folder. `add_items` rejects an item whose file does not exist. The host page reads the file from `/media/<subject_id>/<file>` and sends it to the frame as `body.image.data_url`. The limit is 4 MB. A larger image sets `body.image.too_large` and the frame sends the `error` code `image_too_large`.

Boxes are `[x0, y0, x1, y1]` with values from 0 to 1 of the image width and height.
