from datetime import date

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired, InputRequired, Length, Optional, ValidationError

from app.blueprints.campos import DataPtBr, RadioPtBr, SelecaoPtBr, escolhas, inteiro_ou_vazio
from app.models.lancamento import FORMAS_PAGAMENTO
from app.services.dinheiro import para_centavos
from app.services.erros import ErroDeNegocio
from app.services.lancamento_service import DATA_MAXIMA, DATA_MINIMA, TAMANHO_MAXIMO_DESCRICAO


class LancamentoForm(FlaskForm):
    tipo = RadioPtBr(
        "Tipo",
        choices=escolhas([("despesa", "Despesa"), ("receita", "Receita")]),
        default="despesa",
        validators=[DataRequired("Escolha se é receita ou despesa.")],
    )
    valor = StringField("Valor (R$)", validators=[DataRequired("Informe o valor.")])
    # InputRequired só reclama de campo vazio; um texto inválido mantém a mensagem específica.
    data = DataPtBr("Data", default=date.today, validators=[InputRequired("Informe a data.")])
    categoria_id = SelecaoPtBr(
        "Categoria", coerce=inteiro_ou_vazio, validators=[InputRequired("Escolha uma categoria.")]
    )
    forma_pagamento = SelecaoPtBr("Forma de pagamento", choices=escolhas(FORMAS_PAGAMENTO), default="pix")
    descricao = StringField(
        "Descrição (opcional)",
        validators=[Optional(), Length(max=TAMANHO_MAXIMO_DESCRICAO,
                                       message=f"A descrição deve ter até {TAMANHO_MAXIMO_DESCRICAO} caracteres.")],
    )
    enviar = SubmitField("Salvar lançamento")

    def validate_valor(self, campo):
        try:
            self.valor_centavos = para_centavos(campo.data)
        except ErroDeNegocio as erro:
            raise ValidationError(str(erro))

    def validate_data(self, campo):
        if campo.data and not DATA_MINIMA <= campo.data <= DATA_MAXIMA:
            raise ValidationError(f"A data deve estar entre {DATA_MINIMA.year} e {DATA_MAXIMA.year}.")


class FiltroLancamentosForm(FlaskForm):
    """Filtros da listagem. Vão pela URL (GET), por isso não usam token CSRF."""

    class Meta:
        csrf = False

    data_inicio = DataPtBr("De", validators=[Optional()])
    data_fim = DataPtBr("Até", validators=[Optional()])
    tipo = SelecaoPtBr(
        "Tipo",
        choices=escolhas([("", "Receitas e despesas"), ("receita", "Só receitas"), ("despesa", "Só despesas")]),
        validators=[Optional()],
    )
    categoria_id = SelecaoPtBr("Categoria", coerce=inteiro_ou_vazio, validators=[Optional()])
    forma_pagamento = SelecaoPtBr(
        "Pagamento", choices=escolhas([("", "Todas")] + list(FORMAS_PAGAMENTO)), validators=[Optional()]
    )
