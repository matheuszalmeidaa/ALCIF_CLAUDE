"""Configuração do sistema A+ Performance.

Tudo vem de variáveis de ambiente para facilitar subir em servidor, Docker ou máquina local.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("APLUS_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("APLUS_DB", DATA_DIR / "aplus.db"))

# Chave de assinatura do cookie de sessão. Se não vier por variável, gera uma e guarda em disco
# para não derrubar a sessão de todo mundo a cada reinício.
_secret_file = DATA_DIR / ".secret_key"
SECRET_KEY = os.getenv("APLUS_SECRET_KEY")
if not SECRET_KEY:
    if _secret_file.exists():
        SECRET_KEY = _secret_file.read_text().strip()
    else:
        SECRET_KEY = secrets.token_urlsafe(48)
        _secret_file.write_text(SECRET_KEY)
        try:
            _secret_file.chmod(0o600)
        except OSError:
            pass

# Token da API de importação (rotina Python / n8n). Sem token configurado, a API fica desligada.
API_TOKEN = os.getenv("APLUS_API_TOKEN", "")

# Senha inicial do admin no primeiro start. Se vazia, uma senha aleatória é gerada e impressa no console.
ADMIN_LOGIN = os.getenv("APLUS_ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.getenv("APLUS_ADMIN_PASSWORD", "")

# Em produção (HTTPS) deixe 1 para o cookie só trafegar em conexão segura.
COOKIE_SECURE = os.getenv("APLUS_COOKIE_SECURE", "0") == "1"
SESSION_MAX_AGE = int(os.getenv("APLUS_SESSION_HORAS", "12")) * 3600

# Limite de upload (MB)
MAX_UPLOAD_MB = int(os.getenv("APLUS_MAX_UPLOAD_MB", "200"))

NOME_EMPRESA = os.getenv("APLUS_NOME_EMPRESA", "ALCIF MAIS")
