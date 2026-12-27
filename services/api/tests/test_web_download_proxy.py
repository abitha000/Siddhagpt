from pathlib import Path

ROUTE_FILE = (
    Path(__file__).resolve().parents[3]
    / "apps"
    / "web"
    / "app"
    / "api"
    / "knowledge"
    / "download"
    / "route.ts"
)


def test_download_proxy_forwards_admin_api_key_header():
    source = ROUTE_FILE.read_text(encoding="utf-8")
    assert 'request.headers.get("x-admin-api-key")' in source
    assert 'headers["x-admin-api-key"] = adminKey' in source
    assert "x-admin-key" not in source
