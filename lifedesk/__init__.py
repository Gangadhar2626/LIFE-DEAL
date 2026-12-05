import os
from pathlib import Path

from flask import Flask
from flask_wtf.csrf import CSRFProtect

from .database import close_db, init_app as init_database
from .reminders import CATEGORIES, bp

csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key-change-me"),
        DATABASE=os.environ.get(
            "LIFEDESK_DATABASE", str(Path(app.instance_path) / "lifedesk.sqlite")
        ),
        DEBUG=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    init_database(app)
    app.teardown_appcontext(close_db)
    csrf.init_app(app)
    app.register_blueprint(bp)
    app.jinja_env.globals["categories"] = CATEGORIES
    return app
