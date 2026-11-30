"""Testes unitários das regras de cadastro e autenticação (RF01, RF02, RNF01)."""
import pytest
from werkzeug.security import check_password_hash

from app.models.usuario import Usuario
from app.services import auth_service
from app.services.erros import ErroDeNegocio


def test_cadastro_guarda_hash_e_nao_a_senha(app):
    usuario = auth_service.cadastrar_usuario("Maria Souza", "maria@exemplo.com", "senha-segura-123")
    assert usuario.id is not None
    assert usuario.senha_hash != "senha-segura-123"
    assert "senha-segura-123" not in usuario.senha_hash
    assert check_password_hash(usuario.senha_hash, "senha-segura-123")


def test_mesma_senha_gera_hashes_diferentes_por_causa_do_sal(app):
    a = auth_service.cadastrar_usuario("Ana", "ana@exemplo.com", "mesma-senha-123")
    b = auth_service.cadastrar_usuario("Beto", "beto@exemplo.com", "mesma-senha-123")
    assert a.senha_hash != b.senha_hash


def test_email_e_normalizado(app):
    usuario = auth_service.cadastrar_usuario("Maria", "  Maria@Exemplo.COM ", "senha-segura-123")
    assert usuario.email == "maria@exemplo.com"


def test_email_duplicado_e_recusado_sem_diferenciar_maiusculas(app):
    auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    with pytest.raises(ErroDeNegocio, match="Já existe uma conta"):
        auth_service.cadastrar_usuario("Outra", "MARIA@exemplo.com", "outra-senha-123")
    assert Usuario.query.count() == 1


@pytest.mark.parametrize(
    "nome, email, senha",
    [
        ("", "a@exemplo.com", "senha-segura-123"),
        ("A", "a@exemplo.com", "senha-segura-123"),
        ("N" * 101, "a@exemplo.com", "senha-segura-123"),
        ("Maria", "", "senha-segura-123"),
        ("Maria", "sem-arroba", "senha-segura-123"),
        ("Maria", "a" * 120 + "@exemplo.com", "senha-segura-123"),
        ("Maria", "a@exemplo.com", "curta"),
        ("Maria", "a@exemplo.com", "1234567"),
        ("Maria", "a@exemplo.com", "x" * 129),
        (None, None, None),
    ],
)
def test_dados_invalidos_sao_recusados_e_nada_e_gravado(app, nome, email, senha):
    with pytest.raises(ErroDeNegocio):
        auth_service.cadastrar_usuario(nome, email, senha)
    assert Usuario.query.count() == 0


def test_senha_com_exatamente_8_caracteres_e_aceita(app):
    assert auth_service.cadastrar_usuario("Maria", "a@exemplo.com", "12345678").id is not None


def test_autenticar_com_credenciais_corretas(app):
    criado = auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    assert auth_service.autenticar("maria@exemplo.com", "senha-segura-123").id == criado.id
    assert auth_service.autenticar("MARIA@exemplo.com ", "senha-segura-123").id == criado.id


def test_autenticar_recusa_senha_errada(app):
    auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    assert auth_service.autenticar("maria@exemplo.com", "senha-errada-123") is None


def test_autenticar_recusa_email_inexistente_e_entradas_vazias(app):
    assert auth_service.autenticar("ninguem@exemplo.com", "qualquer-senha-123") is None
    assert auth_service.autenticar("", "") is None
    assert auth_service.autenticar(None, None) is None


def test_corrida_de_cadastros_e_barrada_pelo_indice_unico(app, monkeypatch):
    """Simula duas requisições simultâneas: a checagem prévia não vê o e-mail,
    mas o índice único do banco impede o segundo cadastro."""
    auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    monkeypatch.setattr(auth_service, "buscar_por_email", lambda _email: None)
    with pytest.raises(ErroDeNegocio, match="Já existe uma conta"):
        auth_service.cadastrar_usuario("Maria 2", "maria@exemplo.com", "senha-segura-123")
    monkeypatch.undo()
    assert Usuario.query.count() == 1


def test_representacao_do_usuario_nao_expoe_dados_pessoais(app):
    usuario = auth_service.cadastrar_usuario("Maria", "maria@exemplo.com", "senha-segura-123")
    texto = repr(usuario)
    assert "maria@exemplo.com" not in texto
    assert "senha" not in texto
