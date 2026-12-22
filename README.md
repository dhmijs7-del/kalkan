# KALKAN — Synthetic RF Monitoring & Counter-UAS Demonstrator

KALKAN is an academic software demonstrator that simulates virtual drone-like and bird-like contacts, synthetic RF spectrum data, rule-based classification, alerts, reporting, and CSV export.

## Scope and limitations
All contacts and RF measurements are synthetic. This project does not connect to a physical radar or RF receiver, does not detect real aircraft, and does not transmit RF or perform real jamming. Any response action is a software simulation only.

## Run the web application locally
1. Install Python 3.10 or newer.
2. Install dependencies:
   `pip install -r requirements.txt`
3. Start the application:
   `streamlit run streamlit_app.py`

## Demo credentials
- `admin` / `admin123`
- `guard` / `guard123`

These are demonstration credentials only. Change or replace the authentication mechanism before any public or real deployment.

## Tests
Run from the repository root:

```bash
python -m unittest discover -s core -p 'test_*.py'
```

## Main modules
- `core/data.py`: virtual contact and synthetic spectrum simulation, SQLite database and reporting.
- `core/logic.py`: rule-based classification, alert priorities, notifications, and simulation-only response.
- `streamlit_app.py`: Streamlit dashboard with virtual radar, synthetic spectrum, event history, and CSV export.
- `core/test_kalkan.py`: automated unit tests.

Academic demonstration project — not an operational counter-UAS system.
