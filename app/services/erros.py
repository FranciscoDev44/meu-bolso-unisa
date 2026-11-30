"""Erros das regras de negócio, mostrados ao usuário em linguagem clara."""


class ErroDeNegocio(Exception):
    """Violação de uma regra do sistema (ex.: e-mail já cadastrado)."""


class RecursoNaoEncontrado(Exception):
    """O registro não existe ou pertence a outro usuário. Nos dois casos a resposta é 404,
    para não revelar a existência de dados alheios (RF03)."""
