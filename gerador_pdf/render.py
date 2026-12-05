r"""Gera os PDFs de um simulado (caderno de questões + gabarito comentado) a partir de questoes.json.

Uso: .venv\Scripts\python.exe gerador_pdf\render.py questoes\simulados_gerados\001 [--saida pasta]
Saída: Simulado_IA_<NNN>_caderno.pdf e Simulado_IA_<NNN>_gabarito.pdf (na pasta do simulado, ou em --saida).
Motor: Microsoft Edge já instalado, via Playwright (channel="msedge"), sem baixar navegador.
A capa é gerada à parte e unida ao miolo; o rodapé "– N de M –" é carimbado depois (PyMuPDF), contando a capa.
"""
import argparse, datetime, json, re, sys
from pathlib import Path

import pymupdf
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
BASE = AQUI.parent
env = Environment(loader=FileSystemLoader(AQUI / "templates"), autoescape=select_autoescape(["j2", "html"]))
CSS = (AQUI / "templates" / "estilo.css").read_text(encoding="utf-8")


def preparar(qs):
    out = []
    for i, q in enumerate(qs, 1):
        q = dict(q)
        q["n"] = i
        q["enunciado_pars"] = [p.strip() for p in re.split(r"\n\s*\n", q["enunciado"]) if p.strip()]
        q["coment"] = {}
        for k in "abcde":
            c = q["comentario"][k].strip()
            m = re.match(r"(CORRETA|INCORRETA|CORRETO|INCORRETO|VERDADEIRA|FALSA|Afirmação (?:FALSA|VERDADEIRA))\b\s*[.:–-]?\s*(.*)", c, re.S)
            q["coment"][k] = ({"rotulo": m.group(1), "sep": ". ", "resto": m.group(2)} if m else {"rotulo": "", "sep": "", "resto": c})
        tf = []
        for t in q["trechos_fonte"]:
            pg = next((p for p in q.get("paginas", []) if int(p.get("pdf", -1)) == int(t["pdf"])), None)
            imp = f", pág. {pg['impressa']}" if pg and pg.get("impressa") else ""
            tf.append({"texto": t["texto"], "ref": f"{t['fonte']} – PDF p.{t['pdf']}{imp}"})
        q["trechos_fonte"] = tf
        out.append(q)
    return out


def html_to_pdf(page, html, destino):
    page.set_content(html, wait_until="load")
    page.pdf(path=str(destino), format="A4", print_background=True, prefer_css_page_size=True)


FONTES = {"arialn": "C:/Windows/Fonts/ARIALN.TTF", "calibrib": "C:/Windows/Fonts/calibrib.ttf",
          "calibri": "C:/Windows/Fonts/calibri.ttf", "timesbd": "C:/Windows/Fonts/timesbd.ttf"}
AZUL, VERMELHO, CINZA = (0.12, 0.44, 0.66), (0.91, 0.21, 0.11), (0.65, 0.65, 0.65)


def _texto_centro(pg, y, txt, fonte, tam, cor):
    f = pymupdf.Font(fontfile=FONTES[fonte])
    w = f.text_length(txt, fontsize=tam)
    pg.insert_text(((pg.rect.width - w) / 2, y), txt, fontsize=tam, fontfile=FONTES[fonte], fontname=fonte, color=cor)
    return w


def carimbar(pdf_path, estilo, numero):
    """Cabeçalho neutro, texto vertical na margem esquerda e rodapé numerado em todas as páginas, menos a capa."""
    doc = pymupdf.open(pdf_path)
    total = doc.page_count
    lateral = f"{'CADERNO DE QUESTÕES' if estilo == 'caderno' else 'GABARITO COMENTADO'} Nº {numero}"
    flat = pymupdf.Font(fontfile=FONTES["timesbd"])
    for i, pg in enumerate(doc):
        if i == 0:
            continue
        W, H = pg.rect.width, pg.rect.height
        w = _texto_centro(pg, 34, "SIMULADO IA", "calibrib", 11, AZUL)
        pg.draw_line(((W - w) / 2 - 6, 38), ((W + w) / 2 + 6, 38), color=VERMELHO, width=1.6)
        _texto_centro(pg, 48, "Base PSCPP", "calibri", 7.5, (0.45, 0.45, 0.45))
        wl = flat.text_length(lateral, fontsize=11)
        pg.insert_text((22, H / 2 + wl / 2), lateral, fontsize=11, fontfile=FONTES["timesbd"], fontname="timesbd",
                       color=CINZA, rotate=90)
        _texto_centro(pg, H - 22, f"– {i + 1} de {total} –" if estilo == "caderno" else str(i + 1), "arialn", 10.5, (0, 0, 0))
    try:
        doc.subset_fonts()  # embute só os caracteres usados (PDF bem menor)
    except Exception:
        pass
    tmp = Path(str(pdf_path) + ".tmp")
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    tmp.replace(pdf_path)


def render(pasta, saida=None):
    pasta = Path(pasta)
    saida = Path(saida) if saida else pasta
    saida.mkdir(parents=True, exist_ok=True)
    qs = json.loads((pasta / "questoes.json").read_text(encoding="utf-8"))
    aprov = [q for q in qs if q.get("verificacao", {}).get("status") == "aprovada"]
    if len(aprov) < len(qs):
        print(f"Aviso: {len(qs) - len(aprov)} questão(ões) não aprovada(s) ficaram de fora.")
    qs = preparar(aprov)
    numero = pasta.name
    materias = ", ".join(dict.fromkeys(re.sub(r"\s*\(.*\)", "", q["materia"]) for q in qs))
    data = datetime.date.today().strftime("%d/%m/%Y")
    arquivos = []
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge")
        page = nav.new_page()
        for tipo, titulo, tpl in [("caderno", "Caderno de Questões", "caderno.html.j2"),
                                  ("gabarito", "Gabarito Comentado", "gabarito.html.j2")]:
            capa_pdf, miolo_pdf = saida / f"_capa_{tipo}.pdf", saida / f"_miolo_{tipo}.pdf"
            html_to_pdf(page, env.get_template("capa.html.j2").render(css=CSS, titulo=titulo, numero=numero,
                        materias=materias, n=len(qs), data=data), capa_pdf)
            html_to_pdf(page, env.get_template(tpl).render(css=CSS, numero=numero, questoes=qs), miolo_pdf)
            final = saida / f"Simulado_IA_{numero}_{tipo}.pdf"
            doc = pymupdf.open(capa_pdf)
            doc.insert_pdf(pymupdf.open(miolo_pdf))
            doc.set_metadata({"title": f"Simulado IA nº {numero} – {titulo}", "author": "Base PSCPP (gerado por IA)",
                              "subject": f"Matérias: {materias}", "creator": "gerador_pdf/render.py"})
            doc.save(final)
            doc.close()
            capa_pdf.unlink(); miolo_pdf.unlink()
            carimbar(final, tipo, numero)
            arquivos.append(final)
        nav.close()
    for f in arquivos:
        print(f"{f}  ({pymupdf.open(f).page_count} págs.)")
    return arquivos


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--saida")
    a = ap.parse_args()
    render(a.pasta, a.saida)
