"""Regras das categorias (RF07) e isolamento entre usuários (RF03)."""
from datetime import date

import pytest

from app.extensions import db
from app.models.categoria import Categoria
from app.services import auth_service, categoria_service, lancamento_service
from app.services.erros import ErroDeNegocio, RecursoNaoEncontrado


@pytest.fixture
def ana(app):
    return auth_service.cadastrar_usuario("Ana", "ana@exemplo.com", "senha-segura-123")


@pytest.fixture
def beto(app):
    return auth_service.cadastrar_usuario("Beto", "beto@exemplo.com", "senha-segura-123")


def _nomes(usuario):
    return [c.nome for c in categoria_service.listar(usuario.id)]


def test_cadastro_cria_as_categorias_padrao(ana):
    assert len(categoria_service.listar(ana.id)) == len(categoria_service.CATEGORIAS_PADRAO)
    assert {"Alimentação", "Salário"} <= set(_nomes(ana))


def test_categorias_padrao_nao_sao_duplicadas(ana):
    categoria_service.garantir_categorias_padrao(ana.id)
    categoria_service.garantir_categorias_padrao(ana.id)
    assert len(categoria_service.listar(ana.id)) == len(categoria_service.CATEGORIAS_PADRAO)


def test_criar_categoria_normaliza_espacos(ana):
    categoria = categoria_service.criar(ana.id, "  Pets   e   cuidados ", "despesa")
    assert categoria.nome == "Pets e cuidados"


@pytest.mark.parametrize("nome", ["", " ", "A", "x" * 51, None])
def test_nome_invalido_e_recusado(ana, nome):
    antes = len(categoria_service.listar(ana.id))
    with pytest.raises(ErroDeNegocio):
        categoria_service.criar(ana.id, nome, "despesa")
    assert len(categoria_service.listar(ana.id)) == antes


def test_tipo_invalido_e_recusado(ana):
    with pytest.raises(ErroDeNegocio, match="receita ou de despesa"):
        categoria_service.criar(ana.id, "Qualquer", "outro")


def test_nome_repetido_e_recusado_sem_diferenciar_maiusculas(ana):
    with pytest.raises(ErroDeNegocio, match="já tem uma categoria"):
        categoria_service.criar(ana.id, "ALIMENTAÇÃO", "despesa")


def test_usuarios_diferentes_podem_ter_categorias_com_o_mesmo_nome(ana, beto):
    categoria_service.criar(ana.id, "Pets", "despesa")
    categoria_service.criar(beto.id, "Pets", "despesa")
    assert "Pets" in _nomes(ana) and "Pets" in _nomes(beto)


def test_renomear(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    categoria_service.renomear(ana.id, categoria.id, "Animais")
    assert db.session.get(Categoria, categoria.id).nome == "Animais"


def test_renomear_para_o_proprio_nome_com_outra_caixa_e_permitido(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    categoria_service.renomear(ana.id, categoria.id, "PETS")
    assert db.session.get(Categoria, categoria.id).nome == "PETS"


def test_renomear_para_nome_existente_e_recusado(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    with pytest.raises(ErroDeNegocio, match="já tem uma categoria"):
        categoria_service.renomear(ana.id, categoria.id, "Lazer")


def test_excluir_categoria_sem_lancamentos(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    categoria_service.excluir(ana.id, categoria.id)
    assert db.session.get(Categoria, categoria.id) is None


def test_nao_exclui_categoria_com_lancamentos_e_explica_o_motivo(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    for _ in range(2):
        lancamento_service.criar(ana.id, tipo="despesa", valor_centavos=1000, data=date(2026, 11, 1),
                                 categoria_id=categoria.id, descricao="", forma_pagamento="pix")
    with pytest.raises(ErroDeNegocio, match="tem 2 lançamentos"):
        categoria_service.excluir(ana.id, categoria.id)
    assert db.session.get(Categoria, categoria.id) is not None


def test_contagem_de_lancamentos_por_categoria(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    lancamento_service.criar(ana.id, tipo="despesa", valor_centavos=1000, data=date(2026, 11, 1),
                             categoria_id=categoria.id, descricao="", forma_pagamento="pix")
    contagem = categoria_service.contar_lancamentos_por_categoria(ana.id)
    assert contagem == {categoria.id: 1}


def test_categoria_de_outro_usuario_nao_e_acessivel(ana, beto):
    categoria = categoria_service.criar(ana.id, "Só da Ana", "despesa")
    with pytest.raises(RecursoNaoEncontrado):
        categoria_service.obter(beto.id, categoria.id)
    with pytest.raises(RecursoNaoEncontrado):
        categoria_service.renomear(beto.id, categoria.id, "Invadida")
    with pytest.raises(RecursoNaoEncontrado):
        categoria_service.excluir(beto.id, categoria.id)
    assert "Só da Ana" not in _nomes(beto)
    assert db.session.get(Categoria, categoria.id).nome == "Só da Ana"


def test_corrida_de_criacao_de_categoria_e_barrada_pelo_indice_unico(ana, monkeypatch):
    """Duas requisições simultâneas passam pela checagem prévia; o índice único do banco decide."""
    monkeypatch.setattr(categoria_service, "_validar_nome", lambda _uid, nome, ignorar_id=None: nome)
    with pytest.raises(ErroDeNegocio, match="já tem uma categoria"):
        categoria_service.criar(ana.id, "Lazer", "despesa")
    assert [c.nome for c in categoria_service.listar(ana.id)].count("Lazer") == 1


def test_corrida_de_renomeacao_e_barrada_pelo_indice_unico(ana, monkeypatch):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    monkeypatch.setattr(categoria_service, "_validar_nome", lambda _uid, nome, ignorar_id=None: nome)
    with pytest.raises(ErroDeNegocio, match="já tem uma categoria"):
        categoria_service.renomear(ana.id, categoria.id, "Lazer")
    monkeypatch.undo()
    db.session.expire_all()
    assert db.session.get(Categoria, categoria.id).nome == "Pets"


def test_representacao_das_entidades_nao_expoe_dados(ana):
    categoria = categoria_service.criar(ana.id, "Pets", "despesa")
    lancamento = lancamento_service.criar(ana.id, tipo="despesa", valor_centavos=1234, data=date(2026, 1, 1),
                                          categoria_id=categoria.id, descricao="Segredo", forma_pagamento="pix")
    for texto in (repr(categoria), repr(lancamento)):
        assert "Pets" not in texto and "Segredo" not in texto and "1234" not in texto
