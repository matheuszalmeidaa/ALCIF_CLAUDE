"""Importação das bases (upload pela tela ou envio pela API).

Cada base tem um layout fixo (colunas, tipo, obrigatória). O importador:
  1. lê CSV (; ou ,) ou Excel;
  2. normaliza nome de coluna (acento, maiúscula, espaço) e aceita apelidos comuns;
  3. converte mês, número no formato BR, flag S/N;
  4. se houver qualquer erro, NADA é gravado (a base antiga continua valendo);
  5. grava conforme o modo (substituir meses do arquivo, substituir tudo ou atualizar por chave).
"""
from __future__ import annotations

import io
import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Coluna:
    nome: str
    tipo: str  # texto | codigo | mes | numero | inteiro | flag | uf
    obrigatoria: bool = False
    descricao: str = ""
    exemplo: str = ""


@dataclass
class Base:
    nome: str
    titulo: str
    tabela: str
    descricao: str
    colunas: list[Coluna]
    modos: list[str]
    chave: list[str] = field(default_factory=list)  # chave primária (para atualizar / duplicados)
    apelidos: dict[str, str] = field(default_factory=dict)
    frequencia: str = ""

    @property
    def modo_padrao(self) -> str:
        return self.modos[0]

    @property
    def tem_mes(self) -> bool:
        return any(c.nome == "mes" for c in self.colunas)


MODOS = {
    "substituir_meses": "Substituir os meses que vêm no arquivo",
    "substituir_tudo": "Substituir a base inteira",
    "atualizar": "Atualizar / incluir pela chave (mantém o resto)",
}

APELIDOS_GERAIS = {
    "competencia": "mes", "mes_ref": "mes", "mes_referencia": "mes", "anomes": "mes", "data": "mes",
    "periodo": "mes", "cod_supervisor": "cod_gerente", "codigo_gerente": "cod_gerente",
    "cod_agente": "cod_parceiro", "codigo_parceiro": "cod_parceiro", "id_parceiro": "cod_parceiro",
    "ibge": "cod_ibge", "codigo_ibge": "cod_ibge", "cod_municipio": "cod_ibge",
    "estado": "uf", "sigla_uf": "uf",
}

BASES: dict[str, Base] = {
    "hierarquia": Base(
        nome="hierarquia", titulo="Hierarquia comercial", tabela="hierarquia", frequencia="Diária",
        descricao="1 linha por gerente/supervisor com a regional e a superintendência atuais. "
                  "É a base que define o que cada login enxerga.",
        modos=["substituir_tudo", "atualizar"], chave=["cod_gerente"],
        colunas=[
            Coluna("cod_gerente", "codigo", True, "Código do gerente/supervisor", "G001"),
            Coluna("nome_gerente", "texto", True, "Nome do gerente", "Maria Silva"),
            Coluna("cod_regional", "codigo", True, "Código da regional", "R01"),
            Coluna("nome_regional", "texto", True, "Nome do regional", "João Souza"),
            Coluna("cod_superintendente", "codigo", True, "Código do superintendente", "S01"),
            Coluna("nome_superintendente", "texto", True, "Nome do superintendente", "Ana Lima"),
            Coluna("uf", "uf", False, "UF de atuação do gerente", "BA"),
            Coluna("cargo", "texto", False, "Cargo exibido no card", "Gerente Comercial"),
            Coluna("foto_url", "texto", False, "URL da foto do gerente", ""),
            Coluna("foto_regional_url", "texto", False, "URL da foto do regional", ""),
            Coluna("foto_superintendente_url", "texto", False, "URL da foto do superintendente", ""),
            Coluna("ativo", "flag", False, "1/0 ou S/N (padrão 1)", "1"),
        ],
        apelidos={"supervisor": "nome_gerente", "nome_supervisor": "nome_gerente", "gerente": "nome_gerente",
                  "regional": "nome_regional", "superintendente": "nome_superintendente",
                  **{f"{p}_{n}": f"cod_{alvo}" for p in ("cod", "id", "codigo")
                     for n, alvo in (("supervisor", "gerente"), ("gerente", "gerente"),
                                     ("regional", "regional"), ("superintendente", "superintendente"))
                     if f"{p}_{n}" != f"cod_{alvo}"}},
    ),
    "producao": Base(
        nome="producao", titulo="Produção (realizado)", tabela="producao", frequencia="Mensal / diária",
        descricao="Produção realizada por mês x gerente x parceiro x banco x convênio. "
                  "Receita e resultado são opcionais (alimentam Spread e Resultado).",
        modos=["substituir_meses", "substituir_tudo"],
        colunas=[
            Coluna("mes", "mes", True, "Mês (2026-09, 09/2026 ou data)", "2026-09"),
            Coluna("cod_gerente", "codigo", True, "Gerente dono da produção no mês", "G001"),
            Coluna("cod_parceiro", "codigo", False, "Código do parceiro", "P0001"),
            Coluna("banco", "texto", False, "Banco", "BANCO X"),
            Coluna("convenio", "texto", False, "Convênio / produto", "INSS"),
            Coluna("uf", "uf", False, "UF da operação (se vazio usa a do parceiro/gerente)", "BA"),
            Coluna("vlr_producao", "numero", True, "Valor produzido (R$)", "15000,50"),
            Coluna("vlr_receita", "numero", False, "Receita / comissão (R$)", "900,00"),
            Coluna("vlr_resultado", "numero", False, "Resultado (R$)", "300,00"),
        ],
        apelidos={"producao": "vlr_producao", "valor_producao": "vlr_producao", "valor": "vlr_producao",
                  "receita": "vlr_receita", "resultado": "vlr_resultado", "produto": "convenio",
                  **{f"{p}_{n}": "cod_gerente" for p in ("cod", "id", "codigo") for n in ("supervisor", "gerente")
                     if f"{p}_{n}" != "cod_gerente"}},
    ),
    "parceiros_mes": Base(
        nome="parceiros_mes", titulo="Parceiros no mês", tabela="parceiros_mes", frequencia="Mensal",
        descricao="Situação de cada parceiro no mês: cadastrado no mês, ativo, produzindo. "
                  "O município do parceiro alimenta a presença em municípios.",
        modos=["substituir_meses", "substituir_tudo"], chave=["mes", "cod_parceiro"],
        colunas=[
            Coluna("mes", "mes", True, "Mês", "2026-09"),
            Coluna("cod_parceiro", "codigo", True, "Código do parceiro", "P0001"),
            Coluna("nome_parceiro", "texto", False, "Nome do parceiro", "Correspondente Exemplo"),
            Coluna("cod_gerente", "codigo", True, "Gerente do parceiro no mês", "G001"),
            Coluna("cod_ibge", "codigo", False, "Código IBGE do município do parceiro", "2927408"),
            Coluna("uf", "uf", False, "UF do parceiro", "BA"),
            Coluna("flag_cadastro", "flag", False, "Cadastrado no mês (1/0)", "0"),
            Coluna("flag_ativo", "flag", False, "Ativo no mês (1/0)", "1"),
            Coluna("flag_produzindo", "flag", False, "Produziu no mês (1/0)", "1"),
        ],
        apelidos={"cadastro": "flag_cadastro", "ativo": "flag_ativo", "produzindo": "flag_produzindo",
                  "flag_cadastro_mes": "flag_cadastro", "parceiro": "nome_parceiro",
                  **{f"{p}_{n}": "cod_gerente" for p in ("cod", "id", "codigo") for n in ("supervisor", "gerente")
                     if f"{p}_{n}" != "cod_gerente"}},
    ),
    "mercado_inss": Base(
        nome="mercado_inss", titulo="Mercado INSS", tabela="mercado_inss", frequencia="Mensal",
        descricao="Produção do mercado (BACEN / Mapa DDD) por mês x UF x banco. Base do marketshare INSS.",
        modos=["substituir_meses", "substituir_tudo"],
        colunas=[
            Coluna("mes", "mes", True, "Mês", "2026-09"),
            Coluna("uf", "uf", True, "UF", "BA"),
            Coluna("banco", "texto", True, "Banco", "BANCO X"),
            Coluna("vlr_mercado", "numero", True, "Produção do mercado (R$)", "125000000"),
        ],
        apelidos={"mercado": "vlr_mercado", "valor_mercado": "vlr_mercado", "producao_mercado": "vlr_mercado"},
    ),
    "municipios": Base(
        nome="municipios", titulo="Municípios (IBGE)", tabela="municipios", frequencia="Eventual",
        descricao="Municípios com população. Acima do corte (padrão 15 mil) entram no marketshare de municípios.",
        modos=["substituir_tudo", "atualizar"], chave=["cod_ibge"],
        colunas=[
            Coluna("cod_ibge", "codigo", True, "Código IBGE", "2927408"),
            Coluna("municipio", "texto", True, "Nome do município", "Salvador"),
            Coluna("uf", "uf", True, "UF", "BA"),
            Coluna("populacao", "inteiro", True, "População", "2418005"),
        ],
        apelidos={"nome_municipio": "municipio", "cidade": "municipio", "pop": "populacao"},
    ),
    "bancos": Base(
        nome="bancos", titulo="Bancos", tabela="bancos", frequencia="Eventual",
        descricao="Cadastro de bancos: logo, se a empresa opera e colocação no mercado.",
        modos=["atualizar", "substituir_tudo"], chave=["banco"],
        colunas=[
            Coluna("banco", "texto", True, "Banco (igual vem na produção)", "BANCO X"),
            Coluna("nome_exibicao", "texto", False, "Nome para tela", "Banco X"),
            Coluna("logo_url", "texto", False, "URL do logo", ""),
            Coluna("alcif_opera", "flag", False, "Empresa opera o banco (1/0)", "1"),
            Coluna("colocacao_mercado", "texto", False, "Colocação no mercado", "1º"),
        ],
    ),
    "produtos": Base(
        nome="produtos", titulo="Convênios / produtos", tabela="produtos", frequencia="Eventual",
        descricao="De-para de convênio para grupo (produção histórica) e mix (tela do gerente). "
                  "Mix = INSS é o que conta como Produção INSS no marketshare.",
        modos=["atualizar", "substituir_tudo"], chave=["convenio"],
        colunas=[
            Coluna("convenio", "texto", True, "Convênio (igual vem na produção)", "INSS"),
            Coluna("grupo", "texto", False, "INSS/FGTS | Convênio/Produtos | CLT", "INSS/FGTS"),
            Coluna("mix", "texto", False, "INSS | Convênios | Produtos | FGTS | CLT", "INSS"),
            Coluna("logo_url", "texto", False, "URL do logo", ""),
        ],
    ),
    "metas": Base(
        nome="metas", titulo="Metas e expectativas", tabela="metas", frequencia="Mensal",
        descricao="META_SHARE por UF (chave = UF) e expectativas da tela de Performance (chave = ALCIF).",
        modos=["substituir_meses", "atualizar", "substituir_tudo"], chave=["mes", "indicador", "chave"],
        colunas=[
            Coluna("mes", "mes", True, "Mês", "2026-09"),
            Coluna("indicador", "texto", True, "META_SHARE, EXP_PRODUCAO_POR_GERENTE ...", "META_SHARE"),
            Coluna("chave", "texto", False, "UF ou ALCIF (padrão ALCIF)", "BA"),
            Coluna("valor", "numero", True, "Valor (share em decimal: 0,05 = 5%)", "0,05"),
        ],
    ),
    "ufs": Base(
        nome="ufs", titulo="UFs (bandeiras)", tabela="ufs", frequencia="Eventual",
        descricao="Já vem com as 27 UFs. Use só para informar URL da bandeira.",
        modos=["atualizar"], chave=["uf"],
        colunas=[
            Coluna("uf", "uf", True, "UF", "BA"),
            Coluna("nome", "texto", True, "Nome", "Bahia"),
            Coluna("regiao", "texto", False, "Região", "Nordeste"),
            Coluna("bandeira_url", "texto", False, "URL da bandeira", ""),
        ],
    ),
}

INDICADORES_EXPECTATIVA = {
    "EXP_PRODUCAO_GERENTES": "Produção gerentes",
    "EXP_PRODUCAO_POR_GERENTE": "Produção por gerente",
    "EXP_GERENTES_ACIMA_CORTE": "Gerentes acima do corte",
    "EXP_CADASTROS_POR_GERENTE": "Cadastros por gerente",
    "EXP_ATIVOS_POR_GERENTE": "Ativos por gerente",
    "EXP_PRODUZINDO_POR_GERENTE": "Produzindo por gerente",
}


class ErroImportacao(Exception):
    def __init__(self, mensagens: list[str]):
        super().__init__("; ".join(mensagens))
        self.mensagens = mensagens


@dataclass
class ResultadoImportacao:
    base: str
    modo: str
    linhas: int
    meses: list[str]
    avisos: list[str]
    removidas: int = 0


# ---------------------------------------------------------------- leitura
def normalizar_nome(nome: str) -> str:
    nome = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode()
    nome = re.sub(r"[^0-9a-zA-Z]+", "_", nome.strip().lower())
    return nome.strip("_")


def ler_arquivo(conteudo: bytes, nome_arquivo: str, base: str | None = None) -> pd.DataFrame:
    nome = (nome_arquivo or "").lower()
    if nome.endswith((".xlsx", ".xlsm", ".xls")):
        planilhas = pd.read_excel(io.BytesIO(conteudo), sheet_name=None, dtype=str, keep_default_na=False)
        if base and base in planilhas:
            return planilhas[base]
        return next(iter(planilhas.values()))
    if nome.endswith(".json"):
        return pd.DataFrame(json.loads(conteudo.decode("utf-8-sig"))).astype(str)
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            texto = conteudo.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    primeira = texto.splitlines()[0] if texto else ""
    sep = ";" if primeira.count(";") >= primeira.count(",") else ","
    return pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False)


# ---------------------------------------------------------------- conversões
_MESES_PT = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8,
             "set": 9, "out": 10, "nov": 11, "dez": 12}


def parse_mes(valor) -> str | None:
    s = str(valor).strip().lower()
    if not s or s in ("nan", "none", "nat"):
        return None
    padroes = [
        (r"^(\d{4})[-/](\d{1,2})(?:[-/]\d{1,2})?(?:[ t].*)?$", lambda m: (m[1], m[2])),
        (r"^(\d{1,2})/(\d{4})$", lambda m: (m[2], m[1])),
        (r"^\d{1,2}/(\d{1,2})/(\d{4})(?: .*)?$", lambda m: (m[2], m[1])),
        (r"^(\d{4})(\d{2})$", lambda m: (m[1], m[2])),
    ]
    for padrao, extrair in padroes:
        m = re.match(padrao, s)
        if m:
            ano, mes = extrair(m)
            ano, mes = int(ano), int(mes)
            if 1 <= mes <= 12 and 1990 <= ano <= 2100:
                return f"{ano:04d}-{mes:02d}"
            return None
    m = re.match(r"^([a-zç]{3})[a-zç]*[/\- ]?(\d{2,4})$", s)
    if m and m[1] in _MESES_PT:
        ano = int(m[2])
        ano = ano + 2000 if ano < 100 else ano
        return f"{ano:04d}-{_MESES_PT[m[1]]:02d}"
    return None


def parse_numero(valor) -> float | None:
    s = str(valor).strip().replace("R$", "").replace("%", "").replace(" ", "").replace(" ", "")
    if not s or s.lower() in ("nan", "none", "-"):
        return None
    negativo = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif "." in s:
        inteiro, dec = s.split(".")
        # "12.500" em base BR é doze mil e quinhentos; "0.125" continua decimal
        if len(dec) == 3 and inteiro.lstrip("-") not in ("", "0"):
            s = inteiro + dec
    try:
        n = float(s)
    except ValueError:
        raise ValueError(valor)
    return -n if negativo else n


def parse_flag(valor) -> int:
    s = normalizar_nome(valor)
    if s in ("1", "1_0", "s", "sim", "true", "verdadeiro", "x", "y", "yes", "ativo"):
        return 1
    if s in ("", "0", "0_0", "n", "nao", "false", "falso", "no", "inativo", "nan", "none"):
        return 0
    raise ValueError(valor)


def parse_codigo(valor) -> str | None:
    s = str(valor).strip()
    if not s or s.lower() in ("nan", "none"):
        return None
    if re.fullmatch(r"-?\d+\.0+", s):
        s = s.split(".")[0]
    return s


def parse_uf(valor) -> str | None:
    s = str(valor).strip().upper()
    if not s or s in ("NAN", "NONE"):
        return None
    if not re.fullmatch(r"[A-Z]{2}", s):
        raise ValueError(valor)
    return s


def parse_texto(valor) -> str | None:
    s = str(valor).strip()
    return s if s and s.lower() not in ("nan", "none") else None


CONVERSORES = {
    "texto": parse_texto, "codigo": parse_codigo, "mes": parse_mes, "numero": parse_numero,
    "inteiro": lambda v: None if (n := parse_numero(v)) is None else int(round(n)),
    "flag": parse_flag, "uf": parse_uf,
}


def preparar(df: pd.DataFrame, base: Base) -> pd.DataFrame:
    """Renomeia, valida e converte. Levanta ErroImportacao com exemplos de linha."""
    apelidos = {**APELIDOS_GERAIS, **base.apelidos}
    nomes_validos = {c.nome for c in base.colunas}
    renomear = {}
    for col in df.columns:
        n = normalizar_nome(col)
        if n not in nomes_validos:
            n = apelidos.get(n, n)
        renomear[col] = n
    df = df.rename(columns=renomear)
    df = df.loc[:, ~df.columns.duplicated()]

    faltando = [c.nome for c in base.colunas if c.obrigatoria and c.nome not in df.columns]
    if faltando:
        raise ErroImportacao([
            f"Coluna(s) obrigatória(s) não encontrada(s): {', '.join(faltando)}.",
            f"Colunas lidas no arquivo: {', '.join(map(str, df.columns))}.",
        ])
    if df.empty:
        raise ErroImportacao(["O arquivo não tem linhas."])

    erros: list[str] = []
    saida = pd.DataFrame(index=df.index)
    for c in base.colunas:
        if c.nome not in df.columns:
            saida[c.nome] = None
            continue
        conversor = CONVERSORES[c.tipo]
        valores = []
        for i, v in df[c.nome].items():
            try:
                convertido = conversor(v)
            except (ValueError, TypeError):
                convertido = None
                if len(erros) < 15:
                    erros.append(f"Linha {i + 2}, coluna {c.nome}: valor inválido '{v}'.")
            else:
                if c.tipo == "mes" and convertido is None and str(v).strip() and len(erros) < 15:
                    erros.append(f"Linha {i + 2}, coluna mes: não reconheci o mês '{v}'.")
            if convertido is None and c.obrigatoria and len(erros) < 15 and str(v).strip() == "":
                erros.append(f"Linha {i + 2}, coluna {c.nome}: valor obrigatório vazio.")
            valores.append(convertido)
        saida[c.nome] = pd.Series(valores, index=df.index, dtype=object)

    for c in base.colunas:
        if c.obrigatoria:
            vazios = int(saida[c.nome].isna().sum())
            if vazios and not erros:
                erros.append(f"{vazios} linha(s) sem valor válido na coluna obrigatória {c.nome}.")
    if erros:
        raise ErroImportacao(erros)

    # padrões
    if base.nome == "hierarquia":
        saida["ativo"] = [1 if v is None else v for v in saida["ativo"]] if "ativo" in df.columns else 1
    if base.nome == "metas":
        saida["chave"] = [(v or "ALCIF").upper() for v in saida["chave"]]
        saida["indicador"] = [str(v).upper() for v in saida["indicador"]]
    if base.nome == "bancos" and "alcif_opera" not in df.columns:
        saida["alcif_opera"] = 1
    if base.nome in ("bancos", "produtos", "producao", "mercado_inss"):
        for col in ("banco", "convenio"):
            if col in saida.columns:
                saida[col] = [v.strip().upper() if isinstance(v, str) else v for v in saida[col]]
    return saida


# ---------------------------------------------------------------- gravação
def importar(conn: sqlite3.Connection, base_nome: str, df: pd.DataFrame, modo: str | None = None,
             arquivo: str = "", usuario: str = "", origem: str = "tela") -> ResultadoImportacao:
    if base_nome not in BASES:
        raise ErroImportacao([f"Base desconhecida: {base_nome}."])
    base = BASES[base_nome]
    modo = modo or base.modo_padrao
    if modo not in base.modos:
        raise ErroImportacao([f"Modo '{modo}' não vale para a base {base.titulo}. Use: {', '.join(base.modos)}."])

    try:
        dados = preparar(df, base)
    except ErroImportacao as e:
        _registrar(conn, base_nome, arquivo, modo, 0, [], usuario, origem, "erro", e.mensagens)
        raise

    avisos: list[str] = []
    if base.chave:
        dup = int(dados.duplicated(subset=base.chave, keep="last").sum())
        if dup:
            avisos.append(f"{dup} linha(s) com chave repetida ({', '.join(base.chave)}): ficou a última.")
            dados = dados.drop_duplicates(subset=base.chave, keep="last")

    meses = sorted({m for m in dados["mes"] if m}) if base.tem_mes else []
    colunas = [c.nome for c in base.colunas]
    registros = [
        tuple(None if (isinstance(v, float) and pd.isna(v)) else v for v in linha)
        for linha in dados[colunas].itertuples(index=False, name=None)
    ]

    removidas = 0
    if modo == "substituir_tudo":
        removidas = conn.execute(f"DELETE FROM {base.tabela}").rowcount
    elif modo == "substituir_meses":
        marcadores = ",".join("?" * len(meses))
        removidas = conn.execute(f"DELETE FROM {base.tabela} WHERE mes IN ({marcadores})", meses).rowcount

    verbo = "INSERT OR REPLACE" if base.chave else "INSERT"
    conn.executemany(
        f"{verbo} INTO {base.tabela} ({', '.join(colunas)}) VALUES ({', '.join('?' * len(colunas))})",
        registros,
    )
    avisos += avisos_consistencia(conn, base_nome, meses)
    _registrar(conn, base_nome, arquivo, modo, len(registros), meses, usuario, origem, "ok", avisos)
    return ResultadoImportacao(base_nome, modo, len(registros), meses, avisos, removidas)


def _registrar(conn, base, arquivo, modo, linhas, meses, usuario, origem, status, mensagens):
    conn.execute(
        "INSERT INTO importacoes (base, arquivo, modo, linhas, meses, usuario, origem, status, mensagens) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (base, arquivo, modo, linhas, ",".join(meses), usuario, origem, status, "\n".join(mensagens)),
    )


def _amostra(conn, sql, params=()) -> tuple[int, str]:
    rows = conn.execute(sql, params).fetchall()
    return len(rows), ", ".join(str(r[0]) for r in rows[:8])


def avisos_consistencia(conn: sqlite3.Connection, base: str | None = None, meses: list[str] | None = None) -> list[str]:
    """Checagens de "está tudo batendo?" — mostradas após o import e na tela de conferência."""
    avisos = []
    filtro_mes, p = "", []
    if meses:
        filtro_mes = f" AND mes IN ({','.join('?' * len(meses))})"
        p = list(meses)

    def checar(condicao_base, sql, params, texto):
        if base is None or base in condicao_base:
            n, amostra = _amostra(conn, sql, params)
            if n:
                avisos.append(texto.format(n=n, amostra=amostra))

    checar(("producao", "hierarquia"),
           f"SELECT DISTINCT cod_gerente FROM producao WHERE cod_gerente NOT IN (SELECT cod_gerente FROM hierarquia){filtro_mes}",
           p, "Produção com {n} gerente(s) fora da hierarquia (entra na empresa, mas não em nenhuma regional): {amostra}.")
    checar(("producao", "produtos"),
           f"SELECT DISTINCT convenio FROM producao WHERE convenio IS NOT NULL AND convenio NOT IN (SELECT convenio FROM produtos){filtro_mes}",
           p, "{n} convênio(s) sem cadastro em Convênios/produtos (caem em 'Outros' e não contam como INSS): {amostra}.")
    checar(("producao", "bancos"),
           f"SELECT DISTINCT banco FROM producao WHERE banco IS NOT NULL AND banco NOT IN (SELECT banco FROM bancos){filtro_mes}",
           p, "{n} banco(s) sem cadastro em Bancos (sem logo): {amostra}.")
    checar(("parceiros_mes", "hierarquia"),
           f"SELECT DISTINCT cod_gerente FROM parceiros_mes WHERE cod_gerente NOT IN (SELECT cod_gerente FROM hierarquia){filtro_mes}",
           p, "Parceiros com {n} gerente(s) fora da hierarquia: {amostra}.")
    checar(("parceiros_mes", "municipios"),
           f"SELECT DISTINCT cod_ibge FROM parceiros_mes WHERE cod_ibge IS NOT NULL AND cod_ibge NOT IN (SELECT cod_ibge FROM municipios){filtro_mes}",
           p, "{n} código(s) IBGE de parceiro sem cadastro em Municípios: {amostra}.")
    checar(("hierarquia",),
           "SELECT login FROM usuarios WHERE ativo = 1 AND perfil = 'gerente' AND codigo_hierarquia NOT IN (SELECT cod_gerente FROM hierarquia) "
           "UNION ALL SELECT login FROM usuarios WHERE ativo = 1 AND perfil = 'regional' AND codigo_hierarquia NOT IN (SELECT cod_regional FROM hierarquia) "
           "UNION ALL SELECT login FROM usuarios WHERE ativo = 1 AND perfil = 'superintendente' AND codigo_hierarquia NOT IN (SELECT cod_superintendente FROM hierarquia)",
           [], "{n} usuário(s) com código que não existe mais na hierarquia (vão ver tela vazia): {amostra}.")
    return avisos


def modelo_csv(base_nome: str) -> str:
    base = BASES[base_nome]
    cabecalho = ";".join(c.nome for c in base.colunas)
    exemplo = ";".join(c.exemplo for c in base.colunas)
    return f"{cabecalho}\n{exemplo}\n"
