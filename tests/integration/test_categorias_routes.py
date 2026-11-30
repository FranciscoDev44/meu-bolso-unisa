"""Telas de categorias (RF07) e isolamento entre usuários (RF03)."""
from datetime import date

import pytest

from app.extensions import db
from app.models.categoria import Categoria
from app.services import categoria_service, lancamento_service
from tests.conftest import id_da_categoria, id_do_usuario

ANA = "ana@exemplo.com"


def texto(resposta):
    return resposta.get_data(as_text=True)


def test_visitante_e_redirecionado_ao_login(client):
    for caminho in ("/categorias/", "/categorias/nova", "/categorias/1/editar", "/categorias/1/excluir"):
        resposta = client.get(caminho)
        assert resposta.status_code == 302 and "/entrar" in resposta.headers["Location"]


def test_conta_nova_ja_vem_com_categorias_padrao(cliente_a):
    pagina = texto(cliente_a.get("/categorias/"))
    for nome in ("Alimentação", "Moradia", "Transporte", "Salário", "Outras receitas"):
        assert nome in pagina


def test_conta_antiga_sem_categorias_ganha_as_padrao_ao_entrar(app, client):
    from app.models.usuario import Usuario
    from werkzeug.security import generate_password_hash
    db.session.add(Usuario(nome="Antiga", email="antiga@exemplo.com", senha_hash=generate_password_hash("senha-segura-123")))
    db.session.commit()
    client.post("/entrar", data={"email": "antiga@exemplo.com", "senha": "senha-segura-123"})
    assert "Alimentação" in texto(client.get("/categorias/"))


def test_criar_categoria(cliente_a):
    resposta = cliente_a.post("/categorias/nova", data={"nome": "Pets", "tipo": "despesa"}, follow_redirects=True)
    assert "Categoria criada." in texto(resposta)
    assert "Pets" in texto(resposta)


@pytest.mark.parametrize(
    "dados, mensagem",
    [
        ({"nome": "", "tipo": "despesa"}, "Informe o nome da categoria."),
        ({"nome": "A", "tipo": "despesa"}, "O nome deve ter de 2 a 50 caracteres."),
        ({"nome": "x" * 51, "tipo": "despesa"}, "O nome deve ter de 2 a 50 caracteres."),
        ({"nome": "Pets", "tipo": ""}, "Escolha o tipo da categoria."),
        ({"nome": "Pets", "tipo": "invalido"}, "Escolha uma opção válida da lista."),
        ({"nome": "alimentação", "tipo": "despesa"}, "Você já tem uma categoria com este nome."),
    ],
)
def test_categoria_invalida_mostra_erro_e_nao_grava(cliente_a, dados, mensagem):
    antes = Categoria.query.count()
    resposta = cliente_a.post("/categorias/nova", data=dados)
    assert resposta.status_code == 200
    assert mensagem in texto(resposta)
    assert Categoria.query.count() == antes


def test_renomear_categoria_sem_poder_mudar_o_tipo(cliente_a):
    categoria_id = id_da_categoria(ANA, "Lazer")
    tela = texto(cliente_a.get(f"/categorias/{categoria_id}/editar"))
    assert "não pode ser alterado" in tela
    assert 'name="tipo"' not in tela
    cliente_a.post(f"/categorias/{categoria_id}/editar", data={"nome": "Diversão", "tipo": "receita"})
    categoria = db.session.get(Categoria, categoria_id)
    db.session.refresh(categoria)
    assert (categoria.nome, categoria.tipo) == ("Diversão", "despesa")


def test_renomear_para_nome_existente_mostra_erro(cliente_a):
    resposta = cliente_a.post(f"/categorias/{id_da_categoria(ANA, 'Lazer')}/editar", data={"nome": "Moradia"})
    assert "Você já tem uma categoria com este nome." in texto(resposta)


def test_excluir_pede_confirmacao_e_depois_remove(cliente_a):
    cliente_a.post("/categorias/nova", data={"nome": "Pets", "tipo": "despesa"})
    categoria_id = id_da_categoria(ANA, "Pets")
    tela = cliente_a.get(f"/categorias/{categoria_id}/excluir")
    assert "Excluir a categoria" in texto(tela) and "Pets" in texto(tela)
    assert db.session.get(Categoria, categoria_id) is not None  # GET não apaga
    resposta = cliente_a.post(f"/categorias/{categoria_id}/excluir", follow_redirects=True)
    assert "Categoria excluída." in texto(resposta)
    db.session.expire_all()
    assert db.session.get(Categoria, categoria_id) is None


def test_categoria_com_lancamentos_nao_oferece_exclusao_e_bloqueia_o_post(cliente_a):
    categoria_id = id_da_categoria(ANA, "Lazer")
    lancamento_service.criar(id_do_usuario(ANA), tipo="despesa", valor_centavos=1000, data=date(2026, 11, 1),
                             categoria_id=categoria_id, descricao="", forma_pagamento="pix")
    assert f"/categorias/{categoria_id}/excluir" not in texto(cliente_a.get("/categorias/"))
    resposta = cliente_a.post(f"/categorias/{categoria_id}/excluir", follow_redirects=True)
    assert "tem 1 lançamento" in texto(resposta)
    db.session.expire_all()
    assert db.session.get(Categoria, categoria_id) is not None


def test_usuario_nao_acessa_categorias_de_outro(app, cliente_a, cliente_b):
    cliente_a.post("/categorias/nova", data={"nome": "Só da Ana", "tipo": "despesa"})
    categoria_id = id_da_categoria(ANA, "Só da Ana")

    assert "Só da Ana" in texto(cliente_a.get("/categorias/"))
    assert "Só da Ana" not in texto(cliente_b.get("/categorias/"))
    assert cliente_b.get(f"/categorias/{categoria_id}/editar").status_code == 404
    assert cliente_b.post(f"/categorias/{categoria_id}/editar", data={"nome": "Invadida"}).status_code == 404
    assert cliente_b.get(f"/categorias/{categoria_id}/excluir").status_code == 404
    assert cliente_b.post(f"/categorias/{categoria_id}/excluir").status_code == 404
    db.session.expire_all()
    assert db.session.get(Categoria, categoria_id).nome == "Só da Ana"


def test_categoria_inexistente_da_404(cliente_a):
    assert cliente_a.get("/categorias/999999/editar").status_code == 404


def test_post_sem_csrf_e_bloqueado(app_csrf):
    from tests.conftest import criar_cliente_logado
    cliente = app_csrf.test_client()
    assert cliente.post("/categorias/nova", data={"nome": "Pets", "tipo": "despesa"}).status_code == 400
