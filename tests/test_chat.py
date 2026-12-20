import pytest
from openai import OpenAIError

from athena_app import chat as chat_module
from athena_app.progresso import XP_POR_MENSAGEM
from athena_app.prompts import IDIOMAS, montar_prompt_sistema

from .conftest import criar_conta

SLUGS = list(IDIOMAS)


# Páginas

def test_home_renderiza(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    html = resposta.get_data(as_text=True)
    assert "<title>Athena" in html
    assert "Athenas" not in html
    assert 'data-bs-toggle="collapse"' in html
    assert "bootstrap.bundle.min.js" in html
    assert "Criar conta" in html


@pytest.mark.parametrize("slug", SLUGS)
def test_chat_renderiza_cada_idioma(logado, slug):
    resposta = logado.get(f"/chat/{slug}")
    assert resposta.status_code == 200
    html = resposta.get_data(as_text=True)
    assert f'data-voz="{IDIOMAS[slug].codigo_voz}"' in html
    assert IDIOMAS[slug].saudacao in html
    assert "jquery" not in html.lower()
    assert "webkitSpeechRecognition.min.js" not in html
    assert 'id="chat-progresso"' in html


@pytest.mark.parametrize(
    ("rota_legada", "slug"),
    [("/chat", "ingles"), ("/chatESP", "espanhol"), ("/chatMAND", "mandarim")],
)
def test_rotas_legadas_redirecionam(logado, rota_legada, slug):
    resposta = logado.get(rota_legada)
    assert resposta.status_code == 301
    assert resposta.headers["Location"].endswith(f"/chat/{slug}")
    assert logado.get(rota_legada, follow_redirects=True).status_code == 200


def test_idioma_inexistente_retorna_404(logado):
    assert logado.get("/chat/klingon").status_code == 404
    resposta = logado.post("/api/chat/klingon", json={"mensagem": "oi"})
    assert resposta.status_code == 404
    assert resposta.get_json()["ok"] is False


# Validação de payload

@pytest.mark.parametrize(
    "kwargs",
    [
        {"json": {"mensagem": ""}},
        {"json": {"mensagem": "   "}},
        {"json": {}},
        {"json": {"mensagem": 123}},
        {"json": ["lista"]},
        {"data": "isso não é json", "content_type": "application/json"},
        {"data": "mensagem=oi", "content_type": "application/x-www-form-urlencoded"},
        {"json": {"mensagem": "a" * (chat_module.MAX_CARACTERES_MENSAGEM + 1)}},
    ],
)
def test_payload_invalido_retorna_400(logado, fake_openai, kwargs):
    chamadas = fake_openai().chamadas
    resposta = logado.post("/api/chat/ingles", **kwargs)
    assert resposta.status_code == 400
    corpo = resposta.get_json()
    assert corpo["ok"] is False
    assert corpo["error"]
    assert chamadas == []


# Envio de mensagem, histórico e XP

def test_envio_preserva_historico_e_registra_xp(logado, fake_openai, consultar):
    completions = fake_openai(respostas=["Hello! Let's talk about food.", "Great answer!"])

    r1 = logado.post("/api/chat/ingles", json={"mensagem": "Hi Athena", "nivel": "intermediario"})
    assert r1.status_code == 200
    corpo = r1.get_json()
    assert corpo["ok"] is True
    assert corpo["content"] == "Hello! Let's talk about food."
    assert corpo["progresso"]["xp_ganho"] == XP_POR_MENSAGEM
    assert corpo["progresso"]["xp_hoje"] == XP_POR_MENSAGEM
    assert corpo["progresso"]["sequencia"] == 1

    r2 = logado.post("/api/chat/ingles", json={"mensagem": "I likes pizza"})
    assert r2.status_code == 200
    assert r2.get_json()["progresso"]["xp_hoje"] == 2 * XP_POR_MENSAGEM

    primeira, segunda = completions.chamadas
    assert primeira["model"] == "modelo-teste"
    assert primeira["messages"][0]["role"] == "system"
    assert "intermediário" in primeira["messages"][0]["content"]
    assert segunda["messages"][1:] == [
        {"role": "user", "content": "Hi Athena"},
        {"role": "assistant", "content": "Hello! Let's talk about food."},
        {"role": "user", "content": "I likes pizza"},
    ]
    # o nível escolhido fica salvo na conta e é reutilizado
    assert "intermediário" in segunda["messages"][0]["content"]
    assert consultar("SELECT nivel FROM usuarios")[0]["nivel"] == "intermediario"

    mensagens = consultar("SELECT role, conteudo FROM mensagens ORDER BY id")
    assert [m["role"] for m in mensagens] == ["user", "assistant", "user", "assistant"]
    assert mensagens[-1]["conteudo"] == "Great answer!"
    atividades = consultar("SELECT tipo, idioma, xp FROM atividades")
    assert [tuple(a) for a in atividades] == [("chat", "ingles", XP_POR_MENSAGEM)] * 2


def test_historico_isolado_por_idioma_e_por_usuario(app, logado, fake_openai):
    completions = fake_openai()
    logado.post("/api/chat/ingles", json={"mensagem": "Hello"})
    logado.post("/api/chat/espanhol", json={"mensagem": "Hola"})

    outro_usuario = app.test_client()
    criar_conta(outro_usuario, nome="Bruno", email="bruno@example.com")
    outro_usuario.post("/api/chat/ingles", json={"mensagem": "Oi de outra pessoa"})

    mensagens_espanhol = completions.chamadas[1]["messages"]
    mensagens_outro_usuario = completions.chamadas[2]["messages"]
    assert [m["content"] for m in mensagens_espanhol[1:]] == ["Hola"]
    assert [m["content"] for m in mensagens_outro_usuario[1:]] == ["Oi de outra pessoa"]


def test_historico_respeita_limite(app, logado, fake_openai):
    app.config["HISTORY_MAX_MESSAGES"] = 4
    completions = fake_openai()
    for i in range(5):
        logado.post("/api/chat/mandarim", json={"mensagem": f"msg {i}"})

    historico_enviado = completions.chamadas[-1]["messages"][1:-1]
    assert len(historico_enviado) == 4
    assert historico_enviado[0] == {"role": "user", "content": "msg 2"}


def test_historico_aparece_ao_recarregar_a_pagina_sem_xss(logado, fake_openai):
    fake_openai(respostas=["Resposta <script>alert(1)</script>"])
    logado.post("/api/chat/ingles", json={"mensagem": "Oi"})
    html = logado.get("/chat/ingles").get_data(as_text=True)
    assert "Resposta \\u003cscript\\u003ealert(1)\\u003c/script\\u003e" in html
    assert "<script>alert(1)</script>" not in html


def test_rotas_legadas_de_envio_continuam_funcionando(logado, fake_openai):
    fake_openai()
    assert logado.post("/send_message", json={"mensagem": "Hi"}).status_code == 200
    assert logado.post("/send_message_ESP", json={"mensagem_ESP": "Hola"}).status_code == 200
    assert logado.post("/send_message_MAND", json={"mensagem_MAND": "你好"}).status_code == 200


# Reset

def test_reset_limpa_apenas_o_idioma_atual_e_mantem_xp(logado, fake_openai, consultar):
    completions = fake_openai()
    logado.post("/api/chat/ingles", json={"mensagem": "Hello"})
    logado.post("/api/chat/espanhol", json={"mensagem": "Hola"})

    resposta = logado.post("/api/chat/ingles/reset")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"ok": True}

    logado.post("/api/chat/ingles", json={"mensagem": "Hello again"})
    logado.post("/api/chat/espanhol", json={"mensagem": "Hola otra vez"})
    assert len(completions.chamadas[2]["messages"]) == 2  # system + nova mensagem
    assert len(completions.chamadas[3]["messages"]) == 4  # system + troca anterior + nova
    assert len(consultar("SELECT id FROM atividades")) == 4


def test_reset_idioma_inexistente(logado):
    assert logado.post("/api/chat/klingon/reset").status_code == 404


# Erros

def test_sem_chave_retorna_503(logado, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    resposta = logado.post("/api/chat/ingles", json={"mensagem": "Hello"})
    assert resposta.status_code == 503
    corpo = resposta.get_json()
    assert corpo["ok"] is False
    assert "OPENAI_API_KEY" in corpo["error"]


def test_falha_da_openai_retorna_502_sem_salvar_nada(logado, fake_openai, consultar):
    fake_openai(erro=OpenAIError("falhou"))
    resposta = logado.post("/api/chat/ingles", json={"mensagem": "Hello"})
    assert resposta.status_code == 502
    assert resposta.get_json()["ok"] is False
    assert consultar("SELECT id FROM mensagens") == []
    assert consultar("SELECT id FROM atividades") == []


def test_erro_inesperado_retorna_500_json(logado, fake_openai):
    fake_openai(erro=RuntimeError("bug"))
    resposta = logado.post("/api/chat/ingles", json={"mensagem": "Hello"})
    assert resposta.status_code == 500
    assert resposta.get_json()["ok"] is False


# Prompts

@pytest.mark.parametrize("slug", SLUGS)
def test_prompts_corrigidos(slug):
    prompt = montar_prompt_sistema(IDIOMAS[slug], "iniciante")
    assert "Athena" in prompt
    assert "**negrito**" in prompt and "~~" in prompt
    assert "''" not in prompt
    for erro in ("brazil", "portugues ", "pronunciação"):
        assert erro not in prompt


def test_modelo_padrao(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    assert chat_module.get_modelo() == "gpt-4o-mini"
