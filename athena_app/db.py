import os
import sqlite3
import threading

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    senha_hash TEXT NOT NULL,
    nivel TEXT NOT NULL DEFAULT 'iniciante',
    meta_diaria_xp INTEGER NOT NULL DEFAULT 50,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mensagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    idioma TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    conteudo TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mensagens_usuario_idioma ON mensagens (usuario_id, idioma, id);

CREATE TABLE IF NOT EXISTS atividades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    idioma TEXT,
    xp INTEGER NOT NULL DEFAULT 0,
    dia TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_atividades_usuario_dia ON atividades (usuario_id, dia);
"""

_bancos_inicializados: set[str] = set()
_lock = threading.Lock()


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        caminho = current_app.config["DATABASE"]
        pasta = os.path.dirname(caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)

        conexao = sqlite3.connect(caminho)
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        with _lock:
            if caminho not in _bancos_inicializados:
                conexao.executescript(SCHEMA)
                _bancos_inicializados.add(caminho)
        g.db = conexao
    return g.db


def close_db(_erro=None) -> None:
    conexao = g.pop("db", None)
    if conexao is not None:
        conexao.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
