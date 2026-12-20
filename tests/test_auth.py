import re

import pytest

from athena_app import create_app
from athena_app.auth import destino_seguro

from .conftest import criar_conta


def test_cadastro_cria_conta_e_faz_login(client, consultar):
    resposta = criar_conta(client)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/painel")

    usuario = consultar("SELECT * FROM usuarios")[0]
    assert usuario["email"] == "ana@example.com"
    assert usuario["senha_hash"] != "senha-segura"
    assert client.get("/painel").status_code == 200


@pytest.mark.parametrize(
    ("dados", "erro"),
    [
        ({"nome": "A"}, "nome entre 2 e 60"),
        ({"email": "invalido"}, "e-mail válido"),
        ({"senha": "curta"}, "pelo menos 8"),
        ({"confirmar": "outra-senha"}, "não conferem"),
    ],
)
def test_cadastro_invalido(client, consultar, dados, erro):
    resposta = criar_conta(client, **dados)
    assert resposta.status_code == 400
    assert erro in resposta.get_data(as_text=True)
    assert consultar("SELECT id FROM usuarios") == []


def test_cadastro_email_duplicado_ignora_maiusculas(app, client):
    criar_conta(client)
    outro = app.test_client()
    resposta = criar_conta(outro, email="ANA@example.com")
    assert resposta.status_code == 400
    assert "Já existe uma conta" in resposta.get_data(as_text=True)


def test_login_logout(app, client):
    criar_conta(client)
    client.post("/sair")
    assert client.get("/painel").status_code == 302

    errado = client.post("/entrar", data={"email": "ana@example.com", "senha": "senha-errada"})
    assert errado.status_code == 401
    assert "E-mail ou senha inválidos" in errado.get_data(as_text=True)

    certo = client.post("/entrar", data={"email": "ANA@example.com", "senha": "senha-segura"})
    assert certo.status_code == 302
    assert client.get("/painel").status_code == 200


def test_login_redireciona_para_destino_seguro(client):
    criar_conta(client)
    client.post("/sair")

    resposta = client.get("/chat/ingles")
    assert resposta.status_code == 302
    assert "/entrar?next=/chat/ingles" in resposta.headers["Location"]

    login = client.post("/entrar?next=/chat/ingles", data={"email": "ana@example.com", "senha": "senha-segura"})
    assert login.headers["Location"].endswith("/chat/ingles")

    client.post("/sair")
    malicioso = client.post(
        "/entrar?next=https://evil.example.com",
        data={"email": "ana@example.com", "senha": "senha-segura"},
    )
    assert malicioso.headers["Location"].endswith("/painel")


@pytest.mark.parametrize(
    ("destino", "esperado"),
    [
        ("/painel", "/painel"),
        ("/chat/ingles?x=1", "/chat/ingles?x=1"),
        ("https://evil.com", None),
        ("//evil.com", None),
        ("/\\evil.com", None),
        ("", None),
        (None, None),
    ],
)
def test_destino_seguro(destino, esperado):
    assert destino_seguro(destino) == esperado


def test_rotas_protegidas_exigem_login(client):
    for rota in ("/painel", "/chat/ingles", "/chat/espanhol", "/chat/mandarim"):
        assert client.get(rota).status_code == 302

    resposta = client.post("/api/chat/ingles", json={"mensagem": "Hello"})
    assert resposta.status_code == 401
    assert resposta.get_json()["ok"] is False
    assert client.post("/api/chat/ingles/reset").status_code == 401


def test_csrf_bloqueia_post_sem_token(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "csrf.db")})
    client = app.test_client()

    sem_token = client.post("/cadastro", data={"nome": "Ana", "email": "ana@example.com",
                                               "senha": "senha-segura", "confirmar_senha": "senha-segura"})
    assert sem_token.status_code == 400

    html = client.get("/cadastro").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    com_token = client.post("/cadastro", data={"csrf_token": token, "nome": "Ana", "email": "ana@example.com",
                                               "senha": "senha-segura", "confirmar_senha": "senha-segura"})
    assert com_token.status_code == 302

    api_sem_token = client.post("/api/chat/ingles", json={"mensagem": "Hello"})
    assert api_sem_token.status_code == 400
    assert api_sem_token.get_json()["ok"] is False

    html = client.get("/chat/ingles").get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)
    api_com_token = client.post("/api/chat/ingles", json={"mensagem": "Hello"}, headers={"X-CSRF-Token": token})
    assert api_com_token.status_code == 503  # passou do CSRF; falta só a chave da OpenAI
