from flask import Flask
from .extensions import db, jwt, migrate, cors
from .db_bootstrap import ensure_invoice_columns, ensure_tenant_and_user_columns, ensure_settings_columns, ensure_plan_limits_seeded, ensure_pdf_tables_seeded, ensure_push_tables
from .routes.auth import auth_bp
from .routes.clients import clients_bp
from .routes.invoices import invoices_bp
from .routes.quotes import quotes_bp
from .routes.billing import billing_bp
from .routes.public import public_bp
from .routes.settings import settings_bp
from .routes.business_profiles import business_profiles_bp
from .routes.admin import admin_bp
from .routes.cron import cron_bp
from .routes.push import push_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/v1/*": {"origins": app.config["CORS_ORIGINS"]}})

    ensure_invoice_columns(app, db)
    ensure_tenant_and_user_columns(app, db)
    ensure_settings_columns(app, db)
    ensure_plan_limits_seeded(app, db)
    ensure_pdf_tables_seeded(app, db)
    ensure_push_tables(app, db)

    app.register_blueprint(auth_bp, url_prefix="/v1/auth")
    app.register_blueprint(clients_bp, url_prefix="/v1/clients")
    app.register_blueprint(invoices_bp, url_prefix="/v1/invoices")
    app.register_blueprint(quotes_bp, url_prefix="/v1/quotes")
    app.register_blueprint(public_bp, url_prefix="/v1/public")
    app.register_blueprint(push_bp, url_prefix="/v1/public")
    app.register_blueprint(billing_bp, url_prefix="/v1/billing")
    app.register_blueprint(settings_bp, url_prefix="/v1/settings")
    app.register_blueprint(business_profiles_bp, url_prefix="/v1/business-profiles")
    app.register_blueprint(admin_bp, url_prefix="/v1/admin")
    app.register_blueprint(cron_bp, url_prefix="/v1/cron")

    return app
