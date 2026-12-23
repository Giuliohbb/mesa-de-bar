# Log de iterações

Cada mudança de comportamento entra aqui com data, o que mudou, números do eval antes e depois e a conclusão.

## 2026-12-23 · v0.1
Port do protótipo em artefato (v1.4) para Python. Ainda sem rodada de eval com modelo real.

Histórico do protótipo, de testes manuais:
- v1.0: personas repetitivas, presas na primeira ideia.
- v1.1: agenda, memória por agente, repertório de ângulos e garçom. Melhorou a variedade, mas ninguém seguia o fio.
- v1.2: fio da conversa, sem vocativo, linguagem simples. Seguiram o fio, mas todos citavam uma meta do perfil do usuário.
- v1.3: perfil só como contexto de fundo. Resolveu o vazamento, mas as falas continuaram genéricas e todas dirigidas ao usuário.
- v1.4: raciocínio antes da fala, jogadas variadas, roda de amigos, modelo mais forte. A avaliar.

## 2026-12-23 · primeira rodada real (mesa_sozinha, sem juiz, via claude -p)
Linha de base: 10 falas, repetição 0, vocativos 0, muletas 0, jargão 0, vazamento 0, falas citando o usuário 0,
equilíbrio de turnos 0.871, 59.4 palavras por fala, 1 provocação do garçom.

Leitura manual: salto grande em relação ao protótipo. Eles conversam entre si, seguem o fio (inveja entre amigos),
contam casos da vida real (Xerox, Windows 95, Schwinger, Los Alamos), concedem pontos e devolvem perguntas.
Problemas: 8 de 10 falas com gesto entre asteriscos (tique novo); falas longas e polidas demais, toda fala fecha com
uma tirada, então soa escrito; Munger não falou nenhuma vez; contagem de tokens de entrada ignorava o cache.

Mudança: limite de tamanho e variação, nem toda fala precisa ser tirada, gesto raro no prompt e removido no código
quando uma das 3 falas anteriores já tinha gesto, bônus pra quem está calado há 6 falas, tokens com cache,
métricas novas (palavras_max, acoes_taxa, personas_caladas). A avaliar.

Resultado (runs/20261223-011904 contra a linha de base): palavras por fala 59.4 -> 30.7, equilíbrio de turnos
0.871 -> 0.97, similaridade média 0.064 -> 0.036, demais métricas de regra continuam zeradas. Mantida.

## 2026-12-23 · primeira rodada com juiz (cenário de ambição, versão anterior à anonimização)
Regra: 12 falas, repetição 0, vocativos 0, muletas 0, jargão 0, vazamento 0, gestos 0, falas citando o usuário 0.167,
equilíbrio 0.976, 34.2 palavras por fala (máx. 41), ninguém calado.
Juiz: fio 4, roda de amigos 3, especificidade 4, naturalidade 3, simplicidade 4, variedade 4.
Fidelidade: Nietzsche 4, Rand 4, Smith 4, Schopenhauer 4, Sêneca 3, Girard 4.
Diagnóstico do juiz: depois que o usuário fala, a roda vira banca (todos respondem a ele com o mesmo molde de réplica,
exemplo e pergunta) e a pergunta dele quase não é respondida; o garçom fala como moderador e dá lição de moral.
Custo: 88 chamadas e cerca de 2 milhões de tokens de entrada, quase tudo prompt de sistema e ferramentas do Claude Code.

Mudança: instruções de momento calculadas sem LLM (quem fala logo depois do usuário responde a ele e responde a
pergunta direto; os seguintes falam com a mesa), formato de fala variado, no máximo uma pergunta seguida, bônus quando
um rival acabou de falar, fala que começa igual a outra recente é refeita, garçom limitado a um comentário curto de
boteco, métrica perguntas_taxa. Chamadas ao Claude Code com prompt de sistema próprio, sem ferramentas e sem MCP.
A avaliar.
