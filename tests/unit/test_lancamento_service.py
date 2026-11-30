"""Regras dos lançamentos (RF04 a RF06, RF08), isolamento (RF03) e precisão monetária (RNF06)."""
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.categoria import Categoria
from app.models.lancamento import Lancamento
from app.services import auth_service, categoria_service, lancamento_service
from app.services.erros import ErroDeNegocio, RecursoNaoEncontrado
from app.services.lancamento_service import Filtros


@pytest.fixture
def ana(app):
    return auth_service.cadastrar_usuario("Ana", "ana@exemplo.com", "senha-segura-123")


@pytest.fixture
def beto(app):
    return auth_service.cadastrar_usuario("Beto", "beto@exemplo.com", "senha-segura-123")


def cat(usuario, nome):
    return Categoria.query.filter_by(usuario_id=usuario.id, nome=nome).one()


def lancar(usuario, nome_categoria="Alimentação", *, tipo="despesa", centavos=1000,
           data=date(2026, 11, 10), forma="pix", descricao="Teste"):
    return lancamento_service.criar(
        usuario.id, tipo=tipo, valor_centavos=centavos, data=data,
        categoria_id=cat(usuario, nome_categoria).id, descricao=descricao, forma_pagamento=forma,
    )


# ---------- Criação e validação (RF04) ----------

def test_criar_lancamento_valido_grava_centavos_inteiros(ana):
    lancamento = lancar(ana, centavos=2590, descricao="  Almoço   com   amigos ")
    assert lancamento.id is not None
    assert lancamento.valor_centavos == 2590
    assert isinstance(lancamento.valor_centavos, int)
    assert lancamento.descricao == "Almoço com amigos"
    assert lancamento.usuario_id == ana.id


def test_descricao_e_opcional(ana):
    assert lancar(ana, descricao="").descricao == ""
    assert lancar(ana, descricao=None).descricao == ""


@pytest.mark.parametrize(
    "alteracao, mensagem",
    [
        ({"tipo": "outro"}, "receita ou uma despesa"),
        ({"tipo": None}, "receita ou uma despesa"),
        ({"centavos": 0}, "maior que zero"),
        ({"centavos": -100}, "maior que zero"),
        ({"centavos": 10.5}, "maior que zero"),
        ({"centavos": True}, "maior que zero"),
        ({"centavos": "1000"}, "maior que zero"),
        ({"centavos": None}, "maior que zero"),
        ({"centavos": 1_000_000_000}, "valor máximo"),
        ({"data": None}, "data válida"),
        ({"data": "2026-11-10"}, "data válida"),
        ({"data": date(1999, 12, 31)}, "data válida"),
        ({"data": date(2101, 1, 1)}, "data válida"),
        ({"forma": "cheque"}, "forma de pagamento"),
        ({"descricao": "x" * 201}, "até 200 caracteres"),
    ],
)
def test_dados_invalidos_sao_recusados_e_nada_e_gravado(ana, alteracao, mensagem):
    with pytest.raises(ErroDeNegocio, match=mensagem):
        lancar(ana, **alteracao)
    assert Lancamento.query.count() == 0


def test_limites_validos_sao_aceitos(ana):
    lancar(ana, centavos=1)
    lancar(ana, centavos=999_999_999)
    lancar(ana, data=date(2000, 1, 1))
    lancar(ana, data=date(2100, 12, 31))
    lancar(ana, descricao="x" * 200)
    assert Lancamento.query.count() == 5


def test_categoria_de_outro_tipo_e_recusada(ana):
    with pytest.raises(ErroDeNegocio, match="não é de despesa"):
        lancar(ana, "Salário", tipo="despesa")
    with pytest.raises(ErroDeNegocio, match="não é de receita"):
        lancar(ana, "Alimentação", tipo="receita")
    assert Lancamento.query.count() == 0


def test_categoria_inexistente_e_recusada(ana):
    with pytest.raises(ErroDeNegocio, match="categoria válida"):
        lancamento_service.criar(ana.id, tipo="despesa", valor_centavos=100, data=date(2026, 1, 1),
                                 categoria_id=99999, descricao="", forma_pagamento="pix")


# ---------- Isolamento entre usuários (RF03) ----------

def test_nao_cria_lancamento_com_categoria_de_outro_usuario(ana, beto):
    with pytest.raises(ErroDeNegocio, match="categoria válida"):
        lancamento_service.criar(beto.id, tipo="despesa", valor_centavos=100, data=date(2026, 1, 1),
                                 categoria_id=cat(ana, "Alimentação").id, descricao="", forma_pagamento="pix")
    assert Lancamento.query.count() == 0


def test_lancamento_de_outro_usuario_nao_e_acessivel_nem_alteravel(ana, beto):
    lancamento = lancar(ana, centavos=5000)
    with pytest.raises(RecursoNaoEncontrado):
        lancamento_service.obter(beto.id, lancamento.id)
    with pytest.raises(RecursoNaoEncontrado):
        lancamento_service.atualizar(beto.id, lancamento.id, tipo="despesa", valor_centavos=1,
                                     data=date(2026, 1, 1), categoria_id=cat(beto, "Lazer").id,
                                     descricao="", forma_pagamento="pix")
    with pytest.raises(RecursoNaoEncontrado):
        lancamento_service.excluir(beto.id, lancamento.id)
    assert db.session.get(Lancamento, lancamento.id).valor_centavos == 5000


def test_listagem_e_totais_so_consideram_o_proprio_usuario(ana, beto):
    lancar(ana, centavos=1000)
    lancar(beto, centavos=7777)
    assert [l.valor_centavos for l in lancamento_service.listar(ana.id).items] == [1000]
    assert lancamento_service.totais(ana.id) == (0, 1000)
    assert lancamento_service.totais(beto.id) == (0, 7777)


def test_filtrar_por_categoria_de_outro_usuario_nao_vaza_dados(ana, beto):
    lancar(ana, centavos=1000)
    pagina = lancamento_service.listar(beto.id, Filtros(categoria_id=cat(ana, "Alimentação").id))
    assert pagina.items == []


# ---------- Edição e exclusão (RF05) ----------

def test_atualizar_lancamento(ana):
    lancamento = lancar(ana, centavos=1000)
    lancamento_service.atualizar(
        ana.id, lancamento.id, tipo="receita", valor_centavos=250000, data=date(2026, 12, 1),
        categoria_id=cat(ana, "Salário").id, descricao="Pagamento", forma_pagamento="boleto",
    )
    atualizado = db.session.get(Lancamento, lancamento.id)
    assert (atualizado.tipo, atualizado.valor_centavos, atualizado.data) == ("receita", 250000, date(2026, 12, 1))
    assert atualizado.categoria.nome == "Salário"
    assert atualizado.descricao == "Pagamento"


def test_atualizar_com_dado_invalido_nao_altera_o_registro(ana):
    lancamento = lancar(ana, centavos=1000)
    with pytest.raises(ErroDeNegocio):
        lancamento_service.atualizar(ana.id, lancamento.id, tipo="despesa", valor_centavos=0,
                                     data=date(2026, 1, 1), categoria_id=cat(ana, "Lazer").id,
                                     descricao="", forma_pagamento="pix")
    db.session.expire_all()
    assert db.session.get(Lancamento, lancamento.id).valor_centavos == 1000


def test_excluir_lancamento(ana):
    lancamento = lancar(ana)
    lancamento_service.excluir(ana.id, lancamento.id)
    assert db.session.get(Lancamento, lancamento.id) is None


# ---------- Listagem, paginação e filtros (RF06, RF08) ----------

def test_listagem_do_mais_recente_ao_mais_antigo(ana):
    lancar(ana, data=date(2026, 1, 5), descricao="antigo")
    lancar(ana, data=date(2026, 11, 20), descricao="novo")
    lancar(ana, data=date(2026, 6, 1), descricao="meio")
    assert [l.descricao for l in lancamento_service.listar(ana.id).items] == ["novo", "meio", "antigo"]


def test_paginacao(ana):
    for dia in range(1, 26):
        lancar(ana, data=date(2026, 10, dia), descricao=f"n{dia}")
    primeira = lancamento_service.listar(ana.id, pagina=1)
    segunda = lancamento_service.listar(ana.id, pagina=2)
    assert (len(primeira.items), len(segunda.items), primeira.total, primeira.pages) == (20, 5, 25, 2)
    assert primeira.items[0].descricao == "n25"
    assert segunda.items[-1].descricao == "n1"
    assert lancamento_service.listar(ana.id, pagina=99).items == []
    assert len(lancamento_service.listar(ana.id, pagina=0).items) == 20
    assert len(lancamento_service.listar(ana.id, pagina=-4).items) == 20


@pytest.fixture
def varios(ana):
    lancar(ana, "Alimentação", centavos=1000, data=date(2026, 10, 5), forma="pix")
    lancar(ana, "Alimentação", centavos=2000, data=date(2026, 11, 5), forma="credito")
    lancar(ana, "Lazer", centavos=3000, data=date(2026, 11, 15), forma="pix")
    lancar(ana, "Salário", tipo="receita", centavos=500000, data=date(2026, 11, 1), forma="boleto")
    return ana


def _centavos(usuario, **filtros):
    pagina = lancamento_service.listar(usuario.id, Filtros(**filtros))
    return sorted(l.valor_centavos for l in pagina.items)


def test_filtro_por_periodo(varios):
    assert _centavos(varios, data_inicio=date(2026, 11, 1), data_fim=date(2026, 11, 30)) == [2000, 3000, 500000]
    assert _centavos(varios, data_inicio=date(2026, 11, 5), data_fim=date(2026, 11, 5)) == [2000]
    assert _centavos(varios, data_inicio=date(2026, 11, 16)) == []
    assert _centavos(varios, data_fim=date(2026, 10, 31)) == [1000]


def test_filtro_por_categoria_tipo_e_forma_de_pagamento(varios):
    assert _centavos(varios, categoria_id=cat(varios, "Alimentação").id) == [1000, 2000]
    assert _centavos(varios, tipo="receita") == [500000]
    assert _centavos(varios, tipo="despesa") == [1000, 2000, 3000]
    assert _centavos(varios, forma_pagamento="pix") == [1000, 3000]


def test_filtros_combinados(varios):
    assert _centavos(varios, tipo="despesa", forma_pagamento="pix", data_inicio=date(2026, 11, 1)) == [3000]
    assert _centavos(varios, categoria_id=cat(varios, "Lazer").id, forma_pagamento="credito") == []


def test_periodo_invertido_e_recusado(varios):
    with pytest.raises(ErroDeNegocio, match="data inicial"):
        lancamento_service.listar(varios.id, Filtros(data_inicio=date(2026, 12, 1), data_fim=date(2026, 1, 1)))


# ---------- Totais (base do RF09) e precisão (RNF06) ----------

def test_totais_respeitam_os_filtros_e_nao_so_a_pagina(varios):
    assert lancamento_service.totais(varios.id) == (500000, 6000)
    assert lancamento_service.totais(varios.id, Filtros(forma_pagamento="pix")) == (0, 4000)
    assert lancamento_service.totais(varios.id, Filtros(tipo="receita")) == (500000, 0)


def test_totais_com_mais_lancamentos_que_uma_pagina(ana):
    for dia in range(1, 26):
        lancar(ana, centavos=100, data=date(2026, 10, dia))
    assert lancamento_service.totais(ana.id) == (0, 2500)


def test_totais_sem_lancamentos(ana):
    assert lancamento_service.totais(ana.id) == (0, 0)


def test_soma_de_centavos_e_exata(ana):
    for _ in range(10):
        lancar(ana, centavos=10)
    assert lancamento_service.totais(ana.id) == (0, 100)


# ---------- Restrições do próprio banco (defesa em profundidade) ----------

def test_banco_recusa_valor_zero_mesmo_sem_passar_pelo_servico(ana):
    db.session.add(Lancamento(usuario_id=ana.id, categoria_id=cat(ana, "Lazer").id, tipo="despesa",
                              valor_centavos=0, data=date(2026, 1, 1), forma_pagamento="pix"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_banco_impede_apagar_categoria_com_lancamentos(ana):
    lancar(ana, "Lazer")
    db.session.delete(cat(ana, "Lazer"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    assert cat(ana, "Lazer") is not None
