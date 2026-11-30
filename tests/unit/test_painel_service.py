"""Regras do painel mensal (RF09 a RF12) e isolamento entre usuários (RF03)."""
import random
from datetime import date

import pytest

from app.models.categoria import Categoria
from app.services import auth_service, lancamento_service, painel_service
from app.services.erros import ErroDeNegocio
from app.services.painel_service import (
    comparar_com_mes_anterior, distribuir_em_decimos, gastos_por_categoria, interpretar_mes,
    maiores_despesas, mes_anterior, mes_seguinte, nome_do_mes, periodo_do_mes, resumo_do_mes,
    variacao_em_decimos,
)

HOJE = date(2026, 11, 15)


@pytest.fixture
def ana(app):
    return auth_service.cadastrar_usuario("Ana", "ana@exemplo.com", "senha-segura-123")


@pytest.fixture
def beto(app):
    return auth_service.cadastrar_usuario("Beto", "beto@exemplo.com", "senha-segura-123")


def lancar(usuario, categoria="Alimentação", *, centavos, data, tipo="despesa", descricao=""):
    cat = Categoria.query.filter_by(usuario_id=usuario.id, nome=categoria).one()
    return lancamento_service.criar(usuario.id, tipo=tipo, valor_centavos=centavos, data=data,
                                    categoria_id=cat.id, descricao=descricao, forma_pagamento="pix")


# ---------- Meses ----------

@pytest.mark.parametrize(
    "texto, esperado",
    [("2026-11", (2026, 11)), ("2000-01", (2000, 1)), ("2100-12", (2100, 12)), (" 2026-03 ", (2026, 3)),
     ("", (2026, 11)), (None, (2026, 11)), ("   ", (2026, 11))],
)
def test_interpretar_mes_valido_ou_vazio(texto, esperado):
    assert interpretar_mes(texto, HOJE) == esperado


@pytest.mark.parametrize(
    "texto",
    ["2026-13", "2026-00", "2026-1", "26-11", "1999-12", "2101-01", "novembro", "2026/11",
     "2026-11-01", "٢٠٢٦-١١", "2026-11; DROP TABLE x", "<script>"],
)
def test_interpretar_mes_invalido(texto):
    with pytest.raises(ErroDeNegocio, match="Mês inválido"):
        interpretar_mes(texto, HOJE)


def test_navegacao_entre_meses_atravessa_o_ano():
    assert mes_anterior(2026, 1) == (2025, 12)
    assert mes_anterior(2026, 11) == (2026, 10)
    assert mes_seguinte(2026, 12) == (2027, 1)
    assert mes_seguinte(2026, 11) == (2026, 12)


@pytest.mark.parametrize(
    "ano, mes, inicio, fim",
    [(2026, 11, date(2026, 11, 1), date(2026, 11, 30)), (2026, 12, date(2026, 12, 1), date(2026, 12, 31)),
     (2028, 2, date(2028, 2, 1), date(2028, 2, 29)), (2027, 2, date(2027, 2, 1), date(2027, 2, 28)),
     (2100, 12, date(2100, 12, 1), date(2100, 12, 31))],
)
def test_primeiro_e_ultimo_dia_do_mes(ano, mes, inicio, fim):
    assert periodo_do_mes(ano, mes) == (inicio, fim)


def test_nome_do_mes_em_portugues():
    assert nome_do_mes(2026, 3) == "março de 2026"
    assert nome_do_mes(2026, 11) == "novembro de 2026"


# ---------- Resumo (RF09) ----------

def test_resumo_so_conta_o_mes_pedido_incluindo_o_primeiro_e_o_ultimo_dia(ana):
    lancar(ana, centavos=999, data=date(2026, 10, 31))      # mês anterior
    lancar(ana, centavos=1000, data=date(2026, 11, 1))      # primeiro dia
    lancar(ana, centavos=2000, data=date(2026, 11, 30))     # último dia
    lancar(ana, centavos=888, data=date(2026, 12, 1))       # mês seguinte
    lancar(ana, "Salário", tipo="receita", centavos=500000, data=date(2026, 11, 5))
    resumo = resumo_do_mes(ana.id, 2026, 11)
    assert (resumo.receitas, resumo.despesas, resumo.saldo, resumo.quantidade) == (500000, 3000, 497000, 3)


def test_saldo_pode_ser_negativo(ana):
    lancar(ana, centavos=5000, data=date(2026, 11, 2))
    assert resumo_do_mes(ana.id, 2026, 11).saldo == -5000


def test_resumo_de_mes_vazio(ana):
    resumo = resumo_do_mes(ana.id, 2026, 1)
    assert (resumo.receitas, resumo.despesas, resumo.saldo, resumo.quantidade) == (0, 0, 0, 0)


def test_resumo_de_fevereiro_bissexto(ana):
    lancar(ana, centavos=100, data=date(2028, 2, 29))
    lancar(ana, centavos=200, data=date(2028, 3, 1))
    assert resumo_do_mes(ana.id, 2028, 2).despesas == 100


# ---------- Gastos por categoria (RF10) ----------

def test_gastos_por_categoria_somam_ordenam_e_ignoram_receitas_e_outros_meses(ana):
    lancar(ana, "Alimentação", centavos=8000, data=date(2026, 11, 2))
    lancar(ana, "Alimentação", centavos=3550, data=date(2026, 11, 20))
    lancar(ana, "Moradia", centavos=20000, data=date(2026, 11, 5))
    lancar(ana, "Lazer", centavos=5000, data=date(2026, 11, 15))
    lancar(ana, "Salário", tipo="receita", centavos=500000, data=date(2026, 11, 1))
    lancar(ana, "Lazer", centavos=77777, data=date(2026, 10, 15))
    linhas = gastos_por_categoria(ana.id, 2026, 11)
    assert [(l.nome, l.centavos) for l in linhas] == [("Moradia", 20000), ("Alimentação", 11550), ("Lazer", 5000)]
    assert [l.decimos for l in linhas] == [547, 316, 137]


def test_soma_das_categorias_e_igual_ao_total_de_despesas_e_percentuais_fecham_em_100(ana):
    for dia, (cat, valor) in enumerate([("Alimentação", 3333), ("Lazer", 3333), ("Moradia", 3334),
                                         ("Saúde", 1), ("Transporte", 7)], start=1):
        lancar(ana, cat, centavos=valor, data=date(2026, 11, dia))
    linhas = gastos_por_categoria(ana.id, 2026, 11)
    assert sum(l.centavos for l in linhas) == resumo_do_mes(ana.id, 2026, 11).despesas
    assert sum(l.decimos for l in linhas) == 1000


def test_empate_de_valores_ordena_por_nome(ana):
    lancar(ana, "Moradia", centavos=1000, data=date(2026, 11, 1))
    lancar(ana, "Lazer", centavos=1000, data=date(2026, 11, 1))
    lancar(ana, "Alimentação", centavos=1000, data=date(2026, 11, 1))
    assert [l.nome for l in gastos_por_categoria(ana.id, 2026, 11)] == ["Alimentação", "Lazer", "Moradia"]


def test_mes_sem_despesas_devolve_lista_vazia(ana):
    lancar(ana, "Salário", tipo="receita", centavos=1000, data=date(2026, 11, 1))
    assert gastos_por_categoria(ana.id, 2026, 11) == []


@pytest.mark.parametrize(
    "valores, esperado",
    [([], []), ([0], [0]), ([5], [1000]), ([1, 1], [500, 500]), ([2500, 500], [833, 167])],
)
def test_distribuicao_de_percentuais_casos_conhecidos(valores, esperado):
    assert distribuir_em_decimos(valores) == esperado


def test_distribuicao_de_percentuais_sempre_soma_100_e_fica_a_menos_de_um_decimo_do_exato():
    sorteio = random.Random(42)
    for _ in range(300):
        valores = [sorteio.randint(1, 1_000_000) for _ in range(sorteio.randint(1, 12))]
        decimos = distribuir_em_decimos(valores)
        total = sum(valores)
        assert sum(decimos) == 1000
        assert all(abs(d - v * 1000 / total) < 1 for d, v in zip(decimos, valores))


# ---------- Maiores despesas (RF11) ----------

def test_maiores_despesas_do_mes_em_ordem_decrescente_limitadas_a_cinco(ana):
    for dia, valor in enumerate([100, 700, 300, 900, 500, 200, 800], start=1):
        lancar(ana, centavos=valor, data=date(2026, 11, dia), descricao=f"d{valor}")
    lancar(ana, "Salário", tipo="receita", centavos=999999, data=date(2026, 11, 10))
    lancar(ana, centavos=555555, data=date(2026, 10, 10))
    assert [l.valor_centavos for l in maiores_despesas(ana.id, 2026, 11)] == [900, 800, 700, 500, 300]
    assert len(maiores_despesas(ana.id, 2026, 11, limite=2)) == 2


def test_desempate_das_maiores_despesas_pela_data_mais_recente(ana):
    lancar(ana, centavos=1000, data=date(2026, 11, 3), descricao="antiga")
    lancar(ana, centavos=1000, data=date(2026, 11, 20), descricao="recente")
    assert [l.descricao for l in maiores_despesas(ana.id, 2026, 11)] == ["recente", "antiga"]


def test_maiores_despesas_de_mes_sem_despesas(ana):
    assert maiores_despesas(ana.id, 2026, 11) == []


# ---------- Comparação com o mês anterior (RF12) ----------

@pytest.mark.parametrize(
    "atual, anterior, esperado",
    [(11550, 10000, 155), (4, 3, 333), (9, 8, 125), (1, 16, -938), (0, 500, -1000), (500, 500, 0),
     (5, 0, None), (0, 0, None), (200, 100, 1000), (36550, 33000, 108)],
)
def test_variacao_percentual_em_decimos_com_arredondamento(atual, anterior, esperado):
    assert variacao_em_decimos(atual, anterior) == esperado


@pytest.fixture
def dois_meses(ana):
    lancar(ana, "Alimentação", centavos=10000, data=date(2026, 10, 10))
    lancar(ana, "Transporte", centavos=3000, data=date(2026, 10, 20))
    lancar(ana, "Moradia", centavos=20000, data=date(2026, 10, 5))
    lancar(ana, "Alimentação", centavos=8000, data=date(2026, 11, 2))
    lancar(ana, "Alimentação", centavos=3550, data=date(2026, 11, 20))
    lancar(ana, "Moradia", centavos=20000, data=date(2026, 11, 5))
    lancar(ana, "Lazer", centavos=5000, data=date(2026, 11, 15))
    lancar(ana, "Salário", tipo="receita", centavos=500000, data=date(2026, 11, 1))
    lancar(ana, "Lazer", centavos=99999, data=date(2026, 9, 15))   # dois meses antes: fora
    return ana


def test_comparacao_cobre_aumento_queda_igual_e_categoria_nova(dois_meses):
    linhas, total = comparar_com_mes_anterior(dois_meses.id, 2026, 11)
    por_nome = {l.nome: l for l in linhas}
    assert [l.nome for l in linhas] == ["Moradia", "Alimentação", "Lazer", "Transporte"]  # maior gasto atual primeiro

    alimentacao = por_nome["Alimentação"]
    assert (alimentacao.anterior, alimentacao.atual, alimentacao.variacao, alimentacao.variacao_decimos) == (10000, 11550, 1550, 155)
    transporte = por_nome["Transporte"]
    assert (transporte.anterior, transporte.atual, transporte.variacao, transporte.variacao_decimos) == (3000, 0, -3000, -1000)
    lazer = por_nome["Lazer"]
    assert (lazer.anterior, lazer.atual, lazer.variacao, lazer.variacao_decimos) == (0, 5000, 5000, None)
    moradia = por_nome["Moradia"]
    assert (moradia.variacao, moradia.variacao_decimos) == (0, 0)

    assert total.categoria_id is None
    assert (total.anterior, total.atual, total.variacao, total.variacao_decimos) == (33000, 36550, 3550, 108)


def test_comparacao_ignora_receitas_e_meses_mais_antigos(dois_meses):
    linhas, total = comparar_com_mes_anterior(dois_meses.id, 2026, 11)
    assert "Salário" not in [l.nome for l in linhas]
    assert total.anterior == 33000  # os R$ 999,99 de setembro não entram


def test_comparacao_de_janeiro_usa_dezembro_do_ano_anterior(ana):
    lancar(ana, centavos=1000, data=date(2026, 12, 31))
    lancar(ana, centavos=1500, data=date(2027, 1, 1))
    _, total = comparar_com_mes_anterior(ana.id, 2027, 1)
    assert (total.anterior, total.atual, total.variacao_decimos) == (1000, 1500, 500)


def test_comparacao_sem_dados_devolve_total_zerado(ana):
    linhas, total = comparar_com_mes_anterior(ana.id, 2026, 11)
    assert linhas == []
    assert (total.anterior, total.atual, total.variacao, total.variacao_decimos) == (0, 0, 0, None)


def test_comparacao_do_primeiro_mes_permitido_nao_quebra(ana):
    assert comparar_com_mes_anterior(ana.id, 2000, 1)[0] == []


# ---------- Isolamento entre usuários (RF03) ----------

def test_painel_nunca_mistura_dados_de_usuarios(dois_meses, beto):
    lancar(beto, "Lazer", centavos=123, data=date(2026, 11, 3))
    ana_id, beto_id = dois_meses.id, beto.id

    assert resumo_do_mes(beto_id, 2026, 11).despesas == 123
    assert resumo_do_mes(ana_id, 2026, 11).despesas == 36550
    assert [(l.nome, l.centavos) for l in gastos_por_categoria(beto_id, 2026, 11)] == [("Lazer", 123)]
    assert [l.valor_centavos for l in maiores_despesas(beto_id, 2026, 11)] == [123]
    _, total = comparar_com_mes_anterior(beto_id, 2026, 11)
    assert (total.anterior, total.atual) == (0, 123)


# ---------- Fronteiras do mês em todas as consultas ----------

@pytest.fixture
def nas_bordas(ana):
    """Despesas no último dia do mês anterior, no primeiro e no último dia do mês, e no dia seguinte."""
    lancar(ana, "Lazer", centavos=1, data=date(2026, 9, 30), descricao="fora: 30/09")
    lancar(ana, "Alimentação", centavos=10, data=date(2026, 10, 1), descricao="anterior: 01/10")
    lancar(ana, "Alimentação", centavos=20, data=date(2026, 10, 31), descricao="anterior: 31/10")
    lancar(ana, "Alimentação", centavos=100, data=date(2026, 11, 1), descricao="atual: 01/11")
    lancar(ana, "Alimentação", centavos=200, data=date(2026, 11, 30), descricao="atual: 30/11")
    lancar(ana, "Lazer", centavos=999, data=date(2026, 12, 1), descricao="fora: 01/12")
    return ana


def test_gastos_por_categoria_incluem_primeiro_e_ultimo_dia_e_excluem_os_vizinhos(nas_bordas):
    assert [(l.nome, l.centavos) for l in gastos_por_categoria(nas_bordas.id, 2026, 11)] == [("Alimentação", 300)]


def test_maiores_despesas_incluem_primeiro_e_ultimo_dia_e_excluem_os_vizinhos(nas_bordas):
    descricoes = {l.descricao for l in maiores_despesas(nas_bordas.id, 2026, 11)}
    assert descricoes == {"atual: 01/11", "atual: 30/11"}


def test_comparacao_usa_as_fronteiras_dos_dois_meses(nas_bordas):
    linhas, total = comparar_com_mes_anterior(nas_bordas.id, 2026, 11)
    assert [(l.nome, l.anterior, l.atual) for l in linhas] == [("Alimentação", 30, 300)]
    assert (total.anterior, total.atual) == (30, 300)   # 30/09 e 01/12 ficam de fora
