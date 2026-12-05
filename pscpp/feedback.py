"""Fila de contestações de questões (botão "Contestar" da plataforma) para a skill `simulado`.

    python -m pscpp.feedback pendentes            # o que ainda não foi tratado, com a questão completa
    python -m pscpp.feedback processar ID --acao "o que foi feito (regra nova no gerador.md, questão corrigida...)"
    python -m pscpp.feedback historico            # tudo que já foi tratado e a ação tomada

Uma contestação é tratada uma vez: a ação fica registrada em `acao`/`processado_em` e não volta mais.
A questão continua fora do cálculo de acerto até o usuário clicar em "Voltar a contar".
"""
import argparse
import datetime
import json
import sys

from . import db


def pendentes(con):
    out = []
    for f in db.linhas(con, """SELECT f.id, f.questao, f.texto, f.criado_em, q.origem, q.obra, q.secao, q.gabarito,
                                      p.dados, (SELECT 1 FROM questao_invalida i WHERE i.questao = f.questao) invalida
                               FROM questao_feedback f JOIN questao q ON q.id = f.questao
                               LEFT JOIN pratica_questao p ON p.id = f.questao
                               WHERE f.processado_em IS NULL ORDER BY f.id"""):
        d = json.loads(f.pop("dados") or "{}")
        f.update(enunciado=d.get("enunciado"), alternativas=d.get("alternativas"), comentario=d.get("comentario"),
                 referencia=d.get("referencia_abnt") or d.get("referencia"), paginas=d.get("paginas"),
                 tipo=d.get("tipo"), trechos_fonte=d.get("trechos_fonte"))
        out.append(f)
    return out


def processar(con, fid, acao):
    if not acao.strip():
        raise ValueError("descreva a ação tomada")
    n = con.execute("UPDATE questao_feedback SET processado_em = ?, acao = ? WHERE id = ? AND processado_em IS NULL",
                    (datetime.datetime.now().isoformat(timespec="seconds"), acao.strip(), fid)).rowcount
    con.commit()
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pscpp.feedback")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pendentes")
    p = sub.add_parser("processar")
    p.add_argument("id", type=int)
    p.add_argument("--acao", required=True)
    sub.add_parser("historico")
    a = ap.parse_args(argv)
    con = db.conectar()
    if a.cmd == "pendentes":
        r = pendentes(con)
        print(json.dumps(r, ensure_ascii=False, indent=1) if r else "nenhuma contestação pendente")
    elif a.cmd == "processar":
        if not processar(con, a.id, a.acao):
            sys.exit(f"contestação {a.id} não existe ou já foi processada")
        print(f"contestação {a.id} processada")
    else:
        for f in db.linhas(con, "SELECT * FROM questao_feedback WHERE processado_em IS NOT NULL ORDER BY id"):
            print(f"{f['id']} {f['questao']} [{f['processado_em'][:10]}] {f['texto']}\n    → {f['acao']}")


if __name__ == "__main__":
    main()
