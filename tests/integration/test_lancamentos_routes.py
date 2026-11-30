"""Telas de lançamentos (RF04 a RF08), isolamento (RF03), validação e segurança."""
from datetime import date

import pytest

from app.extensions import db
from app.models.lancamento import Lancamento
from app.services import lancamento_service
from tests.conftest import criar_cliente_logado, id_da_categoria, id_do_usuario

ANA, BETO = "ana@exemplo.com", "beto@exemplo.com"


def texto(resposta):
    return resposta.get_data(as_text=True)


def postar(cliente, email=ANA, caminho="/lancamentos/novo", **alteracoes):
    dados = {"tipo": "despesa", "valor": "25,90", "data": "2026-11-10", "forma_pagamento": "pix",
             "descricao": "Almoço", "categoria_id": id_da_categoria(email, "Alimentação")}
    dados.update(alteracoes)
    return cliente.post(caminho, data=dados)


def lancar(email, nome_categoria="Alimentação", *, tipo="despesa", centavos=1000,
           data=date(2026, 11, 10), forma="pix", descricao="Teste"):
    return lancamento_service.criar(
        id_do_usuario(email), tipo=tipo, valor_centavos=centavos, data=data,
        categoria_id=id_da_categoria(email, nome_categoria), descricao=descricao, forma_pagamento=forma,
    )


ROTAS_PROTEGIDAS = ["/lancamentos/", "/lancamentos/novo", "/lancamentos/1/editar", "/lancamentos/1/excluir"]


@pytest.mark.parametrize("caminho", ROTAS_PROTEGIDAS)
def test_visitante_e_redirecionado_ao_login(client, caminho):
    resposta = client.get(caminho)
    assert resposta.status_code == 302 and "/entrar" in resposta.headers["Location"]


@pytest.mark.parametrize("caminho", ["/lancamentos/novo", "/lancamentos/1/editar", "/lancamentos/1/excluir"])
def test_visitante_nao_consegue_enviar_formularios(client, caminho):
    resposta = client.post(caminho, data={"valor": "10"})
    assert resposta.status_code == 302 and "/entrar" in resposta.headers["Location"]
    assert Lancamento.query.count() == 0


# ---------- Criar (RF04) ----------

def test_formulario_agrupa_categorias_por_tipo(cliente_a):
    tela = texto(cliente_a.get("/lancamentos/novo"))
    assert '<optgroup label="Despesas">' in tela and '<optgroup label="Receitas">' in tela
    assert "Salário" in tela


def test_criar_despesa_e_ve_na_lista_com_sinal(cliente_a):
    resposta = postar(cliente_a)
    assert resposta.status_code == 302 and resposta.headers["Location"].endswith("/lancamentos/")
    lista = texto(cliente_a.get("/lancamentos/"))
    assert "−R$ 25,90" in lista and "Almoço" in lista and "10/11/2026" in lista
    assert "Pix" in lista and "Alimentação" in lista
    assert Lancamento.query.one().valor_centavos == 2590


def test_criar_receita(cliente_a):
    postar(cliente_a, tipo="receita", valor="1.250,00", descricao="Freela",
           categoria_id=id_da_categoria(ANA, "Salário"), forma_pagamento="boleto")
    lista = texto(cliente_a.get("/lancamentos/"))
    assert "+R$ 1.250,00" in lista and "Boleto" in lista
    assert Lancamento.query.one().valor_centavos == 125000


def test_mensagem_de_sucesso_ao_salvar(cliente_a):
    resposta = cliente_a.post("/lancamentos/novo", data={
        "tipo": "despesa", "valor": "10", "data": "2026-11-10", "forma_pagamento": "pix",
        "categoria_id": id_da_categoria(ANA, "Lazer")}, follow_redirects=True)
    assert "Lançamento salvo." in texto(resposta)


@pytest.mark.parametrize(
    "alteracao, mensagem",
    [
        ({"valor": ""}, "Informe o valor."),
        ({"valor": "abc"}, "Valor inválido"),
        ({"valor": "0"}, "maior que zero"),
        ({"valor": "-5"}, "Valor inválido"),
        ({"valor": "10000000,00"}, "valor máximo"),
        ({"data": ""}, "Informe a data."),
        ({"data": "2026-02-30"}, "Informe uma data válida."),
        ({"data": "10/11/2026"}, "Informe uma data válida."),
        ({"data": "1999-12-31"}, "A data deve estar entre 2000 e 2100."),
        ({"tipo": "invalido"}, "Escolha uma opção válida da lista."),
        ({"tipo": ""}, "Escolha se é receita ou despesa."),
        ({"forma_pagamento": "cheque"}, "Escolha uma opção válida da lista."),
        ({"categoria_id": "abc"}, "Escolha uma opção válida da lista."),
        ({"categoria_id": "999999"}, "Escolha uma opção válida da lista."),
        ({"categoria_id": ""}, "Escolha uma categoria."),
        ({"descricao": "x" * 201}, "até 200 caracteres"),
    ],
)
def test_dados_invalidos_mostram_erro_e_nao_gravam(cliente_a, alteracao, mensagem):
    resposta = postar(cliente_a, **alteracao)
    assert resposta.status_code == 200
    assert mensagem in texto(resposta)
    assert Lancamento.query.count() == 0


def test_categoria_de_tipo_diferente_e_recusada_com_mensagem(cliente_a):
    resposta = postar(cliente_a, tipo="receita")  # categoria Alimentação é de despesa
    assert resposta.status_code == 200
    assert "não é de receita" in texto(resposta)
    assert Lancamento.query.count() == 0


def test_formulario_com_erro_mantem_o_que_foi_digitado(cliente_a):
    resposta = postar(cliente_a, valor="abc", descricao="Mercado do bairro")
    assert 'value="abc"' in texto(resposta) and 'value="Mercado do bairro"' in texto(resposta)


# ---------- Editar e excluir (RF05) ----------

def test_editar_preenche_o_formulario_e_salva(cliente_a):
    lancamento = lancar(ANA, centavos=2590, descricao="Original")
    tela = texto(cliente_a.get(f"/lancamentos/{lancamento.id}/editar"))
    assert 'value="25,90"' in tela and 'value="Original"' in tela and 'value="2026-11-10"' in tela

    resposta = postar(cliente_a, caminho=f"/lancamentos/{lancamento.id}/editar", valor="99,99", descricao="Alterado")
    assert resposta.status_code == 302
    db.session.expire_all()
    atualizado = db.session.get(Lancamento, lancamento.id)
    assert (atualizado.valor_centavos, atualizado.descricao) == (9999, "Alterado")
    assert Lancamento.query.count() == 1


def test_editar_com_erro_nao_altera_o_registro(cliente_a):
    lancamento = lancar(ANA, centavos=2590)
    resposta = postar(cliente_a, caminho=f"/lancamentos/{lancamento.id}/editar", valor="0")
    assert "maior que zero" in texto(resposta)
    db.session.expire_all()
    assert db.session.get(Lancamento, lancamento.id).valor_centavos == 2590


def test_excluir_pede_confirmacao_e_depois_remove(cliente_a):
    lancamento = lancar(ANA, centavos=2590, descricao="Para apagar")
    tela = texto(cliente_a.get(f"/lancamentos/{lancamento.id}/excluir"))
    assert "Excluir este lançamento?" in tela and "Para apagar" in tela and "R$ 25,90" in tela
    assert Lancamento.query.count() == 1  # abrir a confirmação não apaga nada
    resposta = cliente_a.post(f"/lancamentos/{lancamento.id}/excluir", follow_redirects=True)
    assert "Lançamento excluído." in texto(resposta)
    assert Lancamento.query.count() == 0


# ---------- Isolamento entre usuários (RF03) ----------

def test_usuario_nao_ve_nem_altera_lancamentos_de_outro(cliente_a, cliente_b):
    lancamento = lancar(ANA, centavos=8888, descricao="Segredo da Ana")
    assert "Segredo da Ana" in texto(cliente_a.get("/lancamentos/"))

    lista_b = texto(cliente_b.get("/lancamentos/"))
    assert "Segredo da Ana" not in lista_b and "88,88" not in lista_b

    assert cliente_b.get(f"/lancamentos/{lancamento.id}/editar").status_code == 404
    assert postar(cliente_b, email=BETO, caminho=f"/lancamentos/{lancamento.id}/editar", valor="1").status_code == 404
    assert cliente_b.get(f"/lancamentos/{lancamento.id}/excluir").status_code == 404
    assert cliente_b.post(f"/lancamentos/{lancamento.id}/excluir").status_code == 404

    db.session.expire_all()
    intacto = db.session.get(Lancamento, lancamento.id)
    assert (intacto.valor_centavos, intacto.descricao, intacto.usuario_id) == (8888, "Segredo da Ana", id_do_usuario(ANA))


def test_usuario_nao_cria_lancamento_com_categoria_de_outro(cliente_a, cliente_b):
    categoria_da_ana = id_da_categoria(ANA, "Alimentação")
    resposta = postar(cliente_b, email=BETO, categoria_id=categoria_da_ana)
    assert resposta.status_code == 200
    assert "Escolha uma opção válida da lista." in texto(resposta)
    assert Lancamento.query.count() == 0


def test_totais_de_um_usuario_nao_incluem_os_de_outro(cliente_a, cliente_b):
    lancar(ANA, centavos=500000, tipo="receita", nome_categoria="Salário")
    lancar(ANA, centavos=1000)
    pagina_b = texto(cliente_b.get("/lancamentos/"))
    assert "R$ 5.000,00" not in pagina_b and "R$ 10,00" not in pagina_b
    assert "Você ainda não registrou nenhum lançamento." in pagina_b


def test_filtro_por_categoria_de_outro_usuario_e_recusado(cliente_a, cliente_b):
    lancar(ANA, descricao="Da Ana")
    resposta = cliente_b.get("/lancamentos/", query_string={"categoria_id": id_da_categoria(ANA, "Alimentação")})
    assert "Escolha uma opção válida da lista." in texto(resposta)
    assert "Da Ana" not in texto(resposta)


# ---------- Lista, filtros, totais e paginação (RF06, RF08) ----------

def test_lista_vazia_orienta_o_usuario(cliente_a):
    tela = texto(cliente_a.get("/lancamentos/"))
    assert "Você ainda não registrou nenhum lançamento." in tela
    assert "Registrar o primeiro lançamento" in tela


@pytest.fixture
def cenario(cliente_a):
    lancar(ANA, "Alimentação", centavos=1000, data=date(2026, 10, 5), forma="pix", descricao="Mercado outubro")
    lancar(ANA, "Alimentação", centavos=2050, data=date(2026, 11, 5), forma="credito", descricao="Restaurante")
    lancar(ANA, "Lazer", centavos=3000, data=date(2026, 11, 15), forma="pix", descricao="Cinema")
    lancar(ANA, "Salário", tipo="receita", centavos=500000, data=date(2026, 11, 1), forma="boleto", descricao="Salário novembro")
    return cliente_a


def test_totais_sem_filtro(cenario):
    tela = texto(cenario.get("/lancamentos/"))
    assert "R$ 5.000,00" in tela        # receitas
    assert "R$ 60,50" in tela           # despesas
    assert "R$ 4.939,50" in tela        # saldo


def test_filtro_por_tipo(cenario):
    tela = texto(cenario.get("/lancamentos/", query_string={"tipo": "receita"}))
    assert "Salário novembro" in tela
    assert "Restaurante" not in tela and "Cinema" not in tela
    assert "Limpar filtros" in tela


def test_filtro_por_categoria(cenario):
    tela = texto(cenario.get("/lancamentos/", query_string={"categoria_id": id_da_categoria(ANA, "Lazer")}))
    assert "Cinema" in tela and "Restaurante" not in tela


def test_filtro_por_periodo_e_totais_acompanham_o_filtro(cenario):
    tela = texto(cenario.get("/lancamentos/", query_string={"data_inicio": "2026-11-01", "data_fim": "2026-11-30"}))
    assert "Mercado outubro" not in tela
    assert {"Restaurante", "Cinema", "Salário novembro"} <= {t for t in ("Restaurante", "Cinema", "Salário novembro") if t in tela}
    assert "R$ 50,50" in tela           # despesas de novembro: 20,50 + 30,00
    assert "R$ 5.000,00" in tela


def test_filtro_por_forma_de_pagamento_e_combinacao(cenario):
    tela = texto(cenario.get("/lancamentos/", query_string={"forma_pagamento": "pix", "tipo": "despesa",
                                                            "data_inicio": "2026-11-01"}))
    assert "Cinema" in tela
    assert "Mercado outubro" not in tela and "Restaurante" not in tela


def test_filtro_sem_resultado_mostra_mensagem(cenario):
    tela = texto(cenario.get("/lancamentos/", query_string={"data_inicio": "2030-01-01"}))
    assert "Nenhum lançamento corresponde aos filtros escolhidos." in tela


@pytest.mark.parametrize(
    "parametros, mensagem",
    [
        ({"data_inicio": "2026-02-30"}, "Informe uma data válida."),
        ({"tipo": "invalido"}, "Escolha uma opção válida da lista."),
        ({"forma_pagamento": "cheque"}, "Escolha uma opção válida da lista."),
        ({"categoria_id": "abc"}, "Escolha uma opção válida da lista."),
    ],
)
def test_filtro_invalido_mostra_erro_sem_quebrar_a_pagina(cenario, parametros, mensagem):
    resposta = cenario.get("/lancamentos/", query_string=parametros)
    assert resposta.status_code == 200
    assert mensagem in texto(resposta)
    assert "Restaurante" in texto(resposta)  # sem filtro válido, mostra tudo


def test_periodo_invertido_mostra_alerta(cenario):
    resposta = cenario.get("/lancamentos/", query_string={"data_inicio": "2026-12-01", "data_fim": "2026-01-01"})
    assert resposta.status_code == 200
    assert "A data inicial não pode ser depois da data final." in texto(resposta)


def test_paginacao_com_filtros_preservados(cliente_a):
    for dia in range(1, 26):
        lancar(ANA, centavos=100, data=date(2026, 10, dia), descricao=f"Item {dia:02d}")
    primeira = texto(cliente_a.get("/lancamentos/"))
    assert "Página 1 de 2" in primeira and "25 lançamentos" in primeira
    assert "Item 25" in primeira and "Item 05" not in primeira
    assert "pagina=2" in primeira and "Anterior" not in primeira

    segunda = texto(cliente_a.get("/lancamentos/", query_string={"pagina": 2}))
    assert "Item 05" in segunda and "Item 25" not in segunda
    assert "Anterior" in segunda and "Próxima" not in segunda

    filtrada = texto(cliente_a.get("/lancamentos/", query_string={"tipo": "despesa"}))
    assert "tipo=despesa" in filtrada and "pagina=2" in filtrada
    assert "R$ 25,00" in filtrada  # total de todos os 25, não só da página


@pytest.mark.parametrize("pagina", ["abc", "-3", "0", "999999"])
def test_pagina_invalida_nao_quebra(cliente_a, pagina):
    lancar(ANA)
    assert cliente_a.get("/lancamentos/", query_string={"pagina": pagina}).status_code == 200


# ---------- Segurança e persistência ----------

def test_descricao_com_html_e_exibida_como_texto(cliente_a):
    postar(cliente_a, descricao="<img src=x onerror=alert(1)>")
    lista = texto(cliente_a.get("/lancamentos/"))
    assert "<img src=x" not in lista
    assert "&lt;img src=x onerror=alert(1)&gt;" in lista


def test_texto_de_injecao_de_sql_na_descricao_e_nos_filtros(cliente_a):
    postar(cliente_a, descricao="'); DROP TABLE lancamentos;--")
    assert Lancamento.query.count() == 1
    resposta = cliente_a.get("/lancamentos/", query_string={"tipo": "' OR '1'='1", "data_inicio": "1; DROP TABLE x"})
    assert resposta.status_code == 200
    assert Lancamento.query.count() == 1


def test_formularios_exigem_token_csrf(app_csrf):
    cliente = app_csrf.test_client()
    for caminho in ("/lancamentos/novo", "/lancamentos/1/excluir", "/categorias/nova"):
        assert cliente.post(caminho, data={"valor": "10"}).status_code == 400


def test_lancamentos_persistem_apos_recriar_a_aplicacao(app, cliente_a):
    from app import create_app
    postar(cliente_a, descricao="Persistente")
    db.session.remove()
    outra = create_app("testing", {"SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"]})
    with outra.app_context():
        assert [l.descricao for l in Lancamento.query.all()] == ["Persistente"]
        db.session.remove()


def test_menu_leva_ao_painel_aos_lancamentos_e_as_categorias(cliente_a):
    tela = texto(cliente_a.get("/painel/"))
    for destino in ("/painel/", "/lancamentos/", "/categorias/"):
        assert f'href="{destino}"' in tela


def test_editar_com_categoria_de_outro_tipo_mostra_mensagem_e_nao_altera(cliente_a):
    lancamento = lancar(ANA, centavos=2590)
    resposta = postar(cliente_a, caminho=f"/lancamentos/{lancamento.id}/editar", tipo="receita")
    assert resposta.status_code == 200
    assert "não é de receita" in texto(resposta)
    db.session.expire_all()
    assert db.session.get(Lancamento, lancamento.id).tipo == "despesa"
