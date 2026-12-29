# Mesa de bar

**English** · [Português](README.pt-BR.md)

*Mesa de bar* is Portuguese for a bar table, the plastic kind you find on a Brazilian sidewalk, where friends argue about life over cold beer.

A multi-agent simulation of a bar table conversation. You sit down with AI personas of great thinkers (Nietzsche, Seneca, Adam Smith, or a modern table with Charlie Munger, Feynman, Steve Jobs and others) and talk about whatever you want. They argue with you and with each other.

The conversation runs in Brazilian Portuguese. The project is built in public.

## Why this is hard

Getting one LLM to play a persona is easy. Getting six of them to hold a conversation that feels real is not. The first prototypes failed in very specific ways.

- Every persona kept forcing its most famous idea into any topic.
- They all answered the user instead of talking to each other, so it felt like a panel interview.
- They repeated the same lines and verbal tics, and kept bringing up one detail they knew about the user.
- They name-dropped books nobody at a real bar would mention.

This repo treats those failures as measurable problems and iterates against them.

## How a turn works

1. **Listen.** Every agent reads the table in parallel and returns how much it wants to speak (0 to 10), a private thought, its agenda for the night and who it wants to address.
2. **Pick.** Plain rules choose the speaker. Being mentioned raises your score, having just spoken lowers it.
3. **Think, then speak.** The chosen agent reads what was actually said, decides where it honestly agrees or disagrees, picks a conversational move it has not used recently (concede and flip, counterexample, a real question, a story, needling someone else, changing its mind, a joke) and only then writes the line.
4. **Check.** Cheap rule checks catch repetition, banned tics, opening with someone's name and leaks of the user's profile. A failing line is regenerated once.
5. **Waiter.** Every few turns, or when the table goes quiet, a silent waiter agent summarizes the conversation. When the topic is exhausted it suggests a neighboring one, and the table drifts there on its own, through a story or a "that reminds me", the way real conversations change subject.

With many people at the table the talk gets cyclical, so by default only three agents form the core of each thread. The others pay a penalty to speak and mostly come in with short asides or when someone calls them. The core is picked again whenever the waiter opens a new thread.

Each agent keeps a short memory of the points it already made and the angles it already used, so it is pushed toward new material.

Personas also carry the people in their lives (to give examples the way people do, through a relative or a colleague), the topics that fire them up, the ones they dodge, and the contradictions between what they preach and how they lived.

You can pull one or two personas aside with `/canto` for a one on one. Like a real conversation that shrinks to two people, it gets longer turns, fewer topics and more personal, and the rest of the table does not hear it. The listening step is close to the *Inner Thoughts* framework (Liu et al., CHI 2025). The observations of real conversations behind these features are in [docs/CONVERSA.md](docs/CONVERSA.md).

Each persona file follows a rich schema ([docs/PERSONA_SCHEMA.md](docs/PERSONA_SCHEMA.md)): life phases, how the person actually talked, views on everyday topics, real people from their life, habits, contradictions and how they would see everyone else at the table, with sources and an explicit list of uncertainties. A literature review that guides the next architecture (agent memory, multi-party turn-taking, persona fidelity, mood and relationships, LLM judges) is in [docs/PESQUISA.md](docs/PESQUISA.md).

## Retrieval

Each persona can have a corpus of its own words in `corpus/<persona_id>/` (books in the public domain, interview transcripts for the modern table). The relevant chunks go into the prompt so the persona sounds like the person, not like a summary of the person. The corpus is never committed. See [docs/CORPUS.md](docs/CORPUS.md).

## Evaluation

`mesa-eval` runs scripted scenarios headless and writes a report with two kinds of signal.

- **Rule metrics.** Repetition rate, vocatives, tics, jargon, profile leaks, share of lines aimed at the user, turn balance between agents.
- **LLM judge.** A fixed rubric scoring whether the conversation follows a thread, feels like friends talking, reacts specifically instead of reciting, sounds spoken, stays simple, varies, and whether each persona sounds like the real person. It also quotes the worst and best lines.

`python -m evals.compare runs/A runs/B` diffs two runs, so every prompt change can be checked against the last one. `python -m evals.annotate runs/A runs/B` opens a local page that shows the same scenario from both runs side by side, blind and in random order, and records which one you prefer, with optional tags and a note. Those votes calibrate the judge and double as preference data for a future fine-tuning experiment. The iteration history lives in [docs/LOG.md](docs/LOG.md).

## Running it

```bash
git clone https://github.com/Giuliohbb/mesa-de-bar
cd mesa-de-bar
python3 -m venv .venv && source .venv/bin/activate   # on Ubuntu you may need: sudo apt install python3-venv
pip install -e ".[dev]"            # add ,rag for embeddings
cp .env.example .env               # pick how to call the model (see below)

mesa --mesa moderna --tema "o que é sucesso de verdade"
mesa --barato --debug              # cheaper models, shows each line's reasoning
mesa --mesa moderna --pessoas munger,feynman,suassuna   # pick who sits at the table
mesa --nucleo 2                    # how many stay at the center (0 = everyone equal)
mesa-eval --barato                 # run the eval scenarios
pytest                             # offline tests with a fake model
```

### Model providers

`--provedor auto` (the default) picks the first one available.

- **anthropic.** An Anthropic API key in `.env`, billed per use.
- **claude-code.** Runs each call through `claude -p` with Claude Code signed in to your Claude subscription, so it uses your plan limits instead of API credits. Good for personal experiments.
- **openai-compat.** Any OpenAI compatible endpoint, including providers with free tiers and a local Ollama. Set `MESA_BASE_URL`, `MESA_API_KEY` and `MESA_MODEL`.

Your name and a short background about you go in `.env` (`MESA_USER_NAME`, `MESA_USER_PROFILE`), which is never committed. The eval scenarios use a fictional user.

Inside the chat, type to speak, press enter for one more line, or use `/rolar 4`, `/dar munger`, `/pensamentos`, `/canto feynman`, `/voltar`, `/chamar nietzsche`, `/tirar silvio`, `/mesa`, `/debug`, `/salvar`, `/uso`.

## Layout

```
mesa/          orchestrator, prompts, checks, state, retrieval, CLI
personas/      one YAML per persona, grouped by table
evals/         scenarios, rule metrics, LLM judge, runner, compare
scripts/       corpus helpers (subtitles to text, build index)
tests/         offline tests
docs/          roadmap, corpus notes, field notes on real conversations, iteration log
```

## A note on the personas

All personas are of people who have died, written from their public work and well known stories. The simulation paraphrases, it does not invent quotes, and it is a thinking toy, not a claim about what these people would actually say.

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md).
