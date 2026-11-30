"""Tela do painel mensal (RF09 a RF12): conteúdo, navegação, consistência com a lista e segurança."""
import json
import re
from datetime import date
from html import unescape

import pytest

from app.models.lancamento import Lancamento
from app.services import datas, lancamento_service
from tests.conftest import criar_cliente_logado, id_da_categoria, id_do_usuario

ANA, BETO = "ana@exemplo.com", "beto@exemplo.com"


def texto(resposta):
    return resposta.get_data(as_text=True)


def limpo(resposta_ou_html):
    """Texto visível: sem tags e com espaços normalizados."""
    html = texto(resposta_ou_html) if hasattr(resposta_ou_html, "get_data") else resposta_ou_html
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def lancar(email, categoria, centavos, data, tipo="despesa", descricao=""):
    return lancamento_service.criar(
        id_do_usuario(email), tipo=tipo, valor_centavos=centavos, data=data,
        categoria_id=id_da_categoria(email, categoria), descricao=descricao, forma_pagamento="pix",
    )


@pytest.fixture(autouse=True)
def hoje_fixo(monkeypatch):
    """Congela "hoje" em 15/11/2026 para o mês padrão do painel ser previsível."""
    monkeypatch.setattr(datas, "hoje", lambda: date(2026, 11, 15))


@pytest.fixture
def cenario(cliente_a):
    lancar(ANA, "Alimentação", 10000, date(2026, 10, 10), descricao="Mercado outubro")
    lancar(ANA, "Transporte", 3000, date(2026, 10, 20))
    lancar(ANA, "Moradia", 20000, date(2026, 10, 5))
    lancar(ANA, "Alimentação", 8000, date(2026, 11, 2), descricao="Mercado novembro")
    lancar(ANA, "Alimentação", 3550, date(2026, 11, 20), descricao="Padaria")
    lancar(ANA, "Moradia", 20000, date(2026, 11, 5), descricao="Aluguel")
    lancar(ANA, "Lazer", 5000, date(2026, 11, 15), descricao="Cinema")
    lancar(ANA, "Salário", 500000, date(2026, 11, 1), tipo="receita", descricao="Salário novembro")
    return cliente_a


# ---------- Acesso ----------

def test_visitante_e_redirecionado_ao_login(client):
    resposta = client.get("/painel/")
    assert resposta.status_code == 302 and "/entrar" in resposta.headers["Location"]


def test_arquivos_estaticos_do_grafico_sao_servidos(client):
    for caminho in ("/static/vendor/chartjs/chart.umd.js", "/static/js/painel.js"):
        assert client.get(caminho).status_code == 200


# ---------- Resumo (RF09) ----------

def test_mes_padrao_e_o_mes_atual_com_resumo_correto(cenario):
    pagina = limpo(cenario.get("/painel/"))
    assert "Novembro de 2026" in pagina
    assert "Receitas R$ 5.000,00" in pagina
    assert "Despesas R$ 365,50" in pagina
    assert "Saldo do mês R$ 4.634,50" in pagina
    assert "Voltar ao mês atual" not in pagina


def test_saldo_negativo_aparece_com_sinal(cliente_a):
    lancar(ANA, "Lazer", 5000, date(2026, 11, 2))
    assert "Saldo do mês −R$ 50,00" in limpo(cliente_a.get("/painel/"))


def test_mes_explicito_na_url(cenario):
    pagina = limpo(cenario.get("/painel/", query_string={"mes": "2026-10"}))
    assert "Outubro de 2026" in pagina and "Despesas R$ 330,00" in pagina and "Receitas R$ 0,00" in pagina
    assert "Voltar ao mês atual" in pagina


def test_mes_invalido_mostra_aviso_e_cai_no_mes_atual(cenario):
    for invalido in ("2026-13", "abc", "1999-01", "2026-11'; DROP TABLE lancamentos;--"):
        resposta = cenario.get("/painel/", query_string={"mes": invalido})
        assert resposta.status_code == 200
        assert "Mês inválido. Use o formato AAAA-MM" in texto(resposta)
        assert "Novembro de 2026" in limpo(resposta)
    assert Lancamento.query.count() == 8


# ---------- Gastos por categoria (RF10) ----------

def test_tabela_de_categorias_com_valor_percentual_e_total(cenario):
    pagina = limpo(cenario.get("/painel/"))
    assert "Moradia R$ 200,00 54,7%" in pagina
    assert "Alimentação R$ 115,50 31,6%" in pagina
    assert "Lazer R$ 50,00 13,7%" in pagina
    assert "Total R$ 365,50 100,0%" in pagina
    assert pagina.index("Moradia R$ 200,00") < pagina.index("Alimentação R$ 115,50") < pagina.index("Lazer R$ 50,00")


def test_dados_do_grafico_batem_com_a_tabela(cenario):
    html = texto(cenario.get("/painel/"))
    achado = re.search(r'<script type="application/json" id="dados-grafico">(.*?)</script>', html, re.S)
    dados = json.loads(achado.group(1))
    assert dados["rotulos"] == ["Moradia", "Alimentação", "Lazer"]
    assert dados["valores"] == [20000, 11550, 5000]
    assert dados["textos"][0] == "R$ 200,00 (54,7%)"
    assert "grafico-categorias" in html and "vendor/chartjs/chart.umd.js" in html and "js/painel.js" in html
    assert 'role="img"' in html and "aria-label=\"Gráfico de barras" in html


def test_link_da_categoria_leva_a_lista_com_o_mesmo_total(cenario):
    html = texto(cenario.get("/painel/"))
    achado = re.search(r'href="(/lancamentos/\?[^"]*)"\s+aria-label="Ver os lançamentos de Alimentação', html)
    assert achado, "link de Alimentação não encontrado"
    destino = unescape(achado.group(1))
    assert "tipo=despesa" in destino and "data_inicio=2026-11-01" in destino and "data_fim=2026-11-30" in destino
    lista = limpo(cenario.get(destino))
    assert "Despesas R$ 115,50" in lista                      # o mesmo valor da tabela do painel
    assert "Mercado novembro" in lista and "Padaria" in lista
    assert "Mercado outubro" not in lista and "Aluguel" not in lista


def test_total_do_painel_e_igual_ao_total_da_lista_no_mesmo_periodo(cenario):
    painel = limpo(cenario.get("/painel/"))
    lista = limpo(cenario.get("/lancamentos/", query_string={"data_inicio": "2026-11-01", "data_fim": "2026-11-30"}))
    for trecho in ("Receitas R$ 5.000,00", "Despesas R$ 365,50"):
        assert trecho in painel and trecho in lista


# ---------- Maiores despesas (RF11) ----------

def test_maiores_despesas_do_mes(cenario):
    pagina = limpo(cenario.get("/painel/"))
    secao = pagina[pagina.index("Maiores despesas do mês"):pagina.index("Comparação com o mês anterior")]
    ordem = [secao.index(t) for t in ("Aluguel", "Mercado novembro", "Cinema", "Padaria")]
    assert ordem == sorted(ordem)
    assert "Salário novembro" not in secao and "Mercado outubro" not in secao


# ---------- Comparação com o mês anterior (RF12) ----------

def test_comparacao_mostra_variacao_em_valor_e_percentual(cenario):
    pagina = limpo(cenario.get("/painel/"))
    secao = pagina[pagina.index("Comparação com o mês anterior"):]
    assert "Outubro de 2026" in secao and "Novembro de 2026" in secao
    assert "Alimentação R$ 100,00 R$ 115,50 Aumentou +R$ 15,50 (+15,5%)" in secao
    assert "Transporte R$ 30,00 R$ 0,00 Diminuiu −R$ 30,00 (−100,0%)" in secao
    assert "Lazer R$ 0,00 R$ 50,00 Aumentou +R$ 50,00 (sem gasto no mês anterior)" in secao
    assert "Moradia R$ 200,00 R$ 200,00 sem variação" in secao
    assert "Total de despesas R$ 330,00 R$ 365,50 Aumentou +R$ 35,50 (+10,8%)" in secao


# ---------- Navegação entre meses ----------

def test_links_de_mes_anterior_e_seguinte(cenario):
    html = texto(cenario.get("/painel/"))
    assert "mes=2026-10" in html and "mes=2026-12" in html
    assert 'aria-label="Mês anterior: outubro de 2026"' in html


def test_navegacao_atravessa_a_virada_do_ano(cenario):
    assert 'aria-label="Mês anterior: dezembro de 2026"' in texto(cenario.get("/painel/", query_string={"mes": "2027-01"}))
    assert "mes=2027-01" in texto(cenario.get("/painel/", query_string={"mes": "2026-12"}))


def test_limites_do_calendario_nao_oferecem_link_inexistente(cenario):
    primeiro = texto(cenario.get("/painel/", query_string={"mes": "2000-01"}))
    ultimo = texto(cenario.get("/painel/", query_string={"mes": "2100-12"}))
    assert "Mês anterior" not in primeiro and "Próximo mês" in primeiro
    assert "Próximo mês" not in ultimo and "Mês anterior" in ultimo


def test_seletor_de_mes_traz_o_mes_exibido(cenario):
    html = texto(cenario.get("/painel/", query_string={"mes": "2026-10"}))
    assert 'name="mes"' in html and 'value="2026-10"' in html


# ---------- Estados vazios ----------

def test_mes_sem_lancamentos_orienta_o_usuario(cliente_a):
    resposta = cliente_a.get("/painel/", query_string={"mes": "2026-01"})
    pagina, html = limpo(resposta), texto(resposta)
    assert "Nenhum lançamento em janeiro de 2026." in pagina
    assert "Registrar lançamento" in pagina
    assert "chart.umd.js" not in html and "Para onde foi o dinheiro" not in pagina


def test_mes_so_com_receitas_avisa_que_nao_ha_despesas(cliente_a):
    lancar(ANA, "Salário", 100000, date(2026, 8, 5), tipo="receita")
    resposta = cliente_a.get("/painel/", query_string={"mes": "2026-08"})
    assert "Nenhuma despesa registrada em agosto de 2026." in limpo(resposta)
    assert "chart.umd.js" not in texto(resposta)


def test_mes_sem_gasto_mas_com_mes_anterior_ainda_mostra_a_comparacao(cliente_a):
    lancar(ANA, "Lazer", 4000, date(2026, 10, 3))
    pagina = limpo(cliente_a.get("/painel/"))
    assert "Nenhum lançamento em novembro de 2026." in pagina
    assert "Lazer R$ 40,00 R$ 0,00 Diminuiu −R$ 40,00 (−100,0%)" in pagina


# ---------- Isolamento (RF03) e segurança ----------

def test_painel_de_um_usuario_nao_mostra_dados_de_outro(cenario, cliente_b):
    pagina = limpo(cliente_b.get("/painel/"))
    assert "Nenhum lançamento em novembro de 2026." in pagina
    for segredo in ("R$ 5.000,00", "R$ 365,50", "Aluguel", "Moradia R$"):
        assert segredo not in pagina
    pagina_outubro = limpo(cliente_b.get("/painel/", query_string={"mes": "2026-10"}))
    assert "Mercado outubro" not in pagina_outubro and "R$ 330,00" not in pagina_outubro


def test_nome_de_categoria_malicioso_nao_executa_no_painel(cliente_a):
    cliente_a.post("/categorias/nova", data={"nome": "</script><script>alert(1)</script>", "tipo": "despesa"})
    lancar(ANA, "</script><script>alert(1)</script>", 1000, date(2026, 11, 2))
    html = texto(cliente_a.get("/painel/"))
    assert "</script><script>alert(1)" not in html
    assert "&lt;/script&gt;" in html          # na tabela, como texto
    assert "\\u003c/script\\u003e" in html     # nos dados do gráfico, escapado


def test_painel_exige_apenas_leitura_nao_aceita_post(cenario):
    assert cenario.post("/painel/", data={"mes": "2026-10"}).status_code == 405
