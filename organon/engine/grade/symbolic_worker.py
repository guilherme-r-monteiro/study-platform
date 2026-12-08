import json
import sys

from pydantic import JsonValue

from organon.engine.grade.model import SymbolicForm
from organon.engine.grade.symbolic import compare

CHECK_FAILED = "check_failed"


def _result(method: str, params: dict[str, JsonValue]) -> dict[str, JsonValue]:
    if method != "compare":
        return {}
    outcome = compare(params["typed"], params["reference"], params["variables"], SymbolicForm(params["form"]))
    return {"outcome": outcome.value}


def _reply(request: dict[str, JsonValue]) -> dict[str, JsonValue]:
    try:
        return {"id": request["id"], "result": _result(request["method"], request["params"])}
    except Exception as error:
        return {"id": request["id"], "error": {"code": CHECK_FAILED, "message": type(error).__name__}}


def main() -> None:
    for line in sys.stdin:
        print(json.dumps(_reply(json.loads(line))), flush=True)


if __name__ == "__main__":
    main()
