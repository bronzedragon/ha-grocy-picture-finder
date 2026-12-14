import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ingress import IngressPrefixMiddleware


def test_non_supervisor_cannot_access_app_even_with_ingress_header():
    def downstream(environ, start_response):
        raise AssertionError("non-Supervisor request reached app")

    status = []
    middleware = IngressPrefixMiddleware(downstream)
    result = middleware({"REMOTE_ADDR": "192.0.2.1", "HTTP_X_INGRESS_PATH": "/fake"}, lambda s, h: status.append(s))
    assert status == ["403 Forbidden"]
    assert result == [b"Forbidden"]


def test_supervisor_ingress_prefix_is_preserved():
    def downstream(environ, start_response):
        assert environ["SCRIPT_NAME"] == "/api/hassio_ingress/example"
        start_response("200 OK", [])
        return [b"ok"]

    status = []
    middleware = IngressPrefixMiddleware(downstream)
    result = middleware({"REMOTE_ADDR": "172.30.32.2", "HTTP_X_INGRESS_PATH": "/api/hassio_ingress/example/"}, lambda s, h: status.append(s))
    assert status == ["200 OK"]
    assert result == [b"ok"]
