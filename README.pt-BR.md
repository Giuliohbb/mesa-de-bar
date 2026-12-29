# Mesa de bar

[English](README.md) · **Português**

Uma simulação multiagente de conversa de bar. Você senta à mesa com personas de IA de grandes pensadores (Nietzsche, Sêneca, Adam Smith, ou uma mesa moderna com Charlie Munger, Feynman, Steve Jobs e outros) e conversa sobre o que quiser. Eles discutem com você e entre si.

A conversa é em português do Brasil. O projeto é construído em público.

## Por que isso é difícil

Fazer um LLM interpretar uma persona é fácil. Fazer seis deles sustentarem uma conversa que pareça real não é. Os primeiros protótipos falharam de jeitos bem específicos.

- Cada persona encaixava a sua ideia mais famosa em qualquer assunto.
- Todos respondiam ao usuário em vez de conversar entre si, e a mesa virava uma banca de entrevista.
- Repetiam as mesmas frases e muletas, e viviam voltando no único detalhe que sabiam sobre o usuário.
- Citavam livros que ninguém mencionaria num bar de verdade.

Este repo trata essas falhas como problemas mensuráveis e itera em cima delas.

## Como funciona um turno

1. **Escutar.** Todos os agentes leem a mesa em paralelo e devolvem o quanto querem falar (de 0 a 10), um pensamento que não dizem em voz alta, a agenda deles pra noite e com quem querem falar.
2. **Escolher.** Regras simples decidem quem fala. Ser citado aumenta a pontuação, ter acabado de falar diminui.
3. **Pensar, depois falar.** O agente escolhido lê o que foi dito de fato, decide onde concorda ou discorda honestamente, escolhe uma jogada que não usou há pouco (conceder e virar o argumento, contraexemplo, pergunta de verdade, um caso, provocar outro da mesa, mudar de ideia, piada) e só então escreve a fala.
4. **Checar.** Checagens baratas, por regra, pegam repetição, muletas proibidas, fala que começa com o nome de alguém e vazamento do perfil do usuário. A fala que falha é refeita uma vez.
5. **Garçom.** A cada alguns turnos, ou quando a mesa esfria, um agente garçom silencioso resume a conversa. Quando o assunto se esgota, ele sugere um assunto vizinho, e a própria mesa escorrega pra ele, com um caso ou um "isso me lembra", do jeito que as conversas de verdade mudam de assunto.

Com muita gente na mesa a conversa fica cíclica, então por padrão só três agentes formam o núcleo de cada assunto. Os outros pagam uma penalidade pra falar e entram principalmente com apartes curtos ou quando alguém os chama. O núcleo é escolhido de novo sempre que o garçom abre um assunto novo.

Cada agente guarda uma memória curta dos pontos que já defendeu e dos ângulos que já usou, o que empurra ele pra material novo.

As personas também carregam as pessoas da vida delas (pra dar exemplo do jeito que a gente dá, por um parente ou um colega), os assuntos que as fazem entrar com tudo, os que elas desviam e as contradições entre o que pregavam e como viveram.

Dá pra puxar uma ou duas personas pro canto com `/canto`, numa conversa a sós. Como numa conversa real que encolhe pra duas pessoas, as falas ficam mais longas, os assuntos são menos e mais pessoais, e o resto da mesa não ouve. A etapa de escuta é parecida com o framework *Inner Thoughts* (Liu et al., CHI 2025). As observações de conversas reais por trás dessas features estão em [docs/CONVERSA.md](docs/CONVERSA.md).

Cada ficha de persona segue um esquema rico ([docs/PERSONA_SCHEMA.md](docs/PERSONA_SCHEMA.md)): fases da vida, como a pessoa falava de verdade, visões sobre temas do dia a dia, gente real da vida dela, hábitos, contradições e como ela veria cada um da mesa, com fontes e uma lista explícita de incertezas. Uma revisão de literatura que orienta a próxima arquitetura (memória de agentes, tomada de turno em grupo, fidelidade de persona, ânimo e relações, juízes LLM) está em [docs/PESQUISA.md](docs/PESQUISA.md).

## Recuperação de trechos

Cada persona pode ter um corpus com as próprias palavras em `corpus/<id_da_persona>/` (livros em domínio público, transcrições de entrevistas pra mesa moderna). Os trechos relevantes entram no prompt, pra que a persona soe como a pessoa, e não como um resumo dela. O corpus nunca vai pro git. Veja [docs/CORPUS.md](docs/CORPUS.md).

## Avaliação

O `mesa-eval` roda cenários roteirizados sem interface e gera um relatório com dois tipos de sinal.

- **Métricas por regra.** Taxa de repetição, vocativos, muletas, jargão, vazamento de perfil, proporção de falas dirigidas ao usuário e equilíbrio de turnos entre os agentes.
- **Juiz por LLM.** Uma rubrica fixa que dá nota pra se a conversa segue um fio, se parece uma roda de amigos, se as falas reagem de forma específica em vez de recitar, se soam faladas, se continuam simples, se variam, e se cada persona soa como a pessoa real. Ele também aponta as piores falas e a melhor.

O `python -m evals.compare runs/A runs/B` compara duas rodadas, então cada mudança de prompt pode ser conferida contra a anterior. O `python -m evals.annotate runs/A runs/B` abre uma página local que mostra o mesmo cenário das duas rodadas lado a lado, às cegas e em ordem sorteada, e registra qual você prefere, com etiquetas e uma nota opcionais. Esses votos calibram o juiz e servem também como dado de preferência para um futuro experimento de fine-tuning. O histórico das iterações fica em [docs/LOG.md](docs/LOG.md).

## Como rodar

```bash
git clone https://github.com/Giuliohbb/mesa-de-bar
cd mesa-de-bar
python3 -m venv .venv && source .venv/bin/activate   # no Ubuntu pode precisar de: sudo apt install python3-venv
pip install -e ".[dev]"            # acrescente ,rag para usar embeddings
cp .env.example .env               # escolha como chamar o modelo (veja abaixo)

mesa --mesa moderna --tema "o que é sucesso de verdade"
mesa --barato --debug              # modelos mais baratos, mostra o raciocínio de cada fala
mesa --mesa moderna --pessoas munger,feynman,suassuna   # escolha quem senta à mesa
mesa --nucleo 2                    # quantos ficam no centro da conversa (0 = todos iguais)
mesa-eval --barato                 # roda os cenários de avaliação
pytest                             # testes offline com um modelo falso
```

### Provedores de modelo

O `--provedor auto` (padrão) usa o primeiro disponível.

- **anthropic.** Uma chave da API da Anthropic no `.env`, cobrada por uso.
- **claude-code.** Faz cada chamada pelo `claude -p`, com o Claude Code logado na sua assinatura do Claude, então consome o limite do plano em vez de créditos de API. Bom pra experimentos pessoais.
- **openai-compat.** Qualquer API compatível com a da OpenAI, incluindo provedores com plano grátis e um Ollama local. Configure `MESA_BASE_URL`, `MESA_API_KEY` e `MESA_MODEL`.

Seu nome e uma frase sobre você vão no `.env` (`MESA_USER_NAME`, `MESA_USER_PROFILE`), que nunca vai pro git. Os cenários de avaliação usam um usuário fictício.

Dentro do chat, digite pra falar, aperte Enter pra mais uma fala, ou use `/rolar 4`, `/dar munger`, `/pensamentos`, `/canto feynman`, `/voltar`, `/chamar nietzsche`, `/tirar silvio`, `/mesa`, `/debug`, `/salvar`, `/uso`.

## Estrutura

```
mesa/          orquestrador, prompts, checagens, estado, recuperação, CLI
personas/      um YAML por persona, separados por mesa
evals/         cenários, métricas por regra, juiz, execução, comparação
scripts/       utilitários do corpus (legenda pra texto, montar índice)
tests/         testes offline
docs/          roadmap, notas do corpus, notas de campo sobre conversas reais e log de iterações
```

## Sobre as personas

Todas as personas são de pessoas que já morreram, escritas a partir da obra pública e de histórias conhecidas delas. A simulação parafraseia, não inventa citações, e é um brinquedo pra pensar, não uma afirmação sobre o que essas pessoas diriam de verdade.

## Roadmap

Veja [docs/ROADMAP.md](docs/ROADMAP.md).
