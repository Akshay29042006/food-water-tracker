# Food and Water Tracker

A Flask-based web application to track daily food consumption and water intake.

## Features
- User registration and login
- Food consumption tracking
- Water intake tracking
- Dashboard
- Reports
- User settings

## Technologies
- Python
- Flask
- SQLite
- HTML
- CSS

## Installation

1. Clone the repository.
2. Create a virtual environment:

   python3 -m venv .venv

3. Activate it:

   source .venv/bin/activate

4. Install dependencies:

   pip install -r requirements.txt

5. Set the Flask secret key:

   export FLASK_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"

6. Run the application:

   python app.py

7. Open http://127.0.0.1:5000
