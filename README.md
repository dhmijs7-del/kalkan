# KALKAN — Synthetic RF Monitoring & Counter-UAS Demonstrator

KALKAN is an academic software demonstrator that simulates virtual drone-like and bird-like contacts, synthetic RF spectrum data, rule-based classification, alerts, reporting, and CSV export.

## Important scope notice
All contacts and RF measurements are synthetic. This project does not connect to a physical radar or RF receiver, does not detect real aircraft, and does not transmit RF or perform real jamming. Any response action is a software simulation only.

## Web demo
This repository includes a Streamlit interface. Install dependencies with `pip install -r requirements.txt` and run `streamlit run streamlit_app.py`.

## Desktop version
The original Tkinter application is in `core/app.py`. Run it with `python core/app.py` after installing Python.

## Tests
Run `python -m unittest discover -s core -p 'test_*.py'`.

## Demo credentials
The demo database creates `admin / admin123` and `guard / guard123` accounts. These are demonstration credentials only and must be changed before any public or real deployment.

## Modules
- Synthetic signal simulation and virtual contacts
- Radar and synthetic spectrum visualization
- Rule-based classification and alert priority
- SQLite event history, notifications, statistics, and CSV reporting

Academic demonstration project — not an operational counter-UAS system.
