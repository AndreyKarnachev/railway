# Railway Ticketing System (Python + web UI)

Python version of the ex4 project with a browser UI. Same prices, discounts, deals and 15-minute booking rule.

## Set up on a new PC
1. Install Python 3.9+ from https://www.python.org/downloads/ (Windows: tick **"Add python.exe to PATH"**).
2. Unzip this folder anywhere.
3. Start it: **Windows** double-click `start.bat` (or run `py app.py`); **Mac/Linux** `python3 app.py`.
4. Your browser opens at http://localhost:8000. Stop with Ctrl+C.

No `pip install` is needed to run the program.

## Run the tests
    python -m unittest discover -v

## Measure coverage (statement + branch, must be 100%)
    pip install coverage
    python -m coverage run -m unittest discover
    python -m coverage report
    python -m coverage html        (optional: opens-in-browser report in htmlcov/index.html)

On Windows use `py -m ...` instead of `python -m ...` if `python` is not found.

## Files
- `app.py` - pricing rules, saving (data.json), and the small web server
- `index.html` - the user interface
- `tests/` - automated tests (`test_pricing`, `test_search`, `test_customers`, `test_bookings`, `test_storage`, `test_api`)
- `.coveragerc` - coverage settings (branch coverage on, fails below 100%)
- `data.json` - created automatically; delete it to reset all customers/reservations
