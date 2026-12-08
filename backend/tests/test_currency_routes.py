#Currency routes

#Sources
#https://docs.pytest.org/en/stable/how-to/monkeypatch.html
import pytest
from decimal import Decimal
import backend
import library
from library import RateError
from helpers import makeUser, makeCategory, addTransaction, transactionId


@pytest.fixture()
def client():
    backend.app.config.update({"TESTING": True})
    return backend.app.test_client()


#Used to change the value of the rate mid-way through a test (e.g. 1 USD = 0.5 EUR (False) )
@pytest.fixture()
def rate(monkeypatch):
    current = {"USD": Decimal("0.5")}
    def fake(base, quote, now=None):
        return Decimal("1") if base == quote else current[base]
    monkeypatch.setattr(backend, "fetchRate", fake)    # patch the name backend.py uses, not the one in library.py
    return current

#Fakes the API being unavailable
@pytest.fixture()
def rateDown(monkeypatch):
    def fake(base, quote, now=None):
        if base == quote:
            return Decimal("1")
        raise RateError("down")
    monkeypatch.setattr(backend, "fetchRate", fake)



def test_foreign_transaction_shows_original_and_converted(client, rate):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="100.00", currency="USD")
    page = client.get("/transactions").get_data(as_text=True)
    assert description in page and "100.00 USD" in page and "≈ 50.00 EUR" in page


def test_dashboard_uses_converted_amount(client, rate):
    makeUser(client)
    addTransaction(client, makeCategory(client, "Travel", "expense"), amount="100.00", currency="USD")
    assert "Expenses: 50.00 EUR" in client.get("/dashboard").get_data(as_text=True)


def test_base_currency_needs_no_rate_service(client, monkeypatch):
    monkeypatch.setattr(library.requests, "get", lambda *a, **k: pytest.fail("no request expected for EUR"))
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="20.00", currency="EUR")
    assert description in client.get("/transactions").get_data(as_text=True)


def test_rate_service_down_saves_nothing_and_says_why(client, rateDown):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="100.00", currency="USD")
    page = client.get("/transactions").get_data(as_text=True)
    assert description not in page and "Exchange rate unavailable" in page

#Testing potential SQL attack via unsupported currency
@pytest.mark.parametrize("code", ["XYZ", "", "USD/../x", "usd; DROP TABLE users"])
def test_unsupported_currency_saves_nothing(client, rate, code):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="10.00", currency=code)
    assert description not in client.get("/transactions").get_data(as_text=True)


def test_edit_to_foreign_currency_recalculates(client, rate):
    makeUser(client)
    categoryId = makeCategory(client)
    description = addTransaction(client, categoryId, amount="10.00")
    tid = transactionId(client, description)
    client.post("/transactions/%d/edit" % tid, data={"description": description, "amount": "40.00", "currency": "USD",
                "category_id": categoryId, "transaction_date": "2026-10-01"})
    assert "≈ 20.00 EUR" in client.get("/transactions").get_data(as_text=True)


def test_editing_only_the_description_keeps_the_old_converted_amount(client, rate):
    makeUser(client)
    categoryId = makeCategory(client)
    description = addTransaction(client, categoryId, amount="100.00", currency="USD")    #saved at 0.5 = 50.00
    tid = transactionId(client, description)
    rate["USD"] = Decimal("0.9")                                                         #Change the rate
    client.post("/transactions/%d/edit" % tid, data={"description": "renamed-" + description, "amount": "100.00",
                "currency": "USD", "category_id": categoryId, "transaction_date": "2026-10-01"})
    page = client.get("/transactions").get_data(as_text=True)
    assert "renamed-" + description in page and "≈ 50.00 EUR" in page and "≈ 90.00" not in page


def test_edit_page_preselects_saved_currency(client, rate):
    makeUser(client)
    description = addTransaction(client, makeCategory(client), amount="100.00", currency="USD")
    page = client.get("/transactions/%d/edit" % transactionId(client, description)).get_data(as_text=True)
    assert '<option value="USD" selected>' in page


#Testing /api/convert in backend.py
def test_convert_requires_login(client):
    response = client.get("/api/convert?amount=10&currency=USD")
    assert response.status_code == 401 and response.get_json() == {"error": "You need to be logged in to see this page."}

@pytest.mark.parametrize("query", ["", "amount=abc&currency=USD", "amount=10&currency=XYZ", "amount=-1&currency=USD", "amount=NaN&currency=USD"])
def test_convert_rejects_bad_input(client, rate, query):
    makeUser(client)
    assert client.get("/api/convert?" + query).status_code == 400

def test_convert_returns_converted_amount(client, rate):
    makeUser(client)
    response = client.get("/api/convert?amount=100&currency=usd")
    assert response.status_code == 200
    assert response.get_json() == {"amount": "100.00", "currency": "USD", "rate": "0.5", "amount_base": "50.00", "base_currency": "EUR"}

def test_convert_502_when_rate_service_down(client, rateDown):
    makeUser(client)
    response = client.get("/api/convert?amount=100&currency=USD")
    assert response.status_code == 502 and "error" in response.get_json()