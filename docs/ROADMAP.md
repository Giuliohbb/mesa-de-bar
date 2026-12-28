# Roadmap

## v0.1 (agora)
- Pipeline portado do protótipo em artefato: escuta, escolha de turno, raciocínio antes da fala, jogadas variadas, garçom.
- Duas mesas: clássica e moderna.
- CLI no terminal.
- Harness de avaliação com métricas de regra e juiz por LLM.

## v0.2 Corpus e RAG
- Textos de domínio público dos clássicos.
- Transcrições de entrevistas e palestras da mesa moderna (uso pessoal, fora do git).
- Medir se o RAG melhora fidelidade e especificidade no eval.

Também em v0.2: extrair de biografias e entrevistas um metadado de estilo de conversa de cada persona (quanto cita outras pessoas, que casos conta, como faz piada, como discorda). Ver docs/CONVERSA.md.

## v0.3 Interface web
- Backend FastAPI com streaming.
- Visual do protótipo: mesa redonda vista de cima, avatares, chat em estilo de grupo, painel de pensamentos.
- Medidores de ânimo de cada personagem, e do ânimo de cada um com cada outro.
- Vozes diferentes por personagem.

## v0.4 Experimento de fine-tuning
- Comparar prompt + RAG contra um modelo aberto ajustado com LoRA no corpus de uma persona (Feynman ou Munger).
- Mesmo eval, mesmos cenários.

## v0.5 Mesa em 3D
- Avatares estilizados em volta de uma mesa, com animação de quem está falando.
