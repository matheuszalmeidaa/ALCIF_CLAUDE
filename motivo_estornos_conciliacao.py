# -*- coding: utf-8 -*-
"""Consolida as abas mensais da planilha "Motivo de Estornos - Conciliação"
em um único CSV para o BI.

A coluna VALOR sai sempre em valor absoluto (sem sinal negativo), no
formato brasileiro com vírgula e duas casas: 1000,00.
"""
import gspread
import pandas as pd
import unicodedata
import re
import os
import json
import time
from google.oauth2.service_account import Credentials
from datetime import datetime

# ─── CONFIGURAÇÕES ───────────────────────────────────────────
# As credenciais da service account ficam FORA do código, em um JSON
# não versionado. O caminho pode ser trocado pela variável de ambiente
# CREDENCIAIS_GOOGLE (padrão: credenciais.json ao lado deste script).
CAMINHO_CREDENCIAIS = os.environ.get(
    "CREDENCIAIS_GOOGLE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "credenciais.json"),
)

SHEETS_ID = "1Rt7fThk8SXJrV3DZ5WSCa22aDhE790sTRj6rrF-qPXM"
CSV_SAIDA = "/root/Debitos/Motivo de Estornos - Conciliação.csv"

COLUNAS = ['PROPOSTA', 'BANCO', 'DATA', 'VALOR', 'MOTIVO', 'OBSERVACAO']

MESES = [
    'JANEIRO', 'FEVEREIRO', 'MARÇO', 'ABRIL', 'MAIO', 'JUNHO',
    'JULHO', 'AGOSTO', 'SETEMBRO', 'OUTUBRO', 'NOVEMBRO', 'DEZEMBRO'
]

ABAS_POR_LOTE = 10  # abas baixadas por chamada de API (values_batch_get)

# células de VALOR que não puderam ser convertidas (relatório de auditoria)
descartados = []

# ─── FUNÇÕES ─────────────────────────────────────────────────

def normalizar_chave(chave):
    return unicodedata.normalize('NFD', chave) \
        .encode('ascii', 'ignore').decode('utf-8').upper().strip()


def limpar_valor(valor):
    """Converte moeda em texto para valor ABSOLUTO no formato 1000,00.

    Variações reais encontradas na planilha:
      '-R$ 1.000,00'  -> '1000,00'
      ' R$  (571,92)' -> '571,92'   (negativo contábil, era 2023)
      '-R$ 8.017'     -> '8017,00'  (milhar sem centavos)
      '1,234.56'      -> '1234,56'  (formato americano)
      'R$ -'          -> '0,00'     (zero no formato contábil)
    Célula não numérica (ex.: '########') vira None e entra na auditoria.
    """
    if valor is None:
        return None
    s = str(valor).strip()
    if not s:
        return None
    s = re.sub(r'R\$\s*', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[-–—()]', '', s)  # sinal é descartado: saída sempre positiva
    if not s:
        return '0,00'
    if ',' in s and '.' in s:
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')  # 1.234,56 (pt-BR)
        else:
            s = s.replace(',', '')                    # 1,234.56 (US)
    elif ',' in s:
        s = s.replace(',', '.')                       # 999,99
    elif '.' in s:
        # só há pontos: é milhar quando os grupos têm 3 dígitos (1.000 / 1.234.567)
        partes = s.split('.')
        if all(len(p) == 3 for p in partes[1:]) and 1 <= len(partes[0]) <= 3:
            s = s.replace('.', '')
    try:
        numero = float(s)
    except ValueError:
        return None
    return f"{abs(numero):.2f}".replace('.', ',')


def limpar_texto(valor):
    if not valor:
        return None
    v = str(valor)
    v = re.sub(r'[\r\n]+', ' ', v)
    v = v.replace('"', "'").replace(';', ',').strip()
    return v or None


def gerar_periodos(abas_existentes):
    padrao = re.compile(
        r'^(JANEIRO|FEVEREIRO|MARÇO|ABRIL|MAIO|JUNHO|JULHO|AGOSTO|SETEMBRO|OUTUBRO|NOVEMBRO|DEZEMBRO)/\d{4}$'
    )
    periodos = [aba for aba in abas_existentes if padrao.match(aba)]

    def ordem(p):
        mes, ano = p.split('/')
        return (int(ano), MESES.index(mes))

    return sorted(periodos, key=ordem)


def executar_com_retry(operacao, descricao, tentativas=5, espera_base=30):
    for tentativa in range(1, tentativas + 1):
        try:
            return operacao()
        except gspread.exceptions.APIError as e:
            if '429' in str(e) and tentativa < tentativas:
                espera = espera_base * tentativa
                print(f"    🚨 Quota excedida em {descricao} — aguardando {espera}s ({tentativa}/{tentativas})...")
                time.sleep(espera)
            else:
                raise


def buscar_dados_abas(planilha, periodos):
    """Baixa as abas em lotes: ~4 chamadas de API no total, em vez de uma
    por aba — elimina os erros 429 e os sleeps longos. Se a versão do
    gspread não tiver values_batch_get, cai para a leitura aba a aba."""
    dados_por_aba = {}
    if hasattr(planilha, 'values_batch_get'):
        for i in range(0, len(periodos), ABAS_POR_LOTE):
            lote = periodos[i:i + ABAS_POR_LOTE]
            ranges = [f"'{p}'!A1:Z" for p in lote]
            resposta = executar_com_retry(
                lambda: planilha.values_batch_get(ranges),
                f"lote {lote[0]} a {lote[-1]}",
            )
            for periodo, faixa in zip(lote, resposta['valueRanges']):
                dados_por_aba[periodo] = faixa.get('values', [])
            time.sleep(2)
    else:
        for periodo in periodos:
            dados_por_aba[periodo] = executar_com_retry(
                lambda: planilha.worksheet(periodo).get_all_values(), periodo)
            time.sleep(2)
    return dados_por_aba


def processar_dados(periodo, dados):
    if not dados or len(dados) < 2:
        return []

    cabecalho = [normalizar_chave(col) for col in dados[0]]
    resultado = []

    for num_linha, linha_original in enumerate(dados[1:], start=2):
        try:
            # o batch pode devolver linhas mais curtas que o cabeçalho
            linha_original = list(linha_original) + [''] * (len(cabecalho) - len(linha_original))

            if not any(str(v).strip() for v in linha_original):
                continue

            row = dict(zip(cabecalho, linha_original))
            linha = {}

            for col in COLUNAS:
                valor = row.get(normalizar_chave(col))
                if col == 'VALOR':
                    linha[col] = limpar_valor(valor)
                    if linha[col] is None and str(valor or '').strip():
                        descartados.append((periodo, num_linha, str(valor).strip()))
                else:
                    linha[col] = limpar_texto(valor)

            resultado.append(linha)

        except Exception as e:
            print(f"❌ Erro processando linha {num_linha} em {periodo}: {e}")

    return resultado

# ─── MAIN ────────────────────────────────────────────────────

def main():
    inicio = datetime.now()

    print("🔌 Conectando ao Google Sheets...")
    scopes = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    with open(CAMINHO_CREDENCIAIS) as arquivo:
        credenciais = json.load(arquivo)
    creds = Credentials.from_service_account_info(credenciais, scopes=scopes)
    gc = gspread.authorize(creds)

    print("📂 Abrindo planilha...")
    planilha = executar_com_retry(lambda: gc.open_by_key(SHEETS_ID), "abertura")

    print("📋 Buscando abas...")
    abas_existentes = executar_com_retry(
        lambda: [ws.title for ws in planilha.worksheets()], "lista de abas")
    periodos = gerar_periodos(abas_existentes)

    print(f"\n📅 {len(periodos)} períodos encontrados.\n")

    print("⬇️  Baixando abas em lote...")
    dados_por_aba = buscar_dados_abas(planilha, periodos)

    todos_dados = []
    for i, periodo in enumerate(periodos, 1):
        linhas = processar_dados(periodo, dados_por_aba.get(periodo, []))
        todos_dados.extend(linhas)
        print(f"[{i}/{len(periodos)}] {periodo}: {len(linhas)} linhas extraídas.")

    print(f"\n📊 Total consolidado: {len(todos_dados)} linhas")

    if descartados:
        print(f"\n⚠️  {len(descartados)} células de VALOR não numéricas ficaram vazias (corrigir na planilha):")
        for periodo, num_linha, bruto in descartados[:20]:
            print(f"    {periodo} linha {num_linha}: {bruto!r}")
        if len(descartados) > 20:
            print(f"    ... e mais {len(descartados) - 20}")

    for idx, row in enumerate(todos_dados, 1):
        row['ID'] = idx

    df = pd.DataFrame(todos_dados, columns=['ID'] + COLUNAS)

    os.makedirs(os.path.dirname(CSV_SAIDA), exist_ok=True)
    df.to_csv(CSV_SAIDA, index=False, sep=';', encoding='utf-8-sig')

    fim = datetime.now()
    print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("✅ PROCESSO FINALIZADO")
    print(f"📄 Arquivo: {CSV_SAIDA}")
    print(f"📈 Linhas: {len(df)}")
    print(f"⏱️  Tempo total: {fim - inicio}")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")


if __name__ == "__main__":
    main()
