"""Obras sem PowerPoint: o texto vem direto do livro (o PDF/HTML da bibliografia, já catalogado em `indice/base.sqlite`).

Mesmo formato do PPT (`bibliografia.gravar`): seção = título → próximo título. Título = bloco curto todo em negrito ou
com corpo maior que o do texto; capítulo pelo mesmo padrão do PPT (Capítulo, Chapter, Parte…). Cabeçalho e rodapé
repetidos saem; página escaneada usa o texto do OCR já feito na ingestão (`fontes/COD.md`). Tudo entra como preto
(pendente): nada disso foi gravado ainda.

    python -m pscpp.livros importar [OBRA ...] [--forcar]
"""
import argparse
import collections
import datetime
import html
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

from . import bibliografia, db, matriz

BASE = Path(__file__).resolve().parent.parent
PILOT = BASE.parent
CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
SEM_PPT_MANUAL = {"NCA"}  # código de obra que o PPT já cobre com outro nome (NCA1)


def _resolver(rel):
    p = PILOT / rel
    if p.exists():
        return p
    alvo = unicodedata.normalize("NFC", str(rel)).replace("\\", "/")
    pasta = PILOT / Path(rel).parent.parent
    for f in pasta.rglob("*"):
        if unicodedata.normalize("NFC", str(f.relative_to(PILOT))).replace("\\", "/") == alvo:
            return f
    raise FileNotFoundError(rel)


def _limpo(t):
    t = t.replace("­", "")
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
    return re.sub(r"\s+", " ", t).strip()


def _par(slide, texto, titulo, html_):
    n = len(texto)
    cap = titulo and texto[:1].isupper() and "...." not in texto and bool(bibliografia.RE_CAP.match(texto))
    return dict(slide=slide, titulo=titulo, capitulo=cap, html=html_,
                texto=texto, nivel=0, azul=0, cinza=0, preto=n, vermelho=0, roxo=0)


def _ocr_md(cod):
    """Texto por página do Markdown da ingestão (inclui o OCR das páginas escaneadas)."""
    f = BASE / "fontes" / f"{cod}.md"
    if not f.exists():
        return {}
    partes = re.split(r"<!-- p\.(\d+)[^>]*-->", f.read_text(encoding="utf-8"))
    return {int(partes[i]): partes[i + 1] for i in range(1, len(partes) - 1, 2)}


RE_TITULO = re.compile(r"^(?i:regra|rule|art\.?|artigo|cap[ií]tulo|chapter|se[cç][aã]o|section|parte|part|anexo|annex)"
                       r"\s+(\d+|[IVXLC]+|[A-Z])\b(?!.*\.{4})")


def _negrito(s):
    return bool(s["flags"] & 16) or "bold" in s["font"].lower()


def _titulo(t, linhas, corpo):
    """Bloco curto que começa com linha toda em negrito (ou de corpo maior); 'REGRA 5 / Vigilância' conta."""
    if not (3 <= len(t) <= 120) or t.endswith((",", ";")) or not re.search(r"[^\W\d_]{3,}", t):
        return False
    if t[0].islower() or sum(ch.isdigit() for ch in t) > 0.3 * len(t):
        return False  # rótulo de figura ou tabela
    l0 = linhas[0] if linhas else []
    if not l0:
        return False
    return all(_negrito(s) for s in l0) or max(s["size"] for s in l0) >= corpo * 1.15 or bool(RE_TITULO.match(t))


def _pagina_ocr(pagina, texto, estado):
    """Página escaneada (texto do OCR, sem negrito): parágrafo termina em linha curta com pontuação final; título é
    linha curta sem pontuação, com inicial maiúscula (ou 'Regra 5', 'Chapter 2'…). Capítulo repetido no topo
    da página (cabeçalho corrente) só conta quando muda."""
    linhas = [_limpo(l) for l in texto.splitlines()]
    linhas = [l for l in linhas if l and not CPF.search(l) and not re.fullmatch(r"[\d\s\-–—|.]+", l)]
    if not linhas:
        return []
    med = sorted(len(l) for l in linhas)[len(linhas) // 2]
    saida, buf = [], []

    def fecha():
        if buf:
            t = " ".join(buf)
            saida.append(_par(pagina, t, False, f'<span class="c-preto">{html.escape(t)}</span>'))
            buf.clear()
    for j, l in enumerate(linhas):
        cap = (bool(bibliografia.RE_CAP.match(l)) and len(l) <= 90 and l[0].isupper() and len(l.split()) <= 14
               and "...." not in l and not l.endswith((".", ","))) 
        if cap:
            chave = re.sub(r"\W", "", l.lower())  # o OCR varia os espaços do mesmo cabeçalho
            l = estado.setdefault("caps", {}).setdefault(chave, l)
            if j < 3 and l == estado["cap"]:
                continue  # cabeçalho corrente
            estado["cap"] = l
        curta = len(l) <= min(80, 0.6 * med) if med > 40 else len(l) <= 60
        titulo = cap or (RE_TITULO.match(l) and len(l) <= 80) or (
            curta and not buf and l[0].isupper() and not l.endswith((".", ",", ";", ":"))
            and re.search(r"[^\W\d_]{3,}", l) and sum(ch.isdigit() for ch in l) <= 0.3 * len(l))
        if titulo:
            fecha()
            saida.append(_par(pagina, l, True, f'<span class="c-preto"><b>{html.escape(l)}</b></span>'))
            continue
        buf.append(l)
        if l.endswith((".", "?", "!", ":")) and len(l) < 0.85 * med:
            fecha()
    fecha()
    return saida


def _juntar(linhas):
    """Texto e HTML de um bloco do PDF. Muitos PDFs guardam cada palavra num pedaço sem o espaço: ele volta
    quando a distância entre pedaços passa de 15% do corpo. Hífen no fim da linha antes de minúscula se desfaz."""
    txt, htm = "", ""
    for l in linhas:
        lt, lh, ant = "", "", None
        for sp in l["spans"]:
            t = sp["text"]
            if not t:
                continue
            if ant is not None and sp["bbox"][0] - ant["bbox"][2] > 0.15 * sp["size"] \
                    and not lt.endswith(" ") and not t.startswith(" "):
                lt += " "
                lh += " "
            e = html.escape(t)
            if t.strip():
                if _negrito(sp):
                    e = f"<b>{e}</b>"
                if sp["flags"] & 2:
                    e = f"<i>{e}</i>"
            lt += t
            lh += e
            ant = sp
        lt, lh = lt.strip(), lh.strip()
        if not lt:
            continue
        if txt.endswith("-") and lt[:1].islower():
            txt, htm = txt[:-1] + lt, re.sub(r"-((?:</[bi]>)*)$", r"\1", htm) + lh
        else:
            txt, htm = (txt + " " + lt).strip(), (htm + " " + lh).strip()
    txt = re.sub(r"\s+", " ", txt.replace("­", "")).strip()
    return txt, re.sub(r"\s+", " ", htm.replace("­", ""))


def ler_pdf(caminho, cod):
    import pymupdf
    doc = pymupdf.open(caminho)
    paginas = []
    tam = collections.Counter()
    for pg in doc:
        blocos = []
        for b in pg.get_text("dict", sort=True)["blocks"]:
            if b.get("type") != 0:
                continue
            spans = [s for l in b["lines"] for s in l["spans"] if s["text"].strip()]
            if not spans:
                continue
            texto, html_ = _juntar(b["lines"])
            if not texto or CPF.search(texto) or "cpf" in texto.lower():
                continue
            for s in spans:
                tam[round(s["size"])] += len(s["text"])
            blocos.append((b["bbox"], texto, html_, [[x for x in l["spans"] if x["text"].strip()] for l in b["lines"]]))
        paginas.append((pg.rect.height, blocos))
    corpo = tam.most_common(1)[0][0] if tam else 10
    # cabeçalho/rodapé: texto curto na borda que se repete (sem números) em muitas páginas
    borda = collections.Counter()
    for h, blocos in paginas:
        for (x0, y0, x1, y1), t, _, _ in blocos:
            if (y1 < 0.08 * h or y0 > 0.92 * h) and len(t) < 120:
                borda[re.sub(r"\d+", "#", t)] += 1
    repetidos = {k for k, n in borda.items() if n >= max(3, len(paginas) // 5)}
    ocr = None
    saida = []
    estado = {"cap": None}
    for i, (h, blocos) in enumerate(paginas, 1):
        if sum(len(b[1]) for b in blocos) < 40:
            ocr = ocr if ocr is not None else _ocr_md(cod)
            saida += _pagina_ocr(i, ocr.get(i, ""), estado)
            continue
        for (x0, y0, x1, y1), t, h_, linhas in blocos:
            if (y1 < 0.08 * h or y0 > 0.92 * h) and re.sub(r"\d+", "#", t) in repetidos:
                continue
            if re.fullmatch(r"[\d\s\-–—|.]+", t):
                continue  # número de página solto
            if t.startswith("_____") and len(t.strip("_ ")) < 40:
                continue  # filete de cabeçalho ("_____ RIPEAM-72")
            saida.append(_par(i, t, _titulo(t, linhas, corpo), f'<span class="c-preto">{h_}</span>'))
    return saida, len(paginas)


def fontes_sem_ppt(con):
    """{obra: [(codigo, arquivo relativo)]} das obras cobradas que não têm PowerPoint."""
    fora = {o["obra"] for o in matriz.visao(con)["fora"]} - SEM_PPT_MANUAL
    fora |= {r[0] for r in con.execute("SELECT DISTINCT obra FROM biblio_arquivo WHERE pasta = 'livro'")}
    ix = sqlite3.connect(BASE / "indice" / "base.sqlite")
    saida = collections.defaultdict(list)
    for cod, mat, arq in ix.execute("SELECT codigo, materia, arquivo FROM fontes ORDER BY codigo"):
        obra = cod if cod in fora else (mat if mat in fora else None)
        if obra:
            saida[obra].append((cod, arq))
    return saida


def importar(con, obras=None, forcar=False, aviso=print):
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    con.execute("PRAGMA busy_timeout = 60000")  # o transcritor e o servidor escrevem no mesmo banco
    feitos = 0
    for obra, itens in fontes_sem_ppt(con).items():
        if obras and obra not in obras:
            continue
        for cod, rel in itens:
            arq = f"livro/{cod}"
            try:
                f = _resolver(rel)
            except FileNotFoundError:
                aviso and aviso(f"  {arq}: arquivo não encontrado ({rel})")
                continue
            st = f.stat()
            ant = con.execute("SELECT bytes, mtime FROM biblio_arquivo WHERE arquivo = ?", (arq,)).fetchone()
            if ant and not forcar and ant[0] == st.st_size and abs((ant[1] or 0) - st.st_mtime) < 1:
                continue
            if f.suffix.lower() not in (".pdf",):
                aviso and aviso(f"  {arq}: formato {f.suffix} ainda não lido")
                continue
            pars, npags = ler_pdf(f, cod)
            n = bibliografia.gravar(con, arq, "livro", obra, 0, st, npags, pars, agora)
            con.commit()
            feitos += 1
            aviso and aviso(f"  {arq}: {obra}, {npags} págs., {len(pars)} parágrafos, {n} seções")
    return feitos


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m pscpp.livros")
    sp = p.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("importar")
    i.add_argument("obras", nargs="*")
    i.add_argument("--forcar", action="store_true")
    a = p.parse_args(argv)
    con = db.conectar()
    print(f"{importar(con, set(a.obras) or None, a.forcar)} arquivos importados")


if __name__ == "__main__":
    main()
