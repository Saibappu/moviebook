from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from threading import Lock, Thread

import requests
from flask import current_app

from models import Movie, Seat, Show, db


DEFAULT_SHOW_PRICES = [220, 280, 320]
DEFAULT_SHOW_HOURS = [11, 15, 20]
ROW_LABELS = [chr(code) for code in range(ord("A"), ord("K"))]
SEATS_PER_ROW = 12
DEMO_MOVIES = [
    {
        "tmdb_id": 900001,
        "title": "Midnight Signal",
        "description": "A high-stakes surveillance thriller set across one restless night in Mumbai.",
        "genre": "Thriller, Mystery",
        "language": "EN",
        "duration": 128,
        "rating": 8.1,
        "release_date": date(2026, 2, 14),
    },
    {
        "tmdb_id": 900002,
        "title": "Velvet Run",
        "description": "An underground getaway driver is pulled into a neon-lit heist that spirals out of control.",
        "genre": "Action, Crime",
        "language": "EN",
        "duration": 116,
        "rating": 7.8,
        "release_date": date(2026, 1, 25),
    },
    {
        "tmdb_id": 900003,
        "title": "Paper Skies",
        "description": "A warm romance about two ambitious strangers rebuilding their lives after loss.",
        "genre": "Romance, Drama",
        "language": "EN",
        "duration": 121,
        "rating": 7.5,
        "release_date": date(2025, 12, 20),
    },
    {
        "tmdb_id": 900004,
        "title": "Iron Current",
        "description": "A deep-sea rescue mission uncovers a secret that could destabilize an entire nation.",
        "genre": "Sci-Fi, Adventure",
        "language": "EN",
        "duration": 134,
        "rating": 8.3,
        "release_date": date(2026, 3, 1),
    },
    {
        "tmdb_id": 900005,
        "title": "Laugh Track",
        "description": "A struggling comic turns his chaotic personal life into a breakout stand-up special.",
        "genre": "Comedy, Drama",
        "language": "EN",
        "duration": 109,
        "rating": 7.2,
        "release_date": date(2025, 11, 8),
    },
    {
        "tmdb_id": 900006,
        "title": "The Last Monsoon",
        "description": "A village fights rising waters and old betrayals in a sweeping survival drama.",
        "genre": "Drama, Adventure",
        "language": "EN",
        "duration": 142,
        "rating": 8.0,
        "release_date": date(2026, 2, 6),
    },
]


TMDB_SESSION = requests.Session()
TMDB_SESSION.trust_env = False
CATALOG_WARMUP_LOCK = Lock()


def is_demo_tmdb_id(tmdb_id: int) -> bool:
    return tmdb_id >= 900000


def _parse_release_date(value: str | None):
    if not value:
        return None
    return date.fromisoformat(value)


def fetch_now_playing(page: int = 1) -> list[dict]:
    response = TMDB_SESSION.get(
        f"{current_app.config['TMDB_BASE_URL']}/movie/now_playing",
        params={"api_key": current_app.config["TMDB_API_KEY"], "language": "en-US", "page": page},
        timeout=20,
    )
    response.raise_for_status()
    return response.json().get("results", [])


def fetch_movie_details(tmdb_id: int) -> dict:
    response = TMDB_SESSION.get(
        f"{current_app.config['TMDB_BASE_URL']}/movie/{tmdb_id}",
        params={"api_key": current_app.config["TMDB_API_KEY"], "language": "en-US"},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def generate_showtimes(movie: Movie) -> None:
    base_day = datetime.now(timezone.utc).date()
    for index, hour in enumerate(DEFAULT_SHOW_HOURS):
        show_datetime = datetime.combine(
            base_day + timedelta(days=index % 2),
            time(hour=hour, tzinfo=timezone.utc),
        )
        show = Show(
            movie=movie,
            datetime=show_datetime,
            screen=f"Screen {index + 1}",
            total_seats=len(ROW_LABELS) * SEATS_PER_ROW,
            price=DEFAULT_SHOW_PRICES[index],
        )
        db.session.add(show)
        db.session.flush()
        for row_label in ROW_LABELS:
            for seat_number in range(1, SEATS_PER_ROW + 1):
                db.session.add(
                    Seat(
                        show_id=show.id,
                        seat_number=f"{row_label}{seat_number}",
                        row_label=row_label,
                        status="available",
                    )
                )


def cache_movie(tmdb_summary: dict) -> Movie | None:
    existing = Movie.query.filter_by(tmdb_id=tmdb_summary["id"]).first()
    if existing:
        return existing

    details = fetch_movie_details(tmdb_summary["id"])
    movie = Movie(
        tmdb_id=details["id"],
        title=details["title"],
        poster_url=(
            f"{current_app.config['TMDB_IMAGE_POSTER']}{details['poster_path']}"
            if details.get("poster_path")
            else None
        ),
        backdrop_url=(
            f"{current_app.config['TMDB_IMAGE_BACKDROP']}{details['backdrop_path']}"
            if details.get("backdrop_path")
            else None
        ),
        description=details.get("overview") or "No description available.",
        genre=", ".join(genre["name"] for genre in details.get("genres", [])),
        language=(details.get("original_language") or "").upper(),
        duration=details.get("runtime"),
        rating=details.get("vote_average"),
        release_date=_parse_release_date(details.get("release_date")),
    )
    db.session.add(movie)
    db.session.flush()
    generate_showtimes(movie)
    return movie


def remove_demo_catalog() -> None:
    demo_movies = Movie.query.filter(Movie.tmdb_id >= 900000).all()
    for movie in demo_movies:
        db.session.delete(movie)
    db.session.commit()


def seed_demo_catalog() -> None:
    for item in DEMO_MOVIES:
        existing = Movie.query.filter_by(tmdb_id=item["tmdb_id"]).first()
        if existing:
            continue
        movie = Movie(
            tmdb_id=item["tmdb_id"],
            title=item["title"],
            poster_url=None,
            backdrop_url=None,
            description=item["description"],
            genre=item["genre"],
            language=item["language"],
            duration=item["duration"],
            rating=item["rating"],
            release_date=item["release_date"],
        )
        db.session.add(movie)
        db.session.flush()
        generate_showtimes(movie)
    db.session.commit()


def ensure_movie_catalog(minimum_movies: int = 10, fetch_count: int = 20) -> None:
    total_movies = Movie.query.count()
    real_movies = Movie.query.filter(Movie.tmdb_id < 900000).count()

    if total_movies >= minimum_movies and real_movies > 0:
        return

    if not current_app.config["TMDB_API_KEY"]:
        seed_demo_catalog()
        return

    pages = max(1, (fetch_count + 19) // 20)
    try:
        for page in range(1, pages + 1):
            movies = fetch_now_playing(page=page)
            for item in movies:
                cache_movie(item)
            db.session.commit()
        if Movie.query.filter(Movie.tmdb_id < 900000).count() > 0:
            remove_demo_catalog()
    except requests.RequestException:
        db.session.rollback()
        if Movie.query.count() == 0:
            seed_demo_catalog()


def _warm_catalog(app, minimum_movies: int, fetch_count: int) -> None:
    try:
        with app.app_context():
            ensure_movie_catalog(minimum_movies=minimum_movies, fetch_count=fetch_count)
    finally:
        if CATALOG_WARMUP_LOCK.locked():
            CATALOG_WARMUP_LOCK.release()


def warm_catalog_in_background(app, minimum_movies: int = 10, fetch_count: int = 20) -> bool:
    if not CATALOG_WARMUP_LOCK.acquire(blocking=False):
        return False

    worker = Thread(
        target=_warm_catalog,
        args=(app, minimum_movies, fetch_count),
        daemon=True,
        name="movie-catalog-warmup",
    )
    worker.start()
    return True
