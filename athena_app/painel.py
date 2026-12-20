from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from . import progresso
from .auth import login_obrigatorio
from .db import get_db
from .prompts import NIVEIS

bp = Blueprint("principal", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/painel")
@login_obrigatorio
def painel():
    return render_template(
        "painel.html",
        resumo=progresso.resumo_painel(get_db(), g.usuario),
        metas=progresso.METAS_DIARIAS,
        niveis=NIVEIS,
        xp_por_mensagem=progresso.XP_POR_MENSAGEM,
    )


@bp.post("/painel/preferencias")
@login_obrigatorio
def preferencias():
    try:
        meta = int(request.form.get("meta_diaria_xp", ""))
    except ValueError:
        meta = None
    nivel = request.form.get("nivel")

    if meta not in progresso.METAS_DIARIAS or nivel not in NIVEIS:
        flash("Escolha uma meta diária e um nível válidos.", "danger")
        return redirect(url_for("principal.painel"))

    db = get_db()
    db.execute(
        "UPDATE usuarios SET meta_diaria_xp = ?, nivel = ? WHERE id = ?",
        (meta, nivel, g.usuario["id"]),
    )
    db.commit()
    flash("Preferências salvas.", "success")
    return redirect(url_for("principal.painel"))
