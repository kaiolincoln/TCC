import re
import sqlite3
from functools import wraps
from urllib.parse import urlsplit

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .progresso import META_PADRAO, agora_utc
from .prompts import NIVEL_PADRAO
from .seguranca import eh_requisicao_api, erro_json

bp = Blueprint("auth", __name__)

EMAIL_VALIDO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SENHA_MIN = 8


@bp.before_app_request
def carregar_usuario() -> None:
    usuario_id = session.get("usuario_id")
    g.usuario = None
    if usuario_id is not None:
        g.usuario = get_db().execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        if g.usuario is None:
            session.clear()


def login_obrigatorio(view):
    @wraps(view)
    def envoltorio(*args, **kwargs):
        if g.usuario is None:
            if eh_requisicao_api():
                return erro_json("Faça login para continuar.", 401)
            flash("Entre na sua conta para continuar.", "info")
            return redirect(url_for("auth.entrar", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return envoltorio


def destino_seguro(destino: str | None) -> str | None:
    """Aceita apenas caminhos relativos do próprio site (evita open redirect)."""
    if not destino or not destino.startswith("/") or destino.startswith(("//", "/\\")):
        return None
    partes = urlsplit(destino)
    if partes.scheme or partes.netloc:
        return None
    return destino


def _iniciar_sessao(usuario_id: int) -> None:
    session.clear()
    session.permanent = True
    session["usuario_id"] = usuario_id


@bp.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if g.usuario is not None:
        return redirect(url_for("principal.painel"))

    dados = {"nome": "", "email": ""}
    if request.method == "POST":
        dados["nome"] = request.form.get("nome", "").strip()
        dados["email"] = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        confirmacao = request.form.get("confirmar_senha", "")

        erros = []
        if not 2 <= len(dados["nome"]) <= 60:
            erros.append("Informe um nome entre 2 e 60 caracteres.")
        if len(dados["email"]) > 254 or not EMAIL_VALIDO.match(dados["email"]):
            erros.append("Informe um e-mail válido.")
        if not SENHA_MIN <= len(senha) <= 128:
            erros.append(f"A senha deve ter pelo menos {SENHA_MIN} caracteres.")
        if senha != confirmacao:
            erros.append("As senhas não conferem.")

        if not erros:
            db = get_db()
            try:
                cursor = db.execute(
                    "INSERT INTO usuarios (nome, email, senha_hash, nivel, meta_diaria_xp, criado_em)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (dados["nome"], dados["email"], generate_password_hash(senha), NIVEL_PADRAO,
                     META_PADRAO, agora_utc().isoformat()),
                )
                db.commit()
            except sqlite3.IntegrityError:
                erros.append("Já existe uma conta com este e-mail.")
            else:
                _iniciar_sessao(cursor.lastrowid)
                flash(f"Bem-vinda(o) à Athena, {dados['nome']}! Sua conta foi criada.", "success")
                return redirect(url_for("principal.painel"))

        for erro in erros:
            flash(erro, "danger")
        return render_template("auth/cadastro.html", dados=dados), 400

    return render_template("auth/cadastro.html", dados=dados)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    proximo = destino_seguro(request.values.get("next"))
    if g.usuario is not None:
        return redirect(proximo or url_for("principal.painel"))

    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        usuario = get_db().execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        if usuario is not None and check_password_hash(usuario["senha_hash"], senha):
            _iniciar_sessao(usuario["id"])
            flash(f"Que bom ver você de novo, {usuario['nome']}!", "success")
            return redirect(proximo or url_for("principal.painel"))

        flash("E-mail ou senha inválidos.", "danger")
        return render_template("auth/entrar.html", email=email, proximo=proximo), 401

    return render_template("auth/entrar.html", email=email, proximo=proximo)


@bp.post("/sair")
def sair():
    session.clear()
    flash("Você saiu da sua conta. Até a próxima aula!", "info")
    return redirect(url_for("principal.index"))
