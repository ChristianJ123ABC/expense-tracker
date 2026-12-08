#User authentication security tests for password rules, lockout, cookies, logging in and password rules
#Sources
#https://flask.palletsprojects.com/en/stable/testing/
#https://docs.pytest.org/en/stable/how-to/logging.html

import logging, uuid
import pytest
import backend
from helpers import testPassword

@pytest.fixture()
def client():
    backend.app.config.update({"TESTING": True})
    return backend.app.test_client()

#Creates new email and signs them in
def newEmail():
    return "auth-" + uuid.uuid4().hex[:12] + "@test.com"

def loggedIn(client):
    return client.get("/dashboard").status_code == 200     # 302 to /login when logged out


def test_register_rejects_short_password(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": "short9999"})     #9 characters
    client.post("/login", data={"email": email, "password": "short9999"})
    assert not loggedIn(client)

def test_register_rejects_password_equal_to_email(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": email})
    client.post("/login", data={"email": email, "password": email})
    assert not loggedIn(client)

def test_register_then_login_works(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    client.post("/login", data={"email": email, "password": testPassword})
    assert loggedIn(client)

def test_password_is_stored_hashed(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    with backend.app.app_context():
        cursor = backend.mysql.connection.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE email = %s", (email,))
        stored = cursor.fetchone()["password_hash"]
        cursor.close()
    assert stored != testPassword and testPassword not in stored and stored.startswith(("scrypt:", "pbkdf2:"))

def test_wrong_password_and_unknown_email_give_the_same_message(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    wrong = client.post("/login", data={"email": email, "password": "Wrong-password-1"}).get_data(as_text=True)
    unknown = client.post("/login", data={"email": newEmail(), "password": "Wrong-password-1"}).get_data(as_text=True)
    assert "Invalid email address or password." in wrong and "Invalid email address or password." in unknown

def test_five_failures_lock_the_account_even_for_the_right_password(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    for i in range(5):
        client.post("/login", data={"email": email, "password": "Wrong-password-1"})
    response = client.post("/login", data={"email": email, "password": testPassword})
    assert "Too many failed attempts" in response.get_data(as_text=True) and not loggedIn(client)

def test_lockout_ignores_email_capitals(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    for i in range(5):
        client.post("/login", data={"email": email.upper(), "password": "Wrong-password-1"})
    client.post("/login", data={"email": email, "password": testPassword})
    assert not loggedIn(client)

def test_success_resets_the_failure_count(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    for i in range(4):
        client.post("/login", data={"email": email, "password": "Wrong-password-1"})
    client.post("/login", data={"email": email, "password": testPassword})
    assert loggedIn(client)
    client.get("/logout")
    for i in range(4):
        client.post("/login", data={"email": email, "password": "Wrong-password-1"})
    client.post("/login", data={"email": email, "password": testPassword})
    assert loggedIn(client)

def test_logout_ends_the_session(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    client.post("/login", data={"email": email, "password": testPassword})
    client.get("/logout")
    assert not loggedIn(client)

def test_session_cookie_flags(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    cookie = client.post("/login", data={"email": email, "password": testPassword}).headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie

def test_failed_login_log_line_cannot_be_forged(client, caplog):
    with caplog.at_level(logging.WARNING):
        client.post("/login", data={"email": "x@test.com\nINFO fake line", "password": "Wrong-password-1"})
    messages = [r.getMessage() for r in caplog.records if "Failed login" in r.getMessage()]
    assert messages and all("\n" not in m for m in messages)

def test_login_discards_anything_already_in_the_session(client):
    email = newEmail()
    client.post("/register", data={"email": email, "password": testPassword})
    with client.session_transaction() as sess:
        sess["left-over"] = "x"                       #Makes session hold something before login
    client.post("/login", data={"email": email, "password": testPassword})
    with client.session_transaction() as sess:
        assert "left-over" not in sess and "user_id" in sess