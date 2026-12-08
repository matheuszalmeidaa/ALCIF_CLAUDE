"""Login, senhas, sessão e proteção CSRF."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request

PERFIS = {
    "admin": "Administrador",
    "admin_visualizador": "Admin visualizador",
    "superintendente": "Superintendente",
    "regional": "Regional",
    "gerente": "Gerente / Supervisor",
}
PERFIS_HIERARQUIA = ("superintendente", "regional", "gerente")

_ITERACOES = 260_000


def gerar_hash(senha: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), _ITERACOES)
    return f"pbkdf2_sha256${_ITERACOES}${salt}${dk.hex()}"


def conferir_senha(senha: str, senha_hash: str) -> bool:
    try:
        algoritmo, iteracoes, salt, esperado = senha_hash.split("$")
    except ValueError:
        return False
    if algoritmo != "pbkdf2_sha256":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), int(iteracoes))
    return hmac.compare_digest(dk.hex(), esperado)


def validar_forca_senha(senha: str) -> str | None:
    if len(senha) < 8:
        return "A senha precisa ter pelo menos 8 caracteres."
    if senha.isdigit() or senha.isalpha():
        return "Use letras e números na senha."
    return None


def hash_estavel(login: str, senha: str) -> str:
    """Hash com sal derivado da chave secreta: sai igual em todas as cópias do sistema.

    No Vercel várias cópias sobem ao mesmo tempo, cada uma com o próprio banco em /tmp. Com sal
    aleatório a sessão aberta numa cópia era derrubada na outra (a sessão guarda o fim do hash).
    """
    from . import config
    salt = hmac.new(config.SECRET_KEY.encode(), f"sal:{login}".encode(), hashlib.sha256).hexdigest()[:32]
    return gerar_hash(senha, salt)


def senha_temporaria() -> str:
    return secrets.token_urlsafe(8) + "1a"


@dataclass
class Usuario:
    id: int
    login: str
    nome: str
    perfil: str
    codigo_hierarquia: str | None
    trocar_senha: bool

    @property
    def is_admin(self) -> bool:
        return self.perfil == "admin"

    @property
    def ve_tudo(self) -> bool:
        return self.perfil in ("admin", "admin_visualizador")

    @property
    def perfil_nome(self) -> str:
        return PERFIS.get(self.perfil, self.perfil)


def carregar_usuario(conn: sqlite3.Connection, user_id: int) -> Usuario | None:
    row = conn.execute(
        "SELECT id, login, nome, perfil, codigo_hierarquia, trocar_senha FROM usuarios "
        "WHERE id = ? AND ativo = 1",
        (user_id,),
    ).fetchone()
    if not row:
        return None
    return Usuario(row["id"], row["login"], row["nome"], row["perfil"],
                   row["codigo_hierarquia"], bool(row["trocar_senha"]))


# ---- Trava simples contra força bruta (memória do processo) ----
_falhas: dict[str, list[float]] = {}
_MAX_FALHAS = 5
_JANELA = 300  # segundos


def login_bloqueado(chave: str) -> bool:
    agora = time.time()
    tentativas = [t for t in _falhas.get(chave, []) if agora - t < _JANELA]
    _falhas[chave] = tentativas
    return len(tentativas) >= _MAX_FALHAS


def registrar_falha(chave: str) -> None:
    _falhas.setdefault(chave, []).append(time.time())


def limpar_falhas(chave: str) -> None:
    _falhas.pop(chave, None)


def autenticar(conn: sqlite3.Connection, login: str, senha: str) -> Usuario | None:
    row = conn.execute(
        "SELECT id, senha_hash FROM usuarios WHERE login = ? AND ativo = 1", (login.strip(),)
    ).fetchone()
    if not row or not conferir_senha(senha, row["senha_hash"]):
        return None
    conn.execute("UPDATE usuarios SET ultimo_login = datetime('now','localtime') WHERE id = ?", (row["id"],))
    return carregar_usuario(conn, row["id"])


# ---- CSRF: token por sessão, conferido em todo POST de formulário ----
def csrf_token(request: Request) -> str:
    token = request.session.get("csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf"] = token
    return token


def conferir_csrf(request: Request, token: str | None) -> None:
    esperado = request.session.get("csrf")
    if not esperado or not token or not hmac.compare_digest(esperado, token):
        raise HTTPException(status_code=400, detail="Formulário expirado. Recarregue a página e tente de novo.")
