# Expense Tracker

Income and expense tracker deployed onto the cloud.
Transactions can be entered in 10 currencies and are converted to euro with the European Central Bank's daily rate (Frankfurter API)

- Live app: https://perceptive-determination-production-d074.up.railway.app/
- Video: https://studentncirl-my.sharepoint.com/:v:/g/personal/x23524103_student_ncirl_ie/IQCPh-zvKIlqTphhUc0kjJhrAWxTZv-1xGwrm8MEWJJIw6E?nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0&e=gPpsNj

## Stack
Flask, Jinja, Bootstrap 6, Chart.js, MySQL (Railway), gunicorn, Docker, GitHub Actions, Railway.

## Run locally
1. Create `backend/.env` with MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB, MYSQL_PORT, SECRET_KEY
2. `cd backend && pip install -r requirements.txt`
3. `flask --app backend run`

## Run with Docker
1. `docker build -f backend/Dockerfile -t expense-tracker .`
2. `docker run --env-file backend/.env -e PORT=8000 -p 8000:8000 expense-tracker`

## Tests
`cd backend && python -m pytest -v` (104 tests: unit, integration, functional, security, smoke)

## CI/CD
Every push to main runs lint, dependency audit, tests and a Docker build in GitHub Actions. Railway waits for CI to pass, builds the Dockerfile and only switches traffic once /database-check returns 200.
