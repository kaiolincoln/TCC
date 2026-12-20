import logging
import os

from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, url_for
from openai import OpenAI, OpenAIError

from . import progresso
from .auth import login_obrigatorio
from .db import get_db
from .prompts import IDIOMAS, NIVEIS, montar_prompt_sistema, normalizar_nivel
from .seguranca import erro_json

bp = Blueprint("chat", __name__)
logger = logging.getLogger(__name__)

MODELO_PADRAO = "gpt-4o-mini"
MAX_CARACTERES_MENSAGEM = 2000


def get_openai_client() -> OpenAI | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key)


def get_modelo() -> str:
    return os.getenv("OPENAI_MODEL") or MODELO_PADRAO


def obter_historico(usuario_id: int, idioma: str) -> list[dict]:
    limite = current_app.config["HISTORY_MAX_MESSAGES"]
    linhas = get_db().execute(
        "SELECT role, conteudo FROM ("
        "  SELECT id, role, conteudo FROM mensagens WHERE usuario_id = ? AND idioma = ?"
        "  ORDER BY id DESC LIMIT ?"
        ") ORDER BY id",
        (usuario_id, idioma, limite),
    ).fetchall()
    historico = [{"role": linha["role"], "content": linha["conteudo"]} for linha in linhas]
    while historico and historico[0]["role"] != "user":
        historico.pop(0)
    return historico


def salvar_troca(usuario_id: int, idioma: str, pergunta: str, resposta: str) -> None:
    db = get_db()
    momento = progresso.agora_utc().isoformat()
    db.executemany(
        "INSERT INTO mensagens (usuario_id, idioma, role, conteudo, criado_em) VALUES (?, ?, ?, ?, ?)",
        [
            (usuario_id, idioma, "user", pergunta, momento),
            (usuario_id, idioma, "assistant", resposta, momento),
        ],
    )
    progresso.registrar_atividade(db, usuario_id, "chat", progresso.XP_POR_MENSAGEM, idioma)
    db.commit()


@bp.route("/chat/<slug>")
@login_obrigatorio
def pagina(slug):
    idioma = IDIOMAS.get(slug) or abort(404)
    return render_template(
        "chat.html",
        idioma=idioma,
        niveis=NIVEIS,
        nivel_atual=normalizar_nivel(g.usuario["nivel"]),
        historico=obter_historico(g.usuario["id"], idioma.slug),
        resumo=progresso.resumo_rapido(get_db(), g.usuario),
    )


@bp.route("/chat")
def legado_ingles():
    return redirect(url_for("chat.pagina", slug="ingles"), code=301)


@bp.route("/chatESP")
def legado_espanhol():
    return redirect(url_for("chat.pagina", slug="espanhol"), code=301)


@bp.route("/chatMAND")
def legado_mandarim():
    return redirect(url_for("chat.pagina", slug="mandarim"), code=301)


def processar_mensagem(slug: str, chave_legada: str | None = None):
    idioma = IDIOMAS.get(slug)
    if idioma is None:
        return erro_json("Idioma não suportado.", 404)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return erro_json("Envie um JSON válido no formato {\"mensagem\": \"...\"}.", 400)

    mensagem = data.get("mensagem", data.get(chave_legada) if chave_legada else None)
    if not isinstance(mensagem, str) or not mensagem.strip():
        return erro_json("A mensagem não pode estar vazia.", 400)
    mensagem = mensagem.strip()
    if len(mensagem) > MAX_CARACTERES_MENSAGEM:
        return erro_json(f"A mensagem deve ter no máximo {MAX_CARACTERES_MENSAGEM} caracteres.", 400)

    usuario = g.usuario
    db = get_db()
    nivel = normalizar_nivel(data.get("nivel", usuario["nivel"]))
    if nivel != usuario["nivel"]:
        db.execute("UPDATE usuarios SET nivel = ? WHERE id = ?", (nivel, usuario["id"]))
        db.commit()

    client = get_openai_client()
    if client is None:
        return erro_json("A Athena está indisponível: OPENAI_API_KEY não configurada no servidor.", 503)

    mensagens = [
        {"role": "system", "content": montar_prompt_sistema(idioma, nivel)},
        *obter_historico(usuario["id"], idioma.slug),
        {"role": "user", "content": mensagem},
    ]

    try:
        resposta = client.chat.completions.create(model=get_modelo(), messages=mensagens)
        conteudo = (resposta.choices[0].message.content or "").strip()
    except OpenAIError:
        logger.exception("Falha na chamada à API da OpenAI")
        return erro_json("Não consegui falar com a IA agora. Tente novamente em instantes.", 502)
    except Exception:
        logger.exception("Erro inesperado ao processar a mensagem")
        return erro_json("Ocorreu um erro inesperado. Tente novamente.", 500)

    if not conteudo:
        return erro_json("A IA retornou uma resposta vazia. Tente novamente.", 502)

    salvar_troca(usuario["id"], idioma.slug, mensagem, conteudo)
    usuario = db.execute("SELECT * FROM usuarios WHERE id = ?", (usuario["id"],)).fetchone()
    return jsonify({
        "ok": True,
        "content": conteudo,
        "progresso": {"xp_ganho": progresso.XP_POR_MENSAGEM, **progresso.resumo_rapido(db, usuario)},
    })


@bp.post("/api/chat/<slug>")
@login_obrigatorio
def enviar(slug):
    return processar_mensagem(slug)


@bp.post("/api/chat/<slug>/reset")
@login_obrigatorio
def reiniciar(slug):
    if slug not in IDIOMAS:
        return erro_json("Idioma não suportado.", 404)
    db = get_db()
    db.execute("DELETE FROM mensagens WHERE usuario_id = ? AND idioma = ?", (g.usuario["id"], slug))
    db.commit()
    return jsonify({"ok": True})


@bp.post("/send_message")
@login_obrigatorio
def legado_envio_ingles():
    return processar_mensagem("ingles")


@bp.post("/send_message_ESP")
@login_obrigatorio
def legado_envio_espanhol():
    return processar_mensagem("espanhol", "mensagem_ESP")


@bp.post("/send_message_MAND")
@login_obrigatorio
def legado_envio_mandarim():
    return processar_mensagem("mandarim", "mensagem_MAND")
