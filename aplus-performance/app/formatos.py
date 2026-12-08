"""Formatação no padrão brasileiro (filtros do Jinja) e utilitários visuais das telas."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

STATIC = Path(__file__).resolve().parent / "static"

NOMES_MES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
             "Setembro", "Outubro", "Novembro", "Dezembro"]
ABREV_MES = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def _num(valor: float, casas: int) -> str:
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def brl(valor, casas: int = 0) -> str:
    if valor is None:
        return "—"
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {_num(abs(valor), casas)}"


def brl_curto(valor) -> str:
    if valor is None:
        return "—"
    v = abs(valor)
    sinal = "-" if valor < 0 else ""
    if v >= 1e9:
        return f"{sinal}R$ {_num(v / 1e9, 1)} bi"
    if v >= 1e6:
        return f"{sinal}R$ {_num(v / 1e6, 1)} mi"
    if v >= 1e3:
        return f"{sinal}R$ {_num(v / 1e3, 0)} mil"
    return f"{sinal}R$ {_num(v, 0)}"


def mm(valor, casas: int | None = None) -> str:
    """Milhões no estilo da apresentação: 296MM, 2,6MM (uma casa abaixo de 10 milhões)."""
    if valor is None:
        return "—"
    v = valor / 1e6
    if casas is None:
        casas = 0 if abs(v) >= 10 or v == 0 else 1
    return f"{_num(v, casas)}MM"


def milhoes(valor) -> str:
    """'204 Milhões' (linhas de comparação da P04)."""
    if valor is None:
        return "—"
    v = valor / 1e6
    return f"{_num(v, 0 if abs(v) >= 10 else 1)} Milhões"


def compacto(valor) -> str:
    """1,3MM / 15K / 850 (cartão de mix de produção)."""
    if valor is None:
        return "—"
    v = abs(valor)
    sinal = "-" if valor < 0 else ""
    if v >= 1e6:
        return f"{sinal}{_num(v / 1e6, 1)}MM"
    if v >= 1e3:
        return f"{sinal}{_num(v / 1e3, 0)}K"
    return f"{sinal}{_num(v, 0)}"


def mil_aprox(valor) -> str:
    """'2,5 mil' (arredonda para baixo de meio em meio milhar) para textos como 'mais de 2,5 mil parceiros'."""
    if not valor:
        return "0"
    if valor < 1000:
        return _num(valor, 0)
    v = int(valor / 500) * 500 / 1000
    return f"{_num(v, 0 if v == int(v) else 1)} mil"


def inteiro(valor) -> str:
    if valor is None:
        return "—"
    return _num(valor, 0)


def decimal(valor, casas: int = 1) -> str:
    if valor is None:
        return "—"
    return _num(valor, casas)


def pct(valor, casas: int = 1) -> str:
    if valor is None:
        return "—"
    return f"{_num(valor * 100, casas)}%"


def pct_sinal(valor, casas: int = 0) -> str:
    if valor is None:
        return "—"
    return ("+" if valor > 0 else "") + pct(valor, casas)


def iniciais(nome) -> str:
    partes = [p for p in str(nome or "").split() if p[:1].isalpha()]
    if not partes:
        return "?"
    return (partes[0][0] + (partes[-1][0] if len(partes) > 1 else "")).upper()


def primeiro_nome(nome) -> str:
    return str(nome or "").split(" ")[0]


def resto_nome(nome) -> str:
    partes = str(nome or "").split(" ", 1)
    return partes[1] if len(partes) > 1 else ""


def mes_nome(mes) -> str:
    """'2026-08' -> 'Agosto'."""
    if not mes:
        return ""
    return NOMES_MES[int(str(mes)[5:7]) - 1]


def mes_sigla(mes) -> str:
    """'2026-08' -> 'AGO'."""
    if not mes:
        return ""
    return ABREV_MES[int(str(mes)[5:7]) - 1]


def barra_ufs(texto) -> str:
    """'MA,PI,CE' -> 'MA/PI/CE'."""
    return "/".join(u.strip() for u in str(texto or "").split(",") if u.strip())


def slug(texto) -> str:
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


_LOGOS: dict[str, str | None] = {}


def logo(nome, url=None) -> str | None:
    """URL do logo: a da base (logo_url) ou, se vazia, um logo embutido em static/img/logos com o mesmo nome
    (tenta o nome inteiro, a primeira e a última palavra: 'C6 BANK' -> c6.png, 'BANCO INDUSTRIAL' -> industrial.png)."""
    if url:
        return url
    chave = slug(nome)
    if chave not in _LOGOS:
        partes = chave.split("-")
        achado = None
        for c in dict.fromkeys([chave, partes[0], partes[-1]]):
            if c and (STATIC / "img" / "logos" / f"{c}.png").exists():
                achado = f"/static/img/logos/{c}.png"
                break
        _LOGOS[chave] = achado
    return _LOGOS[chave]


def bandeira(uf, url=None) -> str | None:
    if url:
        return url
    uf = str(uf or "").lower()
    if uf and (STATIC / "img" / "bandeiras" / f"{uf}.png").exists():
        return f"/static/img/bandeiras/{uf}.png"
    return None


def encaixe(texto, caberia: int) -> str:
    """Fator de escala da fonte para um título caber numa linha (1 = tamanho normal)."""
    n = len(str(texto or ""))
    return "1" if n <= caberia else f"{max(caberia / n, 0.55):.3f}"


FILTROS = {"encaixe": encaixe, "brl": brl, "brl_curto": brl_curto, "mm": mm, "milhoes": milhoes, "compacto": compacto,
           "mil_aprox": mil_aprox, "inteiro": inteiro, "decimal": decimal, "pct": pct, "pct_sinal": pct_sinal,
           "iniciais": iniciais, "primeiro_nome": primeiro_nome, "resto_nome": resto_nome, "mes_nome": mes_nome,
           "mes_sigla": mes_sigla, "barra_ufs": barra_ufs}
GLOBAIS = {"logo": logo, "bandeira": bandeira}


# ---------------------------------------------------------------- gráficos em HTML/CSS
def escala(valores, altura_max: float, minimo: float = 0.0) -> list[float]:
    """Altura (em em) de cada barra, proporcional ao maior valor."""
    maior = max([v for v in valores if v] or [0])
    if not maior:
        return [minimo for _ in valores]
    return [max(minimo, (v or 0) / maior * altura_max) for v in valores]
