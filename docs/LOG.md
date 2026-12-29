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

## 2026-12-23 · rodada com as mudanças contra a banca (cenário ambicao, usuário fictício)
Regra: falas citando o usuário 0.167 -> 0.0, palavras por fala 34.2 -> 28.4, perguntas 33%, demais métricas limpas.
Juiz: roda de amigos 3 -> 4, demais iguais (fio 4, especificidade 4, naturalidade 3, simplicidade 4, variedade 4).
Fidelidade: Schopenhauer 4 -> 5, Sêneca 3 -> 4, demais 4.
Custo: tokens de entrada 2.09 milhões -> 237 mil nas mesmas 88 chamadas (prompt de sistema próprio, sem ferramentas). Mantida.

Diagnóstico do juiz: quase toda fala é tirada polida com metáfora e fecho de efeito, sem hesitação nem frase banal;
perguntas boas ficam no ar porque a conversa troca de assunto (o garçom e o roteiro interrompem).
Leitura manual: com seis pessoas a conversa fica cíclica; parece melhor ter uns três engajados e o resto entrando
de vez em quando.

Mudança: núcleo de 3 por fio (os outros pagam penalidade e entram com aparte ou quando chamados; quem o usuário chama
entra no núcleo; o núcleo é refeito quando o garçom abre fio novo), registro de fala sorteado por turno (curta e
simples, pensando em voz alta, concessão), quem fala depois de uma pergunta tem que responder, garçom não interrompe
pergunta pendente, opções --pessoas e --nucleo, cenário trio, métrica top3_participacao. A avaliar.

## 2026-12-28 · notas de campo viram features (sem rodada de eval ainda)
Observações de conversas reais (docs/CONVERSA.md): exemplos saem da vida de quem fala; a dois a conversa aprofunda;
assunto muda por associação; opinião depende de quem ouve; entrelinhas; evitar assunto não faz sentido aqui.

Mudança: fichas com círculo de pessoas, temas quentes, temas evitados e contradições; regra de exemplo da vida antes
da obra e de pensar em quem ouve; garçom silencioso por padrão, sugerindo uma ponte que a mesa usa nas 2 falas
seguintes; /canto com falas de até 90 palavras e conversa privada; /voltar, /tirar, /chamar (inclusive de outra mesa);
cenário canto; métrica palavras_canto. A avaliar com ambicao, trio e canto.

## 2026-12-28 · teste manual: pergunta pra mesa vira troca de tiradas
Teste manual na mesa moderna com perguntas abertas do usuário pra mesa toda. Resultado ruim: ninguém respondeu de
verdade às perguntas, as falas viraram tiradas de uma linha, casos soltos e comentários sobre detalhes da fala
anterior (o sofá de um, a esposa de outro). Leitura: as correções anteriores (falas curtas, nem sempre polidas,
responder a quem falou por último, exemplo da vida) somadas empurraram pra banter de sitcom. Os cenários do eval
tinham o usuário afirmando coisas, nunca perguntando pra mesa toda, por isso o eval não pegou.

Mudança: pergunta pra mesa toda (detectada por regra) faz os próximos 3 responderem a ele, cada um uma vez, sem
aparte; toda fala precisa ter uma opinião com porquê, caso e piada só como tempero; proibido comentar detalhe da fala
anterior só pra fazer graça; tamanho de 1 a 4 frases, até 60 palavras; registro "curta" virou "direta"; aparte
menos frequente. Juiz ganhou responde_usuario e substancia. Cenário novo pergunta_aberta. A avaliar.

## 2026-12-29 · fichas ricas e revisão de literatura (sem mudança de comportamento ainda)
As 13 fichas foram reescritas no esquema v2 (docs/PERSONA_SCHEMA.md) por agentes de pesquisa: de 1,5 mil para 18 a 23
mil caracteres cada (cerca de 5 mil tokens), com 11 a 24 fontes, lista de incertezas e corpus para RAG (obras em
domínio público dos clássicos e entrevistas em vídeo dos modernos). Revisão de literatura com 39 referências conferidas
em docs/PESQUISA.md. Direção context driven registrada no CLAUDE.md.
Próximo passo: rodar a linha de base só com as fichas novas, medir efeito e custo, antes de mexer na arquitetura.
