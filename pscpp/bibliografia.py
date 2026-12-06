"""Bibliografia do usuário a partir dos PowerPoints (cópia local em `bibliografia_ppt/`, fora do git).

Cada pasta "NN - CÓDIGO" é uma obra; o texto está em caixas de texto, um parágrafo por linha. Parágrafo todo em
negrito e curto = título (capítulo se começa com Chapter/Capítulo/Cap./Parte, senão seção). A cor de cada trecho é
o estado da leitura em voz alta: azul gravado, cinza pulado (ou sem tempo), preto pendente; vermelho e roxo são
marcas do usuário. Nada aqui interpreta o conteúdo: só estrutura, cor e contagem de caracteres.

    python -m pscpp.bibliografia importar [pasta]   # idempotente: reimporta só o que mudou
    python -m pscpp.bibliografia resumo
"""
import argparse
import datetime
import html
import os
import re
import sys
from pathlib import Path

from . import config, db

PASTA = config.RAIZ / "bibliografia_ppt" if hasattr(config, "RAIZ") else Path(__file__).resolve().parent.parent / "bibliografia_ppt"
IGNORAR = ("arquivo morto", "não alocados", "nao alocados")

# pasta "NN - X" -> código de obra da plataforma (questao.obra); o que não está aqui usa o próprio X
OBRA_PASTA = {
    "PNA": "PNA", "Mesquita1 - Manobrabilidade": "MN21", "Mesquita2 - Ondas": "ONDAS", "IMO-MSC1053": "MSC1053",
    "IMO-MSC137": "MSC137", "IMO-PDMI": "IMO-PDMI", "Arte Naval": "AN", "IMO-Escada1": "A1045",
    "Escada Completa": "A1045", "NCA": "NCA1", "IMO-SOLAS": "SOLAS", "IMO-Radar": "MSC192", "IMO-AIS": "A1106",
    "IMO-DP2": "MSC1580", "IMO960": "A960", "L7642-PEM": "L7642", "L7652-RPM": "L7652", "L9432-Trans": "L9432",
    "NCA_MET": "NCA3", "METNOÇ": "METNOC", "MET": "METOC", "PP-Conapra": "PPORT", "PIANC-Channel": "PIANC-CH",
    "IMO-Fadiga": "MSC1598", "SBG-Emotion": "SBG", "ONU": "DUDH",
}
# por arquivo, quando a pasta junta obras diferentes
OBRA_ARQUIVO = {"Aviso aos Navegantes": "AVNAV", "Lista de Faróis": "FAROIS"}
# mapeamentos que o usuário ainda deve confirmar
INCERTAS = {"MN21", "PNA", "NCA3", "MSC1598", "A1045"}

AZUIS = {"0000FF", "0070C0", "0033CC", "0066FF", "0000CC", "3366FF", "00B0F0"}
CINZAS_RGB = {"808080", "7F7F7F", "A6A6A6", "BFBFBF", "D9D9D9", "595959", "767171", "AEAAAA", "D0CECE", "3A3838"}
RE_CAP = re.compile(r"^\s*(chapter|cap[ií]tulo|cap\.?\s*\d|parte\s|part\s|se[cç][aã]o\s\d|anexo\s|annex\s)", re.I)
CLASSES = ("azul", "cinza", "preto", "vermelho", "roxo")


def classe_cor(run):
    try:
        c = run.font.color
        if c is None or c.type is None:
            return "preto"
        if c.type == 1:  # RGB
            rgb = str(c.rgb).upper()
            if rgb in AZUIS:
                return "azul"
            if rgb in CINZAS_RGB:
                return "cinza"
            if rgb in ("FF0000", "C00000", "E00000"):
                return "vermelho"
            if rgb in ("7030A0", "9900CC", "660066"):
                return "roxo"
            r, g, b = (int(rgb[i:i + 2], 16) for i in (0, 2, 4))
            if b > 150 and r < 100 and g < 160:
                return "azul"
            if abs(r - g) < 12 and abs(g - b) < 12 and 80 <= r <= 220:
                return "cinza"
            return "preto"
        tema = str(c.theme_color).split()[0]
        if tema.startswith("BACKGROUND_1") or tema.startswith("BACKGROUND_2"):
            return "cinza"  # cor do fundo escurecida = cinza
        if tema.startswith("TEXT_1") and (c.brightness or 0) > 0.2:
            return "cinza"  # preto clareado = cinza
        return "preto"
    except Exception:
        return "preto"


def obra_de(pasta, arquivo):
    nome = re.sub(r"^\d+\s*-\s*", "", pasta).strip()
    for chave, obra in OBRA_ARQUIVO.items():
        if chave.lower() in arquivo.lower():
            return obra, 0
    obra = OBRA_PASTA.get(nome, nome)
    return obra, int(obra in INCERTAS)


MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def _desembrulhar(arvore):
    """Caixa com equação fica dentro de <mc:AlternateContent> (o python-pptx não a vê): usa o conteúdo de <mc:Choice>,
    ou de <mc:Fallback> se não houver Choice. Só na memória; o arquivo não é alterado."""
    for ac in list(arvore.iter(f"{MC}AlternateContent")):
        ramo = ac.find(f"{MC}Choice")
        if ramo is None or not len(ramo):
            ramo = ac.find(f"{MC}Fallback")
        pai = ac.getparent()
        if ramo is None or pai is None:
            continue
        pos = pai.index(ac)
        for j, filho in enumerate(list(ramo)):
            pai.insert(pos + j, filho)
        pai.remove(ac)


def _com_texto(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # grupo
            yield from _com_texto(sh.shapes)
        elif sh.has_text_frame:
            yield sh


def _caixas(slide):
    _desembrulhar(slide.shapes._spTree)
    cx = list(_com_texto(slide.shapes))
    return sorted(cx, key=lambda s: ((s.top or 0) // 200000, s.left or 0))


def ler_pptx(caminho):
    """Lista de parágrafos: dict(slide, titulo, capitulo?, html, texto, contagem por classe de cor)."""
    from pptx import Presentation
    p = Presentation(caminho)
    saida = []
    for si, s in enumerate(p.slides, 1):
        for sh in _caixas(s):
            for para in sh.text_frame.paragraphs:
                runs = [r for r in para.runs if r.text]
                texto = "".join(r.text for r in runs)
                if not texto.strip():
                    continue
                cont = dict.fromkeys(CLASSES, 0)
                partes = []
                for r in runs:
                    k = classe_cor(r)
                    n = len(r.text.strip())
                    cont[k] += n
                    t = html.escape(r.text)
                    if r.font.bold:
                        t = f"<b>{t}</b>"
                    if r.font.italic:
                        t = f"<i>{t}</i>"
                    if r.font.underline:
                        t = f"<u>{t}</u>"
                    partes.append(f'<span class="c-{k}">{t}</span>')
                visiveis = [r for r in runs if r.text.strip()]
                titulo = bool(visiveis) and all(r.font.bold for r in visiveis) and len(texto.strip()) <= 160
                saida.append(dict(slide=si, titulo=titulo, capitulo=titulo and bool(RE_CAP.match(texto)),
                                  html="".join(partes), texto=texto.strip(), nivel=para.level, **cont))
    return saida, len(p.slides)


def _arquivos(pasta):
    for f in sorted(Path(pasta).rglob("*.ppt*")):
        rel = f.relative_to(pasta)
        if f.name.startswith("~$") or len(rel.parts) < 2:
            continue  # raiz (Bibliografia.pptx é o índice geral, não uma obra)
        if any(p.lower() in IGNORAR for p in rel.parts[:-1]):
            continue
        yield f, rel


def importar(con, pasta=None, forcar=False, aviso=print):
    pasta = Path(pasta or PASTA)
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    vistos, feitos = set(), 0
    for f, rel in _arquivos(pasta):
        arq = str(rel)
        vistos.add(arq)
        st = f.stat()
        ant = con.execute("SELECT bytes, mtime FROM biblio_arquivo WHERE arquivo = ?", (arq,)).fetchone()
        if ant and not forcar and ant[0] == st.st_size and abs((ant[1] or 0) - st.st_mtime) < 1:
            continue
        obra, incerta = obra_de(rel.parts[0], f.stem)
        pars, nslides = ler_pptx(f)
        ordem = gravar(con, arq, rel.parts[0], obra, incerta, st, nslides, pars, agora)
        feitos += 1
        if aviso:
            aviso(f"  {arq}: {obra}{' (?)' if incerta else ''}, {len(pars)} parágrafos, {ordem} seções")
    for (arq,) in con.execute("SELECT arquivo FROM biblio_arquivo WHERE pasta <> 'livro'").fetchall():
        if arq not in vistos:
            _apagar(con, arq)
    con.commit()
    return feitos


def gravar(con, arq, pasta, obra, incerta, st, nslides, pars, agora):
    """Grava um arquivo já lido (PPT ou livro) como seções e parágrafos; devolve o nº de seções."""
    _apagar(con, arq)
    con.execute("INSERT INTO biblio_arquivo VALUES (?,?,?,?,?,?,?,?,?)",
                (arq, pasta, obra, incerta, st.st_size, st.st_mtime, nslides, len(pars), agora))
    cap, sec, ordem, corpo = None, None, 0, False

    def nova(titulo, slide):
        nonlocal sec, ordem, corpo
        ordem += 1
        corpo = False
        sec = con.execute("INSERT INTO biblio_secao(arquivo, obra, capitulo, titulo, ordem, slide, paragrafos, "
                          "chars, azul, cinza, preto, vermelho, roxo) VALUES (?,?,?,?,?,?,0,0,0,0,0,0,0)",
                          (arq, obra, cap, titulo, ordem, slide)).lastrowid
    for i, p in enumerate(pars):
        if p["capitulo"]:
            cap = p["texto"][:160]
        if p["titulo"] and sec is not None and not corpo:
            # títulos seguidos (capítulo → seção) formam uma seção só, com o título mais específico
            con.execute("UPDATE biblio_secao SET titulo = ?, capitulo = ? WHERE id = ?", (p["texto"][:160], cap, sec))
        elif p["titulo"] or sec is None:
            nova(p["texto"][:160] if p["titulo"] else "(início)", p["slide"])
        if not p["titulo"]:
            corpo = True
        con.execute("INSERT INTO biblio_paragrafo(secao, ordem, titulo, html, texto, azul, cinza, preto, vermelho, roxo) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)", (sec, i, int(p["titulo"]), p["html"], p["texto"],
                                                     *(p[k] for k in CLASSES)))
        con.execute(f"""UPDATE biblio_secao SET paragrafos = paragrafos + 1, chars = chars + ?,
                        {', '.join(f'{k} = {k} + ?' for k in CLASSES)} WHERE id = ?""",
                    (sum(p[k] for k in CLASSES), *(p[k] for k in CLASSES), sec))
    con.execute("UPDATE biblio_secao SET gravado = azul WHERE arquivo = ?", (arq,))  # o ouvido vem de pscpp.nivel2
    return ordem


def _apagar(con, arq):
    con.execute("DELETE FROM biblio_paragrafo WHERE secao IN (SELECT id FROM biblio_secao WHERE arquivo = ?)", (arq,))
    con.execute("DELETE FROM biblio_secao WHERE arquivo = ?", (arq,))
    con.execute("DELETE FROM biblio_arquivo WHERE arquivo = ?", (arq,))


def resumo(con):
    """Por obra: seções, caracteres e % por estado de leitura (azul/cinza/preto), com vermelho e roxo à parte."""
    return [dict(r) for r in con.execute("""
        SELECT s.obra, MAX(a.obra_incerta) incerta, COUNT(*) secoes, SUM(s.chars) chars,
               1.0 * SUM(s.azul) / MAX(SUM(s.chars), 1) azul, 1.0 * SUM(s.cinza) / MAX(SUM(s.chars), 1) cinza,
               1.0 * SUM(s.preto) / MAX(SUM(s.chars), 1) preto, 1.0 * SUM(s.vermelho) / MAX(SUM(s.chars), 1) vermelho,
               1.0 * SUM(s.roxo) / MAX(SUM(s.chars), 1) roxo
        FROM biblio_secao s JOIN biblio_arquivo a ON a.arquivo = s.arquivo
        GROUP BY s.obra ORDER BY chars DESC""")]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m pscpp.bibliografia")
    sp = p.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("importar")
    i.add_argument("pasta", nargs="?")
    i.add_argument("--forcar", action="store_true")
    sp.add_parser("resumo")
    a = p.parse_args(argv)
    con = db.conectar()
    if a.cmd == "importar":
        n = importar(con, a.pasta, a.forcar)
        print(f"{n} arquivos importados")
    for r in resumo(con):
        print(f"{r['obra']:<10}{'?' if r['incerta'] else ' '} {r['secoes']:>5} seções {r['chars'] / 1000:>7.0f} mil car. "
              f"azul {r['azul']:>4.0%} cinza {r['cinza']:>4.0%} preto {r['preto']:>4.0%} "
              f"vermelho {r['vermelho']:>4.0%} roxo {r['roxo']:>4.0%}")


if __name__ == "__main__":
    main()
