# KALKAN Core

Python core for the synthetic radar and RF monitoring demonstration.

- `data.py`: virtual contacts, synthetic spectrum generation, SQLite database and reporting.
- `logic.py`: rule-based classification, alert priorities and simulation-only response.
- `test_kalkan.py`: unit tests.

Run tests from the repository root:

```bash
python -m unittest discover -s core -p 'test_*.py'
```

All data is synthetic. No real RF reception, transmission, detection or countermeasure operation is performed.
