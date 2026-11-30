"""Modelo de usuário."""
from datetime import datetime, timezone

from flask_login import UserMixin

from app.extensions import db, login_manager


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True, index=True)
    senha_hash = db.Column(db.String(255), nullable=False)
    criado_em = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def __repr__(self):
        return f"<Usuario {self.id}>"


@login_manager.user_loader
def carregar_usuario(usuario_id):
    """Chamado pelo Flask-Login a cada requisição para recuperar o usuário da sessão."""
    return db.session.get(Usuario, int(usuario_id))
