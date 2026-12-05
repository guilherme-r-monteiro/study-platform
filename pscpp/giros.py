"""Tópicos de giro: importação (só leitura) da aba "Giro de Tópicos" e ligação de cada tópico com obra e capítulo.

A coluna "Bibliografia" da planilha é o número da pasta do Anexo 2-B, igual ao campo `pasta` do catálogo. Quando a
pasta tem mais de uma obra (ex.: 02 = PNA vol. II e III; 55 = publicações náuticas), o prefixo do título decide.
"""
import datetime
import json
import re
import unicodedata

from . import config

# prefixo do título do giro -> código da obra na base (normalizado: maiúsculas, sem acento)
ALIASES = {
    "ARTE NAVAL": "AN", "PNA": "PNA2", "NCA_MET": "NCA3", "NCA": "NCA1", "MET-PIANC": "MET-PIANC",
    "MET": "METOC", "METNOC": "METNOC", "MESQUITA 1": "MN21", "MESQUITA 2": "ONDAS", "MESQUITA 3": "ONDAS",
    "PLANEJ PORTUARIO": "PPORT", "PIANC-CHANNEL": "PIANC-CH", "PIANC DMI": "PIANC-DMI", "R72": "COLREG",
    "CARTA 12000": "C12000", "AVISO AOS NAVEGANTES": "AVNAV", "LISTA DE FAROIS": "FAROIS", "LAR": "LAR",
    "ROTEIRO": "ROTEIRO", "CARTA PILOTO": "CPILOTO", "CARTA DE CORRENTE": "CORRMARE", "IMO-PDMI": "IMO-PDMI",
    "IMO-RADAR": "MSC192", "IMO-ADS": "MSC1228", "IMO-DP1": "MSC738", "IMO-DP2": "MSC1580", "IMO960": "A960",
    "IMO FADIGA": "MSC1598", "IMO-SOLAS": "SOLAS", "AIS": "A1106", "ECDIS": "MSC530", "LEI7642": "L7642",
    "LESTA": "LESTA", "RLESTA": "RLESTA", "PSH": "PSH1", "MSC1053": "MSC1053", "MSC137": "MSC137",
}
# obras derivadas que nunca são o alvo de um giro
DERIVADAS = {"TPPM-PT", "COLREG-GUIA", "DP-COP", "MARPOL-VI", "MEPC201"}


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).upper()
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip()


def carregar_catalogo():
    return json.load(open(config.CATALOGO, encoding="utf-8"))


def mapear_obra(titulo, bib, catalogo, freq=None):
    """(obra, como) para um tópico. `freq` = nº de questões por obra, para desempatar."""
    freq = freq or {}
    na_pasta = [c["codigo"] for c in catalogo if c.get("pasta") and bib is not None
                and c["pasta"].isdigit() and int(c["pasta"]) == int(bib) and c["codigo"] not in DERIVADAS]
    t = norm(titulo)
    if t.startswith("PNA"):  # PNA vol. II (resistência/propulsão) x vol. III (controlabilidade), mesma pasta
        vol3 = re.search(r"CONTROLAB|CAP 9|SECAO 1[0-9]|TURNING|ZIG ?ZAG|ESPIRAL|PULLOUT|ACCELERATING|STOPPING|"
                         r"AGUAS RASAS|CANAIS ESTREITOS|SINKAGE|LEME", t)
        return ("PNA3" if vol3 else "PNA2"), "prefixo"
    # prefixo mais longo que bate
    for k in sorted(ALIASES, key=len, reverse=True):
        if t.startswith(k) and (not na_pasta or ALIASES[k] in na_pasta):
            return ALIASES[k], "prefixo"
    for c in sorted(na_pasta, key=len, reverse=True):
        if t.startswith(norm(c)):
            return c, "prefixo"
    for c in sorted((c["codigo"] for c in catalogo if c["codigo"] not in DERIVADAS), key=len, reverse=True):
        if re.match(re.escape(norm(c)) + r"\b", t):
            return c, "prefixo"
    if len(na_pasta) == 1:
        return na_pasta[0], "pasta"
    if na_pasta:
        return max(na_pasta, key=lambda c: freq.get(c, 0)), "pasta (mais questões)"
    return None, "sem obra"


def capitulo(titulo, obra=None):
    """'Cap N' a partir de 'Cap 12 - Item 16', 'Cap 2.3.1', 'Capítulo 3', 'Item 7.5.3' (TUG) ou 'Seção N' (PNA)."""
    t = norm(titulo)
    m = re.search(r"\bSECAO\s*(\d+)", t)
    if obra in ("PNA2", "PNA3"):  # na base, a PNA está dividida por seções
        m = m or re.search(r"\bCAP\s*(\d+)\.\d", t)   # "Cap 14.7" = seção 14
        return f"Seção {int(m.group(1))}" if m else None
    m = re.search(r"\bCAP(?:ITULO)?\.?\s*(\d+)", t)
    if m:
        return f"Cap {int(m.group(1))}"
    m = re.search(r"\bITEM\s*(\d+)", t)
    if m and obra in ("TUG",):
        return f"Cap {int(m.group(1))}"
    m = re.search(r"\bSECAO\s*(\d+)", t)
    if m:
        return f"Seção {int(m.group(1))}"
    return None


def _data(v):
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return None


def ler_planilha(caminho=None):
    """Lê a aba Giro de Tópicos (somente leitura). Devolve (topicos, escala)."""
    import openpyxl
    wb = openpyxl.load_workbook(caminho or config.PLANILHA, read_only=True, data_only=True)
    rows = list(wb["Giro de Tópicos"].iter_rows(values_only=True))
    topicos, escala = [], {}
    for r in rows[4:]:
        r = list(r) + [None] * 24
        if isinstance(r[19], (int, float)) and isinstance(r[20], (int, float)):
            escala[int(r[19])] = int(r[20])
        if not isinstance(r[7], (int, float)) or not r[8]:
            continue
        topicos.append({
            "id": int(r[7]), "titulo": str(r[8]).strip(), "tipo": r[9], "elegivel": 1 if r[10] == "Sim" else 0,
            "bibliografia": int(r[11]) if isinstance(r[11], (int, float)) else None,
            "giro": int(r[0]) if isinstance(r[0], (int, float)) else 0, "ultimo": _data(r[1]),
            "proximo_planilha": _data(r[2]), "minutos": float(r[15]) if isinstance(r[15], (int, float)) else None,
            "simulado_ia": int(r[6]) if isinstance(r[6], (int, float)) else None})
    prog = []
    for r in wb["Gestão da Bibliografia"].iter_rows(min_row=6, values_only=True):
        r = list(r) + [None] * 12
        if isinstance(r[1], (int, float)) and r[6]:
            prog.append((int(r[1]), str(r[6]), r[9] if isinstance(r[9], (int, float)) else None,
                         r[10] if isinstance(r[10], (int, float)) else None,
                         r[8] if isinstance(r[8], (int, float)) else None))
    return topicos, escala, prog


def importar(con, caminho=None):
    topicos, escala, prog = ler_planilha(caminho)
    cat = carregar_catalogo()
    freq = dict(con.execute("SELECT obra, COUNT(*) FROM questao GROUP BY obra").fetchall())
    manual = {}
    try:
        manual = {int(k): v for k, v in json.loads(
            (config.BASE / "desempenho" / "giro_obra_manual.json").read_text(encoding="utf-8")).items()}
    except FileNotFoundError:
        pass
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    con.execute("DELETE FROM giro_topico")
    for t in topicos:
        if t["id"] in manual:
            obra, como = manual[t["id"]].get("obra"), "manual"
            cap = manual[t["id"]].get("capitulo") or capitulo(t["titulo"], obra)
        else:
            obra, como = mapear_obra(t["titulo"], t["bibliografia"], cat, freq)
            cap = capitulo(t["titulo"], obra)
        con.execute("""INSERT INTO giro_topico(id, titulo, tipo, elegivel, bibliografia, giro, ultimo, proximo_planilha,
                       minutos, simulado_ia, obra, capitulo, mapeamento, importado_em)
                       VALUES(:id, :titulo, :tipo, :elegivel, :bibliografia, :giro, :ultimo, :proximo_planilha,
                       :minutos, :simulado_ia, :obra, :cap, :como, :agora)
                       ON CONFLICT(id) DO UPDATE SET titulo=excluded.titulo""",
                    dict(t, obra=obra, cap=cap, como=como, agora=agora))
    if escala:
        con.execute("DELETE FROM giro_escala")
        con.executemany("INSERT INTO giro_escala VALUES(?, ?)", sorted(escala.items()))
    con.execute("DELETE FROM obra_progresso")
    con.executemany("INSERT OR REPLACE INTO obra_progresso VALUES(?,?,?,?,?)", prog)
    con.commit()
    return len(topicos)
