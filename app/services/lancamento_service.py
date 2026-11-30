"""Regras de negócio dos lançamentos (RF04 a RF06 e RF08).

Toda consulta filtra por usuario_id: um usuário nunca enxerga nem altera
lançamentos de outro (RF03).
"""
from dataclasses import dataclass
from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.categoria import TIPO_DESPESA, TIPO_RECEITA, TIPOS
from app.models.lancamento import ROTULO_FORMA_PAGAMENTO, Lancamento
from app.services import categoria_service
from app.services.dinheiro import VALOR_MAXIMO_CENTAVOS
from app.services.erros import ErroDeNegocio, RecursoNaoEncontrado

ITENS_POR_PAGINA = 20
TAMANHO_MAXIMO_DESCRICAO = 200
DATA_MINIMA = date(2000, 1, 1)
DATA_MAXIMA = date(2100, 12, 31)


@dataclass
class Filtros:
    data_inicio: date | None = None
    data_fim: date | None = None
    categoria_id: int | None = None
    tipo: str | None = None
    forma_pagamento: str | None = None


def _validar(usuario_id, tipo, valor_centavos, data, categoria_id, descricao, forma_pagamento):
    """Confere todas as regras e devolve os campos já limpos."""
    if tipo not in TIPOS:
        raise ErroDeNegocio("Escolha se o lançamento é uma receita ou uma despesa.")
    if not isinstance(valor_centavos, int) or isinstance(valor_centavos, bool) or valor_centavos <= 0:
        raise ErroDeNegocio("O valor deve ser maior que zero.")
    if valor_centavos > VALOR_MAXIMO_CENTAVOS:
        raise ErroDeNegocio("O valor máximo permitido é R$ 9.999.999,99.")
    if not isinstance(data, date) or not DATA_MINIMA <= data <= DATA_MAXIMA:
        raise ErroDeNegocio("Informe uma data válida.")
    if forma_pagamento not in ROTULO_FORMA_PAGAMENTO:
        raise ErroDeNegocio("Escolha uma forma de pagamento.")

    descricao = " ".join((descricao or "").split())
    if len(descricao) > TAMANHO_MAXIMO_DESCRICAO:
        raise ErroDeNegocio(f"A descrição deve ter até {TAMANHO_MAXIMO_DESCRICAO} caracteres.")

    try:
        categoria = categoria_service.obter(usuario_id, categoria_id)
    except RecursoNaoEncontrado:
        raise ErroDeNegocio("Escolha uma categoria válida.")
    if categoria.tipo != tipo:
        raise ErroDeNegocio(f"A categoria \"{categoria.nome}\" não é de {tipo}.")

    return {
        "tipo": tipo,
        "valor_centavos": valor_centavos,
        "data": data,
        "categoria_id": categoria.id,
        "descricao": descricao,
        "forma_pagamento": forma_pagamento,
    }


def criar(usuario_id, *, tipo, valor_centavos, data, categoria_id, descricao, forma_pagamento):
    campos = _validar(usuario_id, tipo, valor_centavos, data, categoria_id, descricao, forma_pagamento)
    lancamento = Lancamento(usuario_id=usuario_id, **campos)
    db.session.add(lancamento)
    db.session.commit()
    return lancamento


def obter(usuario_id, lancamento_id):
    """Busca um lançamento do usuário. Se não existir ou for de outro usuário: 404."""
    lancamento = db.session.scalar(
        select(Lancamento)
        .options(selectinload(Lancamento.categoria))
        .where(Lancamento.id == lancamento_id, Lancamento.usuario_id == usuario_id)
    )
    if lancamento is None:
        raise RecursoNaoEncontrado()
    return lancamento


def atualizar(usuario_id, lancamento_id, *, tipo, valor_centavos, data, categoria_id, descricao, forma_pagamento):
    lancamento = obter(usuario_id, lancamento_id)
    campos = _validar(usuario_id, tipo, valor_centavos, data, categoria_id, descricao, forma_pagamento)
    for nome, valor in campos.items():
        setattr(lancamento, nome, valor)
    db.session.commit()
    return lancamento


def excluir(usuario_id, lancamento_id):
    lancamento = obter(usuario_id, lancamento_id)
    db.session.delete(lancamento)
    db.session.commit()


def _condicoes(usuario_id, filtros):
    if filtros.data_inicio and filtros.data_fim and filtros.data_inicio > filtros.data_fim:
        raise ErroDeNegocio("A data inicial não pode ser depois da data final.")
    condicoes = [Lancamento.usuario_id == usuario_id]
    if filtros.data_inicio:
        condicoes.append(Lancamento.data >= filtros.data_inicio)
    if filtros.data_fim:
        condicoes.append(Lancamento.data <= filtros.data_fim)
    if filtros.categoria_id:
        condicoes.append(Lancamento.categoria_id == filtros.categoria_id)
    if filtros.tipo:
        condicoes.append(Lancamento.tipo == filtros.tipo)
    if filtros.forma_pagamento:
        condicoes.append(Lancamento.forma_pagamento == filtros.forma_pagamento)
    return condicoes


def listar(usuario_id, filtros=None, pagina=1):
    """Lançamentos do usuário, do mais recente ao mais antigo, com paginação (RF06, RF08)."""
    filtros = filtros or Filtros()
    consulta = (
        select(Lancamento)
        .options(selectinload(Lancamento.categoria))
        .where(*_condicoes(usuario_id, filtros))
        .order_by(Lancamento.data.desc(), Lancamento.id.desc())
    )
    return db.paginate(consulta, page=max(int(pagina or 1), 1), per_page=ITENS_POR_PAGINA, error_out=False)


def totais(usuario_id, filtros=None):
    """Soma de receitas e despesas (em centavos) dentro dos filtros, não só da página atual."""
    filtros = filtros or Filtros()
    linha = db.session.execute(
        select(
            func.coalesce(func.sum(case((Lancamento.tipo == TIPO_RECEITA, Lancamento.valor_centavos), else_=0)), 0),
            func.coalesce(func.sum(case((Lancamento.tipo == TIPO_DESPESA, Lancamento.valor_centavos), else_=0)), 0),
        ).where(*_condicoes(usuario_id, filtros))
    ).one()
    return int(linha[0]), int(linha[1])
