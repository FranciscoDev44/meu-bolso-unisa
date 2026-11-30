"""Modelo de lançamento: uma receita ou uma despesa (RF04). O valor fica em centavos inteiros (RNF06)."""
from datetime import datetime, timezone

from app.extensions import db

FORMAS_PAGAMENTO = (
    ("dinheiro", "Dinheiro"),
    ("debito", "Cartão de débito"),
    ("credito", "Cartão de crédito"),
    ("pix", "Pix"),
    ("boleto", "Boleto"),
    ("outro", "Outro"),
)
ROTULO_FORMA_PAGAMENTO = dict(FORMAS_PAGAMENTO)


class Lancamento(db.Model):
    __tablename__ = "lancamentos"
    __table_args__ = (
        db.CheckConstraint("valor_centavos > 0", name="ck_lancamentos_valor_positivo"),
        db.CheckConstraint("tipo in ('receita', 'despesa')", name="ck_lancamentos_tipo"),
        db.CheckConstraint(
            "forma_pagamento in ('dinheiro', 'debito', 'credito', 'pix', 'boleto', 'outro')",
            name="ck_lancamentos_forma_pagamento",
        ),
        db.Index("ix_lancamentos_usuario_data", "usuario_id", "data"),
    )

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    # RESTRICT: o banco impede apagar uma categoria que ainda tem lançamentos.
    categoria_id = db.Column(
        db.Integer, db.ForeignKey("categorias.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    tipo = db.Column(db.String(10), nullable=False)
    valor_centavos = db.Column(db.Integer, nullable=False)
    data = db.Column(db.Date, nullable=False)
    descricao = db.Column(db.String(200), nullable=False, default="")
    forma_pagamento = db.Column(db.String(10), nullable=False)
    criado_em = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    categoria = db.relationship("Categoria", back_populates="lancamentos")

    def __repr__(self):
        return f"<Lancamento {self.id}>"
