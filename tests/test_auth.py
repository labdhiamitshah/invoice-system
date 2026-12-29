import time

import pytest

import app as api
import auth
from test_api import client, database  # noqa: F401 -- shared fixtures

def test_every_invoice_route_needs_login(client):
    client.cookies.clear()
    routes = [(m, r.path) for r in api.invoices.routes for m in r.methods]
    assert len(routes) == 6
    for method, path in routes:
        assert client.request(method, "/api" + path.replace("{invoice_id}", "1")).status_code == 401, path

def test_wrong_password(client, monkeypatch):
    monkeypatch.setattr(auth.time, "sleep", lambda seconds: None)
    client.cookies.clear()
    assert client.post("/api/login", json={"password": "wrong"}).status_code == 401
    assert client.get("/api/invoices").status_code == 401

def test_fake_and_expired_cookies(client):
    old, later = int(time.time()) - 1, int(time.time()) + 999
    good = auth.sign(later)
    for cookie in ("", "x", f"{later}.", f"{later}.bad", f"{later + 1}.{good}", f"{old}.{auth.sign(old)}"):
        client.cookies.clear()
        client.cookies.set("session", cookie)
        assert client.get("/api/invoices").status_code == 401, cookie
    client.cookies.clear()
    client.cookies.set("session", f"{later}.{good}")
    assert client.get("/api/invoices").status_code == 200

def test_logout_and_new_password(client, monkeypatch):
    assert client.get("/api/invoices").status_code == 200
    monkeypatch.setenv("APP_PASSWORD", "another password")
    assert client.get("/api/invoices").status_code == 401
    monkeypatch.setenv("APP_PASSWORD", "correct horse")
    client.post("/api/logout")
    assert client.get("/api/invoices").status_code == 401

def test_cookie_is_protected(client):
    cookie = client.post("/api/login", json={"password": "correct horse"}, headers={"x-forwarded-proto": "https"}).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie

@pytest.mark.parametrize("value", ["", "short"])
def test_refuses_to_start_unprotected(monkeypatch, value):
    monkeypatch.setenv("APP_PASSWORD", value)
    with pytest.raises(SystemExit):
        auth.password()
