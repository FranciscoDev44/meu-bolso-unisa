"""Datas no fuso do usuário: perto da meia-noite, UTC e Brasil estão em dias diferentes."""
from datetime import date, datetime, timezone

from app.services import datas


def test_madrugada_de_1_de_dezembro_em_utc_ainda_e_novembro_em_sao_paulo():
    instante = datetime(2026, 12, 1, 1, 30, tzinfo=timezone.utc)
    assert datas.data_local(instante, "America/Sao_Paulo") == date(2026, 11, 30)
    assert datas.data_local(instante, "UTC") == date(2026, 12, 1)


def test_meio_do_dia_nao_muda_de_data():
    assert datas.data_local(datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc), "America/Sao_Paulo") == date(2026, 11, 30)


def test_hoje_usa_o_fuso_configurado(app):
    assert isinstance(datas.hoje(), date)
    app.config["FUSO_HORARIO"] = "Pacific/Kiritimati"  # UTC+14: quase sempre um dia à frente de São Paulo
    adiantado = datas.hoje()
    app.config["FUSO_HORARIO"] = "Pacific/Pago_Pago"   # UTC-11
    atrasado = datas.hoje()
    assert (adiantado - atrasado).days >= 1
