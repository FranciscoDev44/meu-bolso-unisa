"""Fixtures compartilhadas pelos testes. Cada teste usa um banco SQLite novo e isolado."""
import re

import pytest

from app import create_app
from app.extensions import db


def _criar_app(tmp_path, **sobrescritas):
    config = {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'teste.db'}"}
    config.update(sobrescritas)
    aplicacao = create_app("testing", config)

    # Os testes mantêm um contexto de aplicação aberto para consultar o banco. Sem este
    # envoltório, todas as requisições compartilhariam o mesmo `g` do Flask e o Flask-Login
    # "lembraria" o usuário de uma requisição para outra, misturando clientes diferentes.
    # No servidor real cada requisição tem o próprio contexto; aqui reproduzimos isso.
    wsgi_original = aplicacao.wsgi_app

    def wsgi_com_contexto_proprio(environ, start_response):
        with aplicacao.app_context():
            return wsgi_original(environ, start_response)

    aplicacao.wsgi_app = wsgi_com_contexto_proprio
    return aplicacao


@pytest.fixture
def app(tmp_path):
    aplicacao = _criar_app(tmp_path)
    with aplicacao.app_context():
        db.create_all()
        try:
            yield aplicacao
        finally:
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


@pytest.fixture
def app_csrf(tmp_path):
    """Aplicação com a proteção CSRF ligada, como em produção."""
    aplicacao = _criar_app(tmp_path, WTF_CSRF_ENABLED=True)
    with aplicacao.app_context():
        db.create_all()
        try:
            yield aplicacao
        finally:
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


DADOS_VALIDOS = {
    "nome": "Maria Souza",
    "email": "maria@exemplo.com",
    "senha": "senha-segura-123",
    "confirmar_senha": "senha-segura-123",
}


def cadastrar(client, **alteracoes):
    dados = {**DADOS_VALIDOS, **alteracoes}
    return client.post("/cadastro", data=dados)


def entrar(client, email="maria@exemplo.com", senha="senha-segura-123", **extras):
    return client.post("/entrar", data={"email": email, "senha": senha}, **extras)


def extrair_token_csrf(html):
    achado = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert achado, "token CSRF não encontrado na página"
    return achado.group(1)


# ---------- Apoio aos testes da etapa 2 (dois usuários) ----------

def criar_cliente_logado(app, email, nome="Usuário de Teste", senha="senha-segura-123"):
    """Cadastra um usuário pelo sistema, entra com ele e devolve o cliente já autenticado."""
    cliente = app.test_client()
    cliente.post("/cadastro", data={"nome": nome, "email": email, "senha": senha, "confirmar_senha": senha})
    cliente.post("/entrar", data={"email": email, "senha": senha})
    return cliente


def id_do_usuario(email):
    from app.models.usuario import Usuario
    return Usuario.query.filter_by(email=email).one().id


def id_da_categoria(email, nome):
    from app.models.categoria import Categoria
    return Categoria.query.filter_by(usuario_id=id_do_usuario(email), nome=nome).one().id


@pytest.fixture
def cliente_a(app):
    return criar_cliente_logado(app, "ana@exemplo.com", "Ana")


@pytest.fixture
def cliente_b(app, cliente_a):
    return criar_cliente_logado(app, "beto@exemplo.com", "Beto")
