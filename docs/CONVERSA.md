# Como conversas de verdade funcionam

Notas de campo de Giulio Basso, observando conversas reais entre amigos, e o que cada observação virou no projeto. Os nomes e detalhes das pessoas observadas foram tirados de propósito.

## 1. Exemplo vem da vida de quem fala

Quando alguém quer ilustrar um ponto, quase nunca recorre a teoria. Traz algo do próprio trabalho ou de alguém que conhece: um parente, um colega, um amigo. Numa conversa sobre educação financeira, por exemplo, alguém contou do parente que ganha muito mais do que ele e mesmo assim nunca guardou nada, e vive pedindo dinheiro emprestado. O caso aparece porque a pessoa enxerga uma ligação entre o assunto e algo que viveu.

No projeto:
- cada ficha ganhou um `circulo` (gente da vida da pessoa) e a regra de que exemplo sai primeiro da vida, depois da obra;
- a vontade de falar sobe quando o assunto lembra algo que a persona viveu ou alguém que ela conhece.

## 2. A dois, a conversa aprofunda

Com três ou mais, cada um fala pouco, porque precisa deixar os outros falarem, e os assuntos giram rápido. Quando sobram duas pessoas, cada uma fala mais, expõe a visão inteira, fala mais da própria vida (trabalho, relacionamentos) e os dois ficam em um ou dois assuntos por muito mais tempo.

Puxar alguém pro canto acontece por acaso (os dois se encontram na cozinha) ou de propósito, quando alguém quer falar de algo particular ou quer mais atenção. Numa mesa de personas, o motivo mais útil é outro: querer aprofundar um assunto com um pensador específico, em vez de pular de ponto em ponto.

No projeto:
- `/canto ID [ID2]` tira você e uma ou duas personas da mesa. No canto, as falas podem ter até 90 palavras, a conversa fica em poucos assuntos e é mais pessoal, e não tem garçom;
- quem ficou na mesa não ouve o que foi dito no canto;
- `/voltar` traz todo mundo de volta, e o núcleo da mesa é escolhido de novo.

## 3. Assunto muda sozinho, por associação

Numa mesa real ninguém anuncia troca de assunto. Economia puxa política, política puxa a cabeça das pessoas, que puxa mercado de trabalho, que puxa ambição pessoal. A ponte é quase sempre um caso ou um "isso me lembra".

No projeto:
- o garçom parou de falar por padrão. Ele só percebe quando o assunto esgotou e sugere um assunto vizinho, e é a própria mesa que escorrega pra ele, por associação, nas falas seguintes (`waiter_speaks` na configuração volta o comportamento antigo).

## 4. A opinião depende de quem ouve

As pessoas ajustam o que dizem a quem está ouvindo. Alguém pode dizer "comprar casa com esses juros não vale a pena" entre amigos disciplinados e dizer o contrário pra alguém desorganizado, que talvez precise do boleto pra conseguir juntar. Quando alguém traz um "depende de quem" que faz sentido, o outro costuma concordar na hora.

No projeto:
- a regra da fala pede pra persona pensar em quem está ouvindo e permite concordar na hora com um "depende" bem colocado.

## 5. O que não se diz

Muito do que dá pra perceber numa conversa está nas entrelinhas: a pessoa que diz uma coisa e vive outra, a que se cala sobre um assunto e entra com tudo quando outro aparece, o que alguém gostaria de dizer e não diz.

No projeto:
- cada ficha tem `temas_quentes` (o que faz a persona entrar com tudo), `temas_evita` (o que ela desvia ou responde seco) e `contradicoes` (o que ela diz contra o que ela viveu, que os outros podem jogar na cara dela);
- o pensamento interno de cada agente continua guardando o que ele pensa e não diz.

## 6. Evitar assunto pra não desagradar não faz sentido aqui

Entre pessoas, muita gente evita certos assuntos pra não contrariar quem reage mal. Numa mesa de personas isso só atrapalha, porque o objetivo é justamente a conversa acontecer. Se alguém estiver chato demais, o usuário tira da mesa.

No projeto:
- `/tirar ID` manda alguém embora, e `/chamar ID` traz alguém, inclusive da outra mesa.

## O que a pesquisa diz

- Conversas espontâneas raramente passam de quatro pessoas. Acima disso, a mesa tende a se dividir em conversas menores (Dunbar, Duncan e Nettle, 1995, *Size and structure of freely forming conversational groups*). É a base do núcleo de três por assunto.
- A divisão de uma conversa em várias tem nome na análise da conversa: *schisming* (Egbert). O canto é um *schisming* provocado pelo usuário.
- A etapa de "escutar", em que cada agente forma um pensamento interno antes de decidir se fala, é parecida com o framework *Inner Thoughts* (Liu et al., CHI 2025, *Proactive Conversational Agents with Inner Thoughts*).

## Ideias para depois

- Extrair de biografias, autobiografias e entrevistas um "metadado de estilo de conversa" de cada pessoa: quanto ela cita outras pessoas, que tipo de caso conta, como faz piada, como discorda. A conversa é o dado, e o estilo de conversar é o metadado.
- A mesa se dividir sozinha em duas conversas paralelas quando tiver cinco pessoas ou mais.
- Uma persona puxar o usuário pro canto por iniciativa própria.
- Fim de noite: as pessoas vão embora aos poucos até sobrar uma dupla.
