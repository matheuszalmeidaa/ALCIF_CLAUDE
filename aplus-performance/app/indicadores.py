"""Cálculo de todos os indicadores das telas.

Equivalente às medidas DAX do mapeamento, só que em SQL. Cada função recebe o mês de referência
('AAAA-MM') e um Escopo (empresa / superintendência / regional / gerente).
"""
from __future__ import annotations

import sqlite3
from datetime import date

from . import escopo as esc_mod
from .db import parametro, parametro_float
from .escopo import Escopo

EMPRESA = Escopo()
ORDEM_GRUPOS = ["INSS/FGTS", "Convênio/Produtos", "CLT", "Outros"]
ORDEM_MIX = ["INSS", "Convênios", "Produtos", "FGTS", "CLT", "Outros"]


# ------------------------------------------------------------------ meses
def somar_meses(mes: str, n: int) -> str:
    ano, m = int(mes[:4]), int(mes[5:7])
    total = ano * 12 + (m - 1) + n
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def meses_disponiveis(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT DISTINCT mes FROM producao ORDER BY mes DESC").fetchall()
    return [r["mes"] for r in rows]


def mes_padrao(conn: sqlite3.Connection, hoje: date | None = None) -> str:
    """Último mês fechado que tem produção (nunca o mês corrente, que é parcial)."""
    hoje = hoje or date.today()
    corrente = f"{hoje.year:04d}-{hoje.month:02d}"
    meses = meses_disponiveis(conn)
    fechados = [m for m in meses if m < corrente]
    if fechados:
        return fechados[0]
    if meses:
        return meses[0]
    return somar_meses(corrente, -1)


NOMES_MES = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO",
             "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]
ABREV_MES = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def mes_texto(mes: str) -> str:
    return f"{NOMES_MES[int(mes[5:7]) - 1]}, {mes[:4]}"


def mes_abrev(mes: str) -> str:
    return f"{ABREV_MES[int(mes[5:7]) - 1]}/{mes[2:4]}"


def ultimos_meses(mes: str, n: int = 3) -> list[str]:
    return [somar_meses(mes, -i) for i in range(n - 1, -1, -1)]


# ------------------------------------------------------------------ util
def _div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def _in(valores: list) -> tuple[str, list]:
    if not valores:
        return "(NULL)", []
    return f"({','.join('?' * len(valores))})", list(valores)


def variacao(conn: sqlite3.Connection, atual, anterior):
    if atual is None or anterior is None:
        return None
    if parametro(conn, "variacao_base", "anterior") == "atual":
        return _div(atual - anterior, atual)
    return _div(atual - anterior, anterior)


def _criterio_presenca(conn) -> str:
    return "flag_produzindo" if parametro(conn, "presenca_criterio", "ativo") == "produzindo" else "flag_ativo"


# ------------------------------------------------------------------ KPIs básicos
def kpis(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA) -> dict:
    f, p = esc.filtro()
    prod = conn.execute(
        f"SELECT SUM(vlr_producao) AS producao, SUM(vlr_receita) AS receita, SUM(vlr_resultado) AS resultado "
        f"FROM producao WHERE mes = ? AND {f}", [mes] + p).fetchone()
    parc = conn.execute(
        f"SELECT SUM(flag_cadastro) AS cadastros, SUM(flag_ativo) AS ativos, SUM(flag_produzindo) AS produzindo "
        f"FROM parceiros_mes WHERE mes = ? AND {f}", [mes] + p).fetchone()
    inss = conn.execute(
        f"SELECT SUM(vlr_producao) AS v FROM v_producao WHERE mes = ? AND mix = 'INSS' AND {f}", [mes] + p
    ).fetchone()["v"]
    d = {
        "mes": mes,
        "producao": prod["producao"] or 0.0,
        "receita": prod["receita"],
        "resultado": prod["resultado"],
        "cadastros": parc["cadastros"] or 0,
        "ativos": parc["ativos"] or 0,
        "produzindo": parc["produzindo"] or 0,
        "producao_inss": inss or 0.0,
    }
    d["spread"] = _div(d["receita"], d["producao"])
    d["produtividade"] = _div(d["produzindo"], d["ativos"])
    return d


def serie(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA, n: int = 3) -> list[dict]:
    return [kpis(conn, m, esc) for m in ultimos_meses(mes, n)]


def resultados_mes(conn: sqlite3.Connection, mes: str) -> list[dict]:
    """P04: os 4 cartões com M, M-1, M-2 e variações."""
    s = serie(conn, mes, EMPRESA, 3)
    m2, m1, m0 = s
    cartoes = []
    for chave, titulo, fmt in [("producao", "Produção", "brl"), ("cadastros", "Cadastros", "int"),
                               ("ativos", "Ativos", "int"), ("produzindo", "Produzindo", "int")]:
        cartoes.append({
            "titulo": titulo, "fmt": fmt,
            "atual": m0[chave], "m1": m1[chave], "m2": m2[chave],
            "var_m1": variacao(conn, m0[chave], m1[chave]),
            "var_m2": variacao(conn, m1[chave], m2[chave]),
            "rotulos": [mes_abrev(x["mes"]) for x in s],
        })
    return cartoes


def ativos_por_uf(conn: sqlite3.Connection, mes: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT uf, SUM(flag_ativo) AS ativos FROM parceiros_mes WHERE mes = ? AND uf IS NOT NULL GROUP BY uf",
        (mes,)).fetchall()
    return {r["uf"]: r["ativos"] or 0 for r in rows}


def estrutura(conn: sqlite3.Connection, mes: str) -> dict:
    r = conn.execute(
        "SELECT COUNT(DISTINCT cod_superintendente) AS sup, COUNT(DISTINCT cod_regional) AS reg, "
        "COUNT(DISTINCT cod_gerente) AS ger FROM hierarquia WHERE ativo = 1").fetchone()
    k = kpis(conn, mes)
    return {"superintendentes": r["sup"], "regionais": r["reg"], "gerentes": r["ger"], "parceiros_ativos": k["ativos"]}


def lideranca(conn: sqlite3.Connection) -> list[dict]:
    sups = esc_mod.subordinados(conn, EMPRESA)
    for s in sups:
        s["regionais"] = esc_mod.subordinados(conn, Escopo("superintendente", s["codigo"]))
    return sups


# ------------------------------------------------------------------ por gerente / médias
def por_gerente(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA) -> list[dict]:
    cond, p = esc.cond_hierarquia("h")
    rows = conn.execute(
        f"""
        SELECT h.cod_gerente, h.nome_gerente, h.cod_regional, h.nome_regional, h.cod_superintendente, h.uf,
               COALESCE(p.producao, 0) AS producao, p.receita, p.resultado,
               COALESCE(pm.cadastros, 0) AS cadastros, COALESCE(pm.ativos, 0) AS ativos,
               COALESCE(pm.produzindo, 0) AS produzindo
        FROM hierarquia h
        LEFT JOIN (SELECT cod_gerente, SUM(vlr_producao) AS producao, SUM(vlr_receita) AS receita,
                          SUM(vlr_resultado) AS resultado
                   FROM producao WHERE mes = ? GROUP BY cod_gerente) p ON p.cod_gerente = h.cod_gerente
        LEFT JOIN (SELECT cod_gerente, SUM(flag_cadastro) AS cadastros, SUM(flag_ativo) AS ativos,
                          SUM(flag_produzindo) AS produzindo
                   FROM parceiros_mes WHERE mes = ? GROUP BY cod_gerente) pm ON pm.cod_gerente = h.cod_gerente
        WHERE {cond}
        ORDER BY producao DESC
        """, [mes, mes] + p).fetchall()
    return [dict(r) for r in rows]


def _media(lista: list[dict], campo: str):
    valores = [g[campo] for g in lista if g[campo] is not None]
    return sum(valores) / len(valores) if valores else None


def bloco_indicadores(conn: sqlite3.Connection, mes: str, esc: Escopo, media_ref: dict | None = None) -> dict:
    """As 8 medidas dos cartões Média Alcif / Média do líder / Desempenho (P12 e P14).
    media_ref = bloco da Média Alcif, para contar Gerentes Abaixo da Média."""
    gerentes = por_gerente(conn, mes, esc)
    produzindo = [g for g in gerentes if g["producao"] > 0]
    base = produzindo or gerentes
    soma_prod = sum(g["producao"] for g in base)
    receitas = [g["receita"] for g in base if g["receita"] is not None]
    soma_ativos = sum(g["ativos"] for g in base)
    soma_produzindo = sum(g["produzindo"] for g in base)
    mun = municipios(conn, mes, esc)
    ms = marketshare_inss(conn, mes, esc)
    d = {
        "qtd_gerentes": len(produzindo),
        "producao_por_gerente": _media(base, "producao"),
        "cadastros_por_gerente": _media(base, "cadastros"),
        "ativos_por_gerente": _media(base, "ativos"),
        "produzindo_por_gerente": _media(base, "produzindo"),
        "produtividade": _div(soma_produzindo, soma_ativos),
        "ms_municipios": mun["share"],
        "ms_inss": ms["share"],
        "spread": _div(sum(receitas), soma_prod) if receitas else None,
        "resultado_por_gerente": _media([g for g in base if g["resultado"] is not None], "resultado"),
    }
    if media_ref is not None:
        def abaixo(campo, campo_media):
            ref = media_ref.get(campo_media)
            if ref is None:
                return None
            return sum(1 for g in produzindo if g[campo] is not None and g[campo] < ref)
        d["abaixo_media_producao"] = abaixo("producao", "producao_por_gerente")
        d["abaixo_media_resultado"] = abaixo("resultado", "resultado_por_gerente")
    return d


def performance_empresa(conn: sqlite3.Connection, mes: str) -> dict:
    """P10: cenário atual + expectativa (base de metas)."""
    gerentes = por_gerente(conn, mes, EMPRESA)
    produzindo = [g for g in gerentes if g["producao"] > 0]
    corte = parametro_float(conn, "corte_producao_gerente", 3_000_000)
    medias = {c: _media(produzindo, c) for c in ("producao", "cadastros", "ativos", "produzindo")}

    def abaixo(campo):
        m = medias[campo]
        return None if m is None else sum(1 for g in produzindo if g[campo] < m)

    atual = {
        "producao_gerentes": sum(g["producao"] for g in produzindo),
        "qtd_gerentes": len(produzindo),
        "producao_por_gerente": medias["producao"],
        "acima_corte": sum(1 for g in produzindo if g["producao"] >= corte),
        "abaixo_corte": sum(1 for g in produzindo if g["producao"] < corte),
        "cadastros_por_gerente": medias["cadastros"],
        "ativos_por_gerente": medias["ativos"],
        "produzindo_por_gerente": medias["produzindo"],
        "abaixo_producao": abaixo("producao"),
        "abaixo_cadastros": abaixo("cadastros"),
        "abaixo_ativos": abaixo("ativos"),
        "abaixo_produzindo": abaixo("produzindo"),
    }
    rows = conn.execute(
        "SELECT indicador, valor FROM metas WHERE mes = ? AND chave = 'ALCIF' AND indicador LIKE 'EXP_%'",
        (mes,)).fetchall()
    expectativa = {r["indicador"]: r["valor"] for r in rows}
    return {"atual": atual, "expectativa": expectativa, "corte": corte}


# ------------------------------------------------------------------ municípios
def municipios(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA) -> dict:
    ufs = esc_mod.ufs(conn, esc)
    pop_min = parametro_float(conn, "populacao_min_municipio", 15000)
    crit = _criterio_presenca(conn)
    in_uf, p_uf = _in(ufs)
    f, p = esc.filtro("pm.cod_gerente")
    total = {r["uf"]: {"total": r["total"], "acima": r["acima"]} for r in conn.execute(
        f"SELECT uf, COUNT(*) AS total, SUM(CASE WHEN populacao >= ? THEN 1 ELSE 0 END) AS acima "
        f"FROM municipios WHERE uf IN {in_uf} GROUP BY uf", [pop_min] + p_uf)}
    presentes = {r["uf"]: r["n"] for r in conn.execute(
        f"SELECT m.uf, COUNT(DISTINCT pm.cod_ibge) AS n FROM parceiros_mes pm "
        f"JOIN municipios m ON m.cod_ibge = pm.cod_ibge "
        f"WHERE pm.mes = ? AND pm.{crit} = 1 AND m.populacao >= ? AND m.uf IN {in_uf} AND {f} GROUP BY m.uf",
        [mes, pop_min] + p_uf + p)}
    por_uf = []
    for uf in ufs:
        t = total.get(uf, {"total": 0, "acima": 0})
        pres = presentes.get(uf, 0)
        por_uf.append({"uf": uf, "municipios": t["total"], "acima": t["acima"] or 0, "presentes": pres,
                       "share": _div(pres, t["acima"])})
    tot_acima = sum(u["acima"] for u in por_uf)
    tot_pres = sum(u["presentes"] for u in por_uf)
    return {"acima": tot_acima, "presentes": tot_pres, "ausentes": tot_acima - tot_pres,
            "share": _div(tot_pres, tot_acima), "por_uf": por_uf, "pop_min": pop_min}


def lista_municipios(conn: sqlite3.Connection, mes: str, esc: Escopo, ufs: list[str]) -> dict:
    """P15: municípios acima do corte nas UFs do gerente, separados em presentes e ausentes."""
    pop_min = parametro_float(conn, "populacao_min_municipio", 15000)
    crit = _criterio_presenca(conn)
    in_uf, p_uf = _in(ufs)
    f, p = esc.filtro("pm.cod_gerente")
    rows = conn.execute(
        f"""SELECT m.cod_ibge, m.municipio, m.uf, m.populacao,
                   EXISTS (SELECT 1 FROM parceiros_mes pm WHERE pm.cod_ibge = m.cod_ibge AND pm.mes = ?
                           AND pm.{crit} = 1 AND {f}) AS presente
            FROM municipios m WHERE m.uf IN {in_uf} AND m.populacao >= ?
            ORDER BY m.populacao DESC""", [mes] + p + p_uf + [pop_min]).fetchall()
    presentes = [dict(r) for r in rows if r["presente"]]
    ausentes = [dict(r) for r in rows if not r["presente"]]
    return {"presentes": presentes, "ausentes": ausentes, "total": len(rows),
            "share": _div(len(presentes), len(rows))}


# ------------------------------------------------------------------ marketshare INSS
def marketshare_inss(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA) -> dict:
    """Produção INSS ÷ mercado INSS nas UFs do escopo (o TREATAS do DAX)."""
    ufs = esc_mod.ufs(conn, esc)
    if esc.empresa and not ufs:
        ufs = [r["uf"] for r in conn.execute("SELECT DISTINCT uf FROM mercado_inss WHERE mes = ?", (mes,))]
    in_uf, p_uf = _in(ufs)
    f, p = esc.filtro()
    prod = {r["uf"]: r["v"] for r in conn.execute(
        f"SELECT uf, SUM(vlr_producao) AS v FROM v_producao WHERE mes = ? AND mix = 'INSS' AND uf IN {in_uf} "
        f"AND {f} GROUP BY uf", [mes] + p_uf + p)}
    merc = {r["uf"]: r["v"] for r in conn.execute(
        f"SELECT uf, SUM(vlr_mercado) AS v FROM mercado_inss WHERE mes = ? AND uf IN {in_uf} GROUP BY uf",
        [mes] + p_uf)}
    por_uf = [{"uf": uf, "producao_inss": prod.get(uf, 0.0) or 0.0, "mercado": merc.get(uf, 0.0) or 0.0,
               "share": _div(prod.get(uf, 0.0) or 0.0, merc.get(uf))} for uf in ufs]
    tp = sum(u["producao_inss"] for u in por_uf)
    tm = sum(u["mercado"] for u in por_uf)
    return {"producao_inss": tp, "mercado": tm, "share": _div(tp, tm), "por_uf": por_uf}


def bancos_operados(conn: sqlite3.Connection, mes: str) -> list[str]:
    rows = conn.execute("SELECT banco FROM bancos WHERE alcif_opera = 1").fetchall()
    if rows:
        return [r["banco"] for r in rows]
    return [r["banco"] for r in conn.execute(
        "SELECT DISTINCT banco FROM v_producao WHERE mes = ? AND mix = 'INSS' AND banco IS NOT NULL", (mes,))]


def marketshare_banco(conn: sqlite3.Connection, mes: str) -> dict:
    """P06: share INSS por banco, só bancos que a empresa opera."""
    bancos = bancos_operados(conn, mes)
    ufs = esc_mod.ufs(conn, EMPRESA)
    in_b, p_b = _in(bancos)
    filtro_uf, p_uf = ("", [])
    if ufs:
        in_uf, p_uf = _in(ufs)
        filtro_uf = f" AND uf IN {in_uf}"
    prod = {r["banco"]: r["v"] for r in conn.execute(
        f"SELECT banco, SUM(vlr_producao) AS v FROM v_producao WHERE mes = ? AND mix = 'INSS' "
        f"AND banco IN {in_b}{filtro_uf} GROUP BY banco", [mes] + p_b + p_uf)}
    merc = {r["banco"]: r["v"] for r in conn.execute(
        f"SELECT banco, SUM(vlr_mercado) AS v FROM mercado_inss WHERE mes = ? AND banco IN {in_b}{filtro_uf} "
        f"GROUP BY banco", [mes] + p_b + p_uf)}
    nomes = _nomes_bancos(conn)
    linhas = [{"banco": b, "nome": nomes.get(b, {}).get("nome") or b, "producao_inss": prod.get(b, 0.0) or 0.0,
               "mercado": merc.get(b, 0.0) or 0.0, "share": _div(prod.get(b, 0.0) or 0.0, merc.get(b))}
              for b in bancos if merc.get(b)]
    linhas.sort(key=lambda x: x["share"] or 0, reverse=True)
    tp = sum(x["producao_inss"] for x in linhas)
    tm = sum(x["mercado"] for x in linhas)
    return {"linhas": linhas, "share": _div(tp, tm)}


def _nomes_bancos(conn) -> dict:
    return {r["banco"]: {"nome": r["nome_exibicao"], "logo": r["logo_url"], "colocacao": r["colocacao_mercado"]}
            for r in conn.execute("SELECT * FROM bancos")}


# ------------------------------------------------------------------ produção histórica / tops
def producao_historica(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA) -> dict:
    meses = ultimos_meses(mes, 3)
    f, p = esc.filtro()
    in_m, p_m = _in(meses)
    rows = conn.execute(
        f"SELECT mes, grupo, SUM(vlr_producao) AS v FROM v_producao WHERE mes IN {in_m} AND {f} GROUP BY mes, grupo",
        p_m + p).fetchall()
    valores = {(r["mes"], r["grupo"]): r["v"] or 0 for r in rows}
    grupos = [g for g in ORDEM_GRUPOS if any(valores.get((m, g)) for m in meses)]
    grupos += sorted({g for (_, g) in valores} - set(grupos))
    totais = [sum(valores.get((m, g), 0) for g in grupos) for m in meses]
    series = [{"grupo": g, "valores": [valores.get((m, g), 0) for m in meses],
               "pct": [_div(valores.get((m, g), 0), t) for m, t in zip(meses, totais)]} for g in grupos]
    return {"meses": meses, "rotulos": [mes_abrev(m) for m in meses], "series": series, "totais": totais}


def top_bancos(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA, n: int = 3) -> list[dict]:
    f, p = esc.filtro()
    total = kpis(conn, mes, esc)["producao"]
    rows = conn.execute(
        f"SELECT banco, SUM(vlr_producao) AS producao, SUM(vlr_receita) AS receita, SUM(vlr_resultado) AS resultado "
        f"FROM producao WHERE mes = ? AND banco IS NOT NULL AND {f} GROUP BY banco ORDER BY producao DESC LIMIT ?",
        [mes] + p + [n]).fetchall()
    ms = {x["banco"]: x["share"] for x in marketshare_banco(conn, mes)["linhas"]}
    nomes = _nomes_bancos(conn)
    saida = []
    for r in rows:
        info = nomes.get(r["banco"], {})
        saida.append({"banco": r["banco"], "nome": info.get("nome") or r["banco"], "logo": info.get("logo"),
                      "producao": r["producao"], "pct_total": _div(r["producao"], total),
                      "resultado": r["resultado"], "spread": _div(r["receita"], r["producao"]),
                      "ms_inss": ms.get(r["banco"]), "colocacao": info.get("colocacao")})
    return saida


def top_convenios(conn: sqlite3.Connection, mes: str, esc: Escopo = EMPRESA, n: int = 3) -> list[dict]:
    f, p = esc.filtro("p.cod_gerente")
    total = kpis(conn, mes, esc)["producao"]
    rows = conn.execute(
        f"SELECT p.convenio, MAX(pr.logo_url) AS logo, SUM(p.vlr_producao) AS producao, SUM(p.vlr_receita) AS receita, "
        f"SUM(p.vlr_resultado) AS resultado FROM producao p LEFT JOIN produtos pr ON pr.convenio = p.convenio "
        f"WHERE p.mes = ? AND p.convenio IS NOT NULL AND {f} GROUP BY p.convenio ORDER BY producao DESC LIMIT ?",
        [mes] + p + [n]).fetchall()
    return [{"convenio": r["convenio"], "logo": r["logo"], "producao": r["producao"],
             "pct_total": _div(r["producao"], total), "resultado": r["resultado"],
             "spread": _div(r["receita"], r["producao"])} for r in rows]


def mix_producao(conn: sqlite3.Connection, mes: str, esc: Escopo) -> list[dict]:
    f, p = esc.filtro()
    rows = {r["mix"]: r["v"] or 0 for r in conn.execute(
        f"SELECT mix, SUM(vlr_producao) AS v FROM v_producao WHERE mes = ? AND {f} GROUP BY mix", [mes] + p)}
    total = sum(rows.values())
    ordem = [m for m in ORDEM_MIX if m in rows or m != "Outros"] + sorted(set(rows) - set(ORDEM_MIX))
    return [{"mix": m, "producao": rows.get(m, 0), "pct": _div(rows.get(m, 0), total)} for m in ordem]


# ------------------------------------------------------------------ parceiros
def _nome_parceiro_sql() -> str:
    return ("LEFT JOIN (SELECT cod_parceiro, MAX(nome_parceiro) AS nome FROM parceiros_mes GROUP BY cod_parceiro) n "
            "ON n.cod_parceiro = x.cod_parceiro")


def top_parceiros(conn: sqlite3.Connection, mes: str, esc: Escopo, n: int = 3) -> list[dict]:
    f, p = esc.filtro()
    total = kpis(conn, mes, esc)["producao"]
    rows = conn.execute(
        f"SELECT x.cod_parceiro, COALESCE(n.nome, x.cod_parceiro) AS nome, x.producao FROM "
        f"(SELECT cod_parceiro, SUM(vlr_producao) AS producao FROM producao WHERE mes = ? AND cod_parceiro IS NOT NULL "
        f"AND {f} GROUP BY cod_parceiro) x {_nome_parceiro_sql()} ORDER BY x.producao DESC LIMIT ?",
        [mes] + p + [n]).fetchall()
    return [{**dict(r), "pct_total": _div(r["producao"], total)} for r in rows]


def parceiros_em_queda(conn: sqlite3.Connection, mes: str, esc: Escopo, n: int = 3) -> dict:
    anterior = somar_meses(mes, -1)
    f, p = esc.filtro()
    rows = conn.execute(
        f"SELECT x.cod_parceiro, COALESCE(n.nome, x.cod_parceiro) AS nome, x.atual, x.anterior FROM "
        f"(SELECT cod_parceiro, SUM(CASE WHEN mes = ? THEN vlr_producao ELSE 0 END) AS atual, "
        f"        SUM(CASE WHEN mes = ? THEN vlr_producao ELSE 0 END) AS anterior "
        f" FROM producao WHERE mes IN (?, ?) AND cod_parceiro IS NOT NULL AND {f} GROUP BY cod_parceiro) x "
        f"{_nome_parceiro_sql()} WHERE x.atual < x.anterior ORDER BY (x.anterior - x.atual) DESC",
        [mes, anterior, mes, anterior] + p).fetchall()
    linhas = [{**dict(r), "queda_valor": r["atual"] - r["anterior"],
               "queda_pct": variacao(conn, r["atual"], r["anterior"])} for r in rows]
    return {"qtd": len(linhas), "top": linhas[:n],
            "total_anterior": sum(x["anterior"] for x in linhas),
            "total_atual": sum(x["atual"] for x in linhas),
            "total_queda": sum(x["queda_valor"] for x in linhas)}


def spread_parceiros(conn: sqlite3.Connection, mes: str, esc: Escopo, n: int = 3) -> dict:
    minimo = parametro_float(conn, "producao_min_spread_parceiro", 50000)
    f, p = esc.filtro()
    rows = conn.execute(
        f"SELECT x.cod_parceiro, COALESCE(n.nome, x.cod_parceiro) AS nome, x.producao, x.receita, "
        f"x.receita / x.producao AS spread FROM "
        f"(SELECT cod_parceiro, SUM(vlr_producao) AS producao, SUM(vlr_receita) AS receita FROM producao "
        f" WHERE mes = ? AND cod_parceiro IS NOT NULL AND {f} GROUP BY cod_parceiro "
        f" HAVING SUM(vlr_producao) >= ? AND SUM(vlr_receita) IS NOT NULL) x {_nome_parceiro_sql()} "
        f"ORDER BY spread DESC", [mes] + p + [max(minimo, 0.01)]).fetchall()
    linhas = [dict(r) for r in rows]
    return {"melhores": linhas[:n], "piores": list(reversed(linhas[-n:])) if len(linhas) > n else [],
            "minimo": minimo}


# ------------------------------------------------------------------ UFs e metas
def tabela_ufs(conn: sqlite3.Connection, mes: str, esc: Escopo) -> list[dict]:
    ms = {u["uf"]: u for u in marketshare_inss(conn, mes, esc)["por_uf"]}
    mun = {u["uf"]: u for u in municipios(conn, mes, esc)["por_uf"]}
    return [{"uf": uf, "ms_inss": ms.get(uf, {}).get("share"), "municipios": mun.get(uf, {}).get("municipios", 0),
             "acima": mun.get(uf, {}).get("acima", 0), "presentes": mun.get(uf, {}).get("presentes", 0)}
            for uf in esc_mod.ufs(conn, esc)]


def meta_producao(conn: sqlite3.Connection, mes: str, esc: Escopo) -> dict:
    """P13: mercado, share, produção INSS e meta por UF."""
    ms = marketshare_inss(conn, mes, esc)
    padrao = parametro_float(conn, "meta_share_padrao", 0.05)
    regra = parametro(conn, "meta_share_regra", "fixa")
    metas = {r["chave"]: r["valor"] for r in conn.execute(
        "SELECT chave, valor FROM metas WHERE mes = ? AND indicador = 'META_SHARE'", (mes,))}
    meta_geral = metas.get("ALCIF", padrao)
    linhas = []
    for u in ms["por_uf"]:
        meta = metas.get(u["uf"], meta_geral)
        if regra == "maior" and u["share"] is not None:
            meta = max(meta, u["share"])
        meta_prod = u["mercado"] * meta
        linhas.append({**u, "meta_share": meta, "meta_producao": meta_prod,
                       "crescimento": (1 - _div(u["producao_inss"], meta_prod)) if meta_prod else None})
    tm = sum(x["mercado"] for x in linhas)
    tp = sum(x["producao_inss"] for x in linhas)
    tmeta = sum(x["meta_producao"] for x in linhas)
    return {"linhas": linhas, "mercado": tm, "producao_inss": tp, "share": _div(tp, tm),
            "meta_producao": tmeta, "meta_share": _div(tmeta, tm),
            "crescimento": (1 - _div(tp, tmeta)) if tmeta else None}


def evolucao(conn: sqlite3.Connection, mes: str, esc: Escopo) -> dict:
    """Colunas 3 meses (cadastros/ativos/produzindo + produção) e comparativo de spread."""
    s = serie(conn, mes, esc, 3)
    return {"rotulos": [mes_abrev(x["mes"]) for x in s],
            "cadastros": [x["cadastros"] for x in s], "ativos": [x["ativos"] for x in s],
            "produzindo": [x["produzindo"] for x in s], "producao": [x["producao"] for x in s],
            "spread": [x["spread"] for x in s]}
