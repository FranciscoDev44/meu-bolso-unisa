"""Regras de negócio de cadastro e autenticação (RF01, RF02, RNF01)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.usuario import Usuario
from app.services import categoria_service
from app.services.erros import ErroDeNegocio

TAMANHO_MINIMO_SENHA = 8
TAMANHO_MAXIMO_SENHA = 128

# Hash de uma senha inexistente. Quando o e-mail não existe, ainda assim fazemos
# uma verificação de hash, para que o tempo de resposta não revele quais e-mails
# estão cadastrados.
_HASH_FALSO = generate_password_hash("senha-falsa-usada-para-igualar-o-tempo")


def normalizar_email(email):
    return (email or "").strip().lower()


def cadastrar_usuario(nome, email, senha):
    """Cria um usuário. A senha é guardada apenas como hash com sal."""
    nome = (nome or "").strip()
    email = normalizar_email(email)
    senha = senha or ""

    if not 2 <= len(nome) <= 100:
        raise ErroDeNegocio("Informe um nome com 2 a 100 caracteres.")
    if not email or len(email) > 120 or "@" not in email:
        raise ErroDeNegocio("Informe um e-mail válido.")
    if not TAMANHO_MINIMO_SENHA <= len(senha) <= TAMANHO_MAXIMO_SENHA:
        raise ErroDeNegocio(
            f"A senha deve ter de {TAMANHO_MINIMO_SENHA} a {TAMANHO_MAXIMO_SENHA} caracteres."
        )
    if buscar_por_email(email) is not None:
        raise ErroDeNegocio("Já existe uma conta com este e-mail.")

    usuario = Usuario(nome=nome, email=email, senha_hash=generate_password_hash(senha))
    db.session.add(usuario)
    try:
        db.session.commit()
    except IntegrityError:
        # Duas requisições simultâneas com o mesmo e-mail: o índice único decide.
        db.session.rollback()
        raise ErroDeNegocio("Já existe uma conta com este e-mail.")
    categoria_service.garantir_categorias_padrao(usuario.id)
    return usuario


def buscar_por_email(email):
    return db.session.scalar(select(Usuario).where(Usuario.email == normalizar_email(email)))


def autenticar(email, senha):
    """Devolve o usuário se as credenciais estiverem corretas; caso contrário, None."""
    usuario = buscar_por_email(email)
    hash_a_verificar = usuario.senha_hash if usuario else _HASH_FALSO
    senha_confere = check_password_hash(hash_a_verificar, senha or "")
    if usuario is not None and senha_confere:
        return usuario
    return None
