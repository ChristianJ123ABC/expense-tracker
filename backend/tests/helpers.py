#helpers for pytests to avoid repeating code

import re, uuid
from datetime import date

testPassword = "Correct-horse-battery-9"   #Sample password to test


#Registers and logs in a brand new user with a unique email, so tests never collide with each other
def makeUser(client):
    email = "test-" + uuid.uuid4().hex[:12] + "@test.com"
    client.post("/register", data={"email": email, "password": testPassword})
    client.post("/login", data={"email": email, "password": testPassword})
    return email


#Creates a category and returns its id by reading the <option value> list on /transactions
def makeCategory(client, name="Food", categoryType="expense"):
    client.post("/categories", data={"name": name, "type": categoryType})
    page = client.get("/transactions").get_data(as_text=True)
    return int(re.findall(r'<option value\s*=\s*"(\d+)"', page)[-1])


#Adds a transaction through the form and returns the unique description used
def addTransaction(client, categoryId, amount="10.00", **extra):
    description = "item-" + uuid.uuid4().hex[:8]
    data = {"description": description, "amount": amount, "category_id": categoryId,
            "transaction_date": date.today().isoformat()}
    data.update(extra)
    client.post("/transactions", data=data)
    return description


#Finds the id of the transaction with this description from its delete form in the page
def transactionId(client, description):
    page = client.get("/transactions").get_data(as_text=True)
    return int(re.search(r'/transactions/(\d+)/delete', page.split(description)[1]).group(1))