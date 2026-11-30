from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired, Length

from app.blueprints.campos import RadioPtBr, escolhas
from app.services.categoria_service import TAMANHO_MAXIMO_NOME


class CategoriaForm(FlaskForm):
    nome = StringField(
        "Nome",
        validators=[
            DataRequired("Informe o nome da categoria."),
            Length(min=2, max=TAMANHO_MAXIMO_NOME,
                   message=f"O nome deve ter de 2 a {TAMANHO_MAXIMO_NOME} caracteres."),
        ],
    )
    tipo = RadioPtBr(
        "Tipo",
        choices=escolhas([("despesa", "Despesa"), ("receita", "Receita")]),
        default="despesa",
        validators=[DataRequired("Escolha o tipo da categoria.")],
    )
    enviar = SubmitField("Salvar categoria")
