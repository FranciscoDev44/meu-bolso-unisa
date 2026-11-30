"""Conversão de valores monetários em centavos (RF04, RNF06)."""
import pytest

from app.services.dinheiro import centavos_para_campo, formatar_brl, para_centavos
from app.services.erros import ErroDeNegocio


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("25,90", 2590), ("25.90", 2590), ("25", 2500), ("0,01", 1), ("0,10", 10),
        ("12,5", 1250), ("12.5", 1250), ("1.234,56", 123456), ("1234,56", 123456),
        ("1234.56", 123456), ("1.234", 123400), ("1.234.567", 123456700), ("1.000,00", 100000),
        ("R$ 10,00", 1000), ("  R$10  ", 1000), ("19,99", 1999), ("9999999,99", 999_999_999),
        ("007,50", 750),
    ],
)
def test_formatos_validos(texto, esperado):
    assert para_centavos(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    ["", "   ", None, "abc", "0", "0,00", "-5", "-5,00", "1,2,3", "1.2.3", "1.23.456", "12,345",
     "1,234.56", "12,", ",50", ".5", "1e3", "NaN", "inf", "10000000,00", "1000.000,00",
     "١٢,٥٠", "12,50\x00", "R$"],
)
def test_formatos_invalidos_sao_recusados(texto):
    with pytest.raises(ErroDeNegocio):
        para_centavos(texto)


def test_nao_ha_erro_de_ponto_flutuante():
    assert para_centavos("0,10") + para_centavos("0,20") == para_centavos("0,30")
    assert sum(para_centavos("0,10") for _ in range(10)) == 100


@pytest.mark.parametrize(
    "centavos, texto",
    [(0, "R$ 0,00"), (1, "R$ 0,01"), (99, "R$ 0,99"), (2590, "R$ 25,90"), (123456, "R$ 1.234,56"),
     (100000000, "R$ 1.000.000,00"), (None, "R$ 0,00"), (-2590, "-R$ 25,90")],
)
def test_formatacao_em_reais(centavos, texto):
    assert formatar_brl(centavos) == texto


@pytest.mark.parametrize("centavos", [1, 99, 100, 2590, 123456, 999_999_999])
def test_ida_e_volta_entre_campo_e_centavos(centavos):
    assert para_centavos(centavos_para_campo(centavos)) == centavos


from app.services.dinheiro import formatar_brl_com_sinal, formatar_percentual  # noqa: E402


@pytest.mark.parametrize(
    "centavos, texto",
    [(1550, "+R$ 15,50"), (-1550, "−R$ 15,50"), (0, "R$ 0,00"), (None, "R$ 0,00"), (123456, "+R$ 1.234,56")],
)
def test_formatacao_de_variacao_em_reais(centavos, texto):
    assert formatar_brl_com_sinal(centavos) == texto


@pytest.mark.parametrize(
    "decimos, sinal, texto",
    [(345, False, "34,5%"), (1000, False, "100,0%"), (0, False, "0,0%"), (5, False, "0,5%"),
     (155, True, "+15,5%"), (-1000, True, "−100,0%"), (0, True, "0,0%"), (-938, False, "−93,8%")],
)
def test_formatacao_de_percentual(decimos, sinal, texto):
    assert formatar_percentual(decimos, com_sinal=sinal) == texto
