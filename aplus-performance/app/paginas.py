"""Catálogo de telas: os 51 slides do Canva viram 16 telas.

P01–P10 e P16: visão empresa (mesmo número para todo mundo).
P11–P15: visão hierarquia (o escopo do login decide o que aparece).
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Callable

from . import escopo as esc_mod
from . import indicadores as ind
from .escopo import Escopo
from .formatos import CORES, agrupado_com_linha, barras, empilhado, pct, rosca


@dataclass
class Pagina:
    id: str
    titulo: str
    grupo: str  # empresa | hierarquia
    montar: Callable[[sqlite3.Connection, str, Escopo], dict]
    menu: bool = True
    precisa_gerente: bool = False

    @property
    def template(self) -> str:
        return f"paginas/{self.id}.html"


# Grade do mapa do Brasil por UF (linha, coluna): dispensa TopoJSON e funciona offline.
GRADE_UF = {
    "RR": (0, 2), "AP": (0, 4),
    "AM": (1, 1), "PA": (1, 3), "MA": (1, 4), "CE": (1, 5), "RN": (1, 6),
    "AC": (2, 0), "RO": (2, 1), "MT": (2, 2), "TO": (2, 3), "PI": (2, 4), "PE": (2, 5), "PB": (2, 6),
    "MS": (3, 2), "GO": (3, 3), "DF": (3, 4), "BA": (3, 5), "AL": (3, 6),
    "SP": (4, 3), "MG": (4, 4), "ES": (4, 5), "SE": (4, 6),
    "PR": (5, 3), "RJ": (5, 4),
    "SC": (6, 3),
    "RS": (7, 3),
}


def mapa_uf(valores: dict[str, float]) -> list[dict]:
    maximo = max(valores.values(), default=0) or 1
    return [{"uf": uf, "linha": l + 1, "coluna": c + 1, "valor": valores.get(uf),
             "nivel": (valores.get(uf) or 0) / maximo} for uf, (l, c) in GRADE_UF.items()]


# ------------------------------------------------------------------ empresa
def p01(conn, mes, esc):
    return {"mes_texto": ind.mes_texto(mes)}


def p02(conn, mes, esc):
    return {"e": ind.estrutura(conn, mes)}


def p03(conn, mes, esc):
    return {"lideres": ind.lideranca(conn)}


def p04(conn, mes, esc):
    return {"cartoes": ind.resultados_mes(conn, mes), "mapa": mapa_uf(ind.ativos_por_uf(conn, mes))}


def p05(conn, mes, esc):
    mun = ind.municipios(conn, mes, ind.EMPRESA)
    linhas = sorted(mun["por_uf"], key=lambda u: u["share"] or 0, reverse=True)
    grafico = barras([u["uf"] for u in linhas], [u["share"] for u in linhas], fmt="pct",
                     sub_rotulos=[f"{u['acima']} mun." for u in linhas],
                     linha={"valor": mun["share"], "rotulo": f"Empresa {pct(mun['share'])}"})
    return {"mun": mun, "linhas": linhas, "grafico": grafico}


def p06(conn, mes, esc):
    ms = ind.marketshare_banco(conn, mes)
    grafico = barras([b["nome"] for b in ms["linhas"]], [b["share"] for b in ms["linhas"]], fmt="pct2")
    return {"ms": ms, "grafico": grafico}


def p07(conn, mes, esc):
    ms = ind.marketshare_inss(conn, mes, ind.EMPRESA)
    linhas = sorted(ms["por_uf"], key=lambda u: u["share"] or 0, reverse=True)
    grafico = barras([u["uf"] for u in linhas], [u["share"] for u in linhas], fmt="pct2",
                     linha={"valor": ms["share"], "rotulo": f"Empresa {pct(ms['share'], 2)}"})
    return {"ms": ms, "linhas": linhas, "grafico": grafico}


def p08(conn, mes, esc):
    h = ind.producao_historica(conn, mes, ind.EMPRESA)
    grafico = empilhado(h["rotulos"], [{"rotulo": s["grupo"], "valores": s["valores"], "pct": s["pct"]}
                                       for s in h["series"]], fmt="brl_curto", totais=h["totais"])
    return {"h": h, "grafico": grafico}


def p09(conn, mes, esc):
    return {"bancos": ind.top_bancos(conn, mes, ind.EMPRESA), "convenios": ind.top_convenios(conn, mes, ind.EMPRESA)}


def p10(conn, mes, esc):
    return {"perf": ind.performance_empresa(conn, mes)}


def p16(conn, mes, esc):
    return {}


# ------------------------------------------------------------------ hierarquia
def p11(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    equipe = esc_mod.subordinados(conn, esc)
    if esc.nivel == "gerente":
        equipe = []
    return {"lider": lider, "equipe": equipe}


def _graficos_evolucao(conn, mes, esc):
    ev = ind.evolucao(conn, mes, esc)
    g1 = agrupado_com_linha(ev["rotulos"], [
        {"rotulo": "Cadastros", "valores": ev["cadastros"]},
        {"rotulo": "Ativos", "valores": ev["ativos"]},
        {"rotulo": "Produzindo", "valores": ev["produzindo"]},
    ], {"rotulo": "Produção", "valores": ev["producao"]})
    g2 = barras(ev["rotulos"], ev["spread"], fmt="pct2", cor=[CORES["cinza_azul"], CORES["claro"], CORES["petroleo"]])
    return g1, g2


def p12(conn, mes, esc):
    alcif = ind.bloco_indicadores(conn, mes, ind.EMPRESA)
    desempenho = ind.bloco_indicadores(conn, mes, esc, media_ref=alcif)
    g1, g2 = _graficos_evolucao(conn, mes, esc)
    return {
        "lider": esc_mod.lider(conn, esc), "alcif": alcif, "desempenho": desempenho,
        "bancos": ind.top_bancos(conn, mes, esc), "convenios": ind.top_convenios(conn, mes, esc),
        "g_evolucao": g1, "g_spread": g2, "ufs": ind.tabela_ufs(conn, mes, esc),
        "spread_parc": ind.spread_parceiros(conn, mes, esc),
    }


def p13(conn, mes, esc):
    return {"lider": esc_mod.lider(conn, esc), "meta": ind.meta_producao(conn, mes, esc)}


def p14(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    alcif = ind.bloco_indicadores(conn, mes, ind.EMPRESA)
    ref_lider = Escopo("superintendente", lider.get("cod_superintendente"))
    media_lider = ind.bloco_indicadores(conn, mes, ref_lider)
    desempenho = ind.bloco_indicadores(conn, mes, esc, media_ref=alcif)
    g1, g2 = _graficos_evolucao(conn, mes, esc)
    return {
        "lider": lider, "alcif": alcif, "media_lider": media_lider, "desempenho": desempenho,
        "mix": ind.mix_producao(conn, mes, esc), "bancos": ind.top_bancos(conn, mes, esc),
        "convenios": ind.top_convenios(conn, mes, esc), "g_evolucao": g1, "g_spread": g2,
        "parceiros": ind.top_parceiros(conn, mes, esc), "queda": ind.parceiros_em_queda(conn, mes, esc),
        "spread_parc": ind.spread_parceiros(conn, mes, esc),
    }


def p15(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    ufs = esc_mod.ufs(conn, esc)
    mun = ind.lista_municipios(conn, mes, esc, ufs)
    ms = ind.marketshare_inss(conn, mes, esc)
    bandeiras = {r["uf"]: r["bandeira_url"] for r in conn.execute("SELECT uf, bandeira_url FROM ufs")}
    return {
        "lider": lider, "ufs": ufs, "bandeiras": bandeiras, "mun": mun, "ms": ms,
        "grafico": rosca(["Presente", "Ausente"], [len(mun["presentes"]), len(mun["ausentes"])]),
    }


PAGINAS: list[Pagina] = [
    Pagina("p01", "Capa", "empresa", p01),
    Pagina("p02", "Estrutura comercial", "empresa", p02),
    Pagina("p03", "Liderança", "empresa", p03),
    Pagina("p04", "Resultados do mês", "empresa", p04),
    Pagina("p05", "Marketshare de municípios", "empresa", p05),
    Pagina("p06", "Marketshare banco (INSS)", "empresa", p06),
    Pagina("p07", "Marketshare INSS por UF", "empresa", p07),
    Pagina("p08", "Produção histórica", "empresa", p08),
    Pagina("p09", "Principais bancos e convênios", "empresa", p09),
    Pagina("p10", "Performance da empresa", "empresa", p10),
    Pagina("p11", "Equipe", "hierarquia", p11),
    Pagina("p12", "Evolução de indicadores", "hierarquia", p12),
    Pagina("p13", "Meta de produção por UF", "hierarquia", p13),
    Pagina("p14", "Desempenho do gerente", "hierarquia", p14, precisa_gerente=True),
    Pagina("p15", "Resultado / expansão do gerente", "hierarquia", p15, precisa_gerente=True),
    Pagina("p16", "Encerramento", "empresa", p16, menu=False),
]
POR_ID = {p.id: p for p in PAGINAS}


def roteiro(conn: sqlite3.Connection, esc: Escopo, incluir_empresa: bool = True) -> list[tuple[Pagina, Escopo]]:
    """Sequência de slides da apresentação, na mesma ordem do Canva:
    empresa → superintendência (P11–P13) → regional (P11–P13) → cada gerente (P14, P15) → próxima regional."""
    slides: list[tuple[Pagina, Escopo]] = []
    if incluir_empresa:
        slides += [(POR_ID[f"p{i:02d}"], ind.EMPRESA) for i in range(1, 11)]
    for e in esc_mod.caminho(conn, esc):
        if e.nivel == "gerente":
            slides += [(POR_ID["p14"], e), (POR_ID["p15"], e)]
        else:
            slides += [(POR_ID["p11"], e), (POR_ID["p12"], e), (POR_ID["p13"], e)]
    slides.append((POR_ID["p16"], ind.EMPRESA))
    return slides
