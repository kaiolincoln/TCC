import hmac
import secrets

from flask import abort, current_app, jsonify, request, session

METODOS_PROTEGIDOS = {"POST", "PUT", "PATCH", "DELETE"}


def eh_requisicao_api() -> bool:
    return request.path.startswith(("/api/", "/send_message"))


def erro_json(mensagem: str, status: int):
    return jsonify({"ok": False, "error": mensagem}), status


def gerar_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def validar_csrf():
    if request.method not in METODOS_PROTEGIDOS or not current_app.config.get("CSRF_ENABLED", True):
        return None
    enviado = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    esperado = session.get("csrf_token", "")
    if esperado and enviado and hmac.compare_digest(enviado, esperado):
        return None
    if eh_requisicao_api():
        return erro_json("Sua sessão expirou. Recarregue a página e tente novamente.", 400)
    abort(400, description="Token de segurança inválido. Recarregue a página e tente novamente.")


def init_app(app) -> None:
    app.before_request(validar_csrf)
    app.jinja_env.globals["csrf_token"] = gerar_csrf_token
