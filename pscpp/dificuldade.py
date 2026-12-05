"""Dificuldade da turma no banco (tabelas da migração 004) e o acerto previsto por questão.

    python -m pscpp.dificuldade importar [caminho.json]   # padrão: desempenho/curso/dificuldade.json
    python -m pscpp.dificuldade recalcular                # roda scripts/dificuldade.py (θ e δ com as respostas novas) e importa

O JSON vem de `scripts/dificuldade.py` (Rasch 1PL: b de cada questão pelo % da turma, θ do usuário, δ por tópico).
Questões do banco sem dado da turma (SP095–148, IA) recebem o b médio da obra|seção, senão da obra, senão do item
do edital, senão o geral (fonte 'imputado_topico' ou 'geral').
"""
import json
import math
import sys

from . import config, db

JSON = config.BASE / "desempenho" / "curso" / "dificuldade.json"


def sigma(x):
    return 1 / (1 + math.exp(-x))


def importar(con, caminho=JSON):
    d = json.load(open(caminho, encoding="utf-8"))
    m = d["meta"]
    con.execute("DELETE FROM dificuldade_meta")
    con.executemany("INSERT INTO dificuldade_meta VALUES(?, ?)", [
        ("theta", json.dumps(m["theta"])), ("theta_ep", json.dumps(m.get("theta_ep"))),
        ("s_turma", json.dumps(m.get("s_turma"))), ("tau", json.dumps(m.get("tau"))),
        ("gerado_em", json.dumps(m.get("gerado_em"))), ("modelo", json.dumps(m.get("modelo")))])
    con.execute("DELETE FROM dificuldade_topico")
    for nivel, T in d["topicos"].items():
        con.executemany("INSERT INTO dificuldade_topico VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", [
            (nivel, k, t.get("rotulo"), t.get("n"), t.get("peso_prova"), t.get("p_turma"), t.get("b_medio"),
             t.get("acerto_usuario"), t.get("acerto_esperado"), t.get("delta"), t.get("delta_ep"), t.get("ganho_100q"))
            for k, t in T.items()])
    Q = d["questoes"]
    con.execute("DELETE FROM dificuldade_questao")
    con.executemany("INSERT INTO dificuldade_questao VALUES(?,?,?,?,?, 'turma')",
                    [(k, q["p_turma"], q.get("n_turma"), q["b"], q.get("b_ep")) for k, q in Q.items() if q.get("b") is not None])
    # b médio por obra|seção e por obra, das questões com dado da turma
    soma = {}
    for q in Q.values():
        if q.get("b") is None:
            continue
        for k in (f"{q.get('obra')}|{q.get('secao')}" if q.get("secao") else q.get("obra"), q.get("obra"),
                  "e:" + str(q.get("edital")), "*"):
            s = soma.setdefault(k, [0.0, 0])
            s[0] += q["b"]
            s[1] += 1
    media = {k: s[0] / s[1] for k, s in soma.items()}
    faltam = []
    for qid, obra, secao, edital in con.execute(
            "SELECT id, obra, secao, edital FROM questao WHERE id NOT IN (SELECT questao FROM dificuldade_questao)"):
        b = next((media[k] for k in (f"{obra}|{secao}" if secao else obra, obra, f"e:{edital}") if k in media), None)
        faltam.append((qid, round(b if b is not None else media["*"], 3), "imputado_topico" if b is not None else "geral"))
    con.executemany("INSERT INTO dificuldade_questao(questao, b, fonte) VALUES(?,?,?)", faltam)
    con.commit()
    return {"turma": len(Q), "estimadas": len(faltam), "topicos": {n: len(T) for n, T in d["topicos"].items()}}


def theta(con):
    try:
        r = con.execute("SELECT valor FROM dificuldade_meta WHERE chave = 'theta'").fetchone()
    except Exception:
        return None
    return json.loads(r[0]) if r else None


def por_chave(con):
    """{chave obra|seção: {delta, acerto_esperado, ...}} (vazio se não importado)."""
    try:
        D = {r["chave"]: dict(r) for r in con.execute("SELECT * FROM dificuldade_topico WHERE nivel = 'obra_secao'")}
    except Exception:
        return {}
    # obra sem entrada própria: média das seções ponderada por n (tópicos de giro no nível da obra)
    obras = {}
    for k, v in D.items():
        if "|" in k and v["n"]:
            obras.setdefault(k.split("|")[0], []).append(v)
    for o, L in obras.items():
        if o not in D:
            n = sum(v["n"] for v in L)
            D[o] = {"chave": o, "n": n, **{c: sum((v[c] or 0) * v["n"] for v in L) / n
                                           for c in ("delta", "acerto_esperado", "acerto_usuario", "p_turma", "b_medio")}}
    return D


def previsto(con, ids):
    """{questão: acerto previsto σ(θ + δ_tópico − b)} para as questões com dificuldade."""
    th = theta(con)
    if th is None or not ids:
        return {}
    delta = {k: v["delta"] or 0 for k, v in por_chave(con).items()}
    out = {}
    marc = ",".join("?" * len(ids))
    for qid, b, obra, secao in con.execute(f"""SELECT d.questao, d.b, q.obra, q.secao FROM dificuldade_questao d
                                              JOIN questao q ON q.id = d.questao WHERE d.questao IN ({marc})""", list(ids)):
        dl = delta.get(f"{obra}|{secao}" if secao else obra, delta.get(obra, 0))
        out[qid] = sigma(th + dl - b)
    return out


def da_questao(con, qid):
    """{p_turma, previsto, fonte} da questão, ou {} sem dificuldade importada."""
    try:
        r = con.execute("SELECT p_turma, fonte FROM dificuldade_questao WHERE questao = ?", (qid,)).fetchone()
    except Exception:
        return {}
    if not r:
        return {}
    return {"p_turma": r["p_turma"], "previsto": previsto(con, [qid]).get(qid), "dificuldade_fonte": r["fonte"]}


def recalcular(con):
    import subprocess
    subprocess.run([sys.executable, str(config.BASE / "scripts" / "dificuldade.py")], check=True, cwd=config.BASE)
    return importar(con)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "importar":
        print(importar(db.conectar(), sys.argv[2] if len(sys.argv) > 2 else JSON))
    elif cmd == "recalcular":
        print(recalcular(db.conectar()))
    else:
        sys.exit(__doc__)
