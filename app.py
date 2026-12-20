"""Main Flask application factory and entry point for ApexTrust Bank."""

import os
from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect, CSRFError
from config import Config
from database import init_db
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.customer import customer_bp
from routes.banking import banking_bp

csrf = CSRFProtect()


def create_app(config_class=Config):
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure required directories exist
    os.makedirs(os.path.dirname(app.config["DATABASE_PATH"]), exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(__file__), "reports"), exist_ok=True)

    # Enable CSRF protection across all POST forms
    csrf.init_app(app)

    # Automatically initialize SQLite database and seed demo data
    init_db(app.config["DATABASE_PATH"], seed=True)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(banking_bp)

    # Template helpers & globals
    @app.template_filter("inr")
    def format_inr(value):
        try:
            num = float(value or 0)
            return f"₹{num:,.2f}"
        except (ValueError, TypeError):
            return "₹0.00"

    @app.context_processor
    def inject_globals():
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "bank_ifsc": app.config["BANK_IFSC"],
            "current_role": session.get("role"),
            "current_user_name": session.get("full_name"),
        }

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Error handlers
    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/404.html", code=403, title="Access Denied",
                               message="You do not have permission to view this resource."), 403

    @app.errorhandler(500)
    def internal_error(error):
        return render_template("errors/500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return render_template("errors/500.html", code=400, title="Security Token Expired",
                               message="Your form session expired or CSRF token was invalid. Please go back and try again."), 400

    return app


app = create_app()

if __name__ == "__main__":
    print(f"Starting {Config.APP_NAME} ({Config.APP_TAGLINE})")
    print("Open http://127.0.0.1:5000 in your browser")
    app.run(host="127.0.0.1", port=5000, debug=True)
