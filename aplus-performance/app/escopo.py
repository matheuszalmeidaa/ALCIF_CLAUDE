"""Filtro por hierarquia (o "RLS" do sistema).

Todo número das telas de hierarquia passa por um Escopo. O escopo do usuário vem do perfil dele
(superintendente / regional / gerente + código na base de hierarquia) e nunca pode ser ampliado
por parâmetro de URL: qualquer escopo pedido é conferido contra o escopo base do usuário.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .auth import Usuario

CAMPO_NIVEL = {
    "superintendente": "cod_superintendente",
    "regional": "cod_regional",
    "gerente": "cod_gerente",
}
NIVEIS = ("superintendente", "regional", "gerente")


@dataclass(frozen=True)
class Escopo:
    nivel: str | None = None  # None = empresa inteira
    codigo: str | None = None

    @property
    def empresa(self) -> bool:
        return self.nivel is None

    @property
    def chave(self) -> str:
        return "empresa" if self.empresa else f"{self.nivel}:{self.codigo}"

    @classmethod
    def parse(cls, texto: str | None) -> "Escopo | None":
        if not texto:
            return None
        if texto == "empresa":
            return cls()
        nivel, _, codigo = texto.partition(":")
        if nivel in CAMPO_NIVEL and codigo:
            return cls(nivel, codigo)
        return None

    def cond_hierarquia(self, alias: str = "") -> tuple[str, list]:
        """Condição sobre a tabela hierarquia."""
        if self.empresa:
            return "1=1", []
        prefixo = f"{alias}." if alias else ""
        return f"{prefixo}{CAMPO_NIVEL[self.nivel]} = ?", [self.codigo]

    def filtro(self, coluna: str = "cod_gerente") -> tuple[str, list]:
        """Condição para fatos que têm cod_gerente (produção, parceiros)."""
        if self.empresa:
            return "1=1", []
        return (
            f"{coluna} IN (SELECT cod_gerente FROM hierarquia WHERE {CAMPO_NIVEL[self.nivel]} = ?)",
            [self.codigo],
        )


ESCOPO_VAZIO = Escopo("gerente", "__sem_vinculo__")


def escopo_base(usuario: Usuario) -> Escopo:
    if usuario.ve_tudo:
        return Escopo()
    if usuario.perfil in CAMPO_NIVEL and usuario.codigo_hierarquia:
        return Escopo(usuario.perfil, usuario.codigo_hierarquia)
    return ESCOPO_VAZIO


def existe(conn: sqlite3.Connection, esc: Escopo) -> bool:
    """O código do filtro precisa existir na base de hierarquia. Se não existir, nada é mostrado."""
    if esc.empresa:
        return True
    cond, params = esc.cond_hierarquia()
    return conn.execute(f"SELECT 1 FROM hierarquia WHERE {cond} LIMIT 1", params).fetchone() is not None


def permitido(conn: sqlite3.Connection, base: Escopo, alvo: Escopo) -> bool:
    """O alvo só é permitido se todos os gerentes dele estiverem dentro do escopo base."""
    if base.empresa:
        return True
    if alvo.empresa:
        return False
    cond_alvo, p_alvo = alvo.cond_hierarquia()
    cond_base, p_base = base.cond_hierarquia()
    row = conn.execute(
        f"SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN {cond_base} THEN 1 ELSE 0 END), 0) AS dentro "
        f"FROM hierarquia WHERE {cond_alvo}",
        p_base + p_alvo,
    ).fetchone()
    return row["total"] > 0 and row["dentro"] == row["total"]


def opcoes(conn: sqlite3.Connection, base: Escopo) -> list[dict]:
    """Árvore de escopos que o usuário pode escolher (para o seletor de visão)."""
    cond, params = base.cond_hierarquia()
    rows = conn.execute(
        f"SELECT * FROM hierarquia WHERE ativo = 1 AND {cond} "
        "ORDER BY nome_superintendente, nome_regional, nome_gerente",
        params,
    ).fetchall()
    saida: list[dict] = []
    if base.empresa:
        saida.append({"chave": "empresa", "rotulo": "Empresa (todos)", "nivel": 0})
    vistos: set[str] = set()
    for r in rows:
        sup = f"superintendente:{r['cod_superintendente']}"
        reg = f"regional:{r['cod_regional']}"
        if base.nivel in (None, "superintendente") and sup not in vistos:
            vistos.add(sup)
            saida.append({"chave": sup, "rotulo": f"Superintendência · {r['nome_superintendente']}", "nivel": 1})
        if base.nivel in (None, "superintendente", "regional") and reg not in vistos:
            vistos.add(reg)
            saida.append({"chave": reg, "rotulo": f"Regional · {r['nome_regional']}", "nivel": 2})
        saida.append({"chave": f"gerente:{r['cod_gerente']}", "rotulo": r["nome_gerente"], "nivel": 3})
    return saida


def gerentes(conn: sqlite3.Connection, escopo: Escopo, somente_ativos: bool = True) -> list[sqlite3.Row]:
    cond, params = escopo.cond_hierarquia()
    filtro_ativo = "ativo = 1 AND " if somente_ativos else ""
    return conn.execute(
        f"SELECT * FROM hierarquia WHERE {filtro_ativo}{cond} ORDER BY nome_regional, nome_gerente",
        params,
    ).fetchall()


def ufs(conn: sqlite3.Connection, escopo: Escopo) -> list[str]:
    cond, params = escopo.cond_hierarquia()
    rows = conn.execute(
        f"SELECT DISTINCT uf FROM hierarquia WHERE ativo = 1 AND uf IS NOT NULL AND uf <> '' AND {cond} ORDER BY uf",
        params,
    ).fetchall()
    return [r["uf"] for r in rows]


def lider(conn: sqlite3.Connection, escopo: Escopo) -> dict:
    """Nome, foto e cargo de quem lidera o escopo (cabeçalho das telas)."""
    if escopo.empresa:
        return {"nome": None, "foto": None, "cargo": "Empresa", "titulo": None}
    cond, params = escopo.cond_hierarquia()
    r = conn.execute(f"SELECT * FROM hierarquia WHERE {cond} LIMIT 1", params).fetchone()
    if not r:
        return {"nome": "Sem vínculo na hierarquia", "foto": None, "cargo": "", "titulo": "SEM VÍNCULO"}
    if escopo.nivel == "superintendente":
        return {"nome": r["nome_superintendente"], "foto": r["foto_superintendente_url"],
                "cargo": "Superintendente", "titulo": f"SUPERINTENDÊNCIA: {r['nome_superintendente']}".upper()}
    if escopo.nivel == "regional":
        return {"nome": r["nome_regional"], "foto": r["foto_regional_url"],
                "cargo": "Regional", "titulo": f"REGIONAL: {r['nome_regional']}".upper()}
    return {"nome": r["nome_gerente"], "foto": r["foto_url"], "cargo": r["cargo"] or "Gerente",
            "uf": r["uf"], "titulo": r["nome_gerente"].upper(),
            "cod_superintendente": r["cod_superintendente"], "cod_regional": r["cod_regional"]}


def subordinados(conn: sqlite3.Connection, escopo: Escopo) -> list[dict]:
    """Subordinados diretos: empresa → superintendentes; sup → regionais; regional → gerentes."""
    cond, params = escopo.cond_hierarquia()
    if escopo.empresa:
        sql = ("SELECT cod_superintendente AS codigo, nome_superintendente AS nome, "
               "MAX(foto_superintendente_url) AS foto, 'Superintendente' AS cargo, "
               "GROUP_CONCAT(DISTINCT uf) AS uf, 'superintendente' AS nivel "
               f"FROM hierarquia WHERE ativo = 1 AND {cond} GROUP BY 1, 2 ORDER BY 2")
    elif escopo.nivel == "superintendente":
        sql = ("SELECT cod_regional AS codigo, nome_regional AS nome, MAX(foto_regional_url) AS foto, "
               "'Regional' AS cargo, GROUP_CONCAT(DISTINCT uf) AS uf, 'regional' AS nivel "
               f"FROM hierarquia WHERE ativo = 1 AND {cond} GROUP BY 1, 2 ORDER BY 2")
    elif escopo.nivel == "regional":
        sql = ("SELECT cod_gerente AS codigo, nome_gerente AS nome, foto_url AS foto, "
               "COALESCE(cargo, 'Gerente') AS cargo, uf, 'gerente' AS nivel "
               f"FROM hierarquia WHERE ativo = 1 AND {cond} ORDER BY nome_gerente")
    else:
        return []
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def caminho(conn: sqlite3.Connection, escopo: Escopo) -> list[Escopo]:
    """Escopos para montar a apresentação na ordem do Canva:
    superintendência → regional → gerentes da regional → próxima regional → ..."""
    if escopo.nivel == "gerente":
        return [escopo]
    cond, params = escopo.cond_hierarquia()
    rows = conn.execute(
        f"SELECT * FROM hierarquia WHERE ativo = 1 AND {cond} "
        "ORDER BY nome_superintendente, nome_regional, nome_gerente",
        params,
    ).fetchall()
    saida: list[Escopo] = []
    vistos: set[str] = set()
    for r in rows:
        sup = Escopo("superintendente", r["cod_superintendente"])
        reg = Escopo("regional", r["cod_regional"])
        if escopo.nivel in (None, "superintendente") and sup.chave not in vistos:
            vistos.add(sup.chave)
            saida.append(sup)
        if reg.chave not in vistos:
            vistos.add(reg.chave)
            saida.append(reg)
        saida.append(Escopo("gerente", r["cod_gerente"]))
    return saida
