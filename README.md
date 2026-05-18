# Sarkari Vacancy Hub

Production-ready Flask website for posting Government Job Vacancies, Results, Admit Cards, Answer Keys, Syllabus and Admission notifications.

## Features
- 6 categories: Latest Jobs, Result, Admit Card, Answer Key, Syllabus, Admission
- Pre-seeded with current sample vacancies (SSC, UPSC, RRB, IBPS, Army, etc.)
- Hidden admin panel (URL-only access, no link from public site)
- Admin can add / edit / delete / activate-deactivate vacancies
- Change-password from admin panel
- Works on SQLite (local) or PostgreSQL (Render production) automatically
- Ready to deploy on Render with included `render.yaml`

## Run on localhost

```bash
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000

## Admin access

The admin panel is **not linked** anywhere on the public website.
Open it directly via URL:

```
http://localhost:5000/secure-panel-9f3a/login
```

**Default credentials** (change immediately after first login):
- Username: `admin`
- Password: `admin123`

After logging in, use the "Change Password" button in the dashboard.

## Deploy to Render

1. Push this folder to a GitHub repository.
2. On Render, click **New > Blueprint** and pick the repo. `render.yaml` is auto-detected.
3. (Optional but recommended) Add a **PostgreSQL** database on Render and copy its Internal Database URL into an env var named `DATABASE_URL` for the web service. Without it the app uses SQLite (ephemeral on Render's free disk).
4. Change `ADMIN_PASSWORD` in the env vars before first deploy.

After deploy, the admin URL becomes:
```
https://YOUR-APP.onrender.com/secure-panel-9f3a/login
```

## Changing the hidden admin URL

Open `app.py` and edit:
```python
ADMIN_PREFIX = '/secure-panel-9f3a'
```
Pick any hard-to-guess string. All admin routes update automatically.

## Project structure
```
sarkari_app/
├── app.py               # Flask app + routes + seed data
├── requirements.txt
├── Procfile             # for Render / Heroku-style platforms
├── render.yaml          # Render Blueprint config
├── static/style.css
└── templates/           # Jinja2 templates
```
