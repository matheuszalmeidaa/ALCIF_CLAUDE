import pandas as pd
import pytest

from app import importador
from app.importador import parse_mes, parse_numero


@pytest.mark.parametrize("entrada,esperado", [
    ("1.234.567,89", 1234567.89), ("1234567.89", 1234567.89), ("R$ 15.000,50", 15000.50),
    ("12.500", 12500.0), ("0.125", 0.125), ("0,05", 0.05), ("1,234,567.5", 1234567.5),
    ("(1.000,00)", -1000.0), ("", None), ("-", None), ("2500", 2500.0),
])
def test_parse_numero(entrada, esperado):
    assert parse_numero(entrada) == pytest.approx(esperado) if esperado is not None else parse_numero(entrada) is None


@pytest.mark.parametrize("entrada,esperado", [
    ("2026-09", "2026-09"), ("2026-09-01", "2026-09-01"[:7]), ("09/2026", "2026-09"), ("01/09/2026", "2026-09"),
    ("202609", "2026-09"), ("set/26", "2026-09"), ("Setembro 2026", "2026-09"), ("2026-09-01 00:00:00", "2026-09"),
    ("2026-13", None), ("abc", None),
])
def test_parse_mes(entrada, esperado):
    assert parse_mes(entrada) == esperado


def test_coluna_obrigatoria_faltando(conn):
    df = pd.DataFrame([{"mes": "2026-01", "cod_gerente": "G001"}])
    with pytest.raises(importador.ErroImportacao) as e:
        importador.importar(conn, "producao", df)
    assert "vlr_producao" in e.value.mensagens[0]
    conn.rollback()


def test_erro_nao_altera_base(conn):
    antes = conn.execute("SELECT COUNT(*), SUM(vlr_producao) FROM producao").fetchone()
    df = pd.DataFrame([{"mes": "2026-01", "cod_gerente": "G001", "vlr_producao": "100"},
                       {"mes": "mes-errado", "cod_gerente": "G001", "vlr_producao": "100"}])
    with pytest.raises(importador.ErroImportacao):
        importador.importar(conn, "producao", df, "substituir_tudo")
    conn.rollback()
    depois = conn.execute("SELECT COUNT(*), SUM(vlr_producao) FROM producao").fetchone()
    assert tuple(antes) == tuple(depois)


def test_substituir_meses_mexe_so_no_mes_do_arquivo(conn):
    meses_antes = dict(conn.execute("SELECT mes, COUNT(*) FROM mercado_inss GROUP BY mes").fetchall())
    df = pd.DataFrame([{"Competência": "03/2026", "UF": "ba", "Banco": "Banco Alfa", "Mercado": "1.000.000,00"}])
    r = importador.importar(conn, "mercado_inss", df, "substituir_meses")
    assert r.meses == ["2026-03"] and r.linhas == 1
    depois = dict(conn.execute("SELECT mes, COUNT(*) FROM mercado_inss GROUP BY mes").fetchall())
    assert depois["2026-03"] == 1
    assert all(depois[m] == n for m, n in meses_antes.items() if m != "2026-03")
    linha = conn.execute("SELECT * FROM mercado_inss WHERE mes = '2026-03'").fetchone()
    assert (linha["uf"], linha["banco"], linha["vlr_mercado"]) == ("BA", "BANCO ALFA", 1000000.0)
    conn.rollback()


def test_excel_e_apelidos(conn):
    import io
    buf = io.BytesIO()
    pd.DataFrame([{"Código IBGE": 2927408, "Município": "Salvador", "Estado": "BA", "População": 2418005}]).to_excel(buf, index=False)
    df = importador.ler_arquivo(buf.getvalue(), "municipios.xlsx")
    r = importador.importar(conn, "municipios", df, "atualizar")
    assert r.linhas == 1
    row = conn.execute("SELECT * FROM municipios WHERE cod_ibge = '2927408'").fetchone()
    assert row["municipio"] == "Salvador" and row["populacao"] == 2418005
    conn.rollback()


def test_avisa_gerente_fora_da_hierarquia(conn):
    df = pd.DataFrame([{"mes": "2030-01", "cod_gerente": "GXXX", "vlr_producao": "10"}])
    r = importador.importar(conn, "producao", df, "substituir_meses")
    assert any("GXXX" in a for a in r.avisos)
    conn.rollback()


def test_supervisor_e_o_mesmo_nivel_do_gerente():
    import pandas as pd
    from app import importador as im
    hier = pd.DataFrame({"ID Supervisor": ["G9"], "Supervisor": ["Fulano"], "Cod Regional": ["R9"],
                         "Regional": ["Reg 9"], "ID Superintendente": ["S9"], "Superintendente": ["Sup 9"]})
    df = im.preparar(hier.astype(str), im.BASES["hierarquia"])
    assert df.iloc[0]["cod_gerente"] == "G9" and df.iloc[0]["nome_gerente"] == "Fulano"
    assert df.iloc[0]["cod_regional"] == "R9" and df.iloc[0]["cod_superintendente"] == "S9"
    prod = pd.DataFrame({"mes": ["2026-09"], "cod_supervisor": ["G9"], "valor_producao": ["1.000,00"]})
    assert im.preparar(prod, im.BASES["producao"]).iloc[0]["cod_gerente"] == "G9"
