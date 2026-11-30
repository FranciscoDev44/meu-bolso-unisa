"""Datas no fuso horário do usuário. Servidores costumam rodar em UTC e, perto da
meia-noite, a data de lá é diferente da data no Brasil."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import current_app


def data_local(instante, nome_fuso):
    """Data que `instante` (com fuso) tem no fuso `nome_fuso`."""
    return instante.astimezone(ZoneInfo(nome_fuso)).date()


def hoje():
    return data_local(datetime.now(timezone.utc), current_app.config["FUSO_HORARIO"])
