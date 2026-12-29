# Instruções para agentes trabalhando neste repo

## O que é
Simulação multiagente de uma conversa de bar entre personas de pensadores (já falecidos) e o usuário. O objetivo é que a conversa soe como essas pessoas realmente pensariam e conversariam, e não como resumos da obra delas.

## Regras do projeto
- Conversas e prompts em português do Brasil.
- O README existe em duas versões: `README.md` (inglês, a principal, para o build in public) e `README.pt-BR.md` (português). Toda mudança em um deles tem que ir para o outro no mesmo commit, com o mesmo conteúdo e a mesma ordem de seções.
- Personas só de pessoas que já morreram. Nunca criar persona em primeira pessoa de alguém vivo.
- Nunca inventar citações literais nas fichas. Parafrasear.
- `corpus/` e `indexes/` nunca vão pro git (direitos autorais).
- Toda mudança de comportamento dos agentes passa por `mesa/prompts.py`, `mesa/orchestrator.py`, `mesa/checks.py` ou pelas fichas em `personas/`.

## Direção do projeto (decidida em 2026-12-28)
- Context driven: os agentes recebem contexto e memória ricos e decidem com autonomia. Regra fixa só para o que é inegociável. O resto é princípio, usado com julgamento.
- Inegociável: personas só de pessoas que já morreram; nunca inventar citação literal; não copiar material com direitos autorais.
- Perfil do usuário: nem proibido nem obrigatório. O agente usa quando for relevante para a conversa.
- Falar de pessoas vivas na conversa é permitido, com respeito básico, e deixando claro quando a informação é incerta ou pode ser boato.
- Ânimo e relação entre os agentes mudam ao longo da noite, conforme a conversa se desenrola.
- Memória entre sessões fica para uma versão futura.

## Como validar uma mudança
1. `pytest` precisa passar (offline, LLM falso).
2. Rodar `mesa-eval --barato` antes e depois da mudança.
3. Comparar com `python -m evals.compare runs/ANTES runs/DEPOIS`.
4. Só manter a mudança se as notas do juiz não caírem e as métricas de regra não piorarem. Registrar o resultado em `docs/LOG.md` (data, mudança, números antes e depois, conclusão).

## Loop de iteração sem supervisão
Quando rodar sozinho (por exemplo, à noite):
- Trabalhe numa branch `iter/AAAA-MM-DD`, nunca no main.
- Cada iteração: leia o `resumo` e as `piores` falas do último relatório, escolha UM problema, faça uma mudança pequena, rode o eval, compare, registre em `docs/LOG.md`.
- Use `--barato` nas iterações e o modelo completo só para confirmar a melhor versão no fim.
- Pare depois de no máximo 6 iterações ou se o gasto passar do limite combinado com o usuário.
- No fim, abra um PR com o resumo das iterações e o relatório final. Não faça merge.

## Referência de comportamento humano
`docs/CONVERSA.md` reúne observações de conversas reais e o que cada uma virou no código. Antes de mudar como os agentes conversam, leia esse arquivo, e quando uma observação nova virar feature, registre lá.

## Problemas conhecidos (vindos dos testes manuais)
- Personas encaixam a ideia mais famosa em qualquer assunto.
- Todos respondem ao usuário e não conversam entre si.
- Repetição de frases e muletas ("não vivi pra ver", começar com o nome de alguém, propor "testes").
- Uso de detalhes do perfil do usuário sem contexto.
- Referências eruditas que deixam o leigo boiando.
- Corrigir um problema costuma criar o oposto (falas longas demais viraram tiradas de uma linha). Toda mudança roda também o cenário `pergunta_aberta`.
