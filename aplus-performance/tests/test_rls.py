"""O filtro por hierarquia não pode ser furado pela URL."""


def _gerentes(bases, regional):
    h = bases["hierarquia"]
    return h[h.cod_regional == regional]


def test_regional_ve_a_propria_regional(cliente):
    c = cliente("reg.nnordeste")
    assert c.get("/tela/p12").status_code == 200
    assert c.get("/tela/p12?escopo=regional:R02").status_code == 200


def test_regional_nao_ve_outra_regional(cliente, bases):
    c = cliente("reg.nnordeste")
    assert c.get("/tela/p12?escopo=regional:R01").status_code == 403
    assert c.get("/tela/p12?escopo=superintendente:S01").status_code == 403
    assert c.get("/tela/p12?escopo=empresa").status_code == 403
    outro = _gerentes(bases, "R01").iloc[0].cod_gerente
    assert c.get(f"/tela/p14?escopo=gerente:{outro}").status_code == 403
    proprio = _gerentes(bases, "R02").iloc[0].cod_gerente
    assert c.get(f"/tela/p14?escopo=gerente:{proprio}").status_code == 200


def test_apresentacao_do_regional_so_tem_a_equipe_dele(cliente, bases):
    c = cliente("reg.nnordeste")
    html = c.get("/apresentacao/completa?escopo=regional:R02").text.upper()
    for nome in _gerentes(bases, "R02").nome_gerente:
        assert nome.upper() in html
    for nome in bases["hierarquia"][bases["hierarquia"].cod_regional != "R02"].nome_gerente:
        assert nome.upper() not in html, nome


def test_gerente_so_ve_ele_mesmo(cliente, bases):
    c = cliente("ger.g001")
    assert c.get("/tela/p14").status_code == 200
    outro = bases["hierarquia"].iloc[1].cod_gerente
    assert c.get(f"/tela/p14?escopo=gerente:{outro}").status_code == 403
    assert c.get("/tela/p12?escopo=regional:R01").status_code == 403


def test_escopo_mal_formado(cliente):
    c = cliente("reg.nnordeste")
    assert c.get("/tela/p12?escopo=regional:R02' OR 1=1--").status_code == 403
    assert c.get("/tela/p12?escopo=xpto").status_code == 400


def test_superintendente_ve_regionais_dele(cliente):
    c = cliente("sup.nordeste")
    assert c.get("/tela/p12?escopo=regional:R01").status_code == 200
    assert c.get("/tela/p12?escopo=regional:R02").status_code == 200
    assert c.get("/tela/p12?escopo=regional:R03").status_code == 403
    assert c.get("/tela/p12?escopo=superintendente:S02").status_code == 403


def test_admin_visualizador_ve_tudo_mas_nao_administra(cliente):
    c = cliente("visualizador")
    assert c.get("/tela/p12?escopo=regional:R03").status_code == 200
    assert c.get("/tela/p12?escopo=empresa").status_code == 200
    assert c.get("/admin/importar").status_code == 403
    assert c.get("/admin/usuarios").status_code == 403


def test_telas_da_empresa_iguais_para_todos(cliente):
    """P04 (visão empresa) mostra o mesmo número para o regional e para o admin."""
    import re
    a = cliente("visualizador").get("/tela/p04").text
    r = cliente("reg.nnordeste").get("/tela/p04").text
    pega = lambda html: re.findall(r'class="rc-tit"><b>([^<]+)<', html)
    assert pega(a) and pega(a) == pega(r)


def test_sem_login_redireciona(cliente):
    c = cliente()
    r = c.get("/tela/p04", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def _criar_usuario(conn, login, perfil, codigo):
    from app import auth
    conn.execute("INSERT OR REPLACE INTO usuarios (login, nome, senha_hash, perfil, codigo_hierarquia, trocar_senha) "
                 "VALUES (?, ?, ?, ?, ?, 0)", (login, login, auth.gerar_hash("Senha@2026x"), perfil, codigo))
    conn.commit()


def test_filtro_com_codigo_inexistente_nao_mostra_nada(cliente, conn):
    _criar_usuario(conn, "reg.errado", "regional", "R99")
    c = cliente("reg.errado", "Senha@2026x")
    for url in ["/", "/tela/p04", "/tela/p12", "/apresentacao", "/apresentacao/completa",
                "/tela/p12?escopo=empresa", "/tela/p12?escopo=regional:R01"]:
        r = c.get(url)
        assert r.status_code == 403, url
        assert "R$" not in r.text, url


def test_filtro_sem_codigo_nao_mostra_nada(cliente, conn):
    _criar_usuario(conn, "ger.semcodigo", "gerente", None)
    c = cliente("ger.semcodigo", "Senha@2026x")
    r = c.get("/tela/p04")
    assert r.status_code == 403
    assert "sem código de hierarquia" in r.text


def test_mapa_de_telas_so_admin(cliente):
    assert cliente("visualizador").get("/admin/telas").status_code == 403
    r = cliente("admin", "Admin@1234").get("/admin/telas")
    assert r.status_code == 200 and "18, 20, 22" in r.text


def test_metas_digitadas_no_admin(cliente, conn):
    import re as _re
    c = cliente("admin", "Admin@1234")
    mes = conn.execute("SELECT MAX(mes) FROM producao").fetchone()[0]
    pagina = c.get(f"/admin/metas?mes={mes}")
    assert pagina.status_code == 200
    token = _re.search(r'name="csrf" value="([^"]+)"', pagina.text)[1]
    r = c.post("/admin/metas", data={"csrf": token, "mes": mes, "EXP_PRODUCAO_POR_GERENTE": "4.321.000",
                                     "META_SHARE:ALCIF": "6,5", "META_SHARE:BA": "12"}, follow_redirects=False)
    assert r.status_code == 303
    valores = {(i, ch): v for i, ch, v in conn.execute(
        "SELECT indicador, chave, valor FROM metas WHERE mes = ?", (mes,))}
    assert valores[("EXP_PRODUCAO_POR_GERENTE", "ALCIF")] == 4321000
    assert abs(valores[("META_SHARE", "ALCIF")] - 0.065) < 1e-9
    assert abs(valores[("META_SHARE", "BA")] - 0.12) < 1e-9
    assert "4.321.000" in c.get(f"/tela/p10?mes={mes}").text

    # número inválido: nada é salvo
    c.post("/admin/metas", data={"csrf": token, "mes": mes, "EXP_PRODUCAO_POR_GERENTE": "abc",
                                 "META_SHARE:BA": "20"})
    assert abs(conn.execute("SELECT valor FROM metas WHERE mes = ? AND indicador = 'META_SHARE' AND chave = 'BA'",
                            (mes,)).fetchone()[0] - 0.12) < 1e-9
    assert cliente("visualizador").get("/admin/metas").status_code == 403
