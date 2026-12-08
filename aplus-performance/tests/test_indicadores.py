from datetime import date

import pytest

from app import indicadores as ind
from app.escopo import Escopo


def test_mes_padrao_e_ultimo_fechado(conn):
    assert ind.mes_padrao(conn, date(2026, 12, 8)) == "2026-11"
    assert ind.mes_padrao(conn, date(2026, 11, 15)) == "2026-10"


def test_soma_dos_gerentes_bate_com_empresa(conn):
    mes = "2026-11"
    empresa = ind.kpis(conn, mes)
    gerentes = ind.por_gerente(conn, mes)
    assert sum(g["producao"] for g in gerentes) == pytest.approx(empresa["producao"])
    assert sum(g["ativos"] for g in gerentes) == empresa["ativos"]


def test_regional_e_soma_dos_seus_gerentes(conn):
    mes = "2026-11"
    reg = ind.kpis(conn, mes, Escopo("regional", "R01"))
    soma = sum(ind.kpis(conn, mes, Escopo("gerente", g["cod_gerente"]))["producao"]
               for g in ind.por_gerente(conn, mes, Escopo("regional", "R01")))
    assert reg["producao"] == pytest.approx(soma)


def test_variacao_m1(conn):
    cartoes = ind.resultados_mes(conn, "2026-11")
    prod = cartoes[0]
    assert prod["var_m1"] == pytest.approx((prod["atual"] - prod["m1"]) / prod["m1"])


def test_shares_entre_0_e_1(conn):
    mes = "2026-11"
    for esc in (Escopo(), Escopo("superintendente", "S01"), Escopo("regional", "R02"), Escopo("gerente", "G001")):
        ms = ind.marketshare_inss(conn, mes, esc)
        mun = ind.municipios(conn, mes, esc)
        assert ms["share"] is None or 0 <= ms["share"] <= 1
        assert mun["share"] is None or 0 <= mun["share"] <= 1
        assert mun["presentes"] <= mun["acima"]


def test_meta_por_uf_usa_base_de_metas(conn):
    meta = ind.meta_producao(conn, "2026-11", Escopo("superintendente", "S02"))
    sp = next(l for l in meta["linhas"] if l["uf"] == "SP")
    mg = next(l for l in meta["linhas"] if l["uf"] == "MG")
    assert sp["meta_share"] == pytest.approx(0.03)
    assert mg["meta_share"] == pytest.approx(0.05)
    assert sp["meta_producao"] == pytest.approx(sp["mercado"] * 0.03)


def test_parceiros_em_queda(conn):
    q = ind.parceiros_em_queda(conn, "2026-11", Escopo("gerente", "G001"))
    assert all(p["atual"] < p["anterior"] for p in q["top"])
    assert q["qtd"] >= len(q["top"])


def test_roteiro_segue_ordem_do_canva(conn):
    from app.paginas import roteiro
    slides = roteiro(conn, Escopo("regional", "R01"), incluir_empresa=False)
    ids = [p.id for p, _ in slides]
    assert ids[:3] == ["p11", "p12", "p13"]
    assert ids[-1] == "p16"
    assert ids.count("p14") == ids.count("p15") == len(ind.por_gerente(conn, "2026-11", Escopo("regional", "R01")))
