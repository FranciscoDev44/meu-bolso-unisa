"""Fábrica da aplicação Meu Bolso."""
import logging
import os

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError

from app.config import CONFIGURACOES
from app.extensions import csrf, db, login_manager, migrate
from app.models.lancamento import ROTULO_FORMA_PAGAMENTO
from app.services.dinheiro import formatar_brl, formatar_brl_com_sinal, formatar_percentual
from app.services.erros import RecursoNaoEncontrado


def create_app(nome_config=None, sobrescritas=None):
    """Cria e configura a aplicação.

    nome_config: "development", "production" ou "testing". Se omitido, usa a
    variável de ambiente APP_ENV (padrão: development).
    sobrescritas: dicionário opcional que substitui valores da configuração.
    """
    nome_config = nome_config or os.environ.get("APP_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIGURACOES[nome_config])
    if sobrescritas:
        app.config.update(sobrescritas)

    _garantir_chave_secreta(app, nome_config)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app import models  # noqa: F401  (registra os modelos para as migrações)
    from app.blueprints.auth.routes import bp as auth_bp
    from app.blueprints.main.routes import bp as main_bp

    from app.blueprints.categorias.routes import bp as categorias_bp
    from app.blueprints.lancamentos.routes import bp as lancamentos_bp
    from app.blueprints.painel.routes import bp as painel_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(categorias_bp)
    app.register_blueprint(lancamentos_bp)
    app.register_blueprint(painel_bp)

    app.jinja_env.filters["brl"] = formatar_brl
    app.jinja_env.filters["brl_sinal"] = formatar_brl_com_sinal
    app.jinja_env.filters["pct"] = formatar_percentual
    app.jinja_env.filters["pct_sinal"] = lambda d: formatar_percentual(d, com_sinal=True)
    app.jinja_env.filters["data_br"] = lambda d: d.strftime("%d/%m/%Y")
    app.jinja_env.filters["rotulo_forma"] = lambda f: ROTULO_FORMA_PAGAMENTO.get(f, f)

    _registrar_tratadores_de_erro(app)
    return app


def _garantir_chave_secreta(app, nome_config):
    """A chave secreta nunca fica no código. Em produção ela é obrigatória."""
    if app.config.get("SECRET_KEY"):
        return
    if nome_config == "production":
        raise RuntimeError("Defina a variável de ambiente SECRET_KEY antes de iniciar em produção.")
    app.config["SECRET_KEY"] = os.urandom(32).hex()
    logging.getLogger(__name__).warning(
        "SECRET_KEY não definida: foi gerada uma chave temporária. "
        "As sessões serão perdidas ao reiniciar. Copie .env.example para .env e defina a chave."
    )


def _registrar_tratadores_de_erro(app):
    @app.errorhandler(CSRFError)
    def erro_csrf(_erro):
        return render_template(
            "erro.html",
            titulo="Formulário expirado",
            mensagem="O formulário perdeu a validade. Volte à página anterior, recarregue-a e tente de novo.",
        ), 400

    @app.errorhandler(RecursoNaoEncontrado)
    @app.errorhandler(404)
    def nao_encontrado(_erro):
        return render_template(
            "erro.html",
            titulo="Página não encontrada",
            mensagem="O endereço não existe ou você não tem acesso a ele.",
        ), 404

    @app.errorhandler(500)
    def erro_interno(_erro):
        db.session.rollback()
        return render_template(
            "erro.html",
            titulo="Algo deu errado",
            mensagem="Não foi possível concluir a operação. Tente novamente em instantes.",
        ), 500
