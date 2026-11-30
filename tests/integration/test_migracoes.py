"""As migrações precisam criar o mesmo esquema e as mesmas restrições que os modelos declaram (RNF05)."""
import sqlite3

import pytest
from flask_migrate import downgrade, upgrade

from app import create_app
from app.extensions import db


@pytest.fixture
def banco_migrado(tmp_path):
    """Banco criado apenas pelas migrações, como acontece em quem instala o projeto."""
    caminho = tmp_path / "migrado.db"
    aplicacao = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{caminho}"})
    with aplicacao.app_context():
        upgrade(directory="migrations")
        db.session.remove()
        try:
            yield aplicacao, caminho
        finally:
            db.session.remove()
            db.engine.dispose()


def _conectar(caminho):
    conexao = sqlite3.connect(caminho)
    conexao.execute("PRAGMA foreign_keys=ON")
    return conexao


def _tabelas(caminho):
    conexao = _conectar(caminho)
    try:
        return {l[0] for l in conexao.execute("select name from sqlite_master where type='table'")}
    finally:
        conexao.close()


def _novo_lancamento(conexao, **alteracoes):
    campos = {"usuario_id": 1, "categoria_id": 1, "tipo": "despesa", "valor_centavos": 1000,
              "data": "2026-11-10", "descricao": "", "forma_pagamento": "pix", "criado_em": "2026-11-10 10:00:00"}
    campos.update(alteracoes)
    colunas = ", ".join(campos)
    marcadores = ", ".join("?" for _ in campos)
    conexao.execute(f"insert into lancamentos ({colunas}) values ({marcadores})", list(campos.values()))


def test_migracoes_criam_todas_as_tabelas(banco_migrado):
    _, caminho = banco_migrado
    assert {"usuarios", "categorias", "lancamentos"} <= _tabelas(caminho)


def test_banco_migrado_aplica_as_restricoes(banco_migrado):
    _, caminho = banco_migrado
    conexao = _conectar(caminho)
    try:
        conexao.execute("insert into usuarios (nome, email, senha_hash, criado_em) values ('A', 'a@e.com', 'x', '2026-01-01')")
        conexao.execute("insert into categorias (usuario_id, nome, tipo, criado_em) values (1, 'Lazer', 'despesa', '2026-01-01')")

        with pytest.raises(sqlite3.IntegrityError):  # valor precisa ser positivo
            _novo_lancamento(conexao, valor_centavos=0)
        with pytest.raises(sqlite3.IntegrityError):
            _novo_lancamento(conexao, valor_centavos=-5)
        with pytest.raises(sqlite3.IntegrityError):  # tipo inválido
            _novo_lancamento(conexao, tipo="outro")
        with pytest.raises(sqlite3.IntegrityError):  # forma de pagamento inválida
            _novo_lancamento(conexao, forma_pagamento="cheque")
        with pytest.raises(sqlite3.IntegrityError):  # categoria inexistente
            _novo_lancamento(conexao, categoria_id=999)
        with pytest.raises(sqlite3.IntegrityError):  # nome de categoria repetido para o mesmo usuário
            conexao.execute("insert into categorias (usuario_id, nome, tipo, criado_em) values (1, 'Lazer', 'despesa', '2026-01-01')")

        _novo_lancamento(conexao)  # um lançamento válido entra normalmente
        with pytest.raises(sqlite3.IntegrityError):  # RESTRICT: categoria com lançamento não pode ser apagada
            conexao.execute("delete from categorias where id = 1")
    finally:
        conexao.close()


def test_banco_migrado_tem_o_indice_de_usuario_e_data(banco_migrado):
    _, caminho = banco_migrado
    conexao = _conectar(caminho)
    try:
        indices = {l[1] for l in conexao.execute("pragma index_list(lancamentos)")}
    finally:
        conexao.close()
    assert "ix_lancamentos_usuario_data" in indices


def test_migracao_da_etapa_2_pode_ser_desfeita_e_refeita(banco_migrado):
    aplicacao, caminho = banco_migrado
    with aplicacao.app_context():
        downgrade(directory="migrations", revision="-1")
        db.session.remove()
    assert "lancamentos" not in _tabelas(caminho) and "categorias" not in _tabelas(caminho)
    assert "usuarios" in _tabelas(caminho)
    with aplicacao.app_context():
        upgrade(directory="migrations")
        db.session.remove()
    assert {"categorias", "lancamentos"} <= _tabelas(caminho)
