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

#Logged out users are sent to the login page instead of seeing data
def test_logged_out_pages_redirect_to_login(client):
    for url in ("/dashboard", "/transactions", "/categories"):
        response = client.get(url)
        assert response.status_code == 302 and "/login" in response.headers["Location"]


#Valid transaction is saved and shown in the list
def test_add_transaction_appears_in_list(client):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="55.60")
    page = client.get("/transactions").get_data(as_text=True)
    assert description in page and "55.60" in page


def test_bad_date_adds_nothing(client):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), transaction_date="2026-02-30")
    assert description not in client.get("/transactions").get_data(as_text=True)


def test_delete_transaction(client):
    makeUser(client)
    description = addTransaction(client, makeCategory(client))
    client.post("/transactions/%d/delete" % transactionId(client, description))
    assert description not in client.get("/transactions").get_data(as_text=True)


#new description and amount are shown after editing
def test_edit_transaction(client):
    makeUser(client)
    categoryId = makeCategory(client)
    description = addTransaction(client, categoryId, amount="10.00")
    tid = transactionId(client, description)
    client.post("/transactions/%d/edit" % tid, data={"description": "changed-" + description, "amount": "12.50",
                "category_id": categoryId, "transaction_date": "2026-10-01"})
    page = client.get("/transactions").get_data(as_text=True)
    assert "changed-" + description in page and "12.50" in page


#A user cannot save a transaction into a category that belongs to someone else
def test_user_cannot_use_another_users_category(client):
    makeUser(client)
    categoryId = makeCategory(client)
    other = client.application.test_client()
    makeUser(other)
    description = addTransaction(other, categoryId)     #category id belongs to the first user
    assert description not in other.get("/transactions").get_data(as_text=True)


def test_delete_unused_category(client):
    makeUser(client)
    categoryId = makeCategory(client, "Gifts")
    response = client.post("/categories/%d/delete" % categoryId, follow_redirects=True)
    assert b"Category deleted." in response.data

#a category that still has transactions is kept (matches ON DELETE RESTRICT)
def test_cannot_delete_category_with_transactions(client):
    makeUser(client)
    categoryId = makeCategory(client, "Rent")
    addTransaction(client, categoryId)
    response = client.post("/categories/%d/delete" % categoryId, follow_redirects=True)
    assert b"That category has transactions" in response.data


def test_user_cannot_delete_another_users_category(client):
    makeUser(client)
    categoryId = makeCategory(client, "Food")

    other = client.application.test_client()      #Second browser with its own cookies
    makeUser(other)
    response = other.post("/categories/%d/delete" % categoryId, follow_redirects=True)
    assert b"category not found" in response.data
    assert b"Food" in client.get("/categories").data   #Still there for the owner