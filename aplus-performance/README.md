# A+ Performance

Sistema web que substitui a apresentação mensal do Canva (51 slides) e o BI com problema de filtro:
**login por pessoa, filtro automático pela hierarquia comercial, bases importadas por arquivo ou API,
e a apresentação gerada sozinha** para cada superintendência, regional e gerente.

```
Canva (51 slides, 1 cópia por pessoa)  →  16 telas únicas + filtro por login
P01–P10, P16  visão empresa      → mesmo número para todo mundo
P11–P15       visão hierarquia   → cada login vê só a sua parte da hierarquia
```

## Como rodar

Precisa de Python 3.11+.

**Windows:** dê dois cliques em `iniciar.bat`. **Linux/Mac:** `./iniciar.sh`.
Ou na mão:

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Linux/Mac: .venv/bin/pip
.venv/Scripts/uvicorn app.main:app --port 8000     # Linux/Mac: .venv/bin/uvicorn
```

Abra http://localhost:8000. No primeiro start o console mostra o login `admin` e uma senha
temporária (o sistema pede para trocar no primeiro acesso).

### Ver funcionando com dados fictícios

**Windows, jeito rápido:** dois cliques em `iniciar_demo.bat`. Ele sobe o sistema com os dados de
exemplo e abre o navegador em http://localhost:8000 (login `visualizador`, senha `Demo@2026`).

Ou pela linha de comando:

```bash
.venv/Scripts/python scripts/carregar_exemplo.py --csv
```

Carrega 11 meses de dados inventados (2 superintendências, 4 regionais, 21 gerentes, ~2.600 parceiros)
passando pelo mesmo importador da tela, salva os CSVs em `exemplo/` para você ver o layout de cada base,
e cria usuários de teste com senha `Demo@2026`:

| login | perfil | vê |
|---|---|---|
| `visualizador` | Admin visualizador | tudo, sem acesso ao admin |
| `sup.nordeste` | Superintendente S01 | a superintendência dele |
| `reg.nnordeste` | Regional R02 | a regional dela |
| `ger.g001` | Gerente G001 | só ele |

> Não rode o `carregar_exemplo.py` no servidor de produção: ele substitui as bases.

## Perfis de acesso (o "RLS")

| Perfil | O que vê | Admin |
|---|---|---|
| Administrador | tudo | importa bases, cria usuários, reseta senha, parâmetros |
| Admin visualizador | tudo (sem filtro) | não |
| Superintendente | a superintendência dele (e escolhe regional/gerente dentro dela) | não |
| Regional | a regional (e escolhe gerente dentro dela) | não |
| Gerente / Supervisor | só ele | não |

Cada usuário de hierarquia é ligado a um **código** da base de hierarquia (`cod_superintendente`,
`cod_regional` ou `cod_gerente`). O filtro é aplicado no servidor em toda consulta; qualquer visão
pedida pela URL é conferida contra o escopo do login (tentar abrir outra regional devolve 403).
Se a hierarquia mudar (gerente troca de regional), basta reimportar a base: o acesso muda junto.

Telas da visão empresa (P01–P10) e a "Média Alcif" mostram o número da empresa inteira para todos,
como no Canva. A Média Alcif é anônima: nunca lista nome de gerente de fora do escopo.

## Bases

Tudo entra por **Importar bases** (CSV com `;` ou `,`, ou Excel) ou pela API.
Cada base tem botão "baixar modelo" com o cabeçalho certo. O importador aceita acento/maiúscula nos
nomes de coluna e apelidos comuns (`competencia` → `mes`, `ibge` → `cod_ibge` etc.), número no formato
brasileiro (`1.234.567,89`), mês como `2026-09`, `09/2026`, `set/26` ou data.

**Se qualquer linha tiver erro, nada é gravado** e a base anterior continua valendo.

| Base | Grão | Modo padrão | Frequência |
|---|---|---|---|
| `hierarquia` | 1 linha por gerente, com regional e superintendência | substituir tudo | diária |
| `producao` | mês × gerente × parceiro × banco × convênio (só realizado) | substituir os meses do arquivo | mensal/diária |
| `parceiros_mes` | mês × parceiro: cadastro, ativo, produzindo, município | substituir os meses | mensal |
| `mercado_inss` | mês × UF × banco (BACEN / Mapa DDD) | substituir os meses | mensal |
| `municipios` | IBGE com população | substituir tudo | eventual |
| `bancos` | logo, se opera, colocação no mercado | atualizar | eventual |
| `produtos` | convênio → grupo (produção histórica) e mix (INSS, Convênios, Produtos, FGTS, CLT) | atualizar | eventual |
| `metas` | META_SHARE por UF e expectativas da P10 (EXP_*) | substituir os meses | mensal |
| `ufs` | bandeira por UF | atualizar | eventual |

"Substituir os meses do arquivo" permite reenviar só o mês corrente todo dia sem perder o histórico.

Depois de importar, **Conferência** mostra totais por mês, produção por superintendência/regional e
pendências (gerente da produção fora da hierarquia, convênio sem de-para, banco sem cadastro,
município sem IBGE, usuário apontando para código que sumiu). É a tela para "ver se está tudo batendo"
com o BI antes de apresentar.

### Envio automático (rotina Python / n8n)

Defina `APLUS_API_TOKEN` no servidor e envie:

```bash
curl -X POST "https://SEU-SERVIDOR/api/importar/hierarquia?modo=substituir_tudo" \
  -H "Authorization: Bearer $APLUS_API_TOKEN" -F "arquivo=@hierarquia.xlsx"
```

Ou JSON com a lista de registros no corpo. Exemplo pronto em `scripts/enviar_base.py`.
No n8n é um nó HTTP Request com o mesmo header e o arquivo no campo `arquivo`.

## Apresentação

- **▶ Apresentar**: slides 16:9 em tela cheia, setas do teclado para navegar. A sequência é montada
  sozinha na ordem do Canva: empresa → superintendência (P11–P13) → regional (P11–P13) → cada gerente
  da regional (P14, P15) → próxima regional → encerramento. Cada login só gera os slides do seu escopo.
- **Gerar PDF (todas)**: todos os slides numa página só; `Ctrl+P` → Salvar como PDF (paisagem,
  margens nenhuma, gráficos de fundo ligados).

### Visual

As telas seguem o layout da apresentação do Canva: slide 16:9 que escala com a janela, fontes
embutidas (Montserrat, Antonio, Poppins e Sacramento no lugar da letra cursiva), mapa do Brasil
por UF, bandeiras e logos. Fotos das pessoas entram pela coluna `foto_url` da hierarquia (PNG
recortado fica igual ao Canva); sem foto, aparecem as iniciais. Logos de banco e convênio vêm da
coluna `logo_url`, e sem ela o sistema procura `app/static/img/logos/<nome>.png`.

**Encaixe automático** (`app/static/js/encaixe.js`): o slide tem tamanho fixo e o dado não. Depois
de desenhada, cada tela se ajusta sozinha ao volume de dados, sem ninguém mexer:

- nome ou título comprido diminui a fonte até caber; se mesmo assim não couber, quebra em duas
  linhas; só no último caso ganha reticências (o nome inteiro aparece ao passar o mouse);
- rótulo embaixo de coluna fica na largura da própria coluna, quebra linha e diminui junto com os
  vizinhos, então nunca encosta no rótulo do lado;
- as colunas de marketshare baixam até nenhum valor ou bandeira bater na caixa de destaque;
- tabelas (UFs, meta por UF, parceiros) diminuem a fonte até todas as linhas caberem; com mais de
  14 UFs a tabela de UFs quebra em dois blocos;
- valor muito grande nos principais bancos/convênios vira formato curto (R$ 1,1 bi);
- as listas de municípios enchem um painel, passam pro seguinte e o resto vira "+ N municípios".

Tudo em `em`: o ajuste vale pra qualquer tamanho de tela, pra apresentação e pro PDF.

Textos da capa e o presidente/diretor da tela de Liderança ficam em Admin → Parâmetros
(`capa_equipe`, `capa_local`, `presidente_nome`, `presidente_cargo`, `presidente_foto_url`).

## Parâmetros (Admin → Parâmetros)

Os pontos que estavam em aberto no mapeamento viraram parâmetros, sem precisar mexer em código:

| Parâmetro | Padrão | Pergunta do mapeamento |
|---|---|---|
| `meta_share_padrao` | 0,05 | meta de share quando não há META_SHARE por UF |
| `meta_share_regra` | fixa | 7: usar o maior entre share atual e meta (`maior`) |
| `corte_producao_gerente` | 3.000.000 | gerentes acima/abaixo de 3M |
| `producao_min_spread_parceiro` | 50.000 | piso para melhor/pior spread |
| `populacao_min_municipio` | 15.000 | corte do marketshare de municípios |
| `presenca_criterio` | ativo | 5: município "presente" = parceiro ativo ou produzindo |
| `variacao_base` | anterior | variação % sobre o mês anterior (padrão) ou sobre o atual (como o Canva) |

**Spread** = receita ÷ produção (colunas `vlr_receita` e `vlr_producao`). Se a regra for outra
(pergunta 3 do mapeamento), muda em um lugar só: `app/indicadores.py`.

## Rodar os testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Cobrem o importador (formatos BR, erro não grava nada, substituição por mês), os cálculos
(soma dos gerentes = empresa, shares entre 0 e 100%) e o filtro de hierarquia (regional/gerente
não abre visão de outro mexendo na URL).

## Publicar

### Vercel (demonstração)

O projeto já vem com `vercel.json` e `api/index.py`. No Vercel: **Add New → Project**, importe o
repositório e, em **Environment Variables**, cadastre:

| Variável | Valor |
|---|---|
| `APLUS_DEMO` | `1` (carrega os dados fictícios e os usuários de teste) |
| `APLUS_SECRET_KEY` | um texto aleatório longo (sem ele o login cai a cada partida) |
| `APLUS_ADMIN_PASSWORD` | a senha do `admin` |

Limites do Vercel que importam aqui:
- O disco é temporário (`/tmp`): **bases importadas e usuários criados somem** quando a função
  reinicia, e o modo demonstração recarrega o exemplo. Para uso real no Vercel, o banco precisa ir
  para um PostgreSQL (ex.: Neon pelo Marketplace do Vercel).
- Upload de no máximo **4,5 MB** por envio (limite do Vercel). Base maior: divida por mês ou use outra hospedagem.

### Servidor próprio

- `Dockerfile` pronto (`docker build -t aplus . && docker run -p 8000:8000 -v aplus_dados:/app/data aplus`).
- Em produção use HTTPS (atrás de nginx/Caddy/IIS) e deixe `APLUS_COOKIE_SECURE=1`.
- Variáveis: `APLUS_DATA_DIR` (pasta do banco), `APLUS_ADMIN_PASSWORD` (senha do primeiro admin),
  `APLUS_API_TOKEN` (liga a API), `APLUS_SECRET_KEY`, `APLUS_NOME_EMPRESA`, `APLUS_SESSAO_HORAS`.
- O banco é SQLite (arquivo `data/aplus.db`): faça backup desse arquivo. O schema é SQL padrão e migra
  para PostgreSQL/SQL Server se o volume crescer.

## Estrutura

```
app/
  main.py          rotas: login, telas, apresentação, admin, API
  auth.py          senhas (PBKDF2), sessão, CSRF, trava de força bruta
  escopo.py        filtro por hierarquia (RLS)
  importador.py    layout das bases, leitura CSV/Excel, validação e gravação
  indicadores.py   todos os cálculos (equivalente às medidas DAX do mapeamento)
  paginas.py       catálogo das 16 telas e roteiro da apresentação
  formatos.py      formatação BR (R$, MM, %), logos e bandeiras padrão
  mapa_brasil.py   contorno dos estados para o mapa da P04
  demo.py          dados fictícios de demonstração
  templates/       HTML (paginas/p01..p16.html = uma tela cada, no padrão visual da apresentação)
  static/          CSS (gráficos em HTML/CSS), js/encaixe.js (encaixe automático), fontes, logos,
                   bandeiras (funciona sem internet)
api/index.py       entrada da função no Vercel
scripts/
  carregar_exemplo.py   carrega os dados fictícios no banco local
  enviar_base.py        exemplo de envio pela API
tests/
```
