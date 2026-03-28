from pathlib import Path

from flask import Flask, redirect, url_for
from flask_login import LoginManager, current_user

from config import Config
from models import User, db
from utils.tmdb import warm_catalog_in_background


login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id: str):
    return User.query.get(int(user_id))


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.setdefault("TEMPLATES_AUTO_RELOAD", True)

    db.init_app(app)
    login_manager.init_app(app)

    from routes.auth import auth_bp
    from routes.booking import booking_bp
    from routes.movies import movies_bp
    from routes.ticket import ticket_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(movies_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(ticket_bp)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("movies.catalog"))
        return redirect(url_for("auth.login"))

    with app.app_context():
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        db.create_all()

    warm_catalog_in_background(app, minimum_movies=10, fetch_count=20)

    return app
