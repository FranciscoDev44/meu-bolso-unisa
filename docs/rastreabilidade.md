# Rastreabilidade entre requisitos e testes

Situação após a etapa 3. Os testes citados foram executados (353 testes, todos aprovados, 100% de cobertura de linhas). Só entram aqui requisitos com teste real. Arquivos de teste: `tests/unit/` (regras de negócio) e `tests/integration/` (telas, banco e migrações).

| Requisito | Situação | Testes que o verificam |
|---|---|---|
| RF01 Cadastro de usuário | Implementado e testado | `test_auth_service.py`, `test_auth_routes.py` (cadastro válido, e-mail repetido, senha curta, senhas diferentes, dados vazios) |
| RF02 Login e logout | Implementado e testado | `test_auth_routes.py` (login, mensagem única de erro, logout por POST, rotas protegidas, redirecionamento seguro) |
| RF03 Isolamento de dados por usuário | Implementado e testado | `test_lancamento_service.py` e `test_categoria_service.py` (outro usuário não obtém, altera, exclui nem lista dados alheios; não usa categoria alheia), `test_lancamentos_routes.py` e `test_categorias_routes.py` (404 em editar e excluir, listas e totais separados, filtro por categoria alheia recusado) |
| RF04 Cadastrar lançamento | Implementado e testado | `test_lancamento_service.py` (validações de tipo, valor, data, forma de pagamento, descrição e categoria), `test_dinheiro.py` (formatos de valor), `test_lancamentos_routes.py` (criação e mensagens de erro de cada campo) |
| RF05 Editar e excluir lançamento | Implementado e testado | `test_lancamentos_routes.py` (edição, edição com erro, exclusão com confirmação), `test_lancamento_service.py` |
| RF06 Listar lançamentos com paginação | Implementado e testado | `test_lancamento_service.py` (ordem e páginas), `test_lancamentos_routes.py` (paginação, página inválida, lista vazia) |
| RF07 Gerenciar categorias | Implementado e testado | `test_categoria_service.py`, `test_categorias_routes.py` (padrão, criar, renomear, tipo fixo, bloqueio de exclusão com lançamentos) |
| RF08 Filtros | Implementado e testado | `test_lancamento_service.py` e `test_lancamentos_routes.py` (período, categoria, tipo, forma de pagamento, combinações, filtros inválidos, período invertido) |
| RF09 Resumo mensal | Implementado e testado | `test_painel_service.py` (fronteiras do mês, saldo negativo, mês vazio, fevereiro bissexto), `test_painel_routes.py` (valores na tela, mês padrão, mês na URL, mês inválido) |
| RF10 Gastos por categoria | Implementado e testado | `test_painel_service.py` (soma das categorias igual ao total de despesas, percentuais somando exatamente 100,0%, ordem e empate), `test_painel_routes.py` (tabela, dados do gráfico idênticos à tabela, link da categoria leva à lista com o mesmo total) |
| RF11 Maiores despesas | Implementado e testado | `test_painel_service.py` (cinco maiores, desempate, só despesas do mês), `test_painel_routes.py` |
| RF12 Comparação com o mês anterior | Implementado e testado | `test_painel_service.py` (aumento, queda, igual, categoria nova, virada de ano, arredondamento), `test_painel_routes.py` (valor e percentual na tela) |
| RNF01 Senha com hash | Implementado e testado | `test_auth_service.py`, `test_auth_routes.py` |
| RNF02 Proteção contra SQL, XSS e CSRF | Parcial | Verificado nas rotas existentes: injeção de SQL em login, descrição e filtros; HTML escapado em nome e descrição; POST sem token CSRF bloqueado em todos os formulários. Será reavaliado a cada etapa |
| RNF03 Segredos fora do código | Implementado e testado | `test_auth_routes.py` (produção sem chave não inicia; chave temporária em desenvolvimento) |
| RNF05 Persistência | Implementado e testado | `test_auth_routes.py`, `test_lancamentos_routes.py` (dados após recriar a aplicação), `test_migracoes.py` |
| RNF06 Precisão monetária | Implementado e testado | `test_dinheiro.py` (soma exata, ida e volta, sem float), `test_lancamento_service.py` (centavos inteiros, soma de 10 × R$ 0,10) |
| RNF10 Desempenho | Verificado | `test_desempenho.py`: com 6.000 lançamentos, o painel respondeu em 26 ms, a lista em 23 ms (página 1) e 7 ms (página 150) e a lista filtrada em 8 ms, contra o limite de 2 s. É o tempo de geração da página no servidor, sem rede nem desenho no navegador |
| RNF07 Manutenibilidade | Em andamento | Separação em blueprints, services e models |
| RNF08 Execução local | Verificada | Instalação em clone limpo (etapa 1) e servidor real com dois usuários (etapa 2) |
| RNF04 e RNF11 Usabilidade e acessibilidade | Em andamento, sem auditoria | Rótulos ligados aos campos, mensagens de erro associadas por `aria-describedby`, tabelas com legenda e cabeçalhos, confirmação de exclusão sem JavaScript. O gráfico tem alternativa em tabela e descrição textual, respeita a preferência de movimento reduzido, e a variação nunca depende só de cor (sinal e texto para leitor de tela). Falta revisão visual e teste com leitor de tela, previstos na etapa 6 |
| Demais requisitos | Pendentes | Etapas 4 a 6 (RF13 a RF16, RNF09, RNF12) |

## Verificações adicionais

- **JavaScript do gráfico:** `app/static/js/painel.js` foi executado em Node com um `Chart` e um DOM simulados, e a configuração gerada (barras horizontais, rótulos, valores, texto do balão, eixo em reais, movimento reduzido, falhas silenciosas) foi conferida. O desenho real das barras é feito pela biblioteca Chart.js e ainda não foi visto em um navegador.

- **Teste de mutação:** o código foi alterado de propósito (retirar o filtro por dono, aceitar categoria de outro tipo, incluir receitas nas despesas, deixar o último dia do mês de fora, inverter o sinal da variação, truncar em vez de arredondar, entre outros) e os testes falharam em todos os casos. Uma mutação (último dia do mês fora do gráfico) sobreviveu na primeira rodada; foi o que revelou a falta de testes de fronteira, hoje cobertos.
- **Banco migrado:** `test_migracoes.py` confere que as restrições (valor positivo, tipo, forma de pagamento, chave estrangeira com RESTRICT, nome único por usuário) existem no banco criado só pelas migrações.
