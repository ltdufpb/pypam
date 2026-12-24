"""Login, administration and pages."""

import re
import time

import pytest

from pypam import auth, config


def login(server, password, path="/login", username="testuser"):
    return server.post(path, json={"username": username, "password": password})


def test_student_login(server):
    assert login(server, "testpass").json() == {"success": True}
    assert login(server, "wrong").json() == {"success": False}


def test_logout(student):
    assert student.get("/me").json() == {"authenticated": True, "username": "testuser"}
    assert student.post("/logout").json() == {"success": True}
    assert student.get("/me").json() == {"authenticated": False}


def test_admin_manages_users(server):
    assert login(server, "admin123", "/admin/login", "admin").json()["success"]
    assert server.post("/admin/get_users").json()["users"] == ["testuser"]
    assert server.post("/admin/save_user", json={"username": "new", "password": "pass"}).json()["success"]
    assert server.post("/admin/get_users").json()["users"] == ["new", "testuser"]
    assert config.STUDENTS_FILE.stat().st_mode & 0o077 == 0
    assert server.post("/admin/delete_user", json={"username": "new"}).json()["success"]
    assert server.post("/admin/get_users").json()["users"] == ["testuser"]


@pytest.mark.parametrize("path", ["get_users", "save_user", "delete_user"])
def test_students_are_not_administrators(student, path):
    assert student.post(f"/admin/{path}", json={}).status_code == 403


def test_repeated_logins_are_blocked(server, monkeypatch):
    monkeypatch.setattr(config, "MAX_FAILED_ATTEMPTS", 2)
    monkeypatch.setattr(auth, "failed_logins", auth.TTLCache(maxsize=1000, ttl=3))
    for _ in range(2):
        assert login(server, "wrong").json() == {"success": False}
    assert "Wait" in login(server, "testpass").json()["msg"]
    time.sleep(3.1)
    assert login(server, "testpass").json()["success"]


def test_programs_need_a_login(server):
    server.cookies.clear()
    with server.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"t": "auth_error"}
    assert server.post("/replay", json={}).status_code == 403


def test_pages_link_files_with_fingerprints(server):
    for path in ("/", "/admin"):
        page = server.get(path).text
        links = re.findall(r'"(/(?:static|visualizer)/[^"]+)"', page)
        assert links
        for link in links:
            assert re.search(r"\?v=\w{12}$", link), link
            response = server.get(link)
            assert response.status_code == 200, link
            assert "immutable" in response.headers["cache-control"]


def test_student_page_uses_codemirror6(server):
    # CodeMirror 6 always edits through contenteditable, which iOS needs to offer "Paste".
    page = server.get("/").text
    assert "codemirror/5." not in page
    bundle = server.get(re.search(r'"(/static/codemirror\.js\?v=\w+)"', page)[1])
    assert "@codemirror/view@6." in bundle.text[:500]
    assert bundle.headers["content-encoding"] == "gzip"
