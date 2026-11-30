"""RNF10: telas principais em até cerca de 2 segundos com alguns milhares de lançamentos."""
import time
from datetime import date, datetime, timedelta

from sqlalchemy import insert

from app.extensions import db
from app.models.categoria import Categoria
from app.models.lancamento import Lancamento
from tests.conftest import id_do_usuario

LIMITE_SEGUNDOS = 2.0
TOTAL_LANCAMENTOS = 6000


def _popular(email):
    usuario_id = id_do_usuario(email)
    categorias = Categoria.query.filter_by(usuario_id=usuario_id, tipo="despesa").all()
    inicio = date(2025, 12, 1)
    linhas = []
    for i in range(TOTAL_LANCAMENTOS):
        linhas.append({
            "usuario_id": usuario_id, "categoria_id": categorias[i % len(categorias)].id, "tipo": "despesa",
            "valor_centavos": 100 + (i * 37) % 90000, "data": inicio + timedelta(days=i % 365),
            "descricao": f"Lançamento {i}", "forma_pagamento": "pix", "criado_em": datetime(2026, 1, 1),
        })
    db.session.execute(insert(Lancamento), linhas)
    db.session.commit()


def _medir(cliente, caminho, **parametros):
    inicio = time.perf_counter()
    resposta = cliente.get(caminho, query_string=parametros)
    duracao = time.perf_counter() - inicio
    assert resposta.status_code == 200
    return duracao


def test_painel_e_lista_respondem_em_ate_2_segundos_com_6_mil_lancamentos(cliente_a):
    _popular("ana@exemplo.com")
    assert Lancamento.query.count() == TOTAL_LANCAMENTOS

    duracoes = {
        "painel (mês com ~500 lançamentos)": _medir(cliente_a, "/painel/", mes="2026-06"),
        "lista, página 1": _medir(cliente_a, "/lancamentos/"),
        "lista, página 150": _medir(cliente_a, "/lancamentos/", pagina=150),
        "lista filtrada por período e tipo": _medir(cliente_a, "/lancamentos/", tipo="despesa",
                                                    data_inicio="2026-03-01", data_fim="2026-05-31"),
    }
    for nome, segundos in duracoes.items():
        print(f"  desempenho · {nome}: {segundos * 1000:.0f} ms")
        assert segundos < LIMITE_SEGUNDOS, f"{nome} levou {segundos:.2f}s"
