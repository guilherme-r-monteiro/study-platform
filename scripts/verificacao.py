r"""Verificação independente das questões geradas (F4).

  exportar  <pasta> [--lotes 2] [--pendentes]  -> grava <pasta>\verificar_N.md só com enunciado, afirmativas e alternativas
                                    (sem gabarito, comentário, distratores nem trechos) para os verificadores.
  registrar <pasta>              -> lê <pasta>\verificacao_*.jsonl dos verificadores, compara com o gabarito e grava
                                    o status em questoes.json; acrescenta as aprovadas a questoes\geradas.jsonl.
Regra de aprovação: o verificador, resolvendo só pela base, chega ao mesmo gabarito, considera uma única alternativa
defensável e não aponta afirmação sem fonte.
Formato de cada linha do verificador:
  {"id": "...", "resposta": "c", "unica_defensavel": true, "problemas": ["..."], "citacoes": ["TUG PDF p.99"]}
"""
import json, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")


def exportar(pasta, lotes, pendentes=False):
    qs = json.loads((pasta / "questoes.json").read_text(encoding="utf-8"))
    if pendentes:  # só as que ainda não foram aprovadas (ex.: questões consertadas numa rodada de reparo)
        qs = [q for q in qs if q.get("verificacao", {}).get("status") != "aprovada"]
        for v in pasta.glob("verificar_*.md"):
            v.unlink()
    for i in range(lotes):
        md = [f"# Verificação – lote {i + 1}\n"]
        for q in qs[i::lotes]:
            md.append(f"\n## {q['id']}\n\n{q['enunciado']}\n")
            for a in q.get("afirmativas") or []:
                md.append(f"\n{a}")
            md.append("\n")
            for k in "abcde":
                md.append(f"\n({k}) {q['alternativas'][k]}")
            md.append("\n")
        (pasta / f"verificar_{i + 1}.md").write_text("".join(md), encoding="utf-8")
    print(f"{len(qs)} questões exportadas em {lotes} lote(s).")


def registrar(pasta):
    f = pasta / "questoes.json"
    qs = json.loads(f.read_text(encoding="utf-8"))
    ver = {}
    for v in pasta.glob("verificacao_*.jsonl"):
        for l in v.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                ver[r["id"]] = r
    aprov = []
    for q in qs:
        r = ver.get(q["id"])
        if not r:
            continue
        resp = str(r.get("resposta", "")).lower()
        div = []
        if resp != q["gabarito"].lower():
            div.append(f"verificador respondeu '{resp}', gabarito '{q['gabarito']}'")
        if not r.get("unica_defensavel", False):
            div.append("verificador vê mais de uma alternativa defensável")
        div += r.get("problemas", [])
        ok = not div or (resp == q["gabarito"].lower() and r.get("unica_defensavel") and not r.get("problemas"))
        q["verificacao"] = {"status": "aprovada" if ok else "reprovada", "resposta_verificador": resp, "divergencias": div,
                            "citacoes_verificador": r.get("citacoes", [])}
        print(f"{q['id']}: {q['verificacao']['status'].upper()}  gab {q['gabarito']} / verif {resp}" +
              ("" if ok else "  ← " + " | ".join(div)[:220]))
        if ok:
            aprov.append(q)
    f.write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    g = BASE / "questoes" / "geradas.jsonl"
    ja = {json.loads(l)["id"] for l in g.read_text(encoding="utf-8").splitlines() if l.strip()} if g.exists() else set()
    with g.open("a", encoding="utf-8") as fh:
        for q in aprov:
            if q["id"] not in ja:
                fh.write(json.dumps(q, ensure_ascii=False) + "\n")
    print(f"\nAprovadas: {len(aprov)}/{len(qs)} -> {g}")


if __name__ == "__main__":
    cmd, pasta = sys.argv[1], Path(sys.argv[2])
    if cmd == "exportar":
        exportar(pasta, int(sys.argv[sys.argv.index("--lotes") + 1]) if "--lotes" in sys.argv else 2, "--pendentes" in sys.argv)
    else:
        registrar(pasta)
