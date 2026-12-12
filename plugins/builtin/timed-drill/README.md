# Timed drill

Shows one stimulus at a time. The learner taps the category of each stimulus before `time_limit_ms` ends. The frame measures each response with `performance.now()` from the time the stimulus shows. At the limit the stimulus counts as `category: null` with `response_ms` equal to the limit.

A response is correct when its category equals the label and `response_ms` is not above the limit. The score is correct responses divided by the number of stimuli. The input stores `response_ms` of each answer. The drill starts when the frame becomes visible.
