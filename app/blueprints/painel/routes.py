"""Painel mensal (RF09 a RF12): para onde foi o dinheiro no mês."""
from flask import Blueprint, flash, render_template, request
from flask_login import current_user, login_required

from app.services import datas, painel_service
from app.services.dinheiro import formatar_brl, formatar_percentual
from app.services.erros import ErroDeNegocio

bp = Blueprint("painel", __name__, url_prefix="/painel")


def _mes_na_url(par):
    """Mês no formato AAAA-MM para os links de navegação; None se estiver fora do limite."""
    return painel_service.formato_do_mes(*par) if painel_service.mes_valido(*par) else None


@bp.route("/")
@login_required
def mensal():
    hoje = datas.hoje()
    try:
        ano, mes = painel_service.interpretar_mes(request.args.get("mes"), hoje)
    except ErroDeNegocio as erro:
        flash(str(erro), "danger")
        ano, mes = hoje.year, hoje.month

    usuario_id = current_user.id
    categorias = painel_service.gastos_por_categoria(usuario_id, ano, mes)
    comparacao, total_comparacao = painel_service.comparar_com_mes_anterior(usuario_id, ano, mes)
    inicio, fim = painel_service.periodo_do_mes(ano, mes)
    anterior = painel_service.mes_anterior(ano, mes)
    seguinte = painel_service.mes_seguinte(ano, mes)

    return render_template(
        "painel/mensal.html",
        nome_mes=painel_service.nome_do_mes(ano, mes),
        nome_mes_anterior=painel_service.nome_do_mes(*anterior),
        mes_texto=painel_service.formato_do_mes(ano, mes),
        mes_anterior_url=_mes_na_url(anterior),
        mes_seguinte_url=_mes_na_url(seguinte),
        eh_mes_atual=(ano, mes) == (hoje.year, hoje.month),
        resumo=painel_service.resumo_do_mes(usuario_id, ano, mes),
        categorias=categorias,
        maiores=painel_service.maiores_despesas(usuario_id, ano, mes),
        comparacao=comparacao,
        total_comparacao=total_comparacao,
        inicio_iso=inicio.isoformat(),
        fim_iso=fim.isoformat(),
        dados_grafico={
            "rotulos": [c.nome for c in categorias],
            "valores": [c.centavos for c in categorias],
            "textos": [f"{formatar_brl(c.centavos)} ({formatar_percentual(c.decimos)})" for c in categorias],
        },
    )
