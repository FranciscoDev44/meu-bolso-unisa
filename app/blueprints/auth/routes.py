"""Rotas de cadastro, entrada e saída (RF01, RF02)."""
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app.blueprints.auth.forms import CadastroForm, LoginForm
from app.services import auth_service, categoria_service
from app.services.erros import ErroDeNegocio

bp = Blueprint("auth", __name__)


def _destino_seguro(destino):
    """Aceita apenas caminhos internos, para evitar redirecionamento para outro site."""
    if not destino or "\\" in destino:
        return url_for("main.inicio")
    partes = urlparse(destino)
    if partes.scheme or partes.netloc or not destino.startswith("/") or destino.startswith("//"):
        return url_for("main.inicio")
    return destino


@bp.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if current_user.is_authenticated:
        return redirect(url_for("main.inicio"))
    form = CadastroForm()
    if form.validate_on_submit():
        try:
            auth_service.cadastrar_usuario(form.nome.data, form.email.data, form.senha.data)
        except ErroDeNegocio as erro:
            form.email.errors = list(form.email.errors) + [str(erro)]
        else:
            flash("Conta criada. Entre com seu e-mail e senha.", "success")
            return redirect(url_for("auth.entrar"))
    return render_template("auth/cadastro.html", form=form)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if current_user.is_authenticated:
        return redirect(url_for("main.inicio"))
    form = LoginForm()
    if form.validate_on_submit():
        usuario = auth_service.autenticar(form.email.data, form.senha.data)
        if usuario is None:
            # Mensagem única: não revela se o e-mail existe.
            flash("E-mail ou senha incorretos.", "danger")
        else:
            categoria_service.garantir_categorias_padrao(usuario.id)
            login_user(usuario)
            return redirect(_destino_seguro(request.args.get("next")))
    return render_template("auth/entrar.html", form=form)


@bp.route("/sair", methods=["POST"])
def sair():
    logout_user()
    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("auth.entrar"))
