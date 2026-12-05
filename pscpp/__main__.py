"""Linha de comando da plataforma.

  python -m pscpp servidor [--sem-navegador]   sobe a plataforma em http://127.0.0.1:8765
  python -m pscpp importar-giros               relê a aba Giro de Tópicos e a Gestão da Bibliografia (só leitura)
  python -m pscpp agenda                       recalcula a agenda e mostra os giros de hoje
"""
import argparse
import os
import sys
import webbrowser

from . import agenda, config, db, giros

sys.stdout.reconfigure(encoding="utf-8")


def main(argv=None):
    p = argparse.ArgumentParser(prog="pscpp")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("servidor")
    s.add_argument("--sem-navegador", action="store_true")
    s.add_argument("--porta", type=int, default=config.PORTA)
    sp.add_parser("importar-giros")
    sp.add_parser("agenda")
    a = p.parse_args(argv)
    if a.cmd == "servidor":
        import uvicorn
        from .web.app import criar_app
        url = f"http://127.0.0.1:{a.porta}/"
        print("Plataforma em", url, "(Ctrl+C para parar)")
        if not a.sem_navegador:
            webbrowser.open(url)
        uvicorn.run(criar_app(transcrever=os.environ.get("PSCPP_TRANSCREVER", "1") != "0"), host="127.0.0.1", port=a.porta, log_level="warning")
    elif a.cmd == "importar-giros":
        con = db.conectar()
        print(giros.importar(con), "tópicos importados da planilha (somente leitura).")
    elif a.cmd == "agenda":
        con = db.conectar()
        r = agenda.calcular(con)
        print(f"Hoje {r['hoje']} · capacidade {r['capacidade']}/dia · {r['dias_prova']} dias para a prova")
        for it in r["plano"][r["hoje"]]["agendados"]:
            t = r["topicos"][it["topico"]]
            ac = "—" if t["acerto"] is None else f"{t['acerto']:.0%}"
            print(f"  {t['titulo'][:60]:60} giro {it['giro']:>2}  acerto {ac:>4}")


if __name__ == "__main__":
    main()
