# Revisão de literatura: memória, tomada de turno, persona e avaliação

Revisão aplicada ao mesa-de-bar, feita em dezembro de 2026 para apoiar a direção registrada no `CLAUDE.md`: trocar regras fixas por agentes com contexto e memória ricos, que decidem com julgamento. A arquitetura em discussão tem quatro camadas de memória por agente: (1) identidade estática, ficha e corpus via RAG; (2) memória pessoal da noite, o que disse, concedeu, quer retomar e está segurando; (3) modelo dos outros, o que cada um pensa, onde concorda e discorda, ânimo e relação, mudando ao longo da noite; (4) mapa compartilhado, assuntos abertos e fechados e perguntas pendentes. Memória entre sessões fica para depois.

Para cada trabalho: o que propõe, o que mostrou, limitações e uma recomendação apontando a parte do código afetada. Só entraram trabalhos conferidos na fonte; quando li só o resumo, está dito. Tudo é paráfrase.

Aviso geral: quase toda a literatura avalia tarefas, vilas simuladas ou diálogo a dois. Conversa de bar com quatro a sete pessoas, em português, com personas de gente real, ninguém estudou diretamente. As recomendações são extrapolações e cada uma precisa passar pelo `mesa-eval`.

---

## 1. Arquiteturas de memória

**Generative Agents (Park et al., 2023).** Agentes guardam tudo num fluxo de memória em linguagem natural, recuperam por recência, importância (nota de 1 a 10 dada pelo LLM) e relevância, e de tempos em tempos refletem: geram perguntas sobre as memórias recentes e escrevem conclusões que apontam para as memórias que as sustentam. *Mostrou*: 100 avaliadores ordenaram cinco versões por credibilidade; a completa venceu, e tirar a reflexão custou cerca de três pontos de TrueSkill (29,9 contra 26,9), tirar tudo levou a 21,2, abaixo até de respostas escritas por humanos (23,0). *Limitações*: falhas de recuperação, enfeites inventados (um agente "lembra" de um anúncio que nunca foi combinado), fala formal demais; avaliação por entrevista, não conversa em grupo. *Para nós*: importar a reflexão com evidência. A cada ciclo, cada agente escreve conclusões curtas ("o Munger concedeu que sorte conta, mas segura o ponto do incentivo") com os índices das falas de `state.log` que as sustentam, o que alimenta as camadas 2 e 3 e permite conferir enfeites. Afeta `AgentState` em `mesa/state.py` e um passo novo em `mesa/orchestrator.py`. Importância e decaimento não fazem falta: uma noite de 40 a 80 falas cabe no contexto, e o problema não é achar a memória, é usá-la.

**MemGPT (Packer et al., 2023).** Trata a janela como memória principal de um sistema operacional: um bloco de trabalho e a fila de mensagens ficam no prompt, o resto vai para armazenamento externo, e o LLM move dados entre níveis por chamadas de função. *Mostrou*: recuperação de fatos de sessões antigas foi de 32,1% para 92,5% com GPT-4. *Limitações*: com GPT-3.5, que chama funções pior, caiu bastante; às vezes para de buscar cedo. *Para nós*: agora não, porque é caro, frágil com o `--barato` e difícil de testar com o LLM falso do `pytest`. Aproveitar só a ideia de um bloco de trabalho pequeno sempre no prompt. Vira referência quando vier a memória entre sessões.

**LoCoMo (Maharana et al., 2024).** Benchmark de conversas muito longas (média de 600 turnos). *Mostrou*: contexto longo e RAG ajudam mas ficam longe de humanos; na recuperação, **observações curtas extraídas da conversa** venceram trechos crus e resumos de sessão (F1 41,4 contra 31,7 e 32,5); e o modelo com 16 mil tokens de contexto ficou muito mais vulnerável a perguntas sobre coisas que não aconteceram (F1 2,1 contra 13,1 com 4 mil). *Limitações*: mede responder perguntas, não conversar; modelos de 2023. *Para nós*: a memória da noite deve ser feita de observações atômicas, o formato que o campo `ponto` do `speak_prompt` já tenta, estendido a concessões, discordâncias e pendências. E transcrição longa não é neutra: o `transcript_window` deve continuar curto.

**Lost in the Middle (Liu et al., 2024).** Modelos usam melhor o que está no começo ou no fim do contexto e pioram com o que está no meio, mesmo os feitos para contexto longo. *Para nós*: `prompts._base` põe cenário, ficha, RAG, resumo, pontos, agenda, fio, transcrição e perfil, nessa ordem. O estado dinâmico vai acabar no meio. Ordem proposta: identidade no começo, memória da noite, modelo dos outros e transcrição no fim, perto da tarefa.

**Reflexion (Shinn et al., 2023).** O agente escreve uma reflexão verbal sobre o que deu errado e a usa na tentativa seguinte, sem mexer nos pesos; chegou a 91% no HumanEval. Depende de um sinal claro de sucesso, que a conversa não tem. *Para nós*: serve no loop noturno do `CLAUDE.md`, não na mesa. O `resumo` e as `piores` do juiz já são reflexões; registrá-las no `docs/LOG.md` como problema, hipótese, mudança e resultado é o padrão Reflexion aplicado ao desenvolvimento.

**Sumarização recursiva (Wang et al., 2023) e Lyfe Agents (Kaiya et al., 2023).** O primeiro reescreve o resumo a partir do resumo anterior mais o trecho novo e relata respostas mais consistentes em conversas longas; o segundo usa memória de "resumir e esquecer" e diz rodar de 10 a 100 vezes mais barato que alternativas (li os resumos). *Para nós*: o garçom já faz sumarização recursiva. Ele pode manter o mapa compartilhado (camada 4) e disparar a reflexão dos agentes no mesmo ciclo, concentrando o custo a cada `waiter_every` turnos.

---

## 2. Conversa com várias partes

**Inner Thoughts (Liu et al., CHI 2025).** Cada agente mantém pensamentos ocultos em paralelo e fala quando um deles tem motivação suficiente. Etapas: gatilho (mensagem nova ou silêncio), recuperação, formação de pensamentos, avaliação da motivação (1 a 5, com razões a favor e contra) e participação acima de um limiar. Os critérios saíram de um estudo com 24 pessoas em trios: relevância, lacuna de informação, impacto esperado, urgência, coerência, originalidade, equilíbrio e dinâmica. *Mostrou*: em 100 conversas simuladas de quatro agentes, avaliadores preferiram a abordagem à previsão de próximo falante em mais de 82% das vezes, com ganhos em antropomorfismo, coerência e adequação da tomada de turno. *Limitações*: pensamentos às vezes irrelevantes, e **prompts mais rígidos resolviam isso mas deixavam os pensamentos repetitivos**; limiares ajustados na tentativa e erro; custo alto; só texto casual, sem ablação. *Para nós*: a etapa `listen` já é parecida. Falta o que a torna context driven: a vontade vir de critérios avaliados pelo próprio agente, com razões, e não de bônus somados em `Table.rank()` (-5 para quem falou, +5 se o usuário citou, +1,5 se um rival falou, +2,5 para quem está calado, penalidade de periferia). O achado sobre prompts rígidos é o mesmo padrão que o `CLAUDE.md` registra, "corrigir um problema costuma criar o oposto".

**DiscussLLM (Patel et al., 2025).** Treina um modelo a decidir quando intervir numa discussão, prevendo um token de silêncio quando não há o que dizer. *Mostrou*: 96,6% de acerto de momento num modelo único, 93,2% com um classificador separado e 81,7% num Llama 3 sem ajuste; o classificador separado foi cinco vezes mais rápido com qualidade de resposta parecida. *Limitações*: dados sintéticos, só Llama 3, sem avaliação humana, papel de assistente e não de participante. *Para nós*: decidir é mais barato que gerar, como o projeto já faz (modelo menor no `listen`). E o silêncio deve ser saída legítima: hoje `Table.turn()` sempre faz alguém falar. Se ninguém passar de um limiar, a vez pode voltar ao usuário.

**MultiLIGHT (Wei et al., 2023) e MUCA (Mao et al., 2024).** Wei e colegas mostraram que modelos treinados em diálogo a dois não sabem decidir quando falar nem considerar vários personagens, e que dados de grupo ajudam. O MUCA organiza um assistente de grupo em o que dizer, quando e a quem, e relata entradas em momentos adequados em grupos pequenos e médios (os dois, só o resumo). *Para nós*: o `listen_prompt` já devolve as três coisas (`pensamento`, `vontade`, `alvo`). O reforço é que "a quem" pesa tanto quanto "quando", e que "todos respondem ao usuário" é o defeito esperado de modelos de diálogo a dois.

---

## 3. Persona e role-play

**Simulações de 1.000 pessoas (Park et al., 2024).** Agentes criados a partir de entrevistas de duas horas com 1.052 pessoas reais. *Mostrou*: no General Social Survey, 69% de acerto com entrevista e 72,8% com entrevista mais questionário, contra 79,5% de concordância das pessoas consigo mesmas duas semanas depois; com só dados demográficos, 60,4%. *Limitações*: mede opinião, não estilo de conversa; distorções reduzidas, não eliminadas. *Para nós*: a evidência mais forte de que **contexto narrativo rico vence descrição curta**. Apoia o pedido de fichas mais ricas e o esquema v2 de `docs/PERSONA_SCHEMA.md`. Algumas fichas ainda são listas curtas (`personas/classica/seneca.yaml`). Para quem já morreu, a "entrevista" equivalente são cartas, entrevistas gravadas e biografias, o papel do corpus.

**Character-LLM (Shao et al., 2023) e RoleLLM (Wang et al., 2024).** O Character-LLM ajusta um LLaMA 7B por personagem (nove, como Beethoven, César e Sócrates) com cenas reconstruídas a partir da Wikipédia, mais "experiências protetoras" que ensinam o personagem a não saber o que não poderia. O RoleLLM imita estilo de 100 papéis com GPT-4 por prompt e ajusta modelos abertos nesse material. *Mostraram*: os 7B ajustados ficaram comparáveis ao ChatGPT com prompt, com dificuldade em refletir valores; o RoleLLaMA chegou perto do GPT-4 com prompt. *Limitações*: juiz LLM, entrevistas um a um, nada de grupo. *Para nós*: ajuste fino empata com modelo grande bem instruído, não o supera, o que confirma a ordem do `docs/ROADMAP.md` (RAG na v0.2, LoRA só na v0.4). As experiências protetoras sugerem trocar o regex da muleta "não vivi pra ver" (`checks.TICS`) por uma convenção na ficha ou em `setting()`: como a persona lida com o mundo de hoje.

**TimeChara (Ahn et al., 2024).** Mesmo o GPT-4o comete muita "alucinação de ponto no tempo": o personagem sabe o que não saberia naquele momento. *Para nós*: o inverso, a persona comentando o tempo todo que não viveu para ver algo, vem da mesma lacuna. Uma convenção clara resolve as duas, e o agente decide a partir dela.

**InCharacter (Wang et al., 2024) e CharacterEval (Tu et al., 2024).** O InCharacter entrevista o personagem com perguntas de escalas psicológicas e relata acerto de até 80,7% contra a personalidade que humanos percebem. O CharacterEval treinou um modelo de recompensa com anotações humanas que acompanha os humanos melhor que o GPT-4 como juiz (os dois, só o resumo). *Para nós*: um cenário de entrevista por persona, isolada, separa "a ficha está pobre" de "a orquestração atrapalha". E juiz genérico não é o melhor avaliador de fidelidade (seção 5).

**Persona drift (Li et al., 2024).** LLaMA2-chat-70B e GPT-3.5 se afastam das instruções de sistema em até oito rodadas, em parte por decaimento da atenção sobre o prompt. *Para nós*: o projeto evita o pior caso porque cada chamada reconstrói o prompt com a ficha inteira. O risco que sobra é a transcrição puxar o estilo para a média da mesa. Ler a fidelidade do juiz no começo e no fim da conversa, não só no total.

**CoMPosT (Cheng et al., 2023).** Mede caricatura em simulações por individuação (difere de uma resposta genérica?) e exagero (amplifica os traços que definem a persona?). *Mostrou*: no GPT-4, temas **gerais e pouco controversos** são muito suscetíveis a caricatura. *Para nós*: é o nome técnico de "personas encaixam a ideia mais famosa em qualquer assunto", e os temas de bar são quase sempre gerais. Duas ações: o juiz apontar exagero (traço famoso sem o assunto pedir), e a ficha dar opiniões sobre coisas banais (campo `visoes`), para a persona ter o que dizer além da tese.

---

## 4. Emoção, ânimo e relações

**Humanoid Agents (Wang et al., 2023).** Acrescenta aos Generative Agents necessidades básicas, emoção e proximidade. *Mostrou*: proximidade é um inteiro de 0 a 30 que muda **uma unidade por conversa**, conforme o agente gostou ou não dela; emoção é uma de sete categorias e muda de uma vez. Turnos por conversa formam um U invertido, com pico em pares próximos, não nos mais íntimos. Anotadores concordaram razoavelmente com o sistema (F1 0,90 em proximidade). *Limitações*: só conversa a dois, um mundo, um dia, 30 pares avaliados. *Para nós*: **duas velocidades**. `animo` muda rápido, como uma frase curta atualizada a cada escuta; `relacao` muda devagar, um nível pequeno (de -3 a +3) mais um motivo, no máximo um passo por ciclo de reflexão. O número serve à interface da v0.3 e ao `rank()`; no prompt entra a frase.

**Chain-of-Emotion (Croissant et al., 2024).** Antes de responder, uma etapa pergunta como o personagem se sente agora, e o texto entra no prompt. *Mostrou*: num teste de compreensão emocional, o GPT-3.5 foi de 24 (sem memória) e 31 (com memória) para 35 de 42 acertos; 30 jogadores acharam o agente mais natural e mais sensível às emoções dos outros, sem diferença de personalidade percebida. *Limitações*: um modelo, um cenário curto, amostra universitária. *Para nós*: sem chamada extra, o `listen_prompt` devolve `animo` junto de `vontade`.

**Sicofantia (Sharma et al., 2024) e debate entre agentes (Liang et al., 2024).** Sharma e colegas mostraram que cinco assistentes adaptam o que dizem ao que o interlocutor parece pensar e abandonam respostas certas quando contestados, e que preferências humanas favorecem um pouco a concordância. Liang e colegas mostraram que debate entre agentes tira o modelo da primeira ideia, mas **funciona melhor com discordância moderada e fim adaptativo** do que com confronto máximo. *Para nós*: a sicofantia puxa a mesa para concordar rápido (o "depende de quem" de `docs/CONVERSA.md` pode virar desculpa); confronto demais vira caricatura. A memória ajuda nos dois casos: sabendo o que **está segurando** e o que **já concedeu**, o agente não troca de lado a cada fala nem repete a mesma briga. Discordâncias abertas no modelo dos outros impedem a relação de convergir sozinha para "todo mundo se ama", e vale o mesmo para o usuário.

---

## 5. Avaliação

**MT-Bench (Zheng et al., 2023).** Juízes fortes concordaram com humanos em mais de 80% dos casos, nível igual ao entre humanos, mas com vieses de posição, prolixidade e autopromoção. *Para nós*: prolixidade é perigosa aqui, porque o projeto mexe o tempo todo no tamanho das falas. `evals/compare.py` deve mostrar palavras por fala ao lado de cada variação de nota.

**Juízes injustos (Wang et al., 2024) e auto-preferência (Panickssery et al., 2024).** Só trocar a ordem das respostas fez o Vicuna-13B "vencer" o ChatGPT em 66 de 80 perguntas com o ChatGPT de juiz. GPT-4 e Llama 2 reconhecem os próprios textos, e isso se correlaciona com preferi-los. *Para nós*: comparação lado a lado sempre nas duas ordens. Com o provedor `claude-code`, gerador e juiz são da mesma família; ter um juiz de outra família ao menos na confirmação final.

**ACUTE-Eval (Li, Weston e Roller, 2019) e Smith et al. (2022).** O ACUTE-Eval mostra duas conversas completas lado a lado com uma pergunta só, e detectou diferenças significativas em mais pares, com menos anotação, que notas de 1 a 5; autoconversas deram rankings parecidos, exceto para um modelo que degenerava sozinho. Smith e colegas compararam cinco métodos humanos e não acharam vencedor geral. *Para nós*: o `docs/LOG.md` mostra a maioria das notas parada em 4, sinal de escala pouco sensível. Proposta: modo pareado em `evals/compare.py`, por critério, nas duas ordens. Os cenários roteirizados são parecidos com autoconversa e herdam o cuidado: se a mesa entrar em loop, o ranking não vale.

**What makes a good conversation? (See et al., 2019).** Controlando repetição, especificidade, relação com a fala anterior e perguntas, a **repetição foi de longe o maior limitador** da qualidade. A taxa de perguntas com mais engajamento foi cerca de 65,7%, acima dos 28,8% humanos, e perguntar demais piorava. O melhor modelo empatou em engajamento com o estado da arte, mas ficou longe de parecer humano. *Limitações*: conversa a dois entre desconhecidos, modelos de 2019. *Para nós*: confirma a prioridade de `checks.max_similarity`. Engajar e parecer humano são coisas diferentes, e o juiz deve manter `naturalidade` separada de `roda_de_amigos`. E `perguntas_taxa` não tem valor ideal universal; a regra de `table_situation` que proíbe terminar em pergunta é o tipo de regra fixa que a direção nova quer trocar por julgamento.

**JUDGE-BENCH (Bavaresco et al., 2025) e desvio de critério (Shankar et al., 2024).** Onze LLMs reproduzindo anotações humanas em 20 conjuntos variaram muito por modelo, propriedade avaliada e tipo de texto; a conclusão é validar o juiz contra humanos antes de usá-lo. Shankar e colegas mostraram que as pessoas precisam de critérios para avaliar saídas, mas descobrem os critérios avaliando saídas. *Para nós*: a rubrica de `evals/judge.py` já nasce assim, o que é bom. Falta a outra metade: 20 a 30 pares anotados pelo Giulio em três ou quatro critérios, medindo quantas vezes o juiz escolhe igual. Critério com concordância baixa (digamos, abaixo de 70%) não decide se uma mudança fica. Versionar a rubrica no `docs/LOG.md`.

**ChatEval (Chan et al., 2023).** Juízes que discutem antes de dar nota concordaram mais com humanos que um juiz único, **mas só com papéis diferentes**: com o mesmo papel, o acerto ficou igual ao do juiz único (53,8% contra 60% com papéis diversos). *Para nós*: se o juiz virar painel, cada membro precisa de um olhar distinto (um frequentador de bar que nunca leu os autores, um biógrafo, um roteirista). E vale para a mesa: fichas pouco diferenciadas soam iguais.

---

## 6. Análise da conversa e psicologia social

**Tomada de turno (Sacks, Schegloff e Jefferson, 1974).** A conversa é administrada localmente pelos participantes e sensível a quem ouve (*recipient design*). Onde uma fala pode terminar, a vez segue uma ordem: se quem fala escolheu o próximo, ele fala; se não, quem começar primeiro; se ninguém, quem falava pode continuar. *Para nós*: separa regra de julgamento. A primeira opção não é regra robótica, é como gente conversa: hoje `rank()` só percebe que alguém foi escolhido se o nome dele aparece na fala (+3,5, ou +5 quando é o usuário quem cita), e o `alvo` que o agente declarou na escuta conta a favor de quem *quer* falar com o último, não de quem foi chamado. A fala deveria registrar a quem foi dirigida, e esse destinatário ter prioridade forte. A segunda é onde a vontade avaliada pelo agente decide. A terceira justifica deixar o mesmo agente ou o usuário continuar quando ninguém pega a vez, hoje bloqueado pelo -5.

**Até quatro pessoas (Dunbar, Duncan e Nettle, 1995).** Conversas espontâneas raramente passam de quatro participantes, limite que os autores atribuem à produção e percepção da fala. *Para nós*: sustenta o núcleo de três mais o usuário (`core_size`, `pick_core()`). Mas é fala presencial, não texto, e não diz quem deve estar no núcleo. Com o modelo dos outros, o núcleo pode ser escolhido por quem tem algo em jogo no assunto aberto, não pela vontade de um instante.

**Schisming (Egbert, 1997) e pisos paralelos (Aoki et al., 2006).** Egbert descreve como uma conversa se divide em várias de forma colaborativa. Aoki e colegas, a partir dela, analisaram grupos de 8 a 10 pessoas: o turno que provoca a divisão costuma mudar de assunto, abrir sequência nova e mirar destinatários específicos; havia até três ou quatro conversas paralelas, média de 1,8, de vida curta, e a maioria nasceu de dentro da conversa em curso, por apartes, não de um turno de ruptura. *Para nós*: quando a mesa se dividir sozinha ("Ideias para depois" em `docs/CONVERSA.md`), deve ser algo frequente e curto, que nasce de apartes; o `aparte` de `Table.turn()` é a semente. Dividir exige duas duplas, então só com quatro personas ou mais.

**Audience design (Bell, 1984; Clark e Carlson, 1982).** Bell mostra que o estilo de uma pessoa responde sobretudo à plateia: o destinatário pesa mais, ouvintes ratificados menos, quem só escuta menos ainda, e tema e ambiente agem pelo tipo de destinatário que trazem. Clark e Carlson mostram que, em grupo, quem fala dirige atos também aos participantes laterais, e que todo ato dirigido a alguém informa a todos. *Para nós*: é a forma certa para o perfil do usuário na direção nova (nem proibido nem obrigatório). O perfil vira parte do **modelo que o agente tem do usuário**, como o que tem do Munger, usado para calibrar a fala e mencionado quando fizer sentido. Hoje `_base` proíbe mencionar e `checks.leaks_profile` refaz a fala; na direção nova, o uso fora de contexto passa a ser medido pelo juiz. Clark e Carlson também ajudam com "todos respondem ao usuário": dá para responder a ele falando com outro da mesa, porque ele ouve.

**Alinhamento interativo (Pickering e Garrod, 2004).** Em diálogo, os interlocutores alinham vocabulário e estruturas de forma quase automática, o que facilita a conversa. *Para nós*: retomar a palavra do outro é bom; repetir a si mesmo é ruim. `checks.max_similarity` mede palavras em comum entre quaisquer falas e pode punir os dois juntos. Separar autorrepetição de retomada.

---

## O que fazer no mesa-de-bar

Em ordem de prioridade. Cada item passa pelo `mesa-eval`, sempre com `pergunta_aberta`.

**1. Memória da noite e modelo dos outros, sem chamadas novas.**
- `AgentState` ganha a camada 2 (`disse`, `concedeu`, `quer_retomar`, `segurando`, listas curtas de observações com o índice da fala de origem) e a camada 3 (`outros: {pid: {pensa, concordo, discordo, relacao_nivel, relacao_motivo}}`, incluindo o usuário, e `animo`). `TableState` ganha a camada 4 (`assuntos_abertos`, `assuntos_fechados`, `perguntas_pendentes` com quem perguntou, a quem e se foi respondida). Formato de observação: LoCoMo. Índice de origem: Generative Agents.
- Quem fala atualiza a própria camada 2 no JSON do `speak_prompt`; quem escuta atualiza `animo` e a linha sobre quem acabou de falar no JSON do `listen_prompt`; o garçom atualiza a camada 4.
- `prompts._base`: identidade no começo, estado dinâmico e transcrição curta no fim (Lost in the Middle, LoCoMo).

**2. Tomada de turno por julgamento, com poucas proteções.**
- `listen_prompt` devolve a vontade com justificativa nos critérios do Inner Thoughts, lendo a própria memória e as perguntas pendentes.
- `rank()` fica com o mínimo: prioridade forte para quem o falante anterior escolheu (Sacks et al.), não repetir falante salvo se ninguém pegar a vez, núcleo (Dunbar et al.), desempate aleatório. Rival, silêncio e menção saem do código e viram coisas que o agente vê e pesa.
- `table_situation` deixa de dar ordens e passa a informar o mapa ("pergunta do usuário para a mesa, respondida por 1 de 3").
- Silêncio legítimo quando ninguém passa do limiar (DiscussLLM).

**3. Reflexão no ciclo do garçom.** A cada `waiter_every` turnos, cada agente revê relação (um passo no máximo, com motivo, como nos Humanoid Agents), o que quer retomar e o que esgotou, citando as falas. Uma chamada por agente a cada poucos turnos, com o modelo de escuta.

**4. Avaliação que acompanha a mudança.**
- Modo pareado em `evals/compare.py`, nas duas ordens (ACUTE-Eval; Wang et al.), com palavras por fala ao lado (Zheng et al.).
- Critérios novos no `RUBRIC`: adequação da tomada de turno (Inner Thoughts), exagero (CoMPosT), continuidade (o agente lembra o que concedeu?) e uso do perfil fora de contexto, no lugar do bloqueio no turno.
- Cenário de entrevista por persona (InCharacter).
- Validação humana com pares anotados pelo Giulio e rubrica versionada (JUDGE-BENCH; Shankar et al.); juiz de outra família na confirmação (Panickssery et al.).
- Rodar cada cenário mais de uma vez; meio ponto numa rodada só não sustenta decisão.

**5. Fichas ricas antes de ajuste fino.** Completar o esquema v2 e o corpus antes do LoRA (Park et al., 2024; Character-LLM; RoleLLM), com a convenção sobre o mundo de hoje (Character-LLM, TimeChara) e opiniões sobre o banal (CoMPosT).

### O que NÃO fazer

- Memória com ferramentas no estilo MemGPT para uma noite que cabe no contexto.
- Importância e decaimento por recência: resolvem um problema que o projeto não tem.
- Números de emoção e relação no prompt. Número é para interface e `rank()`; o agente lê frases.
- Refletir a cada turno: caro, e pensamento demais e regrado demais fica repetitivo (Inner Thoughts).
- Trocar todas as regras de uma vez. O `docs/LOG.md` mostra cada correção grande criando o oposto; uma troca por iteração.
- Afrouxar o inegociável do `CLAUDE.md` (personas só de mortos, sem citação inventada, sem material protegido). Isso continua regra.
- Confiar só em autoconversa roteirizada (ACUTE-Eval). O teste manual do Giulio continua sendo a referência.

### Onde a literatura discorda ou não decide

- **Contexto longo ou memória estruturada.** LoCoMo e Lost in the Middle favorecem memória estruturada; MemGPT e a sumarização recursiva mostram que as duas se complementam. Para uma noite, transcrição curta mais memória estruturada, mas medir.
- **Ajuste fino ou prompt.** Character-LLM e RoleLLM mostram empate com modelos grandes instruídos; Park et al. (2024) mostram contexto rico indo longe sozinho. Ninguém testou grupo.
- **Quem decide falar.** DiscussLLM: classificador barato perde pouco. Inner Thoughts: avaliação do LLM com razões é preferida, mas com limiares feitos à mão. Caminho do meio: o LLM avalia, código simples aplica o limiar.
- **Emoção explícita.** Chain-of-Emotion e Humanoid Agents ganham com ela, mas em cenários curtos a dois. Em grupo pode virar tique ("como estou irritado..."). Medir antes de expandir.
- **Quanto discordar.** Sicofantia puxa para concordar; debate funciona melhor com confronto moderado. O ponto certo para um bar é empírico.
- **Juiz no lugar de humano.** Zheng et al. acham concordância de nível humano; Bavaresco et al., variação enorme por tarefa. Compatível: o juiz pode ser bom num critério e ruim em outro, e só a validação local diz qual.

---

## Referências

Conferidas na fonte em dezembro de 2026.

- Ahn, J., et al. (2024). TimeChara: Evaluating Point-in-Time Character Hallucination of Role-Playing Large Language Models. Findings of ACL 2024. https://aclanthology.org/2024.findings-acl.197
- Aoki, P. M., Szymanski, M. H., Plurkowski, L., Thornton, J. D., Woodruff, A., & Yi, W. (2006). Where's the "Party" in "Multi-Party"? Analyzing the Structure of Small-Group Sociable Talk. CSCW 2006. https://arxiv.org/abs/cs/0608083
- Bavaresco, A., et al. (2025). LLMs instead of Human Judges? A Large Scale Empirical Study across 20 NLP Evaluation Tasks. ACL 2025. https://aclanthology.org/2025.acl-short.20
- Bell, A. (1984). Language style as audience design. Language in Society 13(2), 145-204. https://doi.org/10.1017/S004740450001037X
- Chan, C.-M., et al. (2023). ChatEval: Towards Better LLM-based Evaluators through Multi-Agent Debate. arXiv. https://arxiv.org/abs/2308.07201
- Cheng, M., Piccardi, T., & Yang, D. (2023). CoMPosT: Characterizing and Evaluating Caricature in LLM Simulations. EMNLP 2023. https://aclanthology.org/2023.emnlp-main.669
- Clark, H. H., & Carlson, T. B. (1982). Hearers and speech acts. Language 58, 332-373. https://web.stanford.edu/~clark/pubs.html
- Croissant, M., Frister, M., Schofield, G., & McCall, C. (2024). An appraisal-based chain-of-emotion architecture for affective language model game agents. PLOS ONE 19(5). https://doi.org/10.1371/journal.pone.0301033
- Dunbar, R. I. M., Duncan, N. D. C., & Nettle, D. (1995). Size and structure of freely forming conversational groups. Human Nature 6(1), 67-78. https://link.springer.com/article/10.1007/BF02734136
- Egbert, M. M. (1997). Schisming: The collaborative transformation from a single conversation to multiple conversations. Research on Language and Social Interaction 30(1), 1-51. https://doi.org/10.1207/s15327973rlsi3001_1
- Kaiya, Z., et al. (2023). Lyfe Agents: Generative Agents for Low-Cost Real-Time Social Interactions. arXiv. https://arxiv.org/abs/2310.02172
- Li, K., et al. (2024). Measuring and Controlling Instruction (In)Stability in Language Model Dialogs. COLM 2024. https://arxiv.org/abs/2402.10962
- Li, M., Weston, J., & Roller, S. (2019). ACUTE-EVAL: Improved Dialogue Evaluation with Optimized Questions and Multi-turn Comparisons. arXiv. https://arxiv.org/abs/1909.03087
- Liang, T., et al. (2024). Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate. EMNLP 2024. https://aclanthology.org/2024.emnlp-main.992
- Liu, N. F., et al. (2024). Lost in the Middle: How Language Models Use Long Contexts. TACL 12. https://aclanthology.org/2024.tacl-1.9/
- Liu, X. B., Fang, S., Shi, W., Wu, C.-S., Igarashi, T., & Chen, X. A. (2025). Proactive Conversational Agents with Inner Thoughts. CHI 2025. https://arxiv.org/abs/2501.00383
- Maharana, A., et al. (2024). Evaluating Very Long-Term Conversational Memory of LLM Agents. ACL 2024. https://aclanthology.org/2024.acl-long.747
- Mao, M., et al. (2024). Multi-User Chat Assistant (MUCA): a Framework Using LLMs to Facilitate Group Conversations. arXiv. https://arxiv.org/abs/2401.04883
- Packer, C., et al. (2023). MemGPT: Towards LLMs as Operating Systems. arXiv. https://arxiv.org/abs/2310.08560
- Panickssery, A., Bowman, S. R., & Feng, S. (2024). LLM Evaluators Recognize and Favor Their Own Generations. NeurIPS 2024. https://arxiv.org/abs/2404.13076
- Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., & Bernstein, M. S. (2023). Generative Agents: Interactive Simulacra of Human Behavior. UIST 2023. https://arxiv.org/abs/2304.03442
- Park, J. S., et al. (2024). Generative Agent Simulations of 1,000 People. arXiv. https://arxiv.org/abs/2411.10109
- Patel, D. A., Melvin, I., Malon, C., & Min, M. R. (2025). DiscussLLM: Teaching Large Language Models When to Speak. arXiv. https://arxiv.org/abs/2508.18167
- Pickering, M. J., & Garrod, S. (2004). Toward a mechanistic psychology of dialogue. Behavioral and Brain Sciences 27(2), 169-190. https://pubmed.ncbi.nlm.nih.gov/15595235/
- Sacks, H., Schegloff, E. A., & Jefferson, G. (1974). A simplest systematics for the organization of turn-taking for conversation. Language 50(4), 696-735. https://doi.org/10.1353/lan.1974.0010
- See, A., Roller, S., Kiela, D., & Weston, J. (2019). What makes a good conversation? How controllable attributes affect human judgments. NAACL 2019. https://aclanthology.org/N19-1170/
- Shankar, S., Zamfirescu-Pereira, J. D., Hartmann, B., Parameswaran, A. G., & Arawjo, I. (2024). Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences. UIST 2024. https://arxiv.org/abs/2404.12272
- Shao, Y., Li, L., Dai, J., & Qiu, X. (2023). Character-LLM: A Trainable Agent for Role-Playing. EMNLP 2023. https://aclanthology.org/2023.emnlp-main.814
- Sharma, M., et al. (2024). Towards Understanding Sycophancy in Language Models. ICLR 2024. https://arxiv.org/abs/2310.13548
- Shinn, N., et al. (2023). Reflexion: Language Agents with Verbal Reinforcement Learning. NeurIPS 2023. https://arxiv.org/abs/2303.11366
- Smith, E., et al. (2022). Human Evaluation of Conversations is an Open Problem: comparing the sensitivity of various methods for evaluating dialogue agents. NLP4ConvAI 2022. https://aclanthology.org/2022.nlp4convai-1.8
- Tu, Q., et al. (2024). CharacterEval: A Chinese Benchmark for Role-Playing Conversational Agent Evaluation. ACL 2024. https://aclanthology.org/2024.acl-long.638
- Wang, P., et al. (2024). Large Language Models are not Fair Evaluators. ACL 2024. https://aclanthology.org/2024.acl-long.511
- Wang, Q., et al. (2023). Recursively Summarizing Enables Long-Term Dialogue Memory in Large Language Models. arXiv (aceito na Neurocomputing). https://arxiv.org/abs/2308.15022
- Wang, X., et al. (2024). InCharacter: Evaluating Personality Fidelity in Role-Playing Agents through Psychological Interviews. ACL 2024. https://arxiv.org/abs/2310.17976
- Wang, Z., Chiu, Y. Y., & Chiu, Y. C. (2023). Humanoid Agents: Platform for Simulating Human-like Generative Agents. EMNLP 2023 (Demos). https://aclanthology.org/2023.emnlp-demo.15
- Wang, Z. M., et al. (2024). RoleLLM: Benchmarking, Eliciting, and Enhancing Role-Playing Abilities of Large Language Models. Findings of ACL 2024. https://aclanthology.org/2024.findings-acl.878
- Wei, J., et al. (2023). Multi-Party Chat: Conversational Agents in Group Settings with Humans and Models. arXiv. https://arxiv.org/abs/2304.13835
- Zheng, L., et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023. https://arxiv.org/abs/2306.05685
