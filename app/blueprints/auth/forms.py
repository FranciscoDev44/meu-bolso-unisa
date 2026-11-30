"""Formulários de autenticação, com validação no servidor (Flask-WTF)."""
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length

from app.services.auth_service import TAMANHO_MAXIMO_SENHA, TAMANHO_MINIMO_SENHA


class CadastroForm(FlaskForm):
    nome = StringField(
        "Nome",
        validators=[
            DataRequired("Informe seu nome."),
            Length(min=2, max=100, message="O nome deve ter de 2 a 100 caracteres."),
        ],
    )
    email = StringField(
        "E-mail",
        validators=[
            DataRequired("Informe seu e-mail."),
            Email("Informe um e-mail válido, como nome@exemplo.com."),
            Length(max=120, message="O e-mail deve ter até 120 caracteres."),
        ],
    )
    senha = PasswordField(
        "Senha",
        validators=[
            DataRequired("Crie uma senha."),
            Length(
                min=TAMANHO_MINIMO_SENHA,
                max=TAMANHO_MAXIMO_SENHA,
                message=f"A senha deve ter de {TAMANHO_MINIMO_SENHA} a {TAMANHO_MAXIMO_SENHA} caracteres.",
            ),
        ],
    )
    confirmar_senha = PasswordField(
        "Repita a senha",
        validators=[
            DataRequired("Repita a senha."),
            EqualTo("senha", message="As senhas não são iguais."),
        ],
    )
    enviar = SubmitField("Criar conta")


class LoginForm(FlaskForm):
    email = StringField(
        "E-mail",
        validators=[DataRequired("Informe seu e-mail."), Length(max=120)],
    )
    senha = PasswordField("Senha", validators=[DataRequired("Informe sua senha.")])
    enviar = SubmitField("Entrar")
