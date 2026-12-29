"""Anotação humana em pares: duas conversas do mesmo cenário lado a lado, você escolhe a melhor.

Uso:
    python -m evals.annotate runs/ANTES runs/DEPOIS
    (abre http://localhost:8765 no navegador)

    python -m evals.annotate runs/ANTES runs/DEPOIS --trechos 6
    (divide cada conversa em trechos de 6 falas, pra render mais pares)

A página não mostra qual conversa é de qual rodada, e sorteia o lado de cada uma, pra
você não ser influenciado. Cada voto vai para evals/anotacoes/<data-hora>.jsonl,
já traduzido de volta para A (primeira rodada) ou B (segunda).
"""

from __future__ import annotations

import argparse
import json
import random
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mesa.personas import list_tables, load_table
from mesa.state import USER_ID, WAITER_ID, TableState

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "anotacoes"

TAGS = ["mais natural", "responde melhor ao usuário", "mais fiel às pessoas", "mais conversa entre eles",
        "menos repetitivo", "mais substância"]


def _names() -> dict[str, str]:
    return {p.id: p.nome for t in list_tables() for p in load_table(t)}


def _lines(state: TableState, names: dict[str, str]) -> list[dict]:
    out = []
    for m in state.log:
        if m.kind == "evento":
            out.append({"who": "", "text": f"({m.text})", "kind": "evento"})
        elif m.speaker == USER_ID:
            out.append({"who": state.user_name, "text": m.text, "kind": "usuario"})
        elif m.speaker == WAITER_ID:
            out.append({"who": "Garçom", "text": m.text, "kind": "garcom"})
        else:
            tag = " (aparte)" if m.kind == "aparte" else (" (no canto)" if m.meta.get("privado") else "")
            out.append({"who": names.get(m.speaker, m.speaker) + tag, "text": m.text, "kind": "agente"})
    return out


def _chunks(lines: list[dict], size: int) -> list[list[dict]]:
    if size <= 0:
        return [lines]
    return [lines[i : i + size] for i in range(0, len(lines), size) if lines[i : i + size]]


def build_pairs(run_a: Path, run_b: Path, size: int, seed: int) -> list[dict]:
    names = _names()
    rng = random.Random(seed)
    pairs = []
    common = sorted({p.stem for p in run_a.glob("*.json")} & {p.stem for p in run_b.glob("*.json")} - {"metrics"})
    for sc in common:
        sa, sb = TableState.load(run_a / f"{sc}.json"), TableState.load(run_b / f"{sc}.json")
        ca, cb = _chunks(_lines(sa, names), size), _chunks(_lines(sb, names), size)
        for i in range(min(len(ca), len(cb))):
            flip = rng.random() < 0.5
            left, right = (cb[i], ca[i]) if flip else (ca[i], cb[i])
            pairs.append({"id": f"{sc}#{i}", "cenario": sc, "tema": sa.topic, "trecho": i,
                          "esquerda": left, "direita": right, "esquerda_e": "B" if flip else "A"})
    rng.shuffle(pairs)
    return pairs


PAGE = """<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Anotação da mesa</title><style>
:root{color-scheme:light dark;--bg:light-dark(#f6f1ea,#17120f);--ink:light-dark(#241a16,#efe6dc);--mut:light-dark(#6d5d55,#ad9c92);--card:light-dark(#fff,#221a16);--line:light-dark(#e3d6c8,#3b2e27);--acc:#d6492f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
header{padding:16px 20px;display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}h1{font-size:22px;margin:0}#prog{color:var(--mut)}
main{display:grid;grid-template-columns:1fr 1fr;gap:16px;padding:0 20px}@media(max-width:800px){main{grid-template-columns:1fr}}
.col{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;max-height:62vh;overflow:auto}
.col h2{font-size:15px;margin:0 0 8px;color:var(--mut)}.l{margin:0 0 10px}.l b{font-weight:600}.usuario{background:light-dark(#fff3c4,#3a3019);padding:6px 8px;border-radius:8px}
.evento,.garcom{color:var(--mut);font-style:italic}footer{padding:16px 20px;display:grid;gap:12px}
.btns{display:flex;gap:10px;flex-wrap:wrap}button{font:inherit;min-height:44px;padding:0 18px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer}
button.main{background:var(--acc);color:#fff;border-color:var(--acc)}button:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.tags{display:flex;gap:8px;flex-wrap:wrap}.tags label{border:1px solid var(--line);border-radius:999px;padding:4px 10px;cursor:pointer;font-size:14px}
textarea{width:100%;min-height:60px;font:inherit;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink);padding:8px}
#done{padding:40px 20px;font-size:18px}
</style></head><body>
<header><h1>Qual conversa está melhor?</h1><span id="prog"></span><span id="ctx" style="color:var(--mut)"></span></header>
<main id="cols"><section class="col" id="L"></section><section class="col" id="R"></section></main>
<footer id="foot">
<div class="btns"><button class="main" data-v="esquerda">Esquerda melhor (1)</button><button data-v="empate">Empate (2)</button><button class="main" data-v="direita">Direita melhor (3)</button><button data-v="pular">Pular</button></div>
<div class="tags" id="tags"></div>
<textarea id="nota" placeholder="Por quê? O que soou falso ou natural? (opcional, mas é o que mais ajuda)"></textarea>
</footer><div id="done" hidden>Acabou. Os votos estão salvos em evals/anotacoes/. Pode fechar a página.</div>
<script>
let pairs=[],i=0;const TAGS=__TAGS__;
const $=id=>document.getElementById(id);
$('tags').innerHTML=TAGS.map((t,k)=>`<label><input type="checkbox" value="${t}"> ${t}</label>`).join('');
function col(el,title,lines){el.textContent='';const h=document.createElement('h2');h.textContent=title;el.append(h);
 for(const l of lines){const p=document.createElement('p');p.className='l '+l.kind;if(l.who){const b=document.createElement('b');b.textContent=l.who+': ';p.append(b)}p.append(document.createTextNode(l.text));el.append(p)}}
function show(){if(i>=pairs.length){$('cols').hidden=true;$('foot').hidden=true;$('done').hidden=false;return}
 const p=pairs[i];$('prog').textContent=`${i+1} de ${pairs.length}`;$('ctx').textContent=`cenário ${p.cenario} · tema: ${p.tema}`+(p.trecho?` · trecho ${p.trecho+1}`:'');
 col($('L'),'Esquerda',p.esquerda);col($('R'),'Direita',p.direita);$('L').scrollTop=0;$('R').scrollTop=0;
 $('nota').value='';document.querySelectorAll('#tags input').forEach(c=>c.checked=false)}
async function vote(v){const p=pairs[i];if(v!=='pular'){const tags=[...document.querySelectorAll('#tags input:checked')].map(c=>c.value);
 await fetch('/api/voto',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:p.id,escolha:v,tags,nota:$('nota').value})})}
 i++;show()}
document.querySelectorAll('.btns button').forEach(b=>b.onclick=()=>vote(b.dataset.v));
addEventListener('keydown',e=>{if(e.target.tagName==='TEXTAREA')return;const m={'1':'esquerda','2':'empate','3':'direita'};if(m[e.key])vote(m[e.key])});
fetch('/api/pares').then(r=>r.json()).then(d=>{pairs=d;show()});
</script></body></html>"""


def serve(pairs: list[dict], meta: dict, port: int) -> None:
    OUT.mkdir(exist_ok=True)
    out_file = OUT / f"{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    by_id = {p["id"]: p for p in pairs}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/pares":
                return self._send(200, json.dumps(pairs, ensure_ascii=False).encode(), "application/json")
            return self._send(200, PAGE.replace("__TAGS__", json.dumps(TAGS, ensure_ascii=False)).encode(), "text/html; charset=utf-8")

        def do_POST(self):
            if self.path != "/api/voto":
                return self._send(404, b"", "text/plain")
            v = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            p = by_id.get(v.get("id"))
            if not p:
                return self._send(400, b"par desconhecido", "text/plain")
            left = p["esquerda_e"]
            right = "B" if left == "A" else "A"
            winner = {"esquerda": left, "direita": right, "empate": "empate"}.get(v.get("escolha"), "?")
            rec = {**meta, "par": p["id"], "cenario": p["cenario"], "trecho": p["trecho"], "vencedor": winner,
                   "tags": v.get("tags", []), "nota": v.get("nota", ""), "quando": datetime.now().isoformat(timespec="seconds")}
            with out_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return self._send(200, b"ok", "text/plain")

    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    url = f"http://localhost:{port}"
    print(f"{len(pairs)} pares. Abra {url} (Ctrl+C pra encerrar). Votos em {out_file}")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nencerrado")


def main() -> None:
    ap = argparse.ArgumentParser(description="Anotação humana em pares")
    ap.add_argument("run_a", help="primeira rodada (A), ex. runs/ANTES")
    ap.add_argument("run_b", help="segunda rodada (B), ex. runs/DEPOIS")
    ap.add_argument("--trechos", type=int, default=0, help="divide as conversas em trechos de N falas")
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    ra, rb = Path(a.run_a), Path(a.run_b)
    pairs = build_pairs(ra, rb, a.trechos, a.seed if a.seed is not None else random.randrange(10**6))
    if not pairs:
        raise SystemExit("Nenhum cenário em comum entre as duas rodadas.")
    serve(pairs, {"A": ra.name, "B": rb.name}, a.porta)


if __name__ == "__main__":
    main()
