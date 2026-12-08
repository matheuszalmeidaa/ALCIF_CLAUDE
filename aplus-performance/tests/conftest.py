import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

_TMP = tempfile.mkdtemp(prefix="aplus_teste_")
os.environ["APLUS_DATA_DIR"] = _TMP
os.environ["APLUS_ADMIN_PASSWORD"] = "Admin@1234"
os.environ["APLUS_API_TOKEN"] = "token-de-teste"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app import db, importador  # noqa: E402
from app.main import app  # noqa: E402
from scripts import carregar_exemplo  # noqa: E402


@pytest.fixture(scope="session")
def bases():
    db.inicializar()
    dados = carregar_exemplo.gerar(seed=11)
    with db.conexao() as conn:
        for nome in ["hierarquia", "municipios", "bancos", "produtos", "parceiros_mes", "producao",
                     "mercado_inss", "metas"]:
            importador.importar(conn, nome, dados[nome].astype(str), "substituir_tudo", nome, "teste", "teste")
        carregar_exemplo.criar_usuarios_demo(conn, dados["hierarquia"])
    return dados


@pytest.fixture(scope="session")
def conn(bases):
    c = db.conectar()
    yield c
    c.close()


def _login(client, login, senha):
    r = client.get("/login")
    token = re.search(r'name="csrf" value="([^"]+)"', r.text)[1]
    return client.post("/login", data={"login": login, "senha": senha, "csrf": token, "proximo": "/"},
                       follow_redirects=False)


@pytest.fixture()
def cliente(bases):
    def fabrica(login=None, senha=carregar_exemplo.SENHA_DEMO):
        c = TestClient(app)
        c.__enter__()
        if login:
            r = _login(c, login, senha)
            assert r.status_code == 303, r.text[:500]
        return c
    return fabrica


@pytest.fixture()
def login():
    return _login
