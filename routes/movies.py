from flask import Blueprint, current_app, render_template
from flask_login import login_required

from models import Movie


movies_bp = Blueprint("movies", __name__)


@movies_bp.route("/movies")
@login_required
def catalog():
    movies = Movie.query.order_by(Movie.release_date.desc().nullslast(), Movie.title.asc()).all()
    featured_movie = movies[0] if movies else None
    return render_template("movies/catalog.html", movies=movies, featured_movie=featured_movie)


@movies_bp.route("/movie/<int:movie_id>")
@login_required
def detail(movie_id: int):
    movie = Movie.query.get_or_404(movie_id)
    shows = sorted(movie.shows, key=lambda show: show.datetime)
    return render_template(
        "movies/detail.html",
        movie=movie,
        shows=shows,
        payments_enabled=bool(current_app.config["RAZORPAY_KEY_ID"] and current_app.config["RAZORPAY_KEY_SECRET"]),
    )
