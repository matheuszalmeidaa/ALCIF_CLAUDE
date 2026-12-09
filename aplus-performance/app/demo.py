"""Dados FICTÍCIOS de demonstração, carregados pelo mesmo importador da tela.

Usado por scripts/carregar_exemplo.py (máquina local) e pelo modo demonstração (APLUS_DEMO=1),
que recarrega tudo sozinho quando o banco está vazio, como acontece a cada partida no Vercel.
Cria também usuários de demonstração (senha Demo@2026) — não use em produção.
"""
from __future__ import annotations

import random
from pathlib import Path

import pandas as pd

from . import auth, db, importador

MESES = [f"2026-{m:02d}" for m in range(1, 12)]
SENHA_DEMO = "Demo@2026"

ESTRUTURA = {
    ("S01", "Superintendência Nordeste"): {
        ("R01", "Regional Bahia/Sergipe"): [("BA", 4), ("SE", 1), ("AL", 1)],
        ("R02", "Regional Norte-Nordeste"): [("PE", 2), ("CE", 2), ("MA", 1), ("PI", 1), ("PB", 1), ("RN", 1)],
    },
    ("S02", "Superintendência Sudeste"): {
        ("R03", "Regional São Paulo"): [("SP", 3)],
        ("R04", "Regional Minas/Rio"): [("MG", 2), ("RJ", 1), ("ES", 1)],
    },
}
NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabriela", "Hugo", "Isabela", "João", "Karina",
         "Lucas", "Marina", "Nelson", "Olívia", "Paulo", "Quésia", "Rafael", "Sabrina", "Tiago", "Úrsula",
         "Vitor", "Wesley", "Yara", "Zeca"]
SOBRENOMES = ["Almeida", "Barbosa", "Cardoso", "Duarte", "Esteves", "Freitas", "Gomes", "Holanda", "Lima",
              "Moraes", "Nunes", "Oliveira", "Pereira", "Queiroz", "Ribeiro", "Santos", "Teixeira", "Vieira"]
BANCOS = [("BANCO ALFA", 1, "1º"), ("BANCO BETA", 1, "3º"), ("BANCO GAMA", 1, "6º"), ("BANCO DELTA", 1, "2º"),
          ("BANCO ÉPSILON", 1, "4º"), ("BANCO ZETA", 0, None), ("BANCO ETA", 0, None)]
PRODUTOS = [("INSS", "INSS/FGTS", "INSS", 0.55), ("FGTS", "INSS/FGTS", "FGTS", 0.12),
            ("SIAPE", "Convênio/Produtos", "Convênios", 0.08), ("GOV ESTADUAL", "Convênio/Produtos", "Convênios", 0.07),
            ("CARTÃO BENEFÍCIO", "Convênio/Produtos", "Produtos", 0.08), ("CLT", "CLT", "CLT", 0.10)]
MUNICIPIOS_POR_UF = {"BA": 140, "SE": 40, "AL": 50, "PE": 90, "CE": 90, "MA": 80, "PI": 60, "PB": 60, "RN": 55,
                     "SP": 160, "MG": 150, "RJ": 60, "ES": 45}


def nome(rnd: random.Random) -> str:
    return f"{rnd.choice(NOMES)} {rnd.choice(SOBRENOMES)}"


def gerar(seed: int = 7) -> dict[str, pd.DataFrame]:
    rnd = random.Random(seed)

    hier = []
    g = 0
    for (cs, ns), regionais in ESTRUTURA.items():
        nome_sup = f"{nome(rnd)}"
        for (cr, nr), ufs in regionais.items():
            nome_reg = f"{nome(rnd)}"
            for uf, qtd in ufs:
                for _ in range(qtd):
                    g += 1
                    hier.append({"cod_gerente": f"G{g:03d}", "nome_gerente": nome(rnd), "cod_regional": cr,
                                 "nome_regional": f"{nome_reg} ({nr.replace('Regional ', '')})",
                                 "cod_superintendente": cs,
                                 "nome_superintendente": f"{nome_sup} ({ns.replace('Superintendência ', '')})",
                                 "uf": uf, "cargo": "Gerente Comercial", "foto_url": "", "foto_regional_url": "",
                                 "foto_superintendente_url": "", "ativo": 1})
    df_hier = pd.DataFrame(hier)

    mun = []
    for uf, qtd in MUNICIPIOS_POR_UF.items():
        for i in range(qtd):
            pop = int(rnd.lognormvariate(9.6, 1.1))
            if i == 0:
                pop = rnd.randint(900_000, 3_000_000)
            mun.append({"cod_ibge": f"{uf}{i:04d}", "municipio": f"Cidade {uf}-{i:03d}" if i else f"Capital {uf}",
                        "uf": uf, "populacao": pop})
    df_mun = pd.DataFrame(mun)
    mun_por_uf = {uf: df_mun[df_mun.uf == uf].sort_values("populacao", ascending=False).cod_ibge.tolist()
                  for uf in MUNICIPIOS_POR_UF}

    # parceiros: cada gerente tem uma carteira com força diferente
    parceiros = []
    p = 0
    forca_gerente = {}
    for h in hier:
        forca_gerente[h["cod_gerente"]] = rnd.uniform(0.5, 1.8)
        for _ in range(rnd.randint(90, 230)):
            p += 1
            cands = mun_por_uf[h["uf"]][: max(8, int(len(mun_por_uf[h["uf"]]) * rnd.uniform(0.3, 0.9)))]
            parceiros.append({"cod_parceiro": f"P{p:05d}", "nome_parceiro": f"Correspondente {p:05d}",
                              "cod_gerente": h["cod_gerente"], "uf": h["uf"],
                              "cod_ibge": rnd.choice(cands[: max(3, len(cands) // 2)]) if rnd.random() < .6 else rnd.choice(cands),
                              "mes_cadastro": rnd.choice(["2025-06"] * 6 + MESES), "forca": rnd.lognormvariate(0, 1)})

    pm, prod = [], []
    bancos_peso = ([5, 3, 3, 4, 2, 1, 1] + [1] * len(BANCOS))[:len(BANCOS)]
    for mi, mes in enumerate(MESES):
        tendencia = 1 + 0.03 * mi
        for par in parceiros:
            if par["mes_cadastro"] > mes:
                continue
            ativo = rnd.random() < 0.85
            produzindo = ativo and rnd.random() < 0.55 * min(1.6, par["forca"])
            pm.append({"mes": mes, "cod_parceiro": par["cod_parceiro"], "nome_parceiro": par["nome_parceiro"],
                       "cod_gerente": par["cod_gerente"], "cod_ibge": par["cod_ibge"], "uf": par["uf"],
                       "flag_cadastro": int(par["mes_cadastro"] == mes), "flag_ativo": int(ativo),
                       "flag_produzindo": int(produzindo)})
            if not produzindo:
                continue
            for _ in range(rnd.randint(1, 3)):
                convenio = rnd.choices(PRODUTOS, weights=[x[3] for x in PRODUTOS])[0][0]
                banco = rnd.choices(BANCOS, weights=bancos_peso)[0][0]
                valor = rnd.lognormvariate(9.9, 1.0) * par["forca"] * forca_gerente[par["cod_gerente"]] * tendencia
                spread = rnd.uniform(0.003, 0.012)
                prod.append({"mes": mes, "cod_gerente": par["cod_gerente"], "cod_parceiro": par["cod_parceiro"],
                             "banco": banco, "convenio": convenio, "uf": "", "vlr_producao": round(valor, 2),
                             "vlr_receita": round(valor * spread, 2), "vlr_resultado": round(valor * spread * .45, 2)})
    df_pm = pd.DataFrame(pm)
    df_prod = pd.DataFrame(prod)

    # mercado INSS: empresa fica entre ~1% e ~12% de share por UF
    inss = df_prod[df_prod.convenio == "INSS"].merge(df_hier[["cod_gerente", "uf"]], on="cod_gerente",
                                                     suffixes=("_x", ""))
    agg = inss.groupby(["mes", "uf", "banco"]).vlr_producao.sum().reset_index()
    share_uf = {uf: rnd.uniform(0.008, 0.12) for uf in MUNICIPIOS_POR_UF}
    merc = []
    for r in agg.itertuples():
        merc.append({"mes": r.mes, "uf": r.uf, "banco": r.banco,
                     "vlr_mercado": round(r.vlr_producao / (share_uf[r.uf] * rnd.uniform(0.6, 1.4)), 2)})
    for mes in MESES:
        for uf in MUNICIPIOS_POR_UF:
            merc.append({"mes": mes, "uf": uf, "banco": "OUTROS BANCOS", "vlr_mercado": round(rnd.uniform(2e7, 9e7), 2)})
    df_merc = pd.DataFrame(merc)

    df_bancos = pd.DataFrame([{"banco": b, "nome_exibicao": b.title().replace("Banco ", "Banco "), "logo_url": "",
                               "alcif_opera": op, "colocacao_mercado": col} for b, op, col in BANCOS])
    df_prod_dim = pd.DataFrame([{"convenio": c, "grupo": gr, "mix": mx, "logo_url": ""} for c, gr, mx, _ in PRODUTOS])

    metas = []
    for mes in MESES:
        metas.append({"mes": mes, "indicador": "META_SHARE", "chave": "ALCIF", "valor": 0.05})
        metas.append({"mes": mes, "indicador": "META_SHARE", "chave": "SP", "valor": 0.03})
    ultimo = MESES[-1]
    metas += [{"mes": ultimo, "indicador": k, "chave": "ALCIF", "valor": v} for k, v in {
        "EXP_PRODUCAO_GERENTES": 120_000_000, "EXP_PRODUCAO_POR_GERENTE": 4_000_000,
        "EXP_GERENTES_ACIMA_CORTE": 20, "EXP_CADASTROS_POR_GERENTE": 8, "EXP_ATIVOS_POR_GERENTE": 160,
        "EXP_PRODUZINDO_POR_GERENTE": 100}.items()]
    df_metas = pd.DataFrame(metas)

    return {"hierarquia": df_hier, "municipios": df_mun, "bancos": df_bancos, "produtos": df_prod_dim,
            "parceiros_mes": df_pm, "producao": df_prod, "mercado_inss": df_merc, "metas": df_metas}


def criar_usuarios_demo(conn, hier: pd.DataFrame) -> list[tuple[str, str, str]]:
    sup = hier.iloc[0]
    reg_r02 = hier[hier.cod_regional == "R02"]
    reg = (reg_r02 if len(reg_r02) else hier).iloc[0]
    ger = hier.iloc[0]
    usuarios = [
        ("visualizador", "Admin visualizador (demo)", "admin_visualizador", None),
        ("sup.nordeste", sup.nome_superintendente, "superintendente", sup.cod_superintendente),
        ("reg.nnordeste", reg.nome_regional, "regional", reg.cod_regional),
        ("ger.g001", ger.nome_gerente, "gerente", ger.cod_gerente),
    ]
    criados = []
    for login, nome_u, perfil, codigo in usuarios:
        conn.execute(
            "INSERT OR REPLACE INTO usuarios (login, nome, senha_hash, perfil, codigo_hierarquia, trocar_senha) "
            "VALUES (?, ?, ?, ?, ?, 0)", (login, nome_u, auth.hash_estavel(login, SENHA_DEMO), perfil, codigo))
        criados.append((login, perfil, codigo or "-"))
    return criados


ORDEM = ["hierarquia", "municipios", "bancos", "produtos", "parceiros_mes", "producao", "mercado_inss", "metas"]


def carregar(pasta_csv: Path | None = None, verbose: bool = True) -> list[tuple[str, str, str]]:
    """Substitui todas as bases pelos dados fictícios e cria os usuários de demonstração."""
    db.inicializar()
    bases = gerar()
    if pasta_csv:
        pasta_csv.mkdir(parents=True, exist_ok=True)
        for nome_base, df in bases.items():
            df.to_csv(pasta_csv / f"{nome_base}.csv", sep=";", index=False, decimal=",", encoding="utf-8-sig")
        if verbose:
            print(f"CSVs salvos em {pasta_csv}")
    with db.conexao() as conn:
        for nome_base in ORDEM:
            df = bases[nome_base].astype(str)
            r = importador.importar(conn, nome_base, df, "substituir_tudo", f"exemplo_{nome_base}",
                                    "carregar_exemplo", "script")
            if verbose:
                print(f"{nome_base:<14} {r.linhas:>8,} linhas".replace(",", "."))
                for a in r.avisos:
                    print("   aviso:", a)
        return criar_usuarios_demo(conn, bases["hierarquia"])


def carregar_se_vazio() -> bool:
    """Modo demonstração: carrega o exemplo só se ainda não houver hierarquia no banco."""
    with db.conexao() as conn:
        if conn.execute("SELECT COUNT(*) FROM hierarquia").fetchone()[0]:
            return False
    carregar(verbose=False)
    return True
