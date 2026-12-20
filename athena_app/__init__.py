import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, g

from . import db, seguranca
from .prompts import IDIOMAS

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

logger = logging.getLogger(__name__)


def _ativo(variavel: str, padrao: str = "0") -> bool:
    return os.getenv(variavel, padrao).lower() in ("1", "true", "yes")


def create_app(config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(RAIZ_PROJETO / "templates"),
        static_folder=str(RAIZ_PROJETO / "static"),
        instance_path=str(RAIZ_PROJETO / "instance"),
    )

    secret_key = os.getenv("FLASK_SECRET_KEY")
    if not secret_key:
        logger.warning("FLASK_SECRET_KEY não definida; usando chave temporária (sessões expiram ao reiniciar).")
        secret_key = secrets.token_hex(32)

    app.config.update(
        SECRET_KEY=secret_key,
        DATABASE=os.getenv("DATABASE_PATH") or os.path.join(app.instance_path, "athena.db"),
        HISTORY_MAX_MESSAGES=int(os.getenv("HISTORY_MAX_MESSAGES", "20")),
        CSRF_ENABLED=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=_ativo("SESSION_COOKIE_SECURE"),
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    seguranca.init_app(app)

    from . import auth, chat, painel

    app.register_blueprint(auth.bp)
    app.register_blueprint(chat.bp)
    app.register_blueprint(painel.bp)

    @app.context_processor
    def contexto_global():
        return {"idiomas": IDIOMAS.values(), "usuario": g.get("usuario")}

    return app
