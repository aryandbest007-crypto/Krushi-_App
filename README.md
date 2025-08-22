
# Krushi App — Flask + SQLite (Multi-language)

A clean, production-ready starter with:
- Absolute SQLite path (no "unable to open database file" errors)
- JSON symptoms for pests (no more "type 'list' is not supported")
- Bootstrap 5 UI + icons and minimal custom CSS
- Seed data for prices, tips, and pests
- Language switcher (EN/HI/MR)

## Setup

```bash
# 1) Create & activate venv (Windows PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2) Install deps
pip install -r requirements.txt

# 3) (Optional) set env vars
# $env:DEFAULT_LANG="en"
# $env:FLASK_SECRET="dev-secret"
# $env:ADMIN_PASSWORD="admin123"

# 4) Run
python app.py
```

Open http://localhost:5000

Admin password defaults to `admin123`. Change via `ADMIN_PASSWORD` env.

## Project Structure

```
krushi_app_best/
  app.py
  data/
    prices.json
    tips.json
    pests.json
  templates/
    base.html, home.html, advisory.html, prices.html, pests.html, admin.html
  translations/
    en.json, hi.json, mr.json
  static/css/app.css
  requirements.txt
```

## Notes

- Symptoms are stored as JSON (`db.JSON`), so you can treat them as Python lists in Python and Jinja: `{{ p.symptoms|join(', ') }}`.
- Seeding converts string symptoms to lists if needed, so older data files still work.
- Prices page includes sorting control.
