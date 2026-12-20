"""Regras de gamificação: XP, meta diária, sequência de dias e histórico."""

import os
import sqlite3
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .prompts import IDIOMAS

XP_POR_MENSAGEM = 10
META_PADRAO = 50
METAS_DIARIAS: dict[int, str] = {
    20: "Leve",
    50: "Regular",
    100: "Sério",
    150: "Intenso",
}
SEMANAS_CALENDARIO = 12
DIAS_SEMANA = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
DESCRICOES_ATIVIDADE = {
    "chat": "Conversa em {idioma}",
}


def fuso_horario() -> ZoneInfo:
    return ZoneInfo(os.getenv("APP_TIMEZONE", "America/Sao_Paulo"))


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def dia_local(momento: datetime) -> date:
    return momento.astimezone(fuso_horario()).date()


def calcular_sequencias(dias: Iterable[date], hoje: date) -> tuple[int, int]:
    """Retorna (sequência atual, recorde) de dias consecutivos com atividade.

    A sequência atual continua valendo se o aluno estudou ontem e ainda não estudou hoje.
    """
    estudados = set(dias)
    recorde = corrente = 0
    anterior = None
    for dia in sorted(estudados):
        corrente = corrente + 1 if anterior and dia - anterior == timedelta(days=1) else 1
        recorde = max(recorde, corrente)
        anterior = dia

    cursor = hoje if hoje in estudados else hoje - timedelta(days=1)
    atual = 0
    while cursor in estudados:
        atual += 1
        cursor -= timedelta(days=1)
    return atual, recorde


def intensidade(xp: int, meta: int) -> int:
    """Nível de 0 a 4 usado nas cores do calendário de atividades."""
    if xp <= 0:
        return 0
    if xp < meta / 2:
        return 1
    if xp < meta:
        return 2
    if xp < meta * 2:
        return 3
    return 4


def registrar_atividade(
    db: sqlite3.Connection,
    usuario_id: int,
    tipo: str,
    xp: int,
    idioma: str | None = None,
    momento: datetime | None = None,
) -> None:
    momento = momento or agora_utc()
    db.execute(
        "INSERT INTO atividades (usuario_id, tipo, idioma, xp, dia, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
        (usuario_id, tipo, idioma, xp, dia_local(momento).isoformat(), momento.isoformat()),
    )


def _xp_por_dia(db: sqlite3.Connection, usuario_id: int) -> dict[date, int]:
    linhas = db.execute(
        "SELECT dia, SUM(xp) AS xp FROM atividades WHERE usuario_id = ? GROUP BY dia",
        (usuario_id,),
    ).fetchall()
    return {date.fromisoformat(linha["dia"]): linha["xp"] for linha in linhas}


def _resumo(xp_por_dia: dict[date, int], meta: int, hoje: date) -> dict:
    sequencia, recorde = calcular_sequencias(xp_por_dia, hoje)
    xp_hoje = xp_por_dia.get(hoje, 0)
    return {
        "xp_total": sum(xp_por_dia.values()),
        "xp_hoje": xp_hoje,
        "meta": meta,
        "meta_pct": min(100, round(xp_hoje * 100 / meta)) if meta else 100,
        "meta_batida": xp_hoje >= meta,
        "sequencia": sequencia,
        "recorde": recorde,
    }


def resumo_rapido(db: sqlite3.Connection, usuario: sqlite3.Row, momento: datetime | None = None) -> dict:
    hoje = dia_local(momento or agora_utc())
    return _resumo(_xp_por_dia(db, usuario["id"]), usuario["meta_diaria_xp"], hoje)


def resumo_painel(db: sqlite3.Connection, usuario: sqlite3.Row, momento: datetime | None = None) -> dict:
    momento = momento or agora_utc()
    hoje = dia_local(momento)
    xp_por_dia = _xp_por_dia(db, usuario["id"])
    meta = usuario["meta_diaria_xp"]
    resumo = _resumo(xp_por_dia, meta, hoje)

    ultimos_7 = []
    escala = max([meta, *(xp_por_dia.get(hoje - timedelta(days=i), 0) for i in range(7))])
    for i in range(6, -1, -1):
        dia = hoje - timedelta(days=i)
        xp = xp_por_dia.get(dia, 0)
        ultimos_7.append({
            "dia": dia,
            "rotulo": "hoje" if dia == hoje else DIAS_SEMANA[dia.weekday()],
            "xp": xp,
            "altura_pct": round(xp * 100 / escala) if escala else 0,
            "meta_batida": xp >= meta,
        })

    dias_desde_domingo = (hoje.weekday() + 1) % 7
    inicio = hoje - timedelta(days=dias_desde_domingo + 7 * (SEMANAS_CALENDARIO - 1))
    calendario = []
    dia = inicio
    while dia <= hoje:
        xp = xp_por_dia.get(dia, 0)
        calendario.append({"dia": dia, "xp": xp, "nivel": intensidade(xp, meta)})
        dia += timedelta(days=1)

    por_idioma = [
        {
            "idioma": IDIOMAS[linha["idioma"]],
            "mensagens": linha["total"],
            "xp": linha["xp"],
        }
        for linha in db.execute(
            "SELECT idioma, COUNT(*) AS total, SUM(xp) AS xp FROM atividades"
            " WHERE usuario_id = ? AND tipo = 'chat' GROUP BY idioma ORDER BY total DESC",
            (usuario["id"],),
        )
        if linha["idioma"] in IDIOMAS
    ]

    fuso = fuso_horario()
    recentes = []
    for linha in db.execute(
        "SELECT tipo, idioma, xp, criado_em FROM atividades WHERE usuario_id = ? ORDER BY criado_em DESC, id DESC LIMIT 10",
        (usuario["id"],),
    ):
        idioma = IDIOMAS.get(linha["idioma"])
        modelo = DESCRICOES_ATIVIDADE.get(linha["tipo"], linha["tipo"])
        recentes.append({
            "descricao": modelo.format(idioma=idioma.nome if idioma else ""),
            "xp": linha["xp"],
            "quando": datetime.fromisoformat(linha["criado_em"]).astimezone(fuso),
        })

    return {
        **resumo,
        "mensagens_total": sum(item["mensagens"] for item in por_idioma),
        "dias_estudados": len(xp_por_dia),
        "ultimos_7_dias": ultimos_7,
        "calendario": calendario,
        "por_idioma": por_idioma,
        "recentes": recentes,
    }
