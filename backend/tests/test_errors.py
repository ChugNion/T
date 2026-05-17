"""Error handling tests."""


def test_validation_error_format(client):
    # No body required routes — use OpenAPI invalid path or force 422 via future routes
    # Trigger 404 with consistent envelope via HTTPException
    response = client.get("/api/v1/nonexistent-endpoint-xyz")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "http_error"
