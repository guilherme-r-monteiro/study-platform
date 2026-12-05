r"""R7 · Plano de consolidação do acervo de gravações (SÓ RELATÓRIO: nada é apagado, movido ou regravado).

Uso:  .venv\Scripts\python.exe scripts\acervo_r7.py [--completo]

Para cada grupo de arquivos com o mesmo nome e o mesmo tamanho (tabela `gravacao`, da varredura das pastas):
  - hash de amostra (tamanho + 3 blocos de 256 KB: início, meio e fim) — com --completo, SHA-1 do arquivo inteiro;
  - cópia idêntica = mesmo nome, tamanho e hash;
  - fica a cópia da pasta datada mais recente (AAAAMMDD no nome da pasta; sem data, a de mtime mais novo).
Saídas: desempenho/r7_plano.csv (arquivo a arquivo; local, fora do git) e docs/plataforma/RELATORIO_R7.md (totais).
Apagar ou zipar qualquer coisa só com OK explícito do usuário, item por item ou em lote aprovado."""
import argparse
import collections
import csv
import datetime
import hashlib
import os
import re
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("PSCPP_DB") or BASE / "desempenho" / "desempenho.sqlite")
PILOT = BASE.parent
BLOCO = 256 * 1024


def hash_arquivo(caminho, tamanho, completo=False):
    h = hashlib.sha1(str(tamanho).encode())
    with open(caminho, "rb") as f:
        if completo or tamanho <= 3 * BLOCO:
            for parte in iter(lambda: f.read(1 << 20), b""):
                h.update(parte)
        else:
            for pos in (0, tamanho // 2 - BLOCO // 2, tamanho - BLOCO):
                f.seek(pos)
                h.update(f.read(BLOCO))
    return h.hexdigest()[:16]


def data_pasta(caminho):
    """Maior AAAAMMDD nas pastas do caminho (a 'foto' mais recente); 0 se não há."""
    datas = [int(m) for m in re.findall(r"(?:^|[\\/])((?:19|20)\d{6})\b", caminho)]
    return max(datas) if datas else 0


def raiz(caminho):
    """Pasta de primeiro nível dentro de Pilot\\…\\Gravações (para os totais por pasta)."""
    rel = os.path.relpath(os.path.dirname(caminho), PILOT).split(os.sep)
    return os.sep.join(rel[:4])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--completo", action="store_true", help="SHA-1 do arquivo inteiro (lê ~185 GB)")
    a = ap.parse_args()
    if os.name == "nt":  # prioridade baixa: a transcrição continua com folga
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    con = sqlite3.connect(DB)
    rows = con.execute("SELECT caminho, nome, bytes, mtime FROM gravacao ORDER BY lower(nome), bytes").fetchall()
    grupos = collections.defaultdict(list)
    for c, n, b, m in rows:
        grupos[(n.lower(), b)].append((c, m))
    linhas, ausentes = [], 0
    feitos = 0
    for (nome, tam), arqs in grupos.items():
        hashes = {}
        for c, m in arqs:
            if len(arqs) == 1:
                hashes[c] = ""
                continue
            try:
                hashes[c] = hash_arquivo(c, tam, a.completo)
            except OSError:
                hashes[c] = None
                ausentes += 1
            feitos += 1
            if feitos % 500 == 0:
                print(f"  {feitos} arquivos com hash…", flush=True)
        # por hash: fica a cópia da pasta datada mais recente
        por_hash = collections.defaultdict(list)
        for c, m in arqs:
            por_hash[hashes[c]].append((c, m))
        for h, lst in por_hash.items():
            lst.sort(key=lambda x: (data_pasta(x[0]), x[1] or 0), reverse=True)
            for k, (c, m) in enumerate(lst):
                acao = "manter" if k == 0 or h is None else "copia_identica"
                linhas.append({"acao": acao, "caminho": c, "nome": nome, "bytes": tam, "hash": h or "",
                               "mantida": lst[0][0] if acao != "manter" else "", "versoes_no_grupo": len(por_hash),
                               "pasta": raiz(c)})
    out = BASE / "desempenho" / "r7_plano.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";")
        w.writeheader()
        w.writerows(linhas)

    manter = [l for l in linhas if l["acao"] == "manter"]
    copias = [l for l in linhas if l["acao"] == "copia_identica"]
    gb = lambda x: x / 1e9
    tot = sum(l["bytes"] for l in linhas)
    lib = sum(l["bytes"] for l in copias)
    versoes = len({(l["nome"], l["bytes"]) for l in linhas if l["versoes_no_grupo"] > 1})
    nomes_varias = collections.Counter(n for n, _ in grupos)
    por_pasta = collections.defaultdict(lambda: [0, 0, 0, 0])
    for l in linhas:
        p = por_pasta[l["pasta"]]
        p[0] += 1
        p[1] += l["bytes"]
        if l["acao"] == "copia_identica":
            p[2] += 1
            p[3] += l["bytes"]
    agora = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    md = [f"# R7 · Plano de consolidação do acervo de gravações (relatório, {agora})", "",
          "**Nada foi apagado, movido ou regravado.** Este é só o plano; executar qualquer parte exige OK explícito.", "",
          f"Método: grupos com mesmo nome e tamanho; hash {'SHA-1 completo' if a.completo else 'de amostra (tamanho + 3 blocos de 256 KB: início, meio, fim)'}; "
          "fica a cópia da pasta datada mais recente (AAAAMMDD no nome da pasta). Detalhe arquivo a arquivo: `desempenho\\r7_plano.csv` (local).", "",
          "| | arquivos | GB |", "|---|---:|---:|",
          f"| Acervo varrido | {len(linhas):,} | {gb(tot):.1f} |".replace(",", "."),
          f"| Mantidos (1 por conteúdo) | {len(manter):,} | {gb(tot - lib):.1f} |".replace(",", "."),
          f"| **Cópias idênticas (liberaria)** | **{len(copias):,}** | **{gb(lib):.1f}** |".replace(",", "."), "",
          f"- Nomes com mais de um tamanho (versões diferentes da mesma gravação, todas mantidas): {sum(1 for v in nomes_varias.values() if v > 1)}.",
          f"- Grupos de mesmo nome e tamanho com conteúdo diferente pelo hash (mantidos todos): {versoes}.",
          f"- Arquivos ilegíveis na hora do hash (mantidos): {ausentes}.", "",
          "## Por pasta", "", "| Pasta | arquivos | GB | cópias idênticas | GB liberáveis |", "|---|---:|---:|---:|---:|"]
    for p, (n, b, nc, bc) in sorted(por_pasta.items(), key=lambda x: -x[1][3]):
        md.append(f"| {p} | {n} | {gb(b):.1f} | {nc} | {gb(bc):.1f} |")
    inteiras = [p for p, (n, b, nc, bc) in por_pasta.items() if n == nc]
    md += ["", f"Pastas em que **todos** os arquivos são cópias idênticas de outra pasta: {len(inteiras)}"] + [f"- {p}" for p in sorted(inteiras)]
    md += ["", "## Próximo passo (só com OK)", "",
           "1. Conferir o CSV (coluna `mantida` diz onde fica a cópia que sobra).",
           "2. Escolher: apagar as cópias idênticas, ou zipar as pastas datadas inteiras num disco externo antes de apagar.",
           "3. Depois de qualquer mudança: `python -m pscpp.audio varrer` (as cópias somem do banco; transcrições e cards são por gravação única e não se perdem)."]
    (BASE / "docs" / "plataforma" / "RELATORIO_R7.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(linhas)} arquivos · {len(copias)} cópias idênticas · liberaria {gb(lib):.1f} GB · {out}")


if __name__ == "__main__":
    main()
