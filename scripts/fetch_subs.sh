#!/usr/bin/env bash
# Baixa só as legendas (sem vídeo) de uma lista de URLs para corpus/<persona>/.
# Uso: scripts/fetch_subs.sh munger urls_munger.txt
# Precisa de yt-dlp instalado. Material para uso pessoal: corpus/ está no .gitignore e nunca vai pro repo.
set -euo pipefail
persona="$1"; list="$2"
mkdir -p "corpus/$persona"
yt-dlp --skip-download --write-subs --write-auto-subs --sub-langs "en.*,pt.*" --sub-format vtt \
  -o "corpus/$persona/%(id)s.%(ext)s" -a "$list"
python scripts/vtt_to_txt.py "corpus/$persona"
