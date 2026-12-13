import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

INFO = {"dias_prova": 42}


class Handler(BaseHTTPRequestHandler):
    def _reply(self, payload: dict[str, object]) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self._reply(INFO)

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length", 0))
        echoed = json.loads(self.rfile.read(length) or b"{}")
        self._reply({"echo": echoed, "content_type": self.headers.get("content-type")})

    def log_message(self, format: str, *args: object) -> None:
        return


def serve(port: int) -> HTTPServer:
    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    import os
    from pathlib import Path

    Path(os.environ["STUB_PID_FILE"]).write_text(str(os.getpid()))
    serve(int(os.environ["PSCPP_PORTA"])).serve_forever()
