"""Campos de formulário com mensagens de erro em português."""
from datetime import datetime

from wtforms import DateField, RadioField, SelectField
from wtforms.fields import SelectChoice
from wtforms.validators import ValidationError

MENSAGEM_OPCAO_INVALIDA = "Escolha uma opção válida da lista."
MENSAGEM_DATA_INVALIDA = "Informe uma data válida."


class _OpcoesEmPortugues:
    """Troca as mensagens em inglês do WTForms pelas mensagens em português."""

    def _valores_validos(self):
        return {self.coerce(opcao.value) for opcao in (self.choices or [])}

    def pre_validate(self, form):
        if self.process_errors:  # a conversão já gerou a mensagem; evita repeti-la
            return
        if self.data not in self._valores_validos():
            raise ValidationError(MENSAGEM_OPCAO_INVALIDA)

    def process_formdata(self, valuelist):
        if not valuelist:
            return
        try:
            self.data = self.coerce(valuelist[0])
        except (ValueError, TypeError):
            self.data = None
            raise ValueError(MENSAGEM_OPCAO_INVALIDA)


class SelecaoPtBr(_OpcoesEmPortugues, SelectField):
    pass


class RadioPtBr(_OpcoesEmPortugues, RadioField):
    pass


class DataPtBr(DateField):
    """Campo de data no formato AAAA-MM-DD (o que o navegador envia). Vazio vira None."""

    def process_formdata(self, valuelist):
        if not valuelist or not valuelist[0].strip():
            self.data = None
            return
        try:
            self.data = datetime.strptime(valuelist[0].strip(), "%Y-%m-%d").date()
        except ValueError:
            self.data = None
            raise ValueError(MENSAGEM_DATA_INVALIDA)


def inteiro_ou_vazio(valor):
    """coerce para listas cujo primeiro item ("") significa "todas"."""
    if valor in ("", None):
        return None
    return int(valor)


def escolhas(pares, grupo=None):
    """Monta a lista de opções de um campo de seleção a partir de pares (valor, rótulo).
    Com `grupo`, as opções aparecem dentro de um <optgroup> com esse nome."""
    return [SelectChoice(valor, rotulo, optgroup=grupo) for valor, rotulo in pares]
