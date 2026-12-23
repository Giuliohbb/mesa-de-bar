# Corpus

Cada persona pode ter textos próprios em `corpus/<id>/*.txt`. Essa pasta está no `.gitignore` e nunca vai pro repositório.

## Mesa clássica
Use traduções em domínio público, por exemplo no Project Gutenberg (gutenberg.org) ou no Wikisource. Procure pelas obras listadas na ficha de cada persona e salve como `.txt` na pasta dela. Tradução em inglês funciona: o modelo usa o material para pensar como o autor e responde em português.

Ids: `nietzsche`, `rand`, `smith`, `schopenhauer`, `seneca`, `girard`.
A obra de Ayn Rand e a de René Girard ainda têm direitos autorais. Para eles, use só anotações e resumos escritos por você.

## Mesa moderna
Transcrições de entrevistas, palestras e reuniões têm direitos autorais. Baixe só para uso pessoal.

1. Monte um arquivo com uma URL de vídeo por linha, por exemplo `urls_munger.txt`.
2. Rode `scripts/fetch_subs.sh munger urls_munger.txt` (precisa do `yt-dlp`). Ele baixa só as legendas e converte em texto.
3. Revise os `.txt` e apague o que não for fala da pessoa.

Ids: `munger`, `jobs`, `hitchens`, `feynman`, `socrates`, `suassuna`, `silvio`.

## Índice
Com o corpus no lugar:

```bash
pip install -e ".[rag]"
python scripts/build_index.py
```

Sem índice, a recuperação funciona por palavras-chave, sem dependências extras.
