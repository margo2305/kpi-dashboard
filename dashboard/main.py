from flask import Flask

from config import get_secret_key
from db.seed import fill_database
from routes.auth import auth_bp
from routes.common import close_db
from routes.dashboard import dashboard_bp
from routes.editing import editing_bp
from routes.reports import reports_bp
from services.calc import fmt

app = Flask(__name__)
app.secret_key = get_secret_key()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.jinja_env.filters["fmt"] = fmt
app.teardown_appcontext(close_db)

app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(editing_bp)
app.register_blueprint(reports_bp)

if __name__ == "__main__":
    fill_database()
    app.run(debug=True)
