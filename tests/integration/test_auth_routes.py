"""Testes de integração de cadastro, login, logout e proteção de rotas (RF01 a RF03)."""
import sqlite3

import pytest

from app import create_app
from app.extensions import db
from app.models.usuario import Usuario
from app.services import auth_service
from tests.conftest import DADOS_VALIDOS, cadastrar, entrar, extrair_token_csrf


def _assert_sem_acesso(client):
    """Quem não está logado é mandado para a tela de login ao pedir uma página protegida."""
    resposta = client.get("/painel/")
    assert resposta.status_code == 302
    assert "/entrar" in resposta.headers["Location"]


# ---------- Páginas e cadastro (RF01) ----------

def test_paginas_publicas_abrem(client):
    assert client.get("/entrar").status_code == 200
    assert client.get("/cadastro").status_code == 200


def test_cadastro_valido_grava_usuario_e_redireciona_para_login(client):
    resposta = cadastrar(client)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/entrar")
    usuario = Usuario.query.one()
    assert usuario.email == "maria@exemplo.com"
    assert usuario.nome == "Maria Souza"


def test_cadastro_mostra_mensagem_de_sucesso_na_tela_de_login(client):
    resposta = client.post("/cadastro", data=DADOS_VALIDOS, follow_redirects=True)
    assert "Conta criada" in resposta.get_data(as_text=True)


def test_email_repetido_mostra_mensagem_clara(client):
    cadastrar(client)
    resposta = cadastrar(client, email="MARIA@exemplo.com")
    assert resposta.status_code == 200
    assert "Já existe uma conta com este e-mail." in resposta.get_data(as_text=True)
    assert Usuario.query.count() == 1


@pytest.mark.parametrize(
    "alteracao, mensagem",
    [
        ({"senha": "curta", "confirmar_senha": "curta"}, "A senha deve ter de 8 a 128 caracteres."),
        ({"confirmar_senha": "outra-senha-123"}, "As senhas não são iguais."),
        ({"email": "isso-nao-e-email"}, "Informe um e-mail válido"),
        ({"nome": ""}, "Informe seu nome."),
        ({"email": ""}, "Informe seu e-mail."),
    ],
)
def test_cadastro_invalido_mostra_erro_e_nao_grava(client, alteracao, mensagem):
    resposta = cadastrar(client, **alteracao)
    assert resposta.status_code == 200
    assert mensagem in resposta.get_data(as_text=True)
    assert Usuario.query.count() == 0


# ---------- Login e logout (RF02) ----------

def test_login_correto_leva_ao_painel_com_o_nome_do_usuario(client):
    cadastrar(client)
    resposta = entrar(client, follow_redirects=True)
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "Painel" in texto and "Maria Souza" in texto
    assert resposta.request.path == "/painel/"


def test_pagina_inicial_redireciona_para_o_painel(client):
    cadastrar(client)
    entrar(client)
    resposta = client.get("/")
    assert resposta.status_code == 302 and resposta.headers["Location"].endswith("/painel/")


def test_login_com_senha_errada_e_com_email_inexistente_dao_a_mesma_mensagem(client):
    cadastrar(client)
    senha_errada = entrar(client, senha="senha-errada-123")
    email_inexistente = entrar(client, email="ninguem@exemplo.com")
    for resposta in (senha_errada, email_inexistente):
        assert resposta.status_code == 200
        assert "E-mail ou senha incorretos." in resposta.get_data(as_text=True)
    _assert_sem_acesso(client)


def test_login_com_campos_vazios_mostra_orientacao(client):
    resposta = client.post("/entrar", data={"email": "", "senha": ""})
    texto = resposta.get_data(as_text=True)
    assert "Informe seu e-mail." in texto
    assert "Informe sua senha." in texto


def test_usuario_logado_e_redirecionado_ao_abrir_login_ou_cadastro(client):
    cadastrar(client)
    entrar(client)
    assert client.get("/entrar").status_code == 302
    assert client.get("/cadastro").status_code == 302


def test_logout_encerra_a_sessao(client):
    cadastrar(client)
    entrar(client)
    assert client.get("/painel/").status_code == 200
    assert client.post("/sair").status_code == 302
    assert client.get("/painel/").status_code == 302


def test_logout_nao_aceita_get(client):
    assert client.get("/sair").status_code == 405


# ---------- Proteção de rotas e redirecionamentos (RF02, RNF02) ----------

def test_rota_protegida_redireciona_visitante_para_login(client):
    resposta = client.get("/")
    assert resposta.status_code == 302
    assert "/entrar" in resposta.headers["Location"]


@pytest.mark.parametrize(
    "destino",
    ["https://site-malicioso.example/", "//site-malicioso.example", "/\\site-malicioso.example", "javascript:alert(1)"],
)
def test_login_ignora_redirecionamento_para_outro_site(client, destino):
    cadastrar(client)
    resposta = client.post("/entrar", query_string={"next": destino},
                           data={"email": "maria@exemplo.com", "senha": "senha-segura-123"})
    assert resposta.status_code == 302
    assert resposta.headers["Location"] == "/"


# ---------- Segurança (RNF01, RNF02) ----------

def test_nome_com_html_e_exibido_como_texto(client):
    cadastrar(client, nome="<script>alert(1)</script>")
    entrar(client)
    texto = client.get("/painel/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in texto
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in texto


def test_texto_de_injecao_de_sql_no_login_nao_autentica_nem_quebra_o_banco(client):
    cadastrar(client)
    resposta = entrar(client, email="' OR '1'='1", senha="' OR '1'='1")
    assert resposta.status_code == 200
    assert "E-mail ou senha incorretos." in resposta.get_data(as_text=True)
    _assert_sem_acesso(client)
    assert Usuario.query.count() == 1


def test_cookie_de_sessao_e_httponly_e_samesite(client):
    cadastrar(client)
    resposta = entrar(client)
    cookies = " ".join(resposta.headers.getlist("Set-Cookie"))
    assert "HttpOnly" in cookies
    assert "SameSite=Lax" in cookies


def test_senha_nao_fica_em_texto_puro_no_banco(app, client):
    cadastrar(client)
    caminho = app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "")
    conexao = sqlite3.connect(caminho)
    try:
        (senha_hash,) = conexao.execute("select senha_hash from usuarios").fetchone()
    finally:
        conexao.close()
    assert "senha-segura-123" not in senha_hash
    assert len(senha_hash) > 50


def test_post_sem_token_csrf_e_bloqueado(app_csrf):
    cliente = app_csrf.test_client()
    resposta = cliente.post("/cadastro", data=DADOS_VALIDOS)
    assert resposta.status_code == 400
    assert "Formulário expirado" in resposta.get_data(as_text=True)
    assert Usuario.query.count() == 0


def test_post_com_token_csrf_valido_e_aceito(app_csrf):
    cliente = app_csrf.test_client()
    token = extrair_token_csrf(cliente.get("/cadastro").get_data(as_text=True))
    resposta = cliente.post("/cadastro", data={**DADOS_VALIDOS, "csrf_token": token})
    assert resposta.status_code == 302
    assert Usuario.query.count() == 1


def test_logout_sem_token_csrf_e_bloqueado(app_csrf):
    cliente = app_csrf.test_client()
    assert cliente.post("/sair").status_code == 400


def test_pagina_inexistente_mostra_mensagem_amigavel(client):
    resposta = client.get("/nao-existe")
    assert resposta.status_code == 404
    assert "Página não encontrada" in resposta.get_data(as_text=True)


# ---------- Configuração e persistência (RNF03, RNF05) ----------

def test_producao_sem_chave_secreta_nao_inicia(tmp_path):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", {"SECRET_KEY": None,
                                  "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'p.db'}"})


def test_dados_persistem_apos_recriar_a_aplicacao(app):
    auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    db.session.remove()

    segunda_instancia = create_app("testing", {"SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"]})
    with segunda_instancia.app_context():
        assert auth_service.autenticar("maria@exemplo.com", "senha-segura-123") is not None
        db.session.remove()


def test_migracoes_criam_a_tabela_de_usuarios(tmp_path):
    from flask_migrate import upgrade

    aplicacao = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'migrado.db'}"})
    with aplicacao.app_context():
        upgrade(directory="migrations")
        db.session.remove()
    conexao = sqlite3.connect(tmp_path / "migrado.db")
    try:
        colunas = {linha[1] for linha in conexao.execute("pragma table_info(usuarios)")}
    finally:
        conexao.close()
    assert {"id", "nome", "email", "senha_hash", "criado_em"} <= colunas


# ---------- Casos complementares ----------

def test_login_respeita_destino_interno_valido(client):
    cadastrar(client)
    resposta = client.post("/entrar", query_string={"next": "/cadastro?x=1"},
                           data={"email": "maria@exemplo.com", "senha": "senha-segura-123"})
    assert resposta.status_code == 302
    assert resposta.headers["Location"] == "/cadastro?x=1"


def test_desenvolvimento_sem_chave_gera_chave_temporaria(tmp_path):
    aplicacao = create_app("development", {"SECRET_KEY": None,
                                           "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'd.db'}"})
    assert len(aplicacao.config["SECRET_KEY"]) >= 32


def test_erro_interno_mostra_mensagem_amigavel_sem_detalhes_tecnicos(tmp_path):
    aplicacao = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'e.db'}",
                                       "PROPAGATE_EXCEPTIONS": False})

    @aplicacao.route("/rota-que-falha")
    def rota_que_falha():
        raise RuntimeError("detalhe interno secreto")

    resposta = aplicacao.test_client().get("/rota-que-falha")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 500
    assert "Algo deu errado" in texto
    assert "detalhe interno secreto" not in texto
