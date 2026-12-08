"""Formatação no padrão brasileiro (filtros do Jinja) e montagem dos gráficos (Chart.js)."""
from __future__ import annotations

CORES = {
    "marinho": "#0E1B5C", "petroleo": "#2E8DB5", "claro": "#7FC4D6", "azul_escuro": "#1B4F72",
    "azul_medio": "#5B8DB8", "cinza_azul": "#A9C6D3", "ouro": "#E0A63A", "vermelho": "#C8553D",
    "verde": "#2E9E6A",
}
PALETA = [CORES[c] for c in ("marinho", "petroleo", "claro", "azul_escuro", "azul_medio", "cinza_azul", "ouro")]


def _num(valor: float, casas: int) -> str:
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def brl(valor, casas: int = 0) -> str:
    if valor is None:
        return "—"
    return f"R$ {_num(valor, casas)}"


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


FILTROS = {"brl": brl, "brl_curto": brl_curto, "inteiro": inteiro, "decimal": decimal, "pct": pct,
           "pct_sinal": pct_sinal, "iniciais": iniciais}


# ---------------------------------------------------------------- gráficos
def barras(rotulos, valores, fmt="brl", cor=None, linha=None, horizontal=False, sub_rotulos=None) -> dict:
    """Colunas simples. linha = {'valor': x, 'rotulo': '...'} desenha a linha constante (painel Analytics)."""
    return {
        "type": "bar",
        "data": {"labels": rotulos,
                 "datasets": [{"data": valores, "backgroundColor": cor or CORES["petroleo"], "borderRadius": 4,
                               "maxBarThickness": 56}]},
        "options": {"indexAxis": "y" if horizontal else "x", "plugins": {"legend": {"display": False}}},
        "aplus": {"fmt": fmt, "rotulos": True, "linha": linha, "sub_rotulos": sub_rotulos},
    }


def empilhado(rotulos, series: list[dict], fmt="brl", totais=None) -> dict:
    return {
        "type": "bar",
        "data": {"labels": rotulos,
                 "datasets": [{"label": s["rotulo"], "data": s["valores"], "backgroundColor": PALETA[i % len(PALETA)],
                               "pct": s.get("pct")} for i, s in enumerate(series)]},
        "options": {"scales": {"x": {"stacked": True}, "y": {"stacked": True}},
                    "plugins": {"legend": {"position": "bottom"}}},
        "aplus": {"fmt": fmt, "rotulos_pct": True, "totais": totais},
    }


def agrupado_com_linha(rotulos, series: list[dict], linha: dict) -> dict:
    """Colunas agrupadas de contagem + Produção como linha no eixo da direita
    (empilhar R$ com contagem distorce a altura, por isso fica separado)."""
    datasets = [{"type": "bar", "label": s["rotulo"], "data": s["valores"], "backgroundColor": PALETA[i + 1],
                 "yAxisID": "y", "borderRadius": 3, "order": 2} for i, s in enumerate(series)]
    datasets.append({"type": "line", "label": linha["rotulo"], "data": linha["valores"], "yAxisID": "y2",
                     "borderColor": CORES["ouro"], "backgroundColor": CORES["ouro"], "tension": 0.3, "order": 1,
                     "pointRadius": 4})
    return {
        "type": "bar",
        "data": {"labels": rotulos, "datasets": datasets},
        "options": {"plugins": {"legend": {"position": "bottom"}},
                    "scales": {"y": {"beginAtZero": True},
                               "y2": {"position": "right", "beginAtZero": True, "grid": {"drawOnChartArea": False}}}},
        "aplus": {"fmt": "int", "fmt_y2": "brl_curto", "rotulos": True},
    }


def rosca(rotulos, valores, cores=None) -> dict:
    return {
        "type": "doughnut",
        "data": {"labels": rotulos,
                 "datasets": [{"data": valores, "backgroundColor": cores or [CORES["petroleo"], CORES["cinza_azul"]]}]},
        "options": {"cutout": "60%", "plugins": {"legend": {"position": "bottom"}}},
        "aplus": {"fmt": "int"},
    }
