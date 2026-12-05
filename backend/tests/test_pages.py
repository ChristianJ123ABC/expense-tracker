#integration tests for pages (routes):
# https://flask.palletsprojects.com/en/stable/testing/
import pytest
from helpers import makeUser, makeCategory, addTransaction, transactionId

@pytest.fixture()
def client():
    from backend import app
    app.config.update({"TESTING": True})   # TESTING lets a crash show up as a test error instead of a plain 500 page
    return app.test_client()

#Trying to make an edit when logged out should redirect to the login page
def test_logged_out_edit_redirects_to_login(client):
    response = client.get("/transactions/1/edit")
    assert response.status_code == 302 and "/login" in response.headers["Location"]

#Invalid input validation for transaction
@pytest.mark.parametrize("amount", ["abc", "", "0", "-5", "NaN"])
def test_bad_amount_adds_nothing(client, amount):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount=amount)
    assert description not in client.get("/transactions").get_data(as_text=True)


def test_user_cannot_edit_or_delete_another_users_transaction(client):
    makeUser(client)
    description = addTransaction(client, makeCategory(client))
    tid = transactionId(client, description)

    other = client.application.test_client()      #Second browser with its own cookies
    makeUser(other)
    other.post("/transactions/%d/delete" % tid)                           #Must not be deleted
    assert other.get("/transactions/%d/edit" % tid).status_code == 302    #Redirected 

    assert description in client.get("/transactions").get_data(as_text=True)   #Checks that it's still there for the owner