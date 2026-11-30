"""Conversão e formatação de valores monetários.

Os valores são guardados como centavos inteiros, o que evita os erros de
arredondamento do ponto flutuante (RNF06).
"""
import re
from decimal import Decimal

from app.services.erros import ErroDeNegocio

VALOR_MAXIMO_CENTAVOS = 999_999_999  # R$ 9.999.999,99

_PADRAO_DECIMAL = re.compile(r"^\d+(\.\d{1,2})?$", re.ASCII)
_PADRAO_MILHAR = re.compile(r"^\d{1,3}(\.\d{3})+$", re.ASCII)


def para_centavos(texto):
    """Converte um texto como "1.234,56", "12,5" ou "12.50" em centavos inteiros.

    Regras: "," é separador decimal; "." só é decimal quando há uma única ocorrência
    seguida de 1 ou 2 dígitos; caso contrário "." é separador de milhar (grupos de 3).
    Valores zero, negativos ou acima do limite são recusados.
    """
    bruto = re.sub(r"\s+", "", str(texto or "")).replace("R$", "")
    if not bruto:
        raise ErroDeNegocio("Informe o valor.")

    if "," in bruto:
        inteiro, _, decimal = bruto.rpartition(",")
        if "," in inteiro or (inteiro and "." in inteiro and not _PADRAO_MILHAR.match(inteiro)):
            raise ErroDeNegocio("Valor inválido. Use o formato 1234,56.")
        normalizado = inteiro.replace(".", "") + "." + decimal
    elif _PADRAO_MILHAR.match(bruto):
        normalizado = bruto.replace(".", "")
    else:
        normalizado = bruto

    if not _PADRAO_DECIMAL.match(normalizado):
        raise ErroDeNegocio("Valor inválido. Use apenas números, como 1234,56.")

    centavos = int((Decimal(normalizado) * 100).to_integral_value())
    if centavos <= 0:
        raise ErroDeNegocio("O valor deve ser maior que zero.")
    if centavos > VALOR_MAXIMO_CENTAVOS:
        raise ErroDeNegocio("O valor máximo permitido é R$ 9.999.999,99.")
    return centavos


def formatar_brl(centavos):
    """Formata centavos como moeda brasileira: 123456 -> "R$ 1.234,56"."""
    centavos = int(centavos or 0)
    sinal = "-" if centavos < 0 else ""
    reais, resto = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{resto:02d}"


def centavos_para_campo(centavos):
    """Valor para preencher o campo de edição: 123456 -> "1234,56"."""
    reais, resto = divmod(int(centavos), 100)
    return f"{reais},{resto:02d}"


def formatar_brl_com_sinal(centavos):
    """Variações: 1500 -> "+R$ 15,00"; -1500 -> "−R$ 15,00"; 0 -> "R$ 0,00"."""
    centavos = int(centavos or 0)
    if centavos == 0:
        return "R$ 0,00"
    return ("+" if centavos > 0 else "−") + formatar_brl(abs(centavos))


def formatar_percentual(decimos, com_sinal=False):
    """Formata décimos de ponto percentual: 345 -> "34,5%"; com_sinal: 155 -> "+15,5%"."""
    decimos = int(decimos)
    sinal = ""
    if decimos < 0:
        sinal = "−"
    elif com_sinal and decimos > 0:
        sinal = "+"
    inteiro, resto = divmod(abs(decimos), 10)
    return f"{sinal}{inteiro},{resto}%"
