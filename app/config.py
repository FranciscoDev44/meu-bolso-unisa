"""Configurações da aplicação por ambiente.

Valores sensíveis (como a chave secreta) são lidos de variáveis de ambiente
ou do arquivo `.env`, que não é versionado (requisito RNF03).
"""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class ConfigBase:
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///meubolso.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY")

    # Fuso usado para decidir qual é "o mês atual" no painel (a data muda à meia-noite local).
    FUSO_HORARIO = os.environ.get("FUSO_HORARIO", "America/Sao_Paulo")

    # Cookie de sessão: inacessível ao JavaScript e não enviado em requisições
    # entre sites (mitiga XSS e CSRF).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    WTF_CSRF_ENABLED = True


class ConfigDesenvolvimento(ConfigBase):
    DEBUG = False  # o modo debug deve ser ligado de forma explícita pelo desenvolvedor


class ConfigProducao(ConfigBase):
    SESSION_COOKIE_SECURE = True  # cookie só trafega em HTTPS


class ConfigTeste(ConfigBase):
    TESTING = True
    SECRET_KEY = "chave-usada-somente-nos-testes"
    WTF_CSRF_ENABLED = False


CONFIGURACOES = {
    "development": ConfigDesenvolvimento,
    "production": ConfigProducao,
    "testing": ConfigTeste,
}
