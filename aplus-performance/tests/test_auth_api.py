import io
import json
import re

import pandas as pd


def test_senha_errada(cliente, login):
    c = cliente()
    assert login(c, "admin", "errada").status_code == 401


def test_post_sem_csrf_e_recusado(cliente):
    c = cliente()
    r = c.post("/login", data={"login": "admin", "senha": "Admin@1234"}, follow_redirects=False)
    assert r.status_code == 400


def test_admin_cria_usuario_e_troca_senha_obrigatoria(cliente, login, conn):
    c = cliente("admin", "Admin@1234")
    tela = c.get("/admin/usuarios").text
    token = re.search(r'name="csrf" value="([^"]+)"', tela)[1]
    r = c.post("/admin/usuarios", data={"login": "novo.reg", "nome": "Novo Regional", "perfil": "regional",
                                       "codigo": "R03", "csrf": token}, follow_redirects=True)
    senha = re.search(r"Senha temporária: (\S+)", r.text)[1]
    n = cliente()
    assert login(n, "novo.reg", senha).status_code == 303
    r = n.get("/tela/p12", follow_redirects=False)
    assert r.headers["location"] == "/trocar-senha"
    # vínculo inválido é recusado
    r = c.post("/admin/usuarios", data={"login": "x.y", "nome": "X", "perfil": "regional", "codigo": "NAOEXISTE",
                                       "csrf": token})
    assert r.status_code == 400


def test_usuario_desativado_perde_a_sessao(cliente, conn):
    c = cliente("ger.g001")
    assert c.get("/tela/p14").status_code == 200
    conn.execute("UPDATE usuarios SET ativo = 0 WHERE login = 'ger.g001'")
    conn.commit()
    try:
        r = c.get("/tela/p14", follow_redirects=False)
        assert r.status_code == 303
    finally:
        conn.execute("UPDATE usuarios SET ativo = 1 WHERE login = 'ger.g001'")
        conn.commit()


def test_api_exige_token(cliente):
    c = cliente()
    assert c.post("/api/importar/metas", content=b"[]").status_code == 401


def test_api_importa_json(cliente, conn):
    c = cliente()
    registros = [{"mes": "2026-11", "indicador": "META_SHARE", "chave": "CE", "valor": "0,07"}]
    r = c.post("/api/importar/metas?modo=atualizar", content=json.dumps(registros).encode(),
               headers={"Authorization": "Bearer token-de-teste", "Content-Type": "application/json"})
    assert r.status_code == 200, r.text
    assert r.json()["linhas"] == 1
    assert conn.execute("SELECT valor FROM metas WHERE mes='2026-11' AND chave='CE'").fetchone()[0] == 0.07


def test_api_importa_csv_com_erro_devolve_422(cliente):
    c = cliente()
    csv = "mes;uf;banco;vlr_mercado\n2026-11;BAHIA;X;10\n".encode()
    r = c.post("/api/importar/mercado_inss", files={"arquivo": ("m.csv", csv, "text/csv")},
               headers={"Authorization": "Bearer token-de-teste"})
    assert r.status_code == 422 and r.json()["ok"] is False


def test_upload_pela_tela(cliente):
    c = cliente("admin", "Admin@1234")
    token = re.search(r'name="csrf" value="([^"]+)"', c.get("/admin/importar").text)[1]
    buf = io.BytesIO()
    pd.DataFrame([{"banco": "BANCO NOVO", "nome_exibicao": "Banco Novo", "alcif_opera": "S"}]).to_excel(buf, index=False)
    r = c.post("/admin/importar", data={"base": "bancos", "modo": "atualizar", "csrf": token},
               files={"arquivo": ("bancos.xlsx", buf.getvalue())}, follow_redirects=True)
    assert "1 linhas gravadas" in r.text
