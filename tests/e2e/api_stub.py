import json
from typing import Any

from playwright.sync_api import Page, Route

ACTIVE = {"subject_id": "s1", "path_id": "p1"}


class ApiStub:
    def __init__(self, page: Page, responses: dict[str, Any]) -> None:
        self.requests: list[tuple[str, dict[str, Any]]] = []
        self._responses = {"get_active": ACTIVE, "post_activity": {"accepted": True}, **responses}
        page.route("**/api/v1/*", self._handle)

    def bodies(self, op: str) -> list[dict[str, Any]]:
        return [body for name, body in self.requests if name == op]

    def _handle(self, route: Route) -> None:
        op = route.request.url.rsplit("/", 1)[1]
        if op not in self._responses:
            route.continue_()
            return
        self.requests.append((op, json.loads(route.request.post_data or "{}")))
        route.fulfill(status=200, content_type="application/json", body=json.dumps(self._responses[op]))
