#Unit tests for library.py

#Sources
#https://docs.pytest.org/en/stable/how-to/parametrize.html
#https://docs.pytest.org/en/stable/how-to/monkeypatch.html
#https://docs.python.org/3/library/unittest.mock-examples.html
#https://stackoverflow.com/questions/15753390/how-can-i-mock-requests-and-the-response

import json, pytest, requests
from datetime import date
from decimal import Decimal
import library
from library import (validAmount, validDate, isEmailValid, validCurrency, parseRate, convertAmount, fetchRate,
                     clearRateCache, passwordProblem, LoginThrottle, ConversionError, RateError)

# # # # # 
# VALIDATION FUNCTIONS
# # # # #
@pytest.mark.parametrize("text, expected", [
    ("55.6", Decimal("55.60")), ("1000000000.00", Decimal("1000000000.00")), ("1000000000.01", None),
    ("0", None), ("-5", None), ("abc", None), ("", None), ("NaN", None),
])
def test_validAmount(text,expected):
    assert validAmount(text) == expected

@pytest.mark.parametrize("text, expected", [
    ("2026-10-26", date(2026, 10, 26)), ("2026-02-30", None), ("26/10/2026", None), ("", None),
])
def test_validDate(text, expected):
    assert validDate(text) == expected

@pytest.mark.parametrize("email, ok", [("a@b.com", True), ("first.last@x.co.uk", True), ("nope", False), ("a@b", False)])
def test_isEmailValid(email, ok):
    assert bool(isEmailValid(email)) == ok


# # # # #
# CURRENCY
# # # # #
@pytest.mark.parametrize("code, expected", [("usd", "USD"), (" EUR ", "EUR"), ("XYZ", None), ("", None), ("USD/EUR", None), ("../x", None)])
def test_validCurrency(code, expected):
    assert validCurrency(code) == expected


goodResponse = {"date": "2026-07-17", "base": "USD", "quote": "EUR", "rate": Decimal("0.8739")}
def test_parseRate_accepts_good_response():
    assert parseRate(goodResponse, "USD", "EUR") == Decimal("0.8739")

@pytest.mark.parametrize("data", [
    "text", None, {"base": "USD", "quote": "EUR"}, {**goodResponse, "base": "GBP"}, {**goodResponse, "quote": "JPY"},
    {**goodResponse, "rate": "0.87"}, {**goodResponse, "rate": True}, {**goodResponse, "rate": 0}, {**goodResponse, "rate": -1},
    {**goodResponse, "rate": Decimal("NaN")}, {**goodResponse, "rate": 2000000},
])
def test_parseRate_rejects_bad_response(data):
    with pytest.raises(RateError):
        parseRate(data, "USD", "EUR")

@pytest.mark.parametrize("amount, rate, expected", [
    ("100", "0.8739", Decimal("87.39")),
    ("0.01", "0.5", Decimal("0.01")),         #0.005 rounds half up to 0.01
    ("55.60", "1", Decimal("55.60")),
])
def test_convertAmount(amount, rate, expected):
    assert convertAmount(amount, rate) == expected

def test_convertAmount_too_small_or_too_big():
    with pytest.raises(ConversionError):
        convertAmount("0.01", "0.0065")        #0.000065 rounds to 0.00
    with pytest.raises(ConversionError):
        convertAmount("9999999999.99", "2")    #Exceeds column holds


#Fake answer from the frankfurter API
class FakeResponse:
    def __init__(self, status=200, text=None):
        self.status_code = status
        self.text = text if text is not None else '{"date": "2026-07-17", "base": "USD", "quote": "EUR", "rate": 0.8739}'
    def json(self, **kwargs):
        return json.loads(self.text, **kwargs)

@pytest.fixture(autouse=True)
def freshCache():
    clearRateCache()          #Rate cached by one test must not leak into the next

def test_fetchRate_same_currency_makes_no_request(monkeypatch):
    monkeypatch.setattr(library.requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    assert fetchRate("EUR", "EUR") == Decimal("1")

def test_fetchRate_success_and_uses_decimal(monkeypatch):
    monkeypatch.setattr(library.requests, "get", lambda *a, **k: FakeResponse())
    rate = fetchRate("USD", "EUR")
    assert rate == Decimal("0.8739") and isinstance(rate, Decimal)

def test_fetchRate_sends_timeout_and_only_whitelisted_codes(monkeypatch):
    seen = {}
    def fake(url, **kwargs):
        seen["url"], seen["kwargs"] = url, kwargs
        return FakeResponse()
    monkeypatch.setattr(library.requests, "get", fake)
    fetchRate("USD", "EUR")
    assert seen["url"] == "https://api.frankfurter.dev/v2/rate/usd/eur" and seen["kwargs"]["timeout"] == 5
    with pytest.raises(RateError):
        fetchRate("USD", "../admin")

def test_fetchRate_timeout_becomes_RateError(monkeypatch):
    def boom(*a, **k): raise requests.Timeout()
    monkeypatch.setattr(library.requests, "get", boom)
    with pytest.raises(RateError):
        fetchRate("USD", "EUR")

@pytest.mark.parametrize("response", [FakeResponse(status=422), FakeResponse(status=500), FakeResponse(text="not json"),
                                      FakeResponse(text='{"base": "USD", "quote": "EUR"}')])
def test_fetchRate_bad_answers_become_RateError(monkeypatch, response):
    monkeypatch.setattr(library.requests, "get", lambda *a, **k: response)
    with pytest.raises(RateError):
        fetchRate("USD", "EUR")

def test_fetchRate_cache_hit_then_expiry(monkeypatch):
    calls = []
    def fake(*a, **k):
        calls.append(1)
        return FakeResponse()
    monkeypatch.setattr(library.requests, "get", fake)
    fetchRate("USD", "EUR", now=1000)
    fetchRate("USD", "EUR", now=1000 + 3599)     # still cached
    assert len(calls) == 1
    fetchRate("USD", "EUR", now=1000 + 3600)     # expired, asks again
    assert len(calls) == 2


# # # # #
# AUTHENTICATION HELPERS
# # # # #

@pytest.mark.parametrize("password, email, ok", [
    ("Tr0ub4dor-and-3-horses", "a@b.com", True), ("short", "a@b.com", False), ("x" * 129, "a@b.com", False),
    ("a@b.com-a@b.com", "a@b.com-a@b.com", False), ("password123", "a@b.com", False), ("1234567890", "a@b.com", False),
])
def test_passwordProblem(password, email, ok):
    assert (passwordProblem(password, email) is None) == ok

def test_LoginThrottle_locks_after_five_failures_and_unlocks_after_window():
    t = LoginThrottle(maxAttempts=5, windowSeconds=900)
    for i in range(4):
        t.recordFailure("a@b.com", now=100 + i)
    assert not t.isLocked("a@b.com", now=110)
    t.recordFailure("a@b.com", now=104)
    assert t.isLocked("a@b.com", now=110)
    assert not t.isLocked("other@b.com", now=110)       # other keys are not affected
    assert not t.isLocked("a@b.com", now=100 + 900 + 5) # old failures are forgotten

def test_LoginThrottle_reset():
    t = LoginThrottle(maxAttempts=2, windowSeconds=900)
    t.recordFailure("a", now=1); t.recordFailure("a", now=2)
    assert t.isLocked("a", now=3)
    t.reset("a")
    assert not t.isLocked("a", now=3)