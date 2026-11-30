# Meu Bolso

Sistema web de controle financeiro pessoal, desenvolvido como Projeto Integrador de Programação Web do curso de Análise e Desenvolvimento de Sistemas.

## Problema que o sistema resolve

Muitas pessoas realizam gastos frequentes sem saber quanto sai por mês nem em quais categorias o dinheiro se concentra. O Meu Bolso permite registrar receitas e despesas, mostrar para onde o dinheiro vai e controlar os gastos por meio de limites mensais por categoria.

## Situação do desenvolvimento

| Etapa | Conteúdo | Situação |
|---|---|---|
| 1 | Esqueleto, configuração, banco, migrações e autenticação (cadastro, login e logout) | Concluída e testada |
| 2 | Categorias, lançamentos (cadastro, edição, exclusão, listagem com filtros e paginação) e isolamento de dados por usuário | Concluída e testada |
| 3 | Painel mensal: resumo, gastos por categoria (gráfico e tabela), maiores despesas e comparação com o mês anterior | Concluída e testada |
| 4 | Limites por categoria | Pendente |
| 5 | Exportação e importação em CSV | Pendente |
| 6 | Acabamento, acessibilidade e testes finais | Pendente |

O mapa entre requisitos e testes está em `docs/rastreabilidade.md`.

## Tecnologias

Python 3.11 ou superior, Flask, SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, Flask-WTF, SQLite, Bootstrap 5 e Chart.js (arquivos locais, sem depender de internet), pytest e pytest-cov.

## Instalação

1. Clone o repositório e entre na pasta do projeto.
2. Crie e ative um ambiente virtual:
   - Windows: `python -m venv .venv` e depois `.venv\Scripts\activate`
   - Linux ou macOS: `python3 -m venv .venv` e depois `source .venv/bin/activate`
3. Instale as dependências: `pip install -r requirements-dev.txt`
4. Copie `.env.example` para `.env` e preencha `SECRET_KEY`. Para gerar uma chave:
   `python -c "import secrets; print(secrets.token_hex(32))"`
5. Crie o banco de dados: `flask --app run db upgrade`

## Execução

```
flask --app run run
```

Acesse http://127.0.0.1:5000 no navegador. A página inicial é o painel do mês atual.

O "mês atual" é calculado no fuso `America/Sao_Paulo`. Para outro fuso, defina `FUSO_HORARIO` no arquivo `.env` (veja `.env.example`).

## Testes

```
pytest
pytest --cov=app --cov-report=term-missing
```

Os testes usam um banco SQLite temporário e não alteram o banco de desenvolvimento. Para medir a cobertura no Python 3.12 sem conflito com o SQLAlchemy, use `COVERAGE_CORE=sysmon pytest --cov=app` (no Windows PowerShell: `$env:COVERAGE_CORE="sysmon"`).

## Estrutura de pastas

```
app/
  __init__.py       fábrica da aplicação e tratamento de erros
  config.py         configurações por ambiente
  extensions.py     banco, login, CSRF e migrações
  models/           tabelas do banco (SQLAlchemy)
  services/         regras de negócio
  blueprints/       rotas e formulários (auth, main, categorias, lancamentos, painel)
  templates/        páginas HTML (Jinja2)
  static/           CSS, JavaScript do gráfico, Bootstrap e Chart.js locais
migrations/         versões do esquema do banco
tests/              unit/ e integration/
docs/               documentação acadêmica, diagramas e capturas de tela
```

## Segurança

Cada usuário só enxerga e altera os próprios dados: toda consulta filtra pelo dono e um registro de outro usuário responde 404. Valores monetários são guardados em centavos inteiros, e o banco recusa valores não positivos e exclusão de categoria com lançamentos. Senhas guardadas apenas como hash com sal. Consultas parametrizadas pelo ORM, escape automático nos templates, proteção CSRF em todos os formulários, cookie de sessão com `HttpOnly` e `SameSite`. A chave secreta fica no arquivo `.env`, que não é versionado.
