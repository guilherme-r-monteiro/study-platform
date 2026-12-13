from organon.engine.grade.model import DrillAnswer, DrillBody, DrillGiven, DrillResponse, GradeResult, JsonObject, parse_shape

ANSWER_PREFIX = "answer."
BODY_PREFIX = "body."


def grade_drill(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    limit = parse_shape(DrillBody, body, BODY_PREFIX).time_limit_ms
    labels = parse_shape(DrillAnswer, answer, ANSWER_PREFIX).labels
    responses = {response.stimulus_id: response for response in parse_shape(DrillGiven, given).responses}
    correct = [stimulus for stimulus, label in labels.items() if _is_correct(responses.get(stimulus), label, limit)]
    missed = [stimulus for stimulus in labels if stimulus not in correct]
    return GradeResult(score=len(correct) / len(labels) if labels else 1.0, feedback=_feedback(correct, missed, responses, len(labels)))


def _is_correct(response: DrillResponse | None, label: str, limit: int) -> bool:
    return response is not None and response.category == label and response.response_ms <= limit


def _feedback(correct: list[str], missed: list[str], responses: dict[str, DrillResponse], total: int) -> str:
    lines = [f"{len(correct)} of {total} correct."]
    if correct:
        mean = sum(responses[stimulus].response_ms for stimulus in correct) / len(correct)
        lines.append(f"Mean time of the correct answers: {round(mean)} ms.")
    if missed:
        lines.append(f"Wrong or too slow: {', '.join(missed)}.")
    return "\n".join(lines)
