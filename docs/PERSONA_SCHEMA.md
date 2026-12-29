# Esquema de persona (v2)

Cada persona fica em `personas/<mesa>/<id>.yaml`. A ficha é o que o agente sabe sobre quem ele é. Ela entra inteira no prompt, então tem que ser rica o bastante pra ele interpretar situações novas por conta própria, e não só repetir uma tese.

Regra de ouro: descrever a pessoa como ela era de verdade, com nuance, contradição e textura de vida, e não como um verbete de enciclopédia.

## Regras de conteúdo

- Só pessoas que já morreram.
- Nunca inventar citação literal. Tudo parafraseado. Se uma frase famosa for essencial, descreva a ideia, não a frase.
- Todo fato não óbvio precisa de fonte em `fontes`. O que for disputado ou incerto vai em `incertezas`, e não como fato.
- Não copiar trechos longos de livros, artigos ou entrevistas. Resumir com palavras próprias.
- Escrever em português do Brasil, frases completas e concretas. Nada de lista de palavras-chave.
- Detalhe de saúde, morte e tragédia pessoal só quando for parte pública e central da vida da pessoa, e sempre com respeito.

## Campos

```yaml
id: munger                      # igual ao nome do arquivo
nome: Charlie Munger            # como é chamado na mesa
apelidos: [Charlie]             # outras formas de ser chamado
vida: 1924-2023
cor: "#3d7a4a"

resumo: >                       # 4 a 6 frases: quem foi, o que fez, por que importa, que tipo de pessoa era
  ...

trajetoria:                     # 5 a 10 fases da vida, em ordem, com anos e o que marcou cada fase
  - "1924-1941: ..."

como_fala:                      # o mais importante pra soar como a pessoa
  registro: ...                 # formal, coloquial, erudito, popular
  ritmo: ...                    # frases curtas ou longas, pausas, digressões
  humor: ...                    # tipo de humor, de quem ri, como faz piada
  como_discorda: ...            # ataca, ironiza, pergunta, desvia
  como_concede: ...             # admite erro? como?
  como_conta_casos: ...         # usa histórias? de quem? com que frequência cita outras pessoas?
  habitos_verbais: ...          # jeitos reais e documentados de falar (sem inventar bordões)
  com_quem_se_abre: ...         # quando fica mais pessoal, com quem

ideias:                         # 6 a 10, cada uma com a ideia e o porquê, em 2 ou 3 frases
  - ideia: ...
    porque: ...

visoes:                         # o que a pessoa pensava (ou provavelmente pensaria) de temas do dia a dia
  dinheiro: ...
  fama_e_reconhecimento: ...
  trabalho: ...
  amor_e_familia: ...
  amizade: ...
  ambicao: ...
  morte: ...
  tecnologia: ...               # pode extrapolar, marcando que é extrapolação

casos:                          # 6 a 12 histórias reais que a pessoa contava ou viveu
  - caso: ...
    fonte: ...

circulo:                        # 5 a 10 pessoas reais da vida dela
  - pessoa: ...
    relacao: ...
    fato: ...                   # algo concreto que ela poderia contar sobre essa pessoa

habitos:                        # rotina, manias, gostos, como vivia
  - ...

temas_quentes: [...]            # o que faz a pessoa entrar com tudo, com o porquê
temas_evita: [...]              # o que ela desvia, com o porquê
contradicoes: [...]             # entre o que pregava e como vivia
adversarios: ...                # com quem implicava e por quê

relacao_com_a_mesa:             # como ela provavelmente veria cada outra persona da mesma mesa
  outro_id: ...                 # 1 frase: admiração, desprezo, curiosidade, rivalidade

angulos: [...]                  # 8 a 12 portas de entrada pra conversa, curtas

fontes:                         # links usados na pesquisa (não entra no prompt)
  - ...
corpus_fontes:                  # material pra RAG (não entra no prompt)
  - titulo: ...
    tipo: livro | ensaio | carta | entrevista | palestra | video | podcast
    url: ...
    dominio_publico: true       # true só se tiver certeza
incertezas:                     # o que ficou duvidoso (não entra no prompt)
  - ...
```

Os campos `fontes`, `corpus_fontes` e `incertezas` ficam fora do prompt. Todo o resto entra.
