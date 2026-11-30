"""Rotas de lançamentos (RF04 a RF06 e RF08)."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.campos import escolhas
from app.blueprints.lancamentos.forms import FiltroLancamentosForm, LancamentoForm
from app.models.categoria import TIPO_DESPESA, TIPO_RECEITA
from app.services import categoria_service, lancamento_service
from app.services.dinheiro import centavos_para_campo
from app.services.erros import ErroDeNegocio
from app.services.lancamento_service import Filtros

bp = Blueprint("lancamentos", __name__, url_prefix="/lancamentos")


def _opcoes_de_categoria():
    """Categorias do usuário agrupadas por tipo, para o campo de seleção do formulário."""
    categorias = categoria_service.listar(current_user.id)
    return (
        escolhas([(c.id, c.nome) for c in categorias if c.tipo == TIPO_DESPESA], grupo="Despesas")
        + escolhas([(c.id, c.nome) for c in categorias if c.tipo == TIPO_RECEITA], grupo="Receitas")
    )


def _campos_do_formulario(form):
    return {
        "tipo": form.tipo.data,
        "valor_centavos": form.valor_centavos,
        "data": form.data.data,
        "categoria_id": form.categoria_id.data,
        "descricao": form.descricao.data or "",
        "forma_pagamento": form.forma_pagamento.data,
    }


@bp.route("/")
@login_required
def lista():
    form = FiltroLancamentosForm(formdata=request.args)
    form.categoria_id.choices = escolhas(
        [("", "Todas")] + [(c.id, c.nome) for c in categoria_service.listar(current_user.id)]
    )

    filtros = Filtros()
    filtros_validos = bool(request.args) and form.validate()
    if filtros_validos:
        filtros = Filtros(
            data_inicio=form.data_inicio.data,
            data_fim=form.data_fim.data,
            categoria_id=form.categoria_id.data,
            tipo=form.tipo.data or None,
            forma_pagamento=form.forma_pagamento.data or None,
        )
    try:
        pagina = lancamento_service.listar(current_user.id, filtros, request.args.get("pagina", 1, type=int))
    except ErroDeNegocio as erro:
        flash(str(erro), "danger")
        filtros, filtros_validos = Filtros(), False
        pagina = lancamento_service.listar(current_user.id, filtros, 1)

    receitas, despesas = lancamento_service.totais(current_user.id, filtros)
    filtros_na_url = (
        {chave: valor for chave, valor in request.args.items() if chave != "pagina" and valor}
        if filtros_validos else {}
    )
    return render_template(
        "lancamentos/lista.html",
        form=form,
        pagina=pagina,
        receitas=receitas,
        despesas=despesas,
        filtrando=bool(filtros_na_url),
        filtros_na_url=filtros_na_url,
    )


@bp.route("/novo", methods=["GET", "POST"])
@login_required
def novo():
    form = LancamentoForm()
    form.categoria_id.choices = _opcoes_de_categoria()
    if form.validate_on_submit():
        try:
            lancamento_service.criar(current_user.id, **_campos_do_formulario(form))
        except ErroDeNegocio as erro:
            flash(str(erro), "danger")
        else:
            flash("Lançamento salvo.", "success")
            return redirect(url_for("lancamentos.lista"))
    return render_template("lancamentos/formulario.html", form=form, titulo="Novo lançamento")


@bp.route("/<int:lancamento_id>/editar", methods=["GET", "POST"])
@login_required
def editar(lancamento_id):
    lancamento = lancamento_service.obter(current_user.id, lancamento_id)
    form = LancamentoForm(data={
        "tipo": lancamento.tipo,
        "valor": centavos_para_campo(lancamento.valor_centavos),
        "data": lancamento.data,
        "categoria_id": lancamento.categoria_id,
        "descricao": lancamento.descricao,
        "forma_pagamento": lancamento.forma_pagamento,
    })
    form.categoria_id.choices = _opcoes_de_categoria()
    if form.validate_on_submit():
        try:
            lancamento_service.atualizar(current_user.id, lancamento_id, **_campos_do_formulario(form))
        except ErroDeNegocio as erro:
            flash(str(erro), "danger")
        else:
            flash("Lançamento atualizado.", "success")
            return redirect(url_for("lancamentos.lista"))
    return render_template("lancamentos/formulario.html", form=form, titulo="Editar lançamento")


@bp.route("/<int:lancamento_id>/excluir", methods=["GET", "POST"])
@login_required
def excluir(lancamento_id):
    lancamento = lancamento_service.obter(current_user.id, lancamento_id)
    if request.method == "POST":
        lancamento_service.excluir(current_user.id, lancamento_id)
        flash("Lançamento excluído.", "success")
        return redirect(url_for("lancamentos.lista"))
    return render_template("lancamentos/excluir.html", lancamento=lancamento)
