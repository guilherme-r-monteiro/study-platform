from fastapi.testclient import TestClient

GZIP = "gzip"
SMALL_BODY_OPERATION = "/api/v1/health"


def test_large_response_is_gzipped(client: TestClient) -> None:
    response = client.get("/js/render.js", headers={"Accept-Encoding": GZIP})

    assert response.status_code == 200
    assert response.headers["content-encoding"] == GZIP


def test_small_response_is_not_gzipped(client: TestClient) -> None:
    response = client.get(SMALL_BODY_OPERATION, headers={"Accept-Encoding": GZIP})

    assert response.status_code == 200
    assert "content-encoding" not in response.headers
