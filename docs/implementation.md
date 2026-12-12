# Banking API QA lab
Synthetic data only. Python Flask, SQLite, SOAP 1.1, XSD, Pytest and Newman.

## Run locally
```sh
pip install -r requirements.txt
export BANK_API_TOKEN=$(python -c 'import secrets; print(secrets.token_hex(32))')
python app.py
```
Import the collection and local environment in Postman; set token to the generated value. Use a fresh database for repeatable transfer tests. Amounts are integer minor currency units.

## Traceability
| Requirement | Evidence |
|---|---|
| Authentication | test_auth, unauthorized Postman request |
| Transfer atomicity and replay | test_transfer, test_insufficient |
| Input validation | test_invalid, test_accounts |
| SOAP schema and faults | test_schema, test_soap, test_malformed |

CI publishes JUnit reports and server logs. Baseline run 49011431507 passed 12 Pytest tests and 6 Newman assertions before enhancements. New results must be verified separately.

Limitations: shared bearer token is not OAuth or user-level authorization; Flask development server is for local testing only. No real banking use. WSDL address is local. XSD validates the operation payload, not the entire SOAP envelope.
