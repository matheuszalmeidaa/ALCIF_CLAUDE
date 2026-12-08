"""A+ Performance — sistema de apresentação de resultados com filtro por hierarquia."""
from __future__ import annotations

import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import auth, config, db, importador
from . import escopo as esc_mod
from . import indicadores as ind
from .formatos import FILTROS, GLOBAIS
from .paginas import CATALOGO, PAGINAS, PERFIS_FILTRO, POR_ID, roteiro

APP_DIR = Path(__file__).resolve().parent


def garantir_admin() -> None:
    with db.conexao() as conn:
        if conn.execute("SELECT COUNT(*) FROM usuarios WHERE perfil = 'admin' AND ativo = 1").fetchone()[0]:
            return
        if conn.execute("SELECT 1 FROM usuarios WHERE login = ?", (config.ADMIN_LOGIN,)).fetchone():
            print(f"Nenhum admin ativo e o login '{config.ADMIN_LOGIN}' já existe com outro perfil. "
                  "Defina APLUS_ADMIN_LOGIN com outro login para criar o admin.", flush=True)
            return
        if config.NA_VERCEL and not config.ADMIN_PASSWORD:
            # Senha temporária não serve no Vercel: cada cópia geraria uma diferente.
            print("AVISO: defina APLUS_ADMIN_PASSWORD no Vercel para criar o login admin.", flush=True)
            return
        senha = config.ADMIN_PASSWORD or auth.senha_temporaria()
        senha_hash = auth.hash_estavel(config.ADMIN_LOGIN, senha) if config.NA_VERCEL else auth.gerar_hash(senha)
        conn.execute(
            "INSERT INTO usuarios (login, nome, senha_hash, perfil, trocar_senha) VALUES (?, ?, ?, 'admin', ?)",
            (config.ADMIN_LOGIN, "Administrador", senha_hash, 0 if config.ADMIN_PASSWORD else 1),
        )
        if not config.ADMIN_PASSWORD:
            print("=" * 64)
            print(f" Primeiro acesso -> login: {config.ADMIN_LOGIN}   senha temporária: {senha}")
            print(" (o sistema vai pedir para trocar no primeiro login)")
            print("=" * 64, flush=True)


_preparado = False


def preparar() -> None:
    """Cria as tabelas e o admin (e os dados fictícios no modo demonstração). Roda uma vez por processo."""
    global _preparado
    if _preparado:
        return
    db.inicializar()
    garantir_admin()
    if config.DEMO:
        from .demo import carregar_se_vazio
        carregar_se_vazio()
    _preparado = True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    preparar()
    yield


app = FastAPI(title="A+ Performance", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY, session_cookie="aplus_sessao",
                   max_age=config.SESSION_MAX_AGE, same_site="lax", https_only=config.COOKIE_SECURE)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

templates = Jinja2Templates(directory=APP_DIR / "templates")
templates.env.filters.update(FILTROS)
templates.env.globals.update(pendencias_config=config.PENDENCIAS, nome_empresa=config.NOME_EMPRESA, PERFIS=auth.PERFIS, MODOS=importador.MODOS,
                             BASES=importador.BASES, PARAMETROS_TEXTO=db.PARAMETROS_TEXTO,
                             empresa_curta=config.NOME_EMPRESA.split()[0].title(), **GLOBAIS)


class Redirecionar(Exception):
    def __init__(self, url: str):
        self.url = url


@app.exception_handler(Redirecionar)
async def _redirecionar(_request: Request, exc: Redirecionar):
    return RedirectResponse(exc.url, status_code=303)


@app.exception_handler(HTTPException)
async def _erro_http(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"erro": exc.detail}, status_code=exc.status_code)
    return templates.TemplateResponse(request, "erro.html", {"status": exc.status_code, "detalhe": exc.detail},
                                      status_code=exc.status_code)


# ------------------------------------------------------------------ sessão / contexto
def flash(request: Request, texto: str, tipo: str = "ok") -> None:
    request.session.setdefault("flash", []).append({"texto": texto, "tipo": tipo})


def usuario_logado(request: Request, conn: sqlite3.Connection = Depends(db.get_db)) -> auth.Usuario:
    uid = request.session.get("uid")
    usuario = auth.carregar_usuario(conn, uid) if uid else None
    if usuario:
        versao = conn.execute("SELECT substr(senha_hash, -12) FROM usuarios WHERE id = ?", (uid,)).fetchone()[0]
        if versao != request.session.get("sv"):
            usuario = None
    if not usuario:
        request.session.clear()
        raise Redirecionar(f"/login?proximo={request.url.path}")
    if usuario.trocar_senha and request.url.path != "/trocar-senha":
        raise Redirecionar("/trocar-senha")
    return usuario


def somente_admin(usuario: auth.Usuario = Depends(usuario_logado)) -> auth.Usuario:
    if not usuario.is_admin:
        raise HTTPException(403, "Área restrita ao administrador.")
    return usuario


def resolver_visao(request: Request, conn: sqlite3.Connection, usuario: auth.Usuario,
                   mes: str | None, escopo: str | None) -> tuple[str, esc_mod.Escopo, esc_mod.Escopo]:
    """Mês e escopo da tela. O escopo pedido nunca passa do escopo do login (RLS)."""
    base = esc_mod.escopo_base(usuario)
    if not esc_mod.existe(conn, base):
        # Usuário com filtro que não bate com a hierarquia: bloqueia tudo, inclusive as telas da empresa.
        if base == esc_mod.ESCOPO_VAZIO:
            motivo = f"o perfil {usuario.perfil} está sem código de hierarquia"
        else:
            motivo = f"o código {base.codigo} ({base.nivel}) não existe na base de hierarquia"
        raise HTTPException(403, f"Seu usuário tem filtro por hierarquia, mas {motivo}. Nenhum dado é "
                                 "mostrado até o administrador corrigir o cadastro em Admin → Usuários.")
    meses = ind.meses_disponiveis(conn)
    mes = mes or request.session.get("mes")
    if not mes or (meses and mes not in meses):
        mes = ind.mes_padrao(conn)

    pedido = esc_mod.Escopo.parse(escopo)
    if escopo and pedido is None:
        raise HTTPException(400, "Visão inválida.")
    if pedido is not None and not esc_mod.permitido(conn, base, pedido):
        raise HTTPException(403, "Você não tem acesso a essa visão da hierarquia.")
    if pedido is None:
        pedido = esc_mod.Escopo.parse(request.session.get("escopo"))
        if pedido is None or not esc_mod.permitido(conn, base, pedido):
            pedido = base
    request.session["mes"] = mes
    request.session["escopo"] = pedido.chave
    return mes, pedido, base


def contexto_base(request: Request, conn: sqlite3.Connection, usuario: auth.Usuario, **extra) -> dict:
    flashes = request.session.pop("flash", [])
    return {"usuario": usuario, "csrf": auth.csrf_token(request), "flashes": flashes,
            "paginas": [p for p in PAGINAS if p.menu], **extra}


def montar_pagina(conn, pagina, mes, esc) -> dict:
    if pagina.precisa_gerente and esc.nivel != "gerente":
        gerentes = esc_mod.gerentes(conn, esc)
        return {"selecionar_gerente": True, "gerentes": gerentes}
    dados = pagina.montar(conn, mes, esc)
    dados["selecionar_gerente"] = False
    return dados


# ------------------------------------------------------------------ login
@app.get("/login", response_class=HTMLResponse)
def tela_login(request: Request, proximo: str = "/"):
    return templates.TemplateResponse(request, "login.html", {"csrf": auth.csrf_token(request), "proximo": proximo,
                                                              "erro": None})


@app.post("/login", response_class=HTMLResponse)
def fazer_login(request: Request, login: str = Form(...), senha: str = Form(...), csrf: str = Form(""),
                proximo: str = Form("/"), conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    chave = f"{login.lower()}|{request.client.host if request.client else ''}"
    erro = None
    if auth.login_bloqueado(chave):
        erro = "Muitas tentativas. Aguarde 5 minutos e tente de novo."
    else:
        usuario = auth.autenticar(conn, login, senha)
        if usuario:
            auth.limpar_falhas(chave)
            request.session.clear()
            request.session["uid"] = usuario.id
            request.session["sv"] = conn.execute("SELECT substr(senha_hash, -12) FROM usuarios WHERE id = ?",
                                                  (usuario.id,)).fetchone()[0]
            destino = proximo if proximo.startswith("/") and not proximo.startswith("//") else "/"
            return RedirectResponse(destino, status_code=303)
        auth.registrar_falha(chave)
        erro = "Login ou senha inválidos."
    return templates.TemplateResponse(request, "login.html", {"csrf": auth.csrf_token(request), "proximo": proximo,
                                                              "erro": erro}, status_code=401)


@app.get("/sair")
def sair(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/trocar-senha", response_class=HTMLResponse)
def tela_trocar_senha(request: Request, usuario: auth.Usuario = Depends(usuario_logado),
                      conn: sqlite3.Connection = Depends(db.get_db)):
    return templates.TemplateResponse(request, "trocar_senha.html", contexto_base(request, conn, usuario, erro=None))


@app.post("/trocar-senha", response_class=HTMLResponse)
def trocar_senha(request: Request, atual: str = Form(...), nova: str = Form(...), confirmar: str = Form(...),
                 csrf: str = Form(""), usuario: auth.Usuario = Depends(usuario_logado),
                 conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    row = conn.execute("SELECT senha_hash FROM usuarios WHERE id = ?", (usuario.id,)).fetchone()
    erro = None
    if not auth.conferir_senha(atual, row["senha_hash"]):
        erro = "Senha atual incorreta."
    elif nova != confirmar:
        erro = "A confirmação não bate com a nova senha."
    elif nova == atual:
        erro = "A nova senha precisa ser diferente da atual."
    else:
        erro = auth.validar_forca_senha(nova)
    if erro:
        return templates.TemplateResponse(request, "trocar_senha.html",
                                          contexto_base(request, conn, usuario, erro=erro), status_code=400)
    novo_hash = auth.gerar_hash(nova)
    conn.execute("UPDATE usuarios SET senha_hash = ?, trocar_senha = 0 WHERE id = ?", (novo_hash, usuario.id))
    conn.commit()
    request.session["sv"] = novo_hash[-12:]
    flash(request, "Senha alterada.")
    return RedirectResponse("/", status_code=303)


# ------------------------------------------------------------------ telas
@app.get("/")
def inicio(usuario: auth.Usuario = Depends(usuario_logado)):
    return RedirectResponse("/tela/p04" if usuario.ve_tudo else "/tela/p12", status_code=303)


@app.get("/tela/{pid}", response_class=HTMLResponse)
def tela(request: Request, pid: str, mes: str | None = None, escopo: str | None = None,
         usuario: auth.Usuario = Depends(usuario_logado), conn: sqlite3.Connection = Depends(db.get_db)):
    pagina = POR_ID.get(pid)
    if not pagina:
        raise HTTPException(404, "Tela não encontrada.")
    mes, esc, base = resolver_visao(request, conn, usuario, mes, escopo)
    esc_tela = ind.EMPRESA if pagina.grupo == "empresa" else esc
    ctx = contexto_base(
        request, conn, usuario, pagina=pagina, mes=mes, mes_texto=ind.mes_texto(mes), escopo=esc,
        meses=ind.meses_disponiveis(conn) or [mes], opcoes=esc_mod.opcoes(conn, base),
        d=montar_pagina(conn, pagina, mes, esc_tela), modo="tela", esc_tela=esc_tela,
    )
    return templates.TemplateResponse(request, "tela.html", ctx)


@app.get("/apresentacao", response_class=HTMLResponse)
def apresentacao(request: Request, n: int = 0, mes: str | None = None, escopo: str | None = None,
                 empresa: int = 1, usuario: auth.Usuario = Depends(usuario_logado),
                 conn: sqlite3.Connection = Depends(db.get_db)):
    mes, esc, _ = resolver_visao(request, conn, usuario, mes, escopo)
    slides = roteiro(conn, esc, incluir_empresa=bool(empresa))
    n = max(0, min(n, len(slides) - 1))
    pagina, esc_slide = slides[n]
    ctx = contexto_base(
        request, conn, usuario, pagina=pagina, mes=mes, mes_texto=ind.mes_texto(mes), escopo=esc,
        d=montar_pagina(conn, pagina, mes, esc_slide), modo="slide", n=n, total=len(slides),
        empresa=empresa, esc_tela=esc_slide,
    )
    return templates.TemplateResponse(request, "apresentacao.html", ctx)


@app.get("/apresentacao/completa", response_class=HTMLResponse)
def apresentacao_completa(request: Request, mes: str | None = None, escopo: str | None = None, empresa: int = 1,
                          usuario: auth.Usuario = Depends(usuario_logado),
                          conn: sqlite3.Connection = Depends(db.get_db)):
    """Todos os slides em sequência, pronto para Ctrl+P → Salvar como PDF (substitui o Canva)."""
    mes, esc, _ = resolver_visao(request, conn, usuario, mes, escopo)
    slides = [{"pagina": p, "d": montar_pagina(conn, p, mes, e), "esc_tela": e}
              for p, e in roteiro(conn, esc, incluir_empresa=bool(empresa))]
    ctx = contexto_base(request, conn, usuario, slides=slides, mes=mes, mes_texto=ind.mes_texto(mes),
                        escopo=esc, modo="slide")
    return templates.TemplateResponse(request, "apresentacao_completa.html", ctx)


# ------------------------------------------------------------------ admin: metas digitadas
CAMPOS_EXPECTATIVA = [
    ("EXP_PRODUCAO_GERENTES", "Produção total dos gerentes (R$)"),
    ("EXP_PRODUCAO_POR_GERENTE", "Produção por gerente (R$)"),
    ("EXP_GERENTES_ACIMA_CORTE", "Gerentes acima do corte (em branco = \"Todos\")"),
    ("EXP_CADASTROS_POR_GERENTE", "Cadastros por gerente"),
    ("EXP_ATIVOS_POR_GERENTE", "Ativos por gerente"),
    ("EXP_PRODUZINDO_POR_GERENTE", "Produzindo por gerente"),
]
CODIGOS_EXPECTATIVA = {c for c, _ in CAMPOS_EXPECTATIVA}


def _texto_numero(valor: float | None) -> str:
    """Número no formato BR para o campo do formulário (120.000.000 / 12,5)."""
    if valor is None:
        return ""
    s = f"{valor:,.4f}".rstrip("0").rstrip(".")
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _metas_do_mes(conn: sqlite3.Connection, mes: str) -> dict[str, str]:
    """Valores do mês já como texto do formulário. Share fica em % (0,05 → 5)."""
    saida = {}
    for r in conn.execute("SELECT indicador, chave, valor FROM metas WHERE mes = ?", (mes,)):
        if r["indicador"] == "META_SHARE":
            saida[f"META_SHARE:{r['chave']}"] = _texto_numero(r["valor"] * 100)
        elif r["indicador"] in CODIGOS_EXPECTATIVA and r["chave"] == "ALCIF":
            saida[r["indicador"]] = _texto_numero(r["valor"])
    return saida


@app.get("/admin/metas", response_class=HTMLResponse)
def admin_metas(request: Request, mes: str | None = None, usuario: auth.Usuario = Depends(somente_admin),
                conn: sqlite3.Connection = Depends(db.get_db)):
    meses = ind.meses_disponiveis(conn)
    mes = importador.parse_mes(mes) if mes else None
    mes = mes or ind.mes_padrao(conn)
    valores, origem = _metas_do_mes(conn, mes), None
    if not valores:
        anterior = conn.execute("SELECT MAX(mes) FROM metas WHERE mes < ?", (mes,)).fetchone()[0]
        if anterior:
            valores, origem = _metas_do_mes(conn, anterior), anterior
    ctx = contexto_base(request, conn, usuario, mes=mes, meses=sorted(set(meses) | {mes}, reverse=True),
                        campos=CAMPOS_EXPECTATIVA, valores=valores, origem=origem,
                        ufs=esc_mod.ufs(conn, esc_mod.Escopo()),
                        meta_padrao=_texto_numero(db.parametro_float(conn, "meta_share_padrao", 0.05) * 100))
    return templates.TemplateResponse(request, "admin/metas.html", ctx)


@app.post("/admin/metas")
async def salvar_metas(request: Request, usuario: auth.Usuario = Depends(somente_admin)):
    form = await request.form()
    auth.conferir_csrf(request, form.get("csrf"))
    mes = importador.parse_mes(form.get("mes"))
    if not mes:
        raise HTTPException(400, "Mês inválido.")
    linhas, erros = [], []
    for campo, texto in form.items():
        if campo in CODIGOS_EXPECTATIVA:
            indicador, chave, escala = campo, "ALCIF", 1.0
        elif campo.startswith("META_SHARE:"):
            chave = campo.split(":", 1)[1]
            if chave != "ALCIF" and importador.parse_uf(chave) != chave:
                continue
            indicador, escala = "META_SHARE", 0.01
        else:
            continue
        try:
            valor = importador.parse_numero(texto)
        except ValueError:
            erros.append(f"{campo}: \"{texto}\"")
            continue
        linhas.append((indicador, chave, None if valor is None else valor * escala))
    if erros:
        flash(request, "Nada foi salvo. Número inválido em " + ", ".join(erros) + ".", "erro")
        return RedirectResponse(f"/admin/metas?mes={mes}", status_code=303)
    with db.conexao() as conn:
        for indicador, chave, valor in linhas:
            if valor is None:
                conn.execute("DELETE FROM metas WHERE mes = ? AND indicador = ? AND chave = ?", (mes, indicador, chave))
            else:
                conn.execute("INSERT OR REPLACE INTO metas (mes, indicador, chave, valor) VALUES (?, ?, ?, ?)",
                             (mes, indicador, chave, valor))
    flash(request, f"Metas de {ind.mes_texto(mes)} salvas.")
    return RedirectResponse(f"/admin/metas?mes={mes}", status_code=303)


# ------------------------------------------------------------------ admin: mapa de telas
@app.get("/admin/telas", response_class=HTMLResponse)
def admin_telas(request: Request, usuario: auth.Usuario = Depends(somente_admin),
                conn: sqlite3.Connection = Depends(db.get_db)):
    ctx = contexto_base(request, conn, usuario, catalogo=CATALOGO, perfis=PERFIS_FILTRO)
    return templates.TemplateResponse(request, "admin/telas.html", ctx)


# ------------------------------------------------------------------ admin: usuários
@app.get("/admin/usuarios", response_class=HTMLResponse)
def admin_usuarios(request: Request, usuario: auth.Usuario = Depends(somente_admin),
                   conn: sqlite3.Connection = Depends(db.get_db)):
    usuarios = conn.execute("SELECT * FROM usuarios ORDER BY ativo DESC, perfil, nome").fetchall()
    codigos = {
        "superintendente": conn.execute("SELECT DISTINCT cod_superintendente AS c, nome_superintendente AS n "
                                        "FROM hierarquia ORDER BY 2").fetchall(),
        "regional": conn.execute("SELECT DISTINCT cod_regional AS c, nome_regional AS n FROM hierarquia "
                                 "ORDER BY 2").fetchall(),
        "gerente": conn.execute("SELECT cod_gerente AS c, nome_gerente AS n FROM hierarquia ORDER BY 2").fetchall(),
    }
    nomes = {f"{nivel}:{r['c']}": r["n"] for nivel, rows in codigos.items() for r in rows}
    return templates.TemplateResponse(request, "admin/usuarios.html", contexto_base(
        request, conn, usuario, usuarios=usuarios, codigos=codigos, nomes=nomes))


def _validar_usuario(conn, perfil: str, codigo: str | None) -> str | None:
    if perfil not in auth.PERFIS:
        raise HTTPException(400, "Perfil inválido.")
    if perfil in auth.PERFIS_HIERARQUIA:
        if not codigo:
            raise HTTPException(400, "Perfis de hierarquia precisam do código na base de hierarquia.")
        campo = esc_mod.CAMPO_NIVEL[perfil]
        if not conn.execute(f"SELECT 1 FROM hierarquia WHERE {campo} = ? LIMIT 1", (codigo,)).fetchone():
            raise HTTPException(400, f"Código {codigo} não existe como {auth.PERFIS[perfil]} na hierarquia.")
        return codigo
    return None


@app.post("/admin/usuarios")
def criar_usuario(request: Request, login: str = Form(...), nome: str = Form(...), perfil: str = Form(...),
                  codigo: str = Form(""), csrf: str = Form(""), usuario: auth.Usuario = Depends(somente_admin),
                  conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    login = login.strip().lower()
    if not login or " " in login:
        raise HTTPException(400, "Login inválido (sem espaços).")
    if conn.execute("SELECT 1 FROM usuarios WHERE login = ?", (login,)).fetchone():
        raise HTTPException(400, f"Já existe o login {login}.")
    codigo_ok = _validar_usuario(conn, perfil, codigo.strip() or None)
    senha = auth.senha_temporaria()
    conn.execute("INSERT INTO usuarios (login, nome, senha_hash, perfil, codigo_hierarquia) VALUES (?, ?, ?, ?, ?)",
                 (login, nome.strip(), auth.gerar_hash(senha), perfil, codigo_ok))
    conn.commit()
    flash(request, f"Usuário {login} criado. Senha temporária: {senha} (troca obrigatória no 1º acesso).")
    return RedirectResponse("/admin/usuarios", status_code=303)


@app.post("/admin/usuarios/{uid}")
def editar_usuario(request: Request, uid: int, nome: str = Form(...), perfil: str = Form(...),
                   codigo: str = Form(""), ativo: str = Form("0"), csrf: str = Form(""),
                   usuario: auth.Usuario = Depends(somente_admin), conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    if uid == usuario.id and (perfil != "admin" or ativo != "1"):
        raise HTTPException(400, "Você não pode tirar seu próprio acesso de administrador.")
    codigo_ok = _validar_usuario(conn, perfil, codigo.strip() or None)
    conn.execute("UPDATE usuarios SET nome = ?, perfil = ?, codigo_hierarquia = ?, ativo = ? WHERE id = ?",
                 (nome.strip(), perfil, codigo_ok, 1 if ativo == "1" else 0, uid))
    conn.commit()
    flash(request, "Usuário atualizado.")
    return RedirectResponse("/admin/usuarios", status_code=303)


@app.post("/admin/usuarios/{uid}/senha")
def resetar_senha(request: Request, uid: int, csrf: str = Form(""), usuario: auth.Usuario = Depends(somente_admin),
                  conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    row = conn.execute("SELECT login FROM usuarios WHERE id = ?", (uid,)).fetchone()
    if not row:
        raise HTTPException(404, "Usuário não encontrado.")
    senha = auth.senha_temporaria()
    conn.execute("UPDATE usuarios SET senha_hash = ?, trocar_senha = 1 WHERE id = ?", (auth.gerar_hash(senha), uid))
    conn.commit()
    flash(request, f"Nova senha temporária de {row['login']}: {senha}")
    return RedirectResponse("/admin/usuarios", status_code=303)


# ------------------------------------------------------------------ admin: importação
@app.get("/admin/importar", response_class=HTMLResponse)
def admin_importar(request: Request, usuario: auth.Usuario = Depends(somente_admin),
                   conn: sqlite3.Connection = Depends(db.get_db)):
    contagens = {}
    for nome, base in importador.BASES.items():
        sql = f"SELECT COUNT(*) AS n{', MIN(mes) AS ini, MAX(mes) AS fim' if base.tem_mes else ''} FROM {base.tabela}"
        contagens[nome] = dict(conn.execute(sql).fetchone())
    historico = conn.execute("SELECT * FROM importacoes ORDER BY id DESC LIMIT 30").fetchall()
    resultado = request.session.pop("resultado_import", None)
    return templates.TemplateResponse(request, "admin/importar.html", contexto_base(
        request, conn, usuario, contagens=contagens, historico=historico, resultado=resultado,
        api_ligada=bool(config.API_TOKEN)))


@app.post("/admin/importar")
def importar_tela(request: Request, base: str = Form(...), modo: str = Form(""), arquivo: UploadFile = File(...),
                  csrf: str = Form(""), usuario: auth.Usuario = Depends(somente_admin),
                  conn: sqlite3.Connection = Depends(db.get_db)):
    auth.conferir_csrf(request, csrf)
    conteudo = arquivo.file.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(conteudo) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Arquivo acima de {config.MAX_UPLOAD_MB} MB.")
    try:
        df = importador.ler_arquivo(conteudo, arquivo.filename or "", base)
        r = importador.importar(conn, base, df, modo or None, arquivo.filename or "", usuario.login, "tela")
        conn.commit()
        request.session["resultado_import"] = {"ok": True, "base": base, "linhas": r.linhas, "meses": r.meses,
                                               "avisos": r.avisos, "removidas": r.removidas, "modo": r.modo}
    except importador.ErroImportacao as e:
        conn.commit()  # mantém o registro do erro no histórico
        request.session["resultado_import"] = {"ok": False, "base": base, "erros": e.mensagens}
    except Exception as e:  # arquivo corrompido, planilha protegida etc.
        conn.rollback()
        request.session["resultado_import"] = {"ok": False, "base": base, "erros": [f"Não consegui ler o arquivo: {e}"]}
    return RedirectResponse("/admin/importar", status_code=303)


@app.get("/admin/modelo/{base}.csv")
def baixar_modelo(base: str, usuario: auth.Usuario = Depends(somente_admin)):
    if base not in importador.BASES:
        raise HTTPException(404, "Base não encontrada.")
    return Response(importador.modelo_csv(base).encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="modelo_{base}.csv"'})


@app.get("/admin/conferencia", response_class=HTMLResponse)
def conferencia(request: Request, usuario: auth.Usuario = Depends(somente_admin),
                conn: sqlite3.Connection = Depends(db.get_db)):
    por_mes = conn.execute(
        """SELECT m.mes,
                  (SELECT COUNT(*) FROM producao WHERE mes = m.mes) AS linhas_prod,
                  (SELECT SUM(vlr_producao) FROM producao WHERE mes = m.mes) AS producao,
                  (SELECT SUM(vlr_receita) FROM producao WHERE mes = m.mes) AS receita,
                  (SELECT SUM(vlr_resultado) FROM producao WHERE mes = m.mes) AS resultado,
                  (SELECT SUM(flag_ativo) FROM parceiros_mes WHERE mes = m.mes) AS ativos,
                  (SELECT SUM(flag_produzindo) FROM parceiros_mes WHERE mes = m.mes) AS produzindo,
                  (SELECT SUM(vlr_mercado) FROM mercado_inss WHERE mes = m.mes) AS mercado
           FROM (SELECT mes FROM producao UNION SELECT mes FROM parceiros_mes UNION SELECT mes FROM mercado_inss) m
           ORDER BY m.mes DESC LIMIT 24""").fetchall()
    mes = ind.mes_padrao(conn)
    por_sup = conn.execute(
        """SELECT COALESCE(h.nome_superintendente, '(fora da hierarquia)') AS sup,
                  COALESCE(h.nome_regional, '—') AS reg, COUNT(DISTINCT p.cod_gerente) AS gerentes,
                  SUM(p.vlr_producao) AS producao
           FROM producao p LEFT JOIN hierarquia h ON h.cod_gerente = p.cod_gerente
           WHERE p.mes = ? GROUP BY 1, 2 ORDER BY 1, 2""", (mes,)).fetchall()
    return templates.TemplateResponse(request, "admin/conferencia.html", contexto_base(
        request, conn, usuario, por_mes=por_mes, por_sup=por_sup, mes=mes,
        avisos=importador.avisos_consistencia(conn)))


@app.get("/admin/parametros", response_class=HTMLResponse)
def admin_parametros(request: Request, usuario: auth.Usuario = Depends(somente_admin),
                     conn: sqlite3.Connection = Depends(db.get_db)):
    params = conn.execute("SELECT * FROM parametros ORDER BY chave").fetchall()
    return templates.TemplateResponse(request, "admin/parametros.html",
                                      contexto_base(request, conn, usuario, params=params))


@app.post("/admin/parametros")
async def salvar_parametros(request: Request, usuario: auth.Usuario = Depends(somente_admin)):
    form = await request.form()
    auth.conferir_csrf(request, form.get("csrf"))
    with db.conexao() as conn:
        for chave in [r["chave"] for r in conn.execute("SELECT chave FROM parametros")]:
            if chave in form:
                valor = str(form[chave]).strip()
                if chave not in db.PARAMETROS_TEXTO and chave not in db.PARAMETROS_LISTA:
                    valor = valor.replace(",", ".")
                conn.execute("UPDATE parametros SET valor = ? WHERE chave = ?", (valor, chave))
    flash(request, "Parâmetros salvos.")
    return RedirectResponse("/admin/parametros", status_code=303)


# ------------------------------------------------------------------ API (rotina Python / n8n)
def conferir_token(request: Request) -> None:
    if not config.API_TOKEN:
        raise HTTPException(503, "API de importação desligada: defina APLUS_API_TOKEN no servidor.")
    enviado = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(enviado, config.API_TOKEN):
        raise HTTPException(401, "Token inválido.")


@app.get("/api/saude")
def saude():
    return {"ok": True}


@app.post("/api/importar/{base}")
async def api_importar(request: Request, base: str, modo: str | None = None, arquivo: UploadFile | None = File(None)):
    """Envia uma base por API.

    - multipart com campo `arquivo` (CSV/XLSX), ou
    - corpo JSON com lista de registros: [{"mes": "2026-09", "cod_gerente": "G001", ...}, ...]
    """
    conferir_token(request)
    if base not in importador.BASES:
        raise HTTPException(404, "Base não encontrada.")
    if arquivo is not None:
        conteudo = await arquivo.read()
        nome = arquivo.filename or ""
    else:
        conteudo = await request.body()
        nome = "api.json"
    if len(conteudo) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, "Arquivo grande demais.")
    conn = db.conectar()
    try:
        df = importador.ler_arquivo(conteudo, nome, base)
        r = importador.importar(conn, base, df, modo, nome, "api", "api")
        conn.commit()
    except importador.ErroImportacao as e:
        conn.commit()  # grava o erro no histórico; os dados não foram alterados
        return JSONResponse({"ok": False, "erros": e.mensagens}, status_code=422)
    except Exception as e:
        conn.rollback()
        return JSONResponse({"ok": False, "erros": [f"Não consegui ler o arquivo: {e}"]}, status_code=422)
    finally:
        conn.close()
    return {"ok": True, "base": base, "modo": r.modo, "linhas": r.linhas, "meses": r.meses,
            "removidas": r.removidas, "avisos": r.avisos}


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /\n"


if config.NA_VERCEL:
    # O Vercel nem sempre dispara o lifespan do ASGI: prepara o banco já na importação da função.
    preparar()
