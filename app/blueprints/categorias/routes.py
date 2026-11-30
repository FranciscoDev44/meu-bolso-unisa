"""Rotas de categorias (RF07)."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.categorias.forms import CategoriaForm
from app.services import categoria_service
from app.services.erros import ErroDeNegocio

bp = Blueprint("categorias", __name__, url_prefix="/categorias")


@bp.route("/")
@login_required
def lista():
    return render_template(
        "categorias/lista.html",
        categorias=categoria_service.listar(current_user.id),
        contagens=categoria_service.contar_lancamentos_por_categoria(current_user.id),
    )


@bp.route("/nova", methods=["GET", "POST"])
@login_required
def nova():
    form = CategoriaForm()
    if form.validate_on_submit():
        try:
            categoria_service.criar(current_user.id, form.nome.data, form.tipo.data)
        except ErroDeNegocio as erro:
            form.nome.errors = list(form.nome.errors) + [str(erro)]
        else:
            flash("Categoria criada.", "success")
            return redirect(url_for("categorias.lista"))
    return render_template("categorias/formulario.html", form=form, titulo="Nova categoria", edicao=False)


@bp.route("/<int:categoria_id>/editar", methods=["GET", "POST"])
@login_required
def editar(categoria_id):
    categoria = categoria_service.obter(current_user.id, categoria_id)
    form = CategoriaForm(data={"nome": categoria.nome, "tipo": categoria.tipo})
    del form.tipo  # o tipo não muda depois de criada
    if form.validate_on_submit():
        try:
            categoria_service.renomear(current_user.id, categoria_id, form.nome.data)
        except ErroDeNegocio as erro:
            form.nome.errors = list(form.nome.errors) + [str(erro)]
        else:
            flash("Categoria atualizada.", "success")
            return redirect(url_for("categorias.lista"))
    return render_template("categorias/formulario.html", form=form, titulo="Editar categoria",
                           edicao=True, categoria=categoria)


@bp.route("/<int:categoria_id>/excluir", methods=["GET", "POST"])
@login_required
def excluir(categoria_id):
    categoria = categoria_service.obter(current_user.id, categoria_id)
    if request.method == "POST":
        try:
            categoria_service.excluir(current_user.id, categoria_id)
        except ErroDeNegocio as erro:
            flash(str(erro), "danger")
        else:
            flash("Categoria excluída.", "success")
        return redirect(url_for("categorias.lista"))
    return render_template("categorias/excluir.html", categoria=categoria)
