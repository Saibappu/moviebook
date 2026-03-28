# MovieBook

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-Full_Stack-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![TMDB](https://img.shields.io/badge/TMDB-Now_Playing-01D277?style=for-the-badge)

MovieBook is a production-style movie ticket booking web app built with Flask, PostgreSQL, SQLAlchemy, Flask-Login, and TMDB. It includes authentication, a cached movie catalog, showtimes, seat selection, responsive custom UI, and an extensible booking flow.

## Highlights

- Custom cinema-style interface built with vanilla HTML, CSS, JavaScript, and Jinja
- Authentication with signup, login, logout, and session management
- TMDB-powered catalog cached in the database instead of being fetched on every request
- Auto-generated shows and seat maps for each movie
- Responsive layout with dark and light themes
- Modular Flask structure ready for GitHub and deployment

## Tech Stack

- Python 3.11+
- Flask
- Flask-SQLAlchemy
- Flask-Login
- bcrypt
- PostgreSQL with Neon
- requests
- python-dotenv
- Vanilla HTML, CSS, and JavaScript
- TMDB API

## Project Structure

```text
.
├── app.py
├── run.py
├── config.py
├── models.py
├── db_seed.py
├── requirements.txt
├── routes/
│   ├── auth.py
│   ├── booking.py
│   ├── movies.py
│   └── ticket.py
├── utils/
│   ├── pdf_generator.py
│   ├── razorpay_client.py
│   └── tmdb.py
├── templates/
├── static/
├── Dockerfile
└── Procfile
```

## Setup

1. Create a virtual environment:

```powershell
py -3.11 -m venv venv
```

2. Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

3. Install dependencies:

```powershell
pip install -r requirements.txt
```

4. Create a `.env` file in the project root and copy the values from `.env.example`.

5. Seed the database:

```powershell
py db_seed.py
```

6. Run the app:

```powershell
py run.py
```

7. Open:

```text
http://127.0.0.1:5000
```

## Environment Variables

```env
SECRET_KEY=replace-with-a-random-secret
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
RAZORPAY_KEY_ID=rzp_test_xxxxxxxxxx
RAZORPAY_KEY_SECRET=xxxxxxxxxx
TMDB_API_KEY=your_tmdb_api_key
```

## Notes

- The app reads from `.env` first. If `.env` is missing during local development, it can fall back to `.env.example`.
- Movie data is warmed in the background at startup and stored in the database for faster page loads.
- Payment and PDF-related code is still present in the codebase, but the current project can also be presented without emphasizing those flows.
- On Windows, WeasyPrint may require extra native libraries if PDF generation is used.

## GitHub Push Checklist

- Keep real secrets only in `.env`
- Do not commit `venv`, `env`, `instance`, or cache folders
- Commit only source files, templates, static assets, and project configuration

## Deployment

The project is ready for platforms like Render with Neon PostgreSQL.

Start command:

```bash
gunicorn --bind 0.0.0.0:$PORT run:app
```

If your host has trouble with WeasyPrint system libraries, use the included Dockerfile.
