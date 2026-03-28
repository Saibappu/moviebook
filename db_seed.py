from app import create_app
from utils.tmdb import ensure_movie_catalog


app = create_app()


with app.app_context():
    ensure_movie_catalog(minimum_movies=20, fetch_count=20)
    print("Database seeded with movies, shows, and seats.")
