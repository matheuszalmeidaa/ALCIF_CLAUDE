"""Catálogo de telas: os 51 slides do Canva viram 16 telas, no mesmo visual da apresentação.

P01–P10 e P16: visão empresa (mesmo número para todo mundo).
P11–P15: visão hierarquia (o escopo do login decide o que aparece).

Os gráficos são HTML/CSS (barras, colunas empilhadas, pizza): ficam idênticos na tela, na
apresentação e no PDF, e não dependem de biblioteca de gráficos.
"""
from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from typing import Callable

from . import escopo as esc_mod
from . import indicadores as ind
from .db import parametro, parametro_float
from .escopo import Escopo
from .formatos import bandeira, escala, primeiro_nome
from .mapa_brasil import UFS as MAPA_UFS
from .mapa_brasil import VIEWBOX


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


# ------------------------------------------------------------------ apoio
def _ufs_info(conn) -> dict[str, dict]:
    return {r["uf"]: {"nome": r["nome"], "regiao": r["regiao"], "bandeira": bandeira(r["uf"], r["bandeira_url"])}
            for r in conn.execute("SELECT uf, nome, regiao, bandeira_url FROM ufs")}


def _regioes(info: dict, ufs_texto: str | None) -> str:
    regioes: list[str] = []
    for uf in str(ufs_texto or "").split(","):
        r = (info.get(uf.strip()) or {}).get("regiao")
        if r and r.upper() not in regioes:
            regioes.append(r.upper())
    return "/".join(regioes)


def _barras(itens: list[dict], altura: float, media=None) -> dict:
    """Colunas das telas de marketshare: altura em em, proporcional ao maior valor."""
    alturas = escala([i["valor"] for i in itens], altura)
    maior = max([i["valor"] or 0 for i in itens] or [0])
    for i, a in zip(itens, alturas):
        i["altura"] = a
    linha = (media / maior * altura) if (media is not None and maior) else None
    return {"itens": itens, "linha": linha}


# ------------------------------------------------------------------ empresa
def p01(conn, mes, esc):
    return {"mes_texto": ind.mes_texto(mes), "equipe": parametro(conn, "capa_equipe", ""),
            "local": parametro(conn, "capa_local", "")}


def p02(conn, mes, esc):
    return {"e": ind.estrutura(conn, mes)}


CORES_LIDERANCA = ["#003F60", "#66A3AF", "#000935"]


def p03(conn, mes, esc):
    info = _ufs_info(conn)
    colunas = [{"nome": s["nome"], "foto": s["foto"],
                "cargo": ("SUPERINTENDENTE " + _regioes(info, s["uf"])).strip()} for s in ind.lideranca(conn)]
    presidente = (parametro(conn, "presidente_nome", "") or "").strip()
    if presidente:
        meio = len(colunas) // 2
        colunas.insert(meio, {"nome": presidente, "cargo": parametro(conn, "presidente_cargo", ""),
                              "foto": parametro(conn, "presidente_foto_url", "") or None, "centro": True})
        centro = meio
    else:
        centro = None
    for i, c in enumerate(colunas):
        if centro is None:
            c["cor"] = CORES_LIDERANCA[2] if i % 2 == 0 else CORES_LIDERANCA[1]
        else:
            dist = abs(i - centro)
            c["cor"] = CORES_LIDERANCA[0] if dist == 0 else CORES_LIDERANCA[1 if dist % 2 else 2]
    return {"colunas": colunas}


# Deslocamento do rótulo da UF nos estados pequenos do mapa (fica do lado, como no Canva).
ROTULO_FORA = {"RN": (13, -9), "PB": (14, 2), "PE": (14, 9), "AL": (11, 7), "SE": (8, 10),
               "ES": (9, 9), "RJ": (2, 12), "DF": (0, 11)}


def p04(conn, mes, esc):
    cartoes = ind.resultados_mes(conn, mes)
    m1, m2 = ind.somar_meses(mes, -1), ind.somar_meses(mes, -2)
    ativos = ind.ativos_por_uf(conn, mes)
    pinos = []
    for uf, g in MAPA_UFS.items():
        v = ativos.get(uf)
        if not v:
            continue
        dx, dy = ROTULO_FORA.get(uf, (0, 9))
        pinos.append({"uf": uf, "valor": v, "x": g["x"], "y": g["y"], "rx": g["x"] + dx, "ry": g["y"] + dy,
                      "fora": uf in ROTULO_FORA})
    return {"cartoes": cartoes, "m1": m1, "m2": m2, "ano": mes[:4], "mes_ref": mes,
            "mapa": {"viewbox": VIEWBOX, "ufs": MAPA_UFS, "pinos": pinos}}


def p05(conn, mes, esc):
    mun = ind.municipios(conn, mes, ind.EMPRESA)
    info = _ufs_info(conn)
    linhas = sorted([u for u in mun["por_uf"] if u["acima"]], key=lambda u: u["share"] or 0, reverse=True)
    itens = [{"rotulo": u["uf"], "sub": u["acima"], "valor": u["share"] or 0, "fmt": "pct1",
              "bandeira": info.get(u["uf"], {}).get("bandeira")} for u in linhas]
    return {"mun": mun, "barras": _barras(itens, 18.6, mun["share"])}


def p06(conn, mes, esc):
    ms = ind.marketshare_banco(conn, mes)
    itens = [{"rotulo": b["nome"], "valor": b["share"] or 0, "fmt": "pct2"} for b in ms["linhas"]]
    return {"ms": ms, "barras": _barras(itens, 6.2)}


def p07(conn, mes, esc):
    ms = ind.marketshare_inss(conn, mes, ind.EMPRESA)
    info = _ufs_info(conn)
    linhas = sorted([u for u in ms["por_uf"] if u["mercado"]], key=lambda u: u["share"] or 0, reverse=True)
    itens = [{"rotulo": u["uf"], "valor": u["share"] or 0, "fmt": "pct2",
              "bandeira": info.get(u["uf"], {}).get("bandeira")} for u in linhas]
    return {"ms": ms, "barras": _barras(itens, 16.5, ms["share"])}


CORES_GRUPO = {"INSS/FGTS": "#0A1C67", "Convênio/Produtos": "#379EBA", "CLT": "#84CFDF", "Outros": "#A9B8CC"}


def p08(conn, mes, esc):
    h = ind.producao_historica(conn, mes, ind.EMPRESA)
    alturas_tot = escala(h["totais"], 20.5)
    colunas = []
    for j, (m, total, alt) in enumerate(zip(h["meses"], h["totais"], alturas_tot)):
        segs = []
        for s in h["series"]:
            v = s["valores"][j]
            if not v:
                continue
            segs.append({"grupo": s["grupo"], "valor": v, "pct": s["pct"][j], "cor": CORES_GRUPO.get(s["grupo"], "#A9B8CC"),
                         "claro": s["grupo"] == "CLT", "altura": alt * v / total if total else 0})
        colunas.append({"mes": m, "total": total, "segs": segs})
    legenda = [{"grupo": s["grupo"], "cor": CORES_GRUPO.get(s["grupo"], "#A9B8CC")} for s in h["series"]]
    return {"h": h, "colunas": colunas, "legenda": legenda, "ano": mes[:4]}


def p09(conn, mes, esc):
    return {"bancos": ind.top_bancos(conn, mes, ind.EMPRESA), "convenios": ind.top_convenios(conn, mes, ind.EMPRESA)}


def p10(conn, mes, esc):
    return {"perf": ind.performance_empresa(conn, mes)}


def p16(conn, mes, esc):
    return {}


# ------------------------------------------------------------------ hierarquia
def p11(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    equipe = [] if esc.nivel == "gerente" else esc_mod.subordinados(conn, esc)
    info = _ufs_info(conn)
    for p in equipe:
        if p["nivel"] == "superintendente":
            p["descricao"] = ("SUPERINTENDENTE " + _regioes(info, p["uf"])).strip()
        else:
            p["descricao"] = f"{p['cargo'] or ''} {'/'.join(sorted(set(str(p['uf'] or '').split(','))))}".strip()
    n = len(equipe)
    tamanho = "g" if n <= 2 else "m" if n <= 4 else "p" if n <= 9 else "pp"
    return {"lider": lider, "equipe": equipe, "tamanho": tamanho}


def _evolucao(conn, mes, esc) -> dict:
    """Colunas dos 3 meses (Produção na base + Cadastros, Ativos e Produzindo empilhados) e comparativo de spread."""
    ev = ind.evolucao(conn, mes, esc)
    meses = ind.ultimos_meses(mes, 3)
    somas = [c + a + p for c, a, p in zip(ev["cadastros"], ev["ativos"], ev["produzindo"])]
    maior = max(somas or [0]) or 1
    colunas = []
    for j, m in enumerate(meses):
        segs = []
        for campo, cor in (("cadastros", "#0B4F73"), ("ativos", "#7FA3B5"), ("produzindo", "#3AA0BF")):
            v = ev[campo][j] or 0
            segs.append({"campo": campo, "valor": v, "cor": cor, "altura": max(1.15, v / maior * 7.2)})
        colunas.append({"mes": m, "producao": ev["producao"][j], "segs": list(reversed(segs))})
    spreads = ev["spread"]
    alturas = escala(spreads, 4.2, 1.4)
    cores = ["#01A5C9", "#6894C0", "#0B1E6B"]
    spread = [{"mes": m, "valor": v, "altura": a, "cor": c} for m, v, a, c in zip(meses, spreads, alturas, cores)]
    return {"colunas": colunas, "spread": spread}


def _spread_parceiros(conn, mes, esc) -> dict:
    sp = ind.spread_parceiros(conn, mes, esc)
    todos = sp["melhores"] + sp["piores"]
    maior = max([x["spread"] or 0 for x in todos] or [0]) or 1
    cores = ["#A3B6CB", "#01A5C9", "#6894C0"]
    for lista in (sp["melhores"], sp["piores"]):
        for i, x in enumerate(lista):
            x["largura"] = max(8, (x["spread"] or 0) / maior * 100)
            x["cor"] = cores[i % 3]
    return sp


UFS_POR_BLOCO = 14


def p12(conn, mes, esc):
    alcif = ind.bloco_indicadores(conn, mes, ind.EMPRESA)
    desempenho = ind.bloco_indicadores(conn, mes, esc, media_ref=alcif)
    info = _ufs_info(conn)
    ufs = ind.tabela_ufs(conn, mes, esc)
    for u in ufs:
        u["bandeira"] = info.get(u["uf"], {}).get("bandeira")
        u["presenca"] = (u["presentes"] / u["acima"]) if u["acima"] else None
    # Até UFS_POR_BLOCO estados numa linha; acima disso a tabela quebra em blocos do mesmo tamanho.
    blocos = max(1, math.ceil(len(ufs) / UFS_POR_BLOCO))
    por_bloco = math.ceil(len(ufs) / blocos) if ufs else 0
    return {
        "ufs_blocos": [ufs[i:i + por_bloco] for i in range(0, len(ufs), por_bloco or 1)], "ufs_por_bloco": por_bloco,
        "lider": esc_mod.lider(conn, esc), "alcif": alcif, "desempenho": desempenho,
        "bancos": ind.top_bancos(conn, mes, esc), "convenios": ind.top_convenios(conn, mes, esc),
        "ev": _evolucao(conn, mes, esc), "ufs": ufs, "sp": _spread_parceiros(conn, mes, esc),
        "pop_min": parametro_float(conn, "populacao_min_municipio", 15000),
    }


def p13(conn, mes, esc):
    meta = ind.meta_producao(conn, mes, esc)
    info = _ufs_info(conn)
    for l in meta["linhas"]:
        l["bandeira"] = info.get(l["uf"], {}).get("bandeira")
    return {"lider": esc_mod.lider(conn, esc), "meta": meta}


MIX_ROTULO = {"INSS": "PRODUÇÃO INSS", "Convênios": "PRODUÇÃO CONVÊNIOS", "Produtos": "PRODUÇÃO PRODUTOS",
              "FGTS": "PRODUÇÃO FGTS", "CLT": "PRODUÇÃO CLT", "Outros": "OUTROS"}


def p14(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    alcif = ind.bloco_indicadores(conn, mes, ind.EMPRESA)
    ref_lider = Escopo("superintendente", lider.get("cod_superintendente"))
    media_lider = ind.bloco_indicadores(conn, mes, ref_lider)
    sup = esc_mod.lider(conn, ref_lider)
    desempenho = ind.bloco_indicadores(conn, mes, esc, media_ref=alcif)
    mix = [{**m, "rotulo": MIX_ROTULO.get(m["mix"], m["mix"].upper())} for m in ind.mix_producao(conn, mes, esc)]
    return {
        "lider": lider, "alcif": alcif, "media_lider": media_lider, "desempenho": desempenho,
        "nome_media_lider": ("MÉDIA " + primeiro_nome(sup.get("nome"))).upper() if sup.get("nome") else "MÉDIA DO LÍDER",
        "mix": mix, "bancos": ind.top_bancos(conn, mes, esc), "convenios": ind.top_convenios(conn, mes, esc),
        "ev": _evolucao(conn, mes, esc), "parceiros": ind.top_parceiros(conn, mes, esc),
        "queda": ind.parceiros_em_queda(conn, mes, esc), "m1": ind.somar_meses(mes, -1), "mes_ref": mes,
        "sp": _spread_parceiros(conn, mes, esc),
    }


# Até quantos municípios a P15 manda pra tela. Quantos aparecem de fato quem decide é o encaixe
# automático (static/js/encaixe.js): enche os painéis e o resto vira "+ N municípios".
MAX_LISTA_MUNICIPIOS = 300


def p15(conn, mes, esc):
    lider = esc_mod.lider(conn, esc)
    ufs = esc_mod.ufs(conn, esc)
    mun = ind.lista_municipios(conn, mes, esc, ufs)
    ms = ind.marketshare_inss(conn, mes, esc)
    info = _ufs_info(conn)
    presentes, ausentes = mun["presentes"], mun["ausentes"]
    total = len(presentes) + len(ausentes)
    pct_pres = len(presentes) / total if total else 0
    n = MAX_LISTA_MUNICIPIOS

    def pos(inicio, fim):  # posição (% do quadrado) do rótulo no meio da fatia; 0° = topo, sentido horário
        a = math.radians((inicio + fim) / 2)
        return round(50 + 30 * math.sin(a), 1), round(50 - 30 * math.cos(a), 1)

    graus = pct_pres * 360
    return {
        "pop_min": parametro_float(conn, "populacao_min_municipio", 15000),
        "pos_pres": pos(0, graus), "pos_aus": pos(graus, 360),
        "lider": lider, "ufs": [{"uf": u, **info.get(u, {})} for u in ufs], "mun": mun, "ms": ms,
        "pct_presente": pct_pres, "graus": round(graus, 2),
        "presentes": presentes[:n], "sobra_presentes": max(0, len(presentes) - n),
        "ausentes": ausentes[:n], "sobra_ausentes": max(0, len(ausentes) - n),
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
    Pagina("p12", "Desempenho e expansão", "hierarquia", p12),
    Pagina("p13", "Meta de produção por UF", "hierarquia", p13),
    Pagina("p14", "Desempenho do gerente", "hierarquia", p14, precisa_gerente=True),
    Pagina("p15", "Resultado / expansão do gerente", "hierarquia", p15, precisa_gerente=True),
    Pagina("p16", "Encerramento", "empresa", p16, menu=False),
]
POR_ID = {p.id: p for p in PAGINAS}


# Mapa de telas: de qual slide do Canva cada tela vem e qual filtro ela usa (Admin → Mapa de telas).
EMPRESA_TXT = "Empresa: mesmo número para todos os logins"
CANVA = {
    "p01": ("1", EMPRESA_TXT), "p02": ("2", EMPRESA_TXT), "p03": ("3", EMPRESA_TXT),
    "p04": ("4", EMPRESA_TXT), "p05": ("5", EMPRESA_TXT), "p06": ("6", EMPRESA_TXT),
    "p07": ("7", EMPRESA_TXT), "p08": ("8", EMPRESA_TXT), "p09": ("9", EMPRESA_TXT),
    "p10": ("10", EMPRESA_TXT),
    "p11": ("11, 14, 30", "Superintendência e regional: uma cópia por líder do escopo do login"),
    "p12": ("12, 15, 31", "Superintendência e regional: uma cópia por líder do escopo do login"),
    "p13": ("13, 16, 32", "Superintendência e regional: uma cópia por líder do escopo do login"),
    "p14": ("18, 20, 22 … 49 (pares)", "Gerente: uma cópia por gerente do escopo do login"),
    "p15": ("19, 21, 23 … 50 (ímpares)", "Gerente: uma cópia por gerente do escopo do login"),
    "p16": ("51", EMPRESA_TXT),
}
CATALOGO = [{"id": p.id, "titulo": p.titulo, "canva": CANVA[p.id][0], "filtro": CANVA[p.id][1],
             "empresa": p.grupo == "empresa"} for p in PAGINAS]
PERFIS_FILTRO = [
    ("Admin", "sem filtro", "Tudo, mais usuários, importação e parâmetros."),
    ("Admin visualizador", "sem filtro", "Tudo, sem acesso à administração."),
    ("Superintendente", "código da superintendência",
     "Telas da empresa + a superintendência dele, cada regional e cada gerente abaixo dele."),
    ("Regional", "código da regional", "Telas da empresa + a regional dele e cada gerente abaixo dele."),
    ("Gerente", "código do gerente", "Telas da empresa + só as telas dele."),
]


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
