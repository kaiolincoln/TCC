from datetime import date, datetime, timedelta, timezone

import pytest

from athena_app import progresso
from athena_app.db import get_db

HOJE = date(2026, 12, 20)


def dias(*deslocamentos):
    return {HOJE - timedelta(days=d) for d in deslocamentos}


@pytest.mark.parametrize(
    ("estudados", "esperado"),
    [
        (set(), (0, 0)),
        (dias(0), (1, 1)),
        (dias(0, 1, 2), (3, 3)),
        (dias(1, 2), (2, 2)),  # ainda não estudou hoje: a sequência de ontem continua valendo
        (dias(2, 3), (0, 2)),  # pulou ontem: sequência zerada, recorde mantido
        (dias(0, 1, 5, 6, 7, 8), (2, 4)),
    ],
)
def test_calcular_sequencias(estudados, esperado):
    assert progresso.calcular_sequencias(estudados, HOJE) == esperado


@pytest.mark.parametrize(
    ("xp", "nivel"),
    [(0, 0), (10, 1), (30, 2), (50, 3), (99, 3), (100, 4)],
)
def test_intensidade(xp, nivel):
    assert progresso.intensidade(xp, 50) == nivel


def test_dia_local_usa_fuso_configurado(monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "America/Sao_Paulo")
    # 01:30 UTC ainda é o dia anterior em São Paulo (UTC-3)
    assert progresso.dia_local(datetime(2026, 12, 21, 1, 30, tzinfo=timezone.utc)) == date(2026, 12, 20)


def test_resumo_painel(app, logado):
    agora = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)
    with app.app_context():
        db = get_db()
        usuario = db.execute("SELECT * FROM usuarios").fetchone()
        for dias_atras, quantidade in [(0, 6), (1, 2), (2, 1), (10, 3)]:
            for _ in range(quantidade):
                progresso.registrar_atividade(db, usuario["id"], "chat", 10, "ingles",
                                              momento=agora - timedelta(days=dias_atras))
        progresso.registrar_atividade(db, usuario["id"], "chat", 10, "espanhol", momento=agora)
        db.commit()

        resumo = progresso.resumo_painel(db, usuario, momento=agora)

    assert resumo["xp_hoje"] == 70
    assert resumo["meta"] == progresso.META_PADRAO
    assert resumo["meta_batida"] is True
    assert resumo["meta_pct"] == 100
    assert resumo["sequencia"] == 3
    assert resumo["recorde"] == 3
    assert resumo["xp_total"] == 130
    assert resumo["dias_estudados"] == 4
    assert resumo["mensagens_total"] == 13

    semana = resumo["ultimos_7_dias"]
    assert len(semana) == 7
    assert semana[-1]["rotulo"] == "hoje"
    assert semana[-1]["altura_pct"] == 100
    assert [d["xp"] for d in semana] == [0, 0, 0, 0, 10, 20, 70]

    calendario = resumo["calendario"]
    assert calendario[0]["dia"].weekday() == 6  # começa num domingo
    assert calendario[-1]["dia"] == date(2026, 12, 20)
    assert 77 <= len(calendario) <= 84

    assert [item["idioma"].slug for item in resumo["por_idioma"]] == ["ingles", "espanhol"]
    assert resumo["recentes"][0]["descricao"] == "Conversa em espanhol"
    assert len(resumo["recentes"]) == 10
