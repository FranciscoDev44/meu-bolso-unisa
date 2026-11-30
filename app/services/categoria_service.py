"""Regras de negócio das categorias (RF07)."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.categoria import TIPO_DESPESA, TIPO_RECEITA, TIPOS, Categoria
from app.models.lancamento import Lancamento
from app.services.erros import ErroDeNegocio, RecursoNaoEncontrado

CATEGORIAS_PADRAO = (
    ("Alimentação", TIPO_DESPESA),
    ("Moradia", TIPO_DESPESA),
    ("Transporte", TIPO_DESPESA),
    ("Saúde", TIPO_DESPESA),
    ("Educação", TIPO_DESPESA),
    ("Lazer", TIPO_DESPESA),
    ("Contas e serviços", TIPO_DESPESA),
    ("Outras despesas", TIPO_DESPESA),
    ("Salário", TIPO_RECEITA),
    ("Outras receitas", TIPO_RECEITA),
)

TAMANHO_MAXIMO_NOME = 50


def garantir_categorias_padrao(usuario_id):
    """Cria as categorias iniciais se o usuário ainda não tem nenhuma. Pode ser chamada
    várias vezes sem duplicar nada."""
    ja_tem = db.session.scalar(
        select(func.count()).select_from(Categoria).where(Categoria.usuario_id == usuario_id)
    )
    if ja_tem:
        return
    for nome, tipo in CATEGORIAS_PADRAO:
        db.session.add(Categoria(usuario_id=usuario_id, nome=nome, tipo=tipo))
    db.session.commit()


def listar(usuario_id):
    consulta = select(Categoria).where(Categoria.usuario_id == usuario_id)
    return list(db.session.scalars(consulta.order_by(Categoria.tipo.desc(), func.lower(Categoria.nome))))


def contar_lancamentos_por_categoria(usuario_id):
    """Devolve {categoria_id: quantidade de lançamentos}, para a tela de categorias."""
    linhas = db.session.execute(
        select(Lancamento.categoria_id, func.count())
        .where(Lancamento.usuario_id == usuario_id)
        .group_by(Lancamento.categoria_id)
    )
    return {categoria_id: total for categoria_id, total in linhas}


def obter(usuario_id, categoria_id):
    """Busca uma categoria do usuário. Se não existir ou for de outro usuário: 404."""
    categoria = db.session.scalar(
        select(Categoria).where(Categoria.id == categoria_id, Categoria.usuario_id == usuario_id)
    )
    if categoria is None:
        raise RecursoNaoEncontrado()
    return categoria


def _validar_nome(usuario_id, nome, ignorar_id=None):
    nome = " ".join((nome or "").split())
    if not 2 <= len(nome) <= TAMANHO_MAXIMO_NOME:
        raise ErroDeNegocio(f"O nome deve ter de 2 a {TAMANHO_MAXIMO_NOME} caracteres.")
    consulta = select(Categoria.id).where(
        Categoria.usuario_id == usuario_id, func.lower(Categoria.nome) == nome.lower()
    )
    if ignorar_id is not None:
        consulta = consulta.where(Categoria.id != ignorar_id)
    if db.session.scalar(consulta) is not None:
        raise ErroDeNegocio("Você já tem uma categoria com este nome.")
    return nome


def criar(usuario_id, nome, tipo):
    if tipo not in TIPOS:
        raise ErroDeNegocio("Escolha se a categoria é de receita ou de despesa.")
    nome = _validar_nome(usuario_id, nome)
    categoria = Categoria(usuario_id=usuario_id, nome=nome, tipo=tipo)
    db.session.add(categoria)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ErroDeNegocio("Você já tem uma categoria com este nome.")
    return categoria


def renomear(usuario_id, categoria_id, nome):
    """Só o nome pode mudar. O tipo fica fixo para não invalidar lançamentos existentes."""
    categoria = obter(usuario_id, categoria_id)
    categoria.nome = _validar_nome(usuario_id, nome, ignorar_id=categoria.id)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ErroDeNegocio("Você já tem uma categoria com este nome.")
    return categoria


def excluir(usuario_id, categoria_id):
    """Não apaga categoria que tenha lançamentos."""
    categoria = obter(usuario_id, categoria_id)
    total = db.session.scalar(
        select(func.count()).select_from(Lancamento).where(Lancamento.categoria_id == categoria.id)
    )
    if total:
        plural = "lançamento" if total == 1 else "lançamentos"
        raise ErroDeNegocio(
            f"A categoria \"{categoria.nome}\" tem {total} {plural}. "
            "Mude a categoria desses lançamentos ou exclua-os antes de apagá-la."
        )
    db.session.delete(categoria)
    db.session.commit()
