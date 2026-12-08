"""Banco de dados (SQLite) e criação do schema.

SQLite atende bem o volume de uma apresentação mensal (milhões de linhas de produção agregada).
Se precisar crescer, o schema é SQL padrão e migra para PostgreSQL sem mudar a regra de negócio.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from . import config

SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS usuarios (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    login             TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nome              TEXT NOT NULL,
    senha_hash        TEXT NOT NULL,
    perfil            TEXT NOT NULL CHECK (perfil IN
                        ('admin','admin_visualizador','superintendente','regional','gerente')),
    codigo_hierarquia TEXT,
    ativo             INTEGER NOT NULL DEFAULT 1,
    trocar_senha      INTEGER NOT NULL DEFAULT 1,
    criado_em         TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    ultimo_login      TEXT
);

-- Dimensão hierarquia: 1 linha por gerente/supervisor, com a regional e a superintendência atuais.
CREATE TABLE IF NOT EXISTS hierarquia (
    cod_gerente              TEXT PRIMARY KEY,
    nome_gerente             TEXT NOT NULL,
    cod_regional             TEXT NOT NULL,
    nome_regional            TEXT NOT NULL,
    cod_superintendente      TEXT NOT NULL,
    nome_superintendente     TEXT NOT NULL,
    uf                       TEXT,
    cargo                    TEXT,
    foto_url                 TEXT,
    foto_regional_url        TEXT,
    foto_superintendente_url TEXT,
    ativo                    INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS ix_hier_reg ON hierarquia (cod_regional);
CREATE INDEX IF NOT EXISTS ix_hier_sup ON hierarquia (cod_superintendente);

-- Fato produção: mês x gerente x parceiro x banco x convênio (realizado, nunca projeção).
CREATE TABLE IF NOT EXISTS producao (
    mes           TEXT NOT NULL,
    cod_gerente   TEXT NOT NULL,
    cod_parceiro  TEXT,
    banco         TEXT,
    convenio      TEXT,
    uf            TEXT,
    vlr_producao  REAL NOT NULL DEFAULT 0,
    vlr_receita   REAL,
    vlr_resultado REAL
);
CREATE INDEX IF NOT EXISTS ix_prod_mes_ger ON producao (mes, cod_gerente);
CREATE INDEX IF NOT EXISTS ix_prod_mes_parc ON producao (mes, cod_parceiro);

-- Fato snapshot de parceiros: mês x parceiro.
CREATE TABLE IF NOT EXISTS parceiros_mes (
    mes             TEXT NOT NULL,
    cod_parceiro    TEXT NOT NULL,
    nome_parceiro   TEXT,
    cod_gerente     TEXT NOT NULL,
    cod_ibge        TEXT,
    uf              TEXT,
    flag_cadastro   INTEGER NOT NULL DEFAULT 0,
    flag_ativo      INTEGER NOT NULL DEFAULT 0,
    flag_produzindo INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (mes, cod_parceiro)
);
CREATE INDEX IF NOT EXISTS ix_pm_mes_ger ON parceiros_mes (mes, cod_gerente);
CREATE INDEX IF NOT EXISTS ix_pm_parc ON parceiros_mes (cod_parceiro);

CREATE TABLE IF NOT EXISTS municipios (
    cod_ibge  TEXT PRIMARY KEY,
    municipio TEXT NOT NULL,
    uf        TEXT NOT NULL,
    populacao INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_mun_uf ON municipios (uf);

-- Mercado INSS (BACEN / Mapa DDD): mês x UF x banco.
CREATE TABLE IF NOT EXISTS mercado_inss (
    mes         TEXT NOT NULL,
    uf          TEXT NOT NULL,
    banco       TEXT NOT NULL,
    vlr_mercado REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_merc_mes ON mercado_inss (mes, uf);

CREATE TABLE IF NOT EXISTS bancos (
    banco             TEXT PRIMARY KEY,
    nome_exibicao     TEXT,
    logo_url          TEXT,
    alcif_opera       INTEGER NOT NULL DEFAULT 1,
    colocacao_mercado TEXT
);

CREATE TABLE IF NOT EXISTS produtos (
    convenio TEXT PRIMARY KEY,
    grupo    TEXT,   -- INSS/FGTS | Convênio/Produtos | CLT  (gráfico de produção histórica)
    mix      TEXT,   -- INSS | Convênios | Produtos | FGTS | CLT (mix do gerente)
    logo_url TEXT
);

-- Metas e expectativas (hoje digitadas no Canva).
-- indicador: META_SHARE, EXP_PRODUCAO_GERENTES, EXP_PRODUCAO_POR_GERENTE, EXP_CADASTROS_POR_GERENTE ...
-- chave: UF (para META_SHARE por UF) ou ALCIF (valor geral).
CREATE TABLE IF NOT EXISTS metas (
    mes       TEXT NOT NULL,
    indicador TEXT NOT NULL,
    chave     TEXT NOT NULL DEFAULT 'ALCIF',
    valor     REAL NOT NULL,
    PRIMARY KEY (mes, indicador, chave)
);

CREATE TABLE IF NOT EXISTS ufs (
    uf           TEXT PRIMARY KEY,
    nome         TEXT NOT NULL,
    regiao       TEXT,
    bandeira_url TEXT
);

CREATE TABLE IF NOT EXISTS parametros (
    chave     TEXT PRIMARY KEY,
    valor     TEXT NOT NULL,
    descricao TEXT
);

CREATE TABLE IF NOT EXISTS importacoes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    base      TEXT NOT NULL,
    arquivo   TEXT,
    modo      TEXT,
    linhas    INTEGER,
    meses     TEXT,
    usuario   TEXT,
    origem    TEXT,
    status    TEXT,
    mensagens TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Produção enriquecida: UF efetiva (da linha, do parceiro no mês ou do gerente) e grupo/mix do produto.
DROP VIEW IF EXISTS v_producao;
CREATE VIEW v_producao AS
SELECT p.mes, p.cod_gerente, p.cod_parceiro, p.banco, p.convenio,
       COALESCE(NULLIF(p.uf, ''), pm.uf, h.uf)  AS uf,
       COALESCE(pr.grupo, 'Outros')             AS grupo,
       COALESCE(pr.mix, 'Outros')               AS mix,
       p.vlr_producao, p.vlr_receita, p.vlr_resultado
FROM producao p
LEFT JOIN parceiros_mes pm ON pm.mes = p.mes AND pm.cod_parceiro = p.cod_parceiro
LEFT JOIN hierarquia   h  ON h.cod_gerente = p.cod_gerente
LEFT JOIN produtos     pr ON pr.convenio = p.convenio;
"""

UFS = [
    ("AC", "Acre", "Norte"), ("AL", "Alagoas", "Nordeste"), ("AP", "Amapá", "Norte"),
    ("AM", "Amazonas", "Norte"), ("BA", "Bahia", "Nordeste"), ("CE", "Ceará", "Nordeste"),
    ("DF", "Distrito Federal", "Centro-Oeste"), ("ES", "Espírito Santo", "Sudeste"),
    ("GO", "Goiás", "Centro-Oeste"), ("MA", "Maranhão", "Nordeste"), ("MT", "Mato Grosso", "Centro-Oeste"),
    ("MS", "Mato Grosso do Sul", "Centro-Oeste"), ("MG", "Minas Gerais", "Sudeste"), ("PA", "Pará", "Norte"),
    ("PB", "Paraíba", "Nordeste"), ("PR", "Paraná", "Sul"), ("PE", "Pernambuco", "Nordeste"),
    ("PI", "Piauí", "Nordeste"), ("RJ", "Rio de Janeiro", "Sudeste"), ("RN", "Rio Grande do Norte", "Nordeste"),
    ("RS", "Rio Grande do Sul", "Sul"), ("RO", "Rondônia", "Norte"), ("RR", "Roraima", "Norte"),
    ("SC", "Santa Catarina", "Sul"), ("SP", "São Paulo", "Sudeste"), ("SE", "Sergipe", "Nordeste"),
    ("TO", "Tocantins", "Norte"),
]

PARAMETROS_PADRAO = [
    ("meta_share_padrao", "0.05", "Meta de marketshare INSS quando não houver meta por UF na base de metas (0,05 = 5%)."),
    ("meta_share_regra", "fixa", "fixa = usa a meta; maior = usa o maior entre o share atual e a meta."),
    ("corte_producao_gerente", "3000000", "Corte de produção para Gerentes acima/abaixo (R$)."),
    ("producao_min_spread_parceiro", "50000", "Produção mínima do parceiro para entrar no melhor/pior spread (R$)."),
    ("populacao_min_municipio", "15000", "População mínima para o município contar no marketshare de municípios."),
    ("presenca_criterio", "ativo", "Município presente quando há parceiro: ativo | produzindo."),
    ("variacao_base", "anterior", "Variação % dividindo pelo mês anterior (anterior) ou pelo mês atual (atual, como no Canva)."),
    ("capa_equipe", "EQUIPE COMERCIAL", "Texto do rodapé da capa (centro)."),
    ("capa_local", "ITABUNA/BA", "Texto do rodapé da capa (direita)."),
    ("presidente_nome", "", "Nome na coluna central da tela Liderança (presidente / diretor). Vazio = sem coluna central."),
    ("presidente_cargo", "PRESIDENTE / DIRETOR COMERCIAL", "Cargo exibido abaixo do nome do presidente."),
    ("presidente_foto_url", "", "URL da foto do presidente (PNG recortado fica igual ao Canva)."),
]
# Parâmetros de texto livre (os demais são números ou listas fixas).
PARAMETROS_TEXTO = {"capa_equipe", "capa_local", "presidente_nome", "presidente_cargo", "presidente_foto_url"}
PARAMETROS_LISTA = {"meta_share_regra", "presenca_criterio", "variacao_base"}


def conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def conexao() -> Iterator[sqlite3.Connection]:
    conn = conectar()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """Dependência FastAPI: uma conexão por requisição."""
    with conexao() as conn:
        yield conn


def inicializar() -> None:
    with conexao() as conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR IGNORE INTO ufs (uf, nome, regiao) VALUES (?, ?, ?)", UFS
        )
        conn.executemany(
            "INSERT OR IGNORE INTO parametros (chave, valor, descricao) VALUES (?, ?, ?)",
            PARAMETROS_PADRAO,
        )


def parametro(conn: sqlite3.Connection, chave: str, padrao: str | None = None) -> str | None:
    row = conn.execute("SELECT valor FROM parametros WHERE chave = ?", (chave,)).fetchone()
    return row["valor"] if row else padrao


def parametro_float(conn: sqlite3.Connection, chave: str, padrao: float) -> float:
    try:
        return float(parametro(conn, chave, str(padrao)))
    except (TypeError, ValueError):
        return padrao
