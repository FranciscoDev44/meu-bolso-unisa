"""Consultas do painel mensal (RF09 a RF12).

Todas as consultas filtram por usuario_id (RF03). Valores em centavos inteiros e
percentuais em décimos de ponto percentual (345 = 34,5%), para não usar ponto flutuante.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.categoria import TIPO_DESPESA, Categoria
from app.models.lancamento import Lancamento
from app.services import lancamento_service
from app.services.erros import ErroDeNegocio
from app.services.lancamento_service import DATA_MAXIMA, DATA_MINIMA, Filtros

LIMITE_MAIORES_DESPESAS = 5
ANO_MINIMO = DATA_MINIMA.year
ANO_MAXIMO = DATA_MAXIMA.year
NOMES_DOS_MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
_PADRAO_MES = re.compile(r"^(\d{4})-(\d{2})$", re.ASCII)


@dataclass(frozen=True)
class ResumoMensal:
    receitas: int
    despesas: int
    saldo: int
    quantidade: int


@dataclass(frozen=True)
class LinhaCategoria:
    categoria_id: int
    nome: str
    centavos: int
    decimos: int  # participação no total de despesas, em décimos de ponto percentual


@dataclass(frozen=True)
class LinhaComparacao:
    categoria_id: int | None  # None na linha de total
    nome: str
    atual: int
    anterior: int
    variacao: int
    variacao_decimos: int | None  # None quando o mês anterior era zero (não há base de comparação)


# ---------- Meses ----------

def interpretar_mes(texto, hoje):
    """Converte "AAAA-MM" em (ano, mês). Vazio significa o mês de `hoje`."""
    texto = (texto or "").strip()
    if not texto:
        return hoje.year, hoje.month
    achado = _PADRAO_MES.match(texto)
    if achado:
        ano, mes = int(achado.group(1)), int(achado.group(2))
        if ANO_MINIMO <= ano <= ANO_MAXIMO and 1 <= mes <= 12:
            return ano, mes
    raise ErroDeNegocio("Mês inválido. Use o formato AAAA-MM, como 2026-11.")


def mes_anterior(ano, mes):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def mes_seguinte(ano, mes):
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def mes_valido(ano, mes):
    return ANO_MINIMO <= ano <= ANO_MAXIMO and 1 <= mes <= 12


def periodo_do_mes(ano, mes):
    """Primeiro e último dia do mês (os dois inclusos)."""
    proximo_ano, proximo_mes = mes_seguinte(ano, mes)
    return date(ano, mes, 1), date(proximo_ano, proximo_mes, 1) - timedelta(days=1)


def nome_do_mes(ano, mes):
    return f"{NOMES_DOS_MESES[mes - 1]} de {ano}"


def formato_do_mes(ano, mes):
    return f"{ano:04d}-{mes:02d}"


# ---------- Resumo (RF09) ----------

def resumo_do_mes(usuario_id, ano, mes):
    inicio, fim = periodo_do_mes(ano, mes)
    filtros = Filtros(data_inicio=inicio, data_fim=fim)
    receitas, despesas = lancamento_service.totais(usuario_id, filtros)
    quantidade = db.session.scalar(
        select(func.count()).select_from(Lancamento).where(
            Lancamento.usuario_id == usuario_id, Lancamento.data >= inicio, Lancamento.data <= fim
        )
    )
    return ResumoMensal(receitas=receitas, despesas=despesas, saldo=receitas - despesas, quantidade=quantidade)


# ---------- Gastos por categoria (RF10) ----------

def distribuir_em_decimos(valores):
    """Participação de cada valor no total, em décimos de ponto percentual, de modo que a
    soma seja exatamente 1000 (100,0%). Usa o método do maior resto, só com inteiros."""
    total = sum(valores)
    if total <= 0:
        return [0] * len(valores)
    decimos = [valor * 1000 // total for valor in valores]
    restos = [valor * 1000 % total for valor in valores]
    faltam = 1000 - sum(decimos)
    for indice in sorted(range(len(valores)), key=lambda i: (-restos[i], i))[:faltam]:
        decimos[indice] += 1
    return decimos


def gastos_por_categoria(usuario_id, ano, mes):
    """Despesas do mês somadas por categoria, da maior para a menor."""
    inicio, fim = periodo_do_mes(ano, mes)
    soma = func.sum(Lancamento.valor_centavos)
    linhas = db.session.execute(
        select(Categoria.id, Categoria.nome, soma)
        .join(Categoria, Categoria.id == Lancamento.categoria_id)
        .where(
            Lancamento.usuario_id == usuario_id,
            Categoria.usuario_id == usuario_id,
            Lancamento.tipo == TIPO_DESPESA,
            Lancamento.data >= inicio,
            Lancamento.data <= fim,
        )
        .group_by(Categoria.id, Categoria.nome)
        .order_by(soma.desc(), func.lower(Categoria.nome), Categoria.id)
    ).all()
    percentuais = distribuir_em_decimos([int(valor) for _id, _nome, valor in linhas])
    return [
        LinhaCategoria(categoria_id=cid, nome=nome, centavos=int(valor), decimos=decimos)
        for (cid, nome, valor), decimos in zip(linhas, percentuais)
    ]


# ---------- Maiores despesas (RF11) ----------

def maiores_despesas(usuario_id, ano, mes, limite=LIMITE_MAIORES_DESPESAS):
    inicio, fim = periodo_do_mes(ano, mes)
    consulta = (
        select(Lancamento)
        .options(selectinload(Lancamento.categoria))
        .where(
            Lancamento.usuario_id == usuario_id,
            Lancamento.tipo == TIPO_DESPESA,
            Lancamento.data >= inicio,
            Lancamento.data <= fim,
        )
        .order_by(Lancamento.valor_centavos.desc(), Lancamento.data.desc(), Lancamento.id.desc())
        .limit(limite)
    )
    return list(db.session.scalars(consulta))


# ---------- Comparação com o mês anterior (RF12) ----------

def variacao_em_decimos(atual, anterior):
    """Variação percentual em décimos de ponto percentual, arredondada com inteiros
    (metade para longe do zero). Sem base de comparação (anterior = 0) devolve None."""
    if anterior == 0:
        return None
    diferenca = atual - anterior
    decimos = (abs(diferenca) * 2000 + anterior) // (2 * anterior)
    return decimos if diferenca >= 0 else -decimos


def comparar_com_mes_anterior(usuario_id, ano, mes):
    """Despesas por categoria no mês e no mês anterior. Devolve (linhas, total)."""
    ano_ant, mes_ant = mes_anterior(ano, mes)
    inicio_anterior, _ = periodo_do_mes(ano_ant, mes_ant)
    inicio_atual, fim_atual = periodo_do_mes(ano, mes)

    no_mes_atual = Lancamento.data >= inicio_atual
    soma_atual = func.sum(case((no_mes_atual, Lancamento.valor_centavos), else_=0))
    soma_anterior = func.sum(case((~no_mes_atual, Lancamento.valor_centavos), else_=0))
    linhas = db.session.execute(
        select(Categoria.id, Categoria.nome, soma_atual, soma_anterior)
        .join(Categoria, Categoria.id == Lancamento.categoria_id)
        .where(
            Lancamento.usuario_id == usuario_id,
            Categoria.usuario_id == usuario_id,
            Lancamento.tipo == TIPO_DESPESA,
            Lancamento.data >= inicio_anterior,
            Lancamento.data <= fim_atual,
        )
        .group_by(Categoria.id, Categoria.nome)
    ).all()

    resultado = [
        LinhaComparacao(
            categoria_id=cid, nome=nome, atual=int(atual), anterior=int(anterior),
            variacao=int(atual) - int(anterior),
            variacao_decimos=variacao_em_decimos(int(atual), int(anterior)),
        )
        for cid, nome, atual, anterior in linhas
    ]
    resultado.sort(key=lambda l: (-l.atual, -l.anterior, l.nome.lower(), l.categoria_id))

    total_atual = sum(l.atual for l in resultado)
    total_anterior = sum(l.anterior for l in resultado)
    total = LinhaComparacao(
        categoria_id=None, nome="Total de despesas", atual=total_atual, anterior=total_anterior,
        variacao=total_atual - total_anterior,
        variacao_decimos=variacao_em_decimos(total_atual, total_anterior),
    )
    return resultado, total
