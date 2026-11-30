"""Modelo de categoria de lançamentos (RF07)."""
from datetime import datetime, timezone

from app.extensions import db

TIPO_DESPESA = "despesa"
TIPO_RECEITA = "receita"
TIPOS = (TIPO_RECEITA, TIPO_DESPESA)


class Categoria(db.Model):
    __tablename__ = "categorias"
    __table_args__ = (
        db.UniqueConstraint("usuario_id", "nome", name="uq_categorias_usuario_nome"),
        db.CheckConstraint("tipo in ('receita', 'despesa')", name="ck_categorias_tipo"),
    )

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False, index=True)
    nome = db.Column(db.String(50), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)
    criado_em = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    lancamentos = db.relationship("Lancamento", back_populates="categoria")

    def __repr__(self):
        return f"<Categoria {self.id}>"
