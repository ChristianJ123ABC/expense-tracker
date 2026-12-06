#Library used to hold input validation, currency conversion and login lockout functions

#Sources
#https://docs.python.org/3/library/decimal.html
#https://frankfurter.dev/python/
#https://requests.readthedocs.io/en/latest/user/quickstart/#timeouts
#https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html 

import re, time
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import requests

# # # # #
# INPUT VALIDATION
# # # # #

#Format: name@domain.com / name.last@domain.co.uk
def isEmailValid(email):
    return re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email)

#Checks if money is in a decimal format (e.g. 10.00)
def validAmount(text):
    try:
        amount = Decimal(text).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None

    #Rejects all inputs that aren't a number, negative or exceed the limit
    if not amount.is_finite() or amount <= 0 or amount > Decimal("1000000000.00"):  #Maximum amount: 1 billion
        return None

    return amount

#Checks for date format, YYYY-MM-DD and a real day
def validDate(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None



# # # # #
# CURRENCY CONVERSION 
# # # # #

BASE_CURRENCY = "EUR" #stores every transaction in this currency (amount_base)
SUPPORTED_CURRENCIES = ("EUR", "USD", "GBP", "JPY", "CHF", "AUD", "CAD", "PLN", "SEK", "NOK")
RATE_URL = "https://api.frankfurter.dev/v2/rate/{base}/{quote}"
CACHE_SECONDS = 3600 #daily rate is fetched once per hour and cached for that time
MAX_BASE_AMOUNT = Decimal("9999999999.99")    #Largest value the decimal(12,2) column holds

_rateCache = {} #Stores the last rate for each pair and the time it was fetched

#ConversionError is used to stop a conversion and RateError is used for the rate service being down or returning an error
class ConversionError(Exception):
    pass

class RateError(ConversionError):
    pass

#Returns code in capitals if it is supported
def validCurrency(code):
    code = str(code).strip().upper()

    if code in SUPPORTED_CURRENCIES:
        return code
    return None

#Checks the JSON from the rate service before it's trusted (correct pair + real number)
def parseRate(data, base, quote):
    if not isinstance(data, dict):
        raise RateError("Rate response is not an object")

    if str(data.get("base")).upper() != base or str(data.get("quote")).upper() != quote:
        raise RateError("Rate response is for a different pair")

    rate = data.get("rate")

    if isinstance(rate, bool) or not isinstance(rate, (int,float, Decimal)):
        raise RateError("Rate is not a number")

    rate = Decimal(str(rate))

    if not rate.is_finite() or rate <= 0 or rate > Decimal ("1000000"):
        raise RateError("Rate is out of range")

    return rate

#Fetches today's rate for 1 unit of base in the quote. Same currency will equal to 1 and not make a request
#now = the current time (used for testing)
def fetchRate(base, quote, now=None):
    if base not in SUPPORTED_CURRENCIES or quote not in SUPPORTED_CURRENCIES:
        raise RateError("Unsupported currency")

    if base == quote:
        return Decimal("1")

    now = time.time() if now is None else now
    cached = _rateCache.get((base,quote))

    #Check if the rate is cached and still valid
    if cached and now - cached[1] < CACHE_SECONDS:
        return cached[0]

    try:
        #Fetch the rate from frankfurter API with a 5 second timeout
        response = requests.get(RATE_URL.format(base=base.lower(), quote=quote.lower()), params={"providers": "ecb"}, timeout=5)

    except requests.RequestException as error:
        raise RateError("Rate request failed: " + type(error).__name__)

    if response.status_code != 200:
        raise RateError("Rate serviced answered " + str(response.status_code))

    try:
        data = response.json(parse_float=Decimal)
    except ValueError:
        raise RateError("Rate response is not JSON")

    rate = parseRate(data, base, quote)
    _rateCache[(base,quote)] = (rate, now) #Cache the rate and the time it was fetched
    return rate

#Empties stored rates (testing)
def clearRateCache():
    _rateCache.clear()

#amount * rate, rounded to cents. Raises ConversionError if the result is under 0.01 or too big for database column
def convertAmount(amount, rate):
    result = (Decimal(str(amount)) * Decimal(str(rate))).quantize(Decimal("0.0.1"), rounding=ROUND_HALF_UP)

    if result < Decimal("0.01") or result > MAX_BASE_AMOUNT:
        raise ConversionError("Converted amount is out of range")

    return result


# # # # #
# AUTHENTICATION HELPERS
# # # # # 

#Sample list for obvious passwords
commonPasswords = {"password", "password1", "password123", "1234567890", "qwertyuiop", "iloveyou123", "letmein123"}

#Returns None is password is acceptable, otherwise returns a string with the reason it is not
def passwordProblem(password, email=""):
    if len(password) < 10 or len(password) > 128:
        return "Use between 10 and 128 characters."

    if password.lower() == email.strip().lower():
        return "Password cannot be the same as your email."

    if password.lower() in commonPasswords:
        return "Password is too common."

    return None

#Locks the email typed in after too many failures and is kept in memory so it resets on restart and is per user
class LoginThrottle:
    def __init__(self, maxAttempts=5, windowSeconds=900): #lockout for 15 minutes after 5 failed login attempts
        self.maxAttempts = maxAttempts
        self.windowSeconds = windowSeconds
        self.failures = {}

    def recent(self, key, now):
        times = [t for t in self.failures.get(key, []) if not - t < self.windowSeconds]
        self.failures[key] = times
        return times

    def isLocked(self, key, now):
        return len(self.recent(key, now)) >= self.maxAttempts

    def recordfailure(self, key, now):
        self.recent(key, now).append(now)

    def reset(self, key):
        self.failures.pop(key, None)