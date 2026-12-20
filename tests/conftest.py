from types import SimpleNamespace

import pytest

from athena_app import chat as chat_module
from athena_app import create_app
from athena_app.db import get_db


class FakeCompletions:
    def __init__(self, respostas=None, erro=None):
        self.respostas = list(respostas or ["Resposta da Athena"])
        self.erro = erro
        self.chamadas = []

    def create(self, **kwargs):
        self.chamadas.append(kwargs)
        if self.erro:
            raise self.erro
        conteudo = self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=conteudo))])


class FakeClient:
    def __init__(self, **kwargs):
        self.completions = FakeCompletions(**kwargs)
        self.chat = SimpleNamespace(completions=self.completions)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setenv("OPENAI_MODEL", "modelo-teste")
    monkeypatch.setenv("APP_TIMEZONE", "America/Sao_Paulo")
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "athena-teste.db"),
        "CSRF_ENABLED": False,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def criar_conta(client, nome="Ana Souza", email="ana@example.com", senha="senha-segura", confirmar=None):
    return client.post("/cadastro", data={
        "nome": nome,
        "email": email,
        "senha": senha,
        "confirmar_senha": senha if confirmar is None else confirmar,
    })


@pytest.fixture
def logado(client):
    resposta = criar_conta(client)
    assert resposta.status_code == 302
    return client


@pytest.fixture
def consultar(app):
    def executar(sql, parametros=()):
        with app.app_context():
            return get_db().execute(sql, parametros).fetchall()

    return executar


@pytest.fixture
def fake_openai(monkeypatch):
    def instalar(**kwargs):
        fake = FakeClient(**kwargs)
        monkeypatch.setattr(chat_module, "get_openai_client", lambda: fake)
        return fake.completions

    return instalar
