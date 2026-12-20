from athena_app.progresso import XP_POR_MENSAGEM


def test_painel_vazio(logado):
    html = logado.get("/painel").get_data(as_text=True)
    assert "Olá, Ana!" in html
    assert "Sua jornada começa aqui" in html
    assert "0 / 50 XP" in html


def test_painel_reflete_mensagens_do_chat(logado, fake_openai):
    fake_openai()
    for _ in range(5):
        logado.post("/api/chat/ingles", json={"mensagem": "Hello"})

    html = logado.get("/painel").get_data(as_text=True)
    assert f"{5 * XP_POR_MENSAGEM} / 50 XP" in html
    assert "Meta batida!" in html
    assert "1 dia" in html
    assert "Conversa em inglês" in html
    assert "Sua jornada começa aqui" not in html


def test_salvar_preferencias(logado, consultar):
    resposta = logado.post("/painel/preferencias", data={"meta_diaria_xp": "100", "nivel": "avancado"})
    assert resposta.status_code == 302
    usuario = consultar("SELECT meta_diaria_xp, nivel FROM usuarios")[0]
    assert (usuario["meta_diaria_xp"], usuario["nivel"]) == (100, "avancado")

    html = logado.get("/painel").get_data(as_text=True)
    assert "0 / 100 XP" in html
    assert "Preferências salvas." in html


def test_preferencias_invalidas_sao_rejeitadas(logado, consultar):
    logado.post("/painel/preferencias", data={"meta_diaria_xp": "999", "nivel": "avancado"})
    logado.post("/painel/preferencias", data={"meta_diaria_xp": "abc", "nivel": "x"})
    usuario = consultar("SELECT meta_diaria_xp, nivel FROM usuarios")[0]
    assert (usuario["meta_diaria_xp"], usuario["nivel"]) == (50, "iniciante")


def test_navbar_mostra_usuario_logado(logado):
    html = logado.get("/").get_data(as_text=True)
    assert "Ir para o meu painel" in html
    assert ">Sair</button>" in html
