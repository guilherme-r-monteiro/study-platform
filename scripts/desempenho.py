r"""Base de desempenho do candidato: respostas (planilha + página web futura) ligadas a questão, obra, capítulo e
item do Conteúdo Programático (Anexo 2-A).

Uso (na pasta Base_PSCPP):
  .venv\Scripts\python.exe scripts\desempenho.py importar      # lê a planilha (só leitura) e os gabaritos; recria tudo
  .venv\Scripts\python.exe scripts\desempenho.py classificar   # liga cada questão a um item do Anexo 2-A (embeddings)
  .venv\Scripts\python.exe scripts\desempenho.py calcular      # recalcula o domínio por tópico
  .venv\Scripts\python.exe scripts\desempenho.py tudo          # os três, em ordem

A planilha continua sendo preenchida à mão: rode "tudo" depois de lançar simulados novos.
Saída: desempenho\desempenho.sqlite (local, fora do git: contém texto das questões do curso).
"""
import argparse, collections, datetime, json, math, re, sqlite3, sys, unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
PLANILHA = BASE.parent / "Pilot 2027" / "20260728-Gestão de Exercícios Simulados e Provas.xlsx"
DB = BASE / "desempenho" / "desempenho.sqlite"
GAB = BASE / "questoes" / "gabaritos"
CAT = {c["codigo"]: c for c in json.load(open(BASE / "catalogo.json", encoding="utf-8"))}
MATERIAS = {"I": "Manobrabilidade do navio", "II": "Arte naval", "III": "Navegação em águas restritas",
            "IV": "Legislação e regulamentação", "V": "Meteorologia e oceanografia", "VI": "Comunicações",
            "VII": "Conhecimentos gerais"}
sys.stdout.reconfigure(encoding="utf-8")

SCHEMA = """
CREATE TABLE IF NOT EXISTS edital(id TEXT PRIMARY KEY, materia TEXT, numero TEXT, titulo TEXT, pai TEXT,
    nivel INTEGER, ordem INTEGER, caminho TEXT);
CREATE TABLE IF NOT EXISTS questao(id TEXT PRIMARY KEY, origem TEXT, simulado INTEGER, numero INTEGER, texto TEXT,
    gabarito TEXT, referencia TEXT, comentario TEXT, obra TEXT, obra_planilha TEXT, secao TEXT, paginas TEXT,
    edital TEXT, edital_score REAL, edital_alt TEXT, edital_fonte TEXT);
CREATE TABLE IF NOT EXISTS resposta(id INTEGER PRIMARY KEY AUTOINCREMENT, questao TEXT, origem TEXT, ordem REAL,
    data TEXT, resposta TEXT, acerto REAL, status_revisao TEXT, nota TEXT, obs TEXT, slide TEXT,
    UNIQUE(questao, origem, data));
CREATE TABLE IF NOT EXISTS dominio(nivel TEXT, chave TEXT, rotulo TEXT, pai TEXT, materia TEXT, n INTEGER,
    acertos REAL, n_peso REAL, taxa REAL, dominio REAL, ic_baixo REAL, ic_alto REAL, recente REAL, tendencia REAL,
    ultimo INTEGER, peso_prova REAL, prioridade REAL, faixa TEXT, PRIMARY KEY(nivel, chave));
CREATE TABLE IF NOT EXISTS meta(chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS pratica_questao(id TEXT PRIMARY KEY, simulado INTEGER, numero INTEGER, dados TEXT);
CREATE TABLE IF NOT EXISTS sessao(id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, ref TEXT, titulo TEXT, modo TEXT,
    questoes TEXT, inicio TEXT, fim TEXT);
"""
# colunas acrescentadas depois da criação (bases antigas ganham as colunas na hora)
EXTRAS = {"resposta": [("tempo_s", "INTEGER"), ("sessao", "INTEGER")]}


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def conectar():
    DB.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    for tab, cols in EXTRAS.items():
        tem = {r[1] for r in con.execute(f"PRAGMA table_info({tab})")}
        for c, tipo in cols:
            if c not in tem:
                con.execute(f"ALTER TABLE {tab} ADD COLUMN {c} {tipo}")
    return con


# ---------------------------------------------------------------- simulados gerados pela IA (página Praticar)
SIM_IA = BASE / "questoes" / "simulados_gerados"


def cmd_registrar_ia(a):
    """Põe as questões APROVADAS dos simulados gerados (questoes\\simulados_gerados\\NNN) na base, para a página
    Praticar. Não mexe nas respostas já dadas."""
    con = conectar()
    pastas = sorted(p for p in SIM_IA.iterdir() if p.is_dir() and p.name.isdigit() and (p / "questoes.json").exists())
    if a.numeros:
        pastas = [p for p in pastas if int(p.name) in {int(n) for n in a.numeros}]
    tot = 0
    for p in pastas:
        num = int(p.name)
        qs = [q for q in json.load(open(p / "questoes.json", encoding="utf-8"))
              if (q.get("verificacao") or {}).get("status") == "aprovada"]
        pedido = json.load(open(p / "pedido.json", encoding="utf-8")) if (p / "pedido.json").exists() else {}
        for k, q in enumerate(qs, 1):
            qid = q["id"]
            alts = q.get("alternativas") or {}
            texto = q["enunciado"].strip() + "\n" + "\n".join(f"({l}) {t}" for l, t in sorted(alts.items()))
            com = q.get("comentario") or {}
            comentario = "\n".join(f"({l}) {t}" for l, t in sorted(com.items())) if isinstance(com, dict) else str(com)
            pags = ",".join(str(x.get("impressa") or x.get("pdf")) for x in q.get("paginas") or [])
            velho = con.execute("SELECT texto, edital, edital_score, edital_alt, edital_fonte FROM questao WHERE id=?",
                                (qid,)).fetchone()
            keep = velho[1:] if velho and velho[0] == texto else (None,) * 4
            con.execute("INSERT OR REPLACE INTO questao VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (qid, "IA", num, k, texto, (q.get("gabarito") or "").upper(), q.get("referencia", ""),
                         comentario, q.get("fonte") or "OUTRA", q.get("materia", ""), secao(q.get("referencia", "")),
                         pags, *keep))
            dados = dict(q, simulado=num, numero=k, restricao=pedido.get("restricao"))
            con.execute("INSERT OR REPLACE INTO pratica_questao VALUES(?,?,?,?)",
                        (qid, num, k, json.dumps(dados, ensure_ascii=False)))
            tot += 1
    con.commit()
    print(f"{tot} questões aprovadas de {len(pastas)} simulado(s) IA disponíveis para praticar.")


# ---------------------------------------------------------------- planilha
def ler_planilha():
    import openpyxl
    wb = openpyxl.load_workbook(PLANILHA, read_only=True, data_only=True)
    # 1) respostas dos Simulados Práticos
    rows = list(wb["Base Simulados"].iter_rows(values_only=True))
    ini = next(i for i, r in enumerate(rows) if r[1] == "Simulado" and r[2] == "Questão") + 1
    resp = []
    for r in rows[ini:]:
        if not isinstance(r[1], (int, float)) or not isinstance(r[2], (int, float)):
            continue
        acerto = r[5] if isinstance(r[5], (int, float)) else None
        resp.append({"simulado": int(r[1]), "questao": int(r[2]), "materia": (r[3] or "").strip(),
                     "acerto": acerto, "status": (str(r[9]).strip() if r[9] else ""),
                     "nota": str(r[10]).strip() if r[10] else "", "obs": str(r[11]).strip() if r[11] else "",
                     "slide": str(r[12]).strip() if r[12] else ""})
    # 2) Conteúdo Programático (Anexo 2-A), coluna A da aba "De Para"
    linhas = [r[0] for r in wb["De Para Conteúdo Prog x Bibliog"].iter_rows(values_only=True)]
    return resp, linhas


def parse_edital(linhas):
    """Árvore do Anexo 2-A. A profundidade vem do nº de componentes do número (1 / 1.2 / 1.2.3); o pai é o último item
    da profundidade anterior (corrige erros de digitação do anexo, como '9.1' logo depois do item 19)."""
    itens, mat, pilha, ordem = [], None, {}, 0
    rom = re.compile(r"^(I|II|III|IV|V|VI|VII)\s*[-–]\s*(.+)")
    num = re.compile(r"^(\d+(?:[.\s]\d+)*)\.?\s+(.+)")
    let = re.compile(r"^([a-j])\)\s*(.+)")
    for l in linhas:
        l = (l or "").strip()
        if not l:
            continue
        if l.startswith("OBSERVAÇÕES"):
            break
        m = rom.match(l)
        if m:
            mat = m.group(1)
            pilha = {0: mat}
            itens.append({"id": mat, "materia": mat, "numero": mat, "titulo": MATERIAS[mat], "pai": None, "nivel": 0})
            continue
        if not mat:
            continue
        m, ml = num.match(l), let.match(l)
        if m:
            comp = re.split(r"[.\s]+", m.group(1).strip("."))
            nivel = len(comp)
            pai = pilha.get(nivel - 1, pilha[max(k for k in pilha if k < nivel)])
            base_id = f"{pai}.{comp[-1]}" if nivel > 1 else f"{mat}.{comp[0]}"
            iid, k = base_id, 2
            while any(x["id"] == iid for x in itens):
                iid, k = f"{base_id}_{k}", k + 1
            it = {"id": iid, "materia": mat, "numero": m.group(1).replace(" ", "."), "titulo": m.group(2).strip(),
                  "pai": pai, "nivel": nivel}
            itens.append(it)
            pilha = {k2: v for k2, v in pilha.items() if k2 < nivel}
            pilha[nivel] = iid
        elif ml and itens:
            pai = itens[-1]["id"] if not let.match(itens[-1]["numero"] + ") ") and itens[-1]["nivel"] > 0 \
                and not re.fullmatch(r"[a-j]", itens[-1]["numero"]) else itens[-1]["pai"]
            nivel = next(x["nivel"] for x in itens if x["id"] == pai) + 1
            itens.append({"id": f"{pai}.{ml.group(1)}", "materia": mat, "numero": ml.group(1),
                          "titulo": ml.group(2).strip(), "pai": pai, "nivel": nivel})
        elif itens and itens[-1]["nivel"] > 0:
            itens[-1]["titulo"] += " " + l  # continuação da linha anterior ("CAPÍTULO I – …" também)
    por_id = {x["id"]: x for x in itens}
    for o, x in enumerate(itens):
        x["ordem"] = o
        cam, p = [], x
        while p:
            cam.append(p["titulo"])
            p = por_id.get(p["pai"])
        x["caminho"] = " > ".join(reversed(cam))
    return itens


# ---------------------------------------------------------------- gabaritos
QS = re.compile(r"\n[ \t]*Quest[ãa]o\s+(\d+)\b[ \t]*(?:\([^)\n]*\))?[ \t]*(?:[:–-][ \t]*|\n)", re.I)


def referencia(rest):
    """Texto da referência: de 'Referência:' até a 1ª linha vazia, alternativa comentada ou 'Comentário:' (máx. 5 linhas)."""
    m = re.search(r"Refer[êe]ncias?\s*:[ \t]*", rest)
    if not m:
        return ""
    out = []
    for l in rest[m.end():].split("\n")[:6]:
        l = l.strip()
        if not l:
            if out:
                break
            continue
        if out and re.match(r"\(?[a-e]\)\s|coment[áa]rio\s*:|guide\s*:|gabarito|\(?[a-e]\)?\s*(IN)?CORRETA", l, re.I):
            break
        out.append(l)
    return " ".join(out)


def parse_gabaritos():
    from teste_extrair import mapear
    out = {}
    for f in sorted(GAB.glob("GC*.md")):
        sim = int(re.findall(r"\d+", f.stem)[0])
        txt = unicodedata.normalize("NFC", f.read_text(encoding="utf-8"))
        txt = re.sub(r"<!-- p\.\d+ -->|\n\s*\d+\s*\n\s*GABARITO COMENTADO N[°ºo] ?\d+\s*\n", "\n", txt)
        parts = QS.split(txt)
        for i in range(1, len(parts) - 1, 2):
            qn, body = int(parts[i]), parts[i + 1]
            m = re.search(r"Gabarito:\s*(?:Alternativa|Letra)?\s*\(?([A-Ea-e])\b", body)
            if not m:
                m2 = re.search(r"Gabarito:\s*(.{0,40})", body)
                enun, letra, rest = body[:m2.start()].strip() if m2 else body[:1500], None, body[m2.end():] if m2 else ""
            else:
                enun, letra, rest = body[:m.start()].strip(), m.group(1).upper(), body[m.end():]
            ref = referencia(rest)
            out[(sim, qn)] = {"texto": re.sub(r"[ \t]+\n", "\n", enun), "gabarito": letra, "referencia": ref[:300],
                              "comentario": rest[:4000].strip(), "obra": mapear(ref, enun) if ref else "",
                              "secao": secao(ref), "paginas": ",".join(paginas(ref))}
    return out


def secao(ref):
    r = norm(ref)
    for pat, fmt in [(r"\bcap(?:itulo|\.)?\s*(\d+|[ivxl]+)\b", "Cap {}"), (r"\bregra\s*(\d+)", "Regra {}"),
                     (r"\bitens?\s*(\d[\d.]*\d|\d)", "Item {}"), (r"\bart(?:igo|\.)?\s*(\d+)", "Art. {}"),
                     (r"\bsec(?:ao|tion|\.)?\s*(\d[\d.]*)", "Seção {}"), (r"\banexo\s*([ivx\d]+)", "Anexo {}")]:
        m = re.search(pat, r)
        if m:
            v = m.group(1).rstrip(".")
            return fmt.format(v.upper() if re.fullmatch(r"[ivxl]+", v) else v)
    return ""


def paginas(ref):
    r = norm(ref)
    out = []
    for m in re.finditer(r"\b(?:pag(?:ina)?s?|pgs?|p)\.?\s*((?:\d+(?:\s*[-–]\s*\d+)?(?:\s*(?:,|e|a|/)\s*)?)+)", r):
        out += re.findall(r"\d+\s*-\s*\d+|\d+", m.group(1))
    return [re.sub(r"\s", "", x) for x in out][:6]


# matéria da planilha -> código da base (quando o gabarito não traz referência que dê para mapear)
PLAN_COD = {"PNA": "PNA?", "NCA": "NCA?", "R72": "COLREG", "ARTE NAVAL": "AN", "MET": "METNOC", "METNOÇ": "METNOC",
            "MESQUITA-MANOBRABILIDADE": "MN21", "MESQUITA-ONDAS": "ONDAS", "MESQUITA3": "ONDAS", "PSH": "PSH1",
            "IMO-PDMI": "IMO-PDMI", "ESCADA": "SOLASV23", "IMO-SOLAS": "SOLAS", "IMO-RADAR": "MSC192",
            "IMO-AIS": "A1106", "IMO-ECDIS": "MSC530", "IMO-DP1": "MSC738", "IMO-DP2": "MSC1580", "IMO960": "A960",
            "PND-FA": "PND", "GLOSSÁRIO DAS FORÇAS ARMADAS": "MD35", "NCA_MET": "NCA3", "PIANC-CHANNEL": "PIANC-CH",
            "ECDIS": "MSC530", "AIS": "A1106", "LISTA DE AUXÍLIO RÁDIO": "LAR", "AVISO AOS NAVEGANTES": "AVNAV",
            "LISTA DE FARÓIS": "FAROIS", "CARTA DE CORRENTE DE MARÉ": "CORRMARE", "CARTA PILOTO": "CPILOTO",
            "CARTA 12000": "C12000", "ROTEIRO": "ROTEIRO", "PLANEJAMENTO PORTUÁRIO": "PPORT", "SBG-EMOTION": "SBG",
            "IMO-FADIGA": "MSC1598", "ONU": "DUDH", "EROG": "EROG", "MARPOL": "D2508", "IMO-ECDIS": "MSC530"}
# nomes curtos para o painel
NOMES = {"PSH1": "Practical Ship Hydrodynamics (Bertram)", "TPPM": "Theory and Practices of Marine Pilotage (Nayak)",
         "PNA2": "PNA vol. II – Resistência e propulsão", "PNA3": "PNA vol. III – Controlabilidade",
         "PNA": "PNA (volume não identificado)", "TUG": "Tug Use in Port (Hensen)",
         "SRF": "Ship Resistance and Flow (Larsson & Raven)", "MSC1053": "MSC/Circ.1053 – Notas sobre manobrabilidade",
         "MSC137": "MSC.137(76) – Padrões de manobrabilidade", "MN21": "Manobrabilidade do Navio Séc. 21 (Mesquita)",
         "ONDAS": "Hidrodinâmica e Ação das Ondas (Mesquita)", "IMO-PDMI": "A.601(15) – Informações de manobra a bordo",
         "ER": "Estabilidade dos Rebocadores (Hensen)", "MAS": "Mooring and Anchoring Ships (Clark)",
         "PIANC-DMI": "PIANC – Ship Dimensions", "BPG": "Bridge Procedures Guide (ICS)", "SOLAS": "SOLAS cap. V",
         "NI": "Navegação Integrada (Bento)", "N511": "NORMAM-511 – Cartas náuticas", "MSC192": "MSC.192(79) – Radar",
         "MSC738": "MSC/Circ.738 – DP", "DP-COP": "DP – Código de prática", "MSC1580": "MSC.1/Circ.1580 – DP",
         "N501": "NORMAM-501 – Levantamentos hidrográficos", "L14813": "Lei 14.813 – Praticagem", "SAR": "SAR – Salvamar",
         "L12815": "Lei 12.815 – Lei dos Portos", "A960": "A.960(23) – Treinamento de práticos",
         "MD35": "MD35-G-01 – Glossário das FA", "PND": "Política Nacional de Defesa", "D12481": "Dec. 12.481 – Política Marítima",
         "D2256": "Dec. 2.256 – REB", "L7642": "Lei 7.642 – PEM", "L7652": "Lei 7.652 – Registro da Propriedade Marítima",
         "L9432": "Lei 9.432 – Transporte aquaviário", "NCA3": "Miguens vol. III", "NCA1": "Miguens vol. I",
         "NCA": "Miguens (volume não identificado)", "NCA2": "Miguens vol. II (fora da base)",
         "METNOC": "Meteorologia: noções básicas (Ynoue)", "MET-PIANC": "PIANC – Hydro/Meteo",
         "N701": "NORMAM-701 – Meteorologia", "PPORT": "Planejamento Portuário (CONAPRA)", "PIANC-CH": "PIANC – Harbour Approach Channels",
         "N224": "NORMAM-224 – Folga dinâmica", "MSC1598": "MSC.1/Circ.1598 – Fadiga", "SBG": "Shiphandling the Beautiful Game",
         "DUDH": "Declaração Universal dos Direitos Humanos", "D2508": "MARPOL (Dec. 2.508)", "MARPOL-VI": "MARPOL Anexo VI",
         "MEPC201": "MEPC.201(62) – MARPOL Anexo V", "ECONOM": "Economia Marítima (Stopford)", "DPM": "Direito Processual Marítimo",
         "NSH": "Naval Shiphandling (Crenshaw)", "MSC1228": "MSC.1/Circ.1228 – Mau tempo", "AN": "Arte Naval (Fonseca)",
         "SFTM": "Shiphandling for the Mariner", "SOLASV23": "SOLAS V/23 – Escada de prático",
         "MSC1495": "MSC.1/Circ.1495 – Escada", "MSC1428": "MSC.1/Circ.1428 – Escada", "A1045": "A.1045(27) – Escada de prático",
         "A1108": "A.1108(29) – Escada", "REB": "Rebocadores Portuários (Fragoso & Cajaty)", "BTM": "Bridge Team Management",
         "N202": "NORMAM-202 (antiga 02)", "N601": "NORMAM-601 (antiga 17) – Auxílios à navegação",
         "N602": "NORMAM-602 (antiga 26) – VTS", "A1106": "A.1106(29) – AIS", "MSC530": "MSC.530(106) – ECDIS",
         "COLREG": "RIPEAM / COLREG", "COLREG-GUIA": "Guia do COLREG (Cockcroft)", "N201": "NORMAM-201 (antiga 01)",
         "N204": "NORMAM-204 (antiga 08) – Tráfego e permanência", "N302": "NORMAM-302 (antiga 09) – Inquéritos",
         "N311": "NORMAM-311 (antiga 12) – Praticagem", "N112": "NORMAM-112 (antiga 22) – Cerimonial",
         "L2180": "Lei 2.180 – Tribunal Marítimo", "LESTA": "LESTA (Lei 9.537)", "RLESTA": "RLESTA (Dec. 2.596)",
         "P37": "Portaria 37/MB – Estrutura da AM", "C12000": "Carta 12000", "AVNAV": "Avisos aos Navegantes",
         "ROTEIRO": "Roteiro", "LAR": "Lista de Auxílios-Rádio", "FAROIS": "Lista de Faróis", "CPILOTO": "Cartas Piloto",
         "CORRMARE": "Cartas de Correntes de Maré", "CATCARTAS": "Catálogo de Cartas", "LC97": "LC 97 – Forças Armadas",
         "METOC": "Meteorologia e Oceanografia (Lobo & Soares)", "SMCP": "SMCP – A.918(22)", "EROG": "Radioperador Geral (EROG)",
         "CIS": "Código Internacional de Sinais", "FAL14": "FAL.6/Circ.14", "TPPM-PT": "TPPM (tradução)"}
# obras citadas que não estão na base (ou não deu para saber o volume): rótulo próprio, fora da base
FORA = {"SQU": "SQUAT", "PNA": "PNA", "NCA": "NCA", "NCA-vol2": "NCA2", "TÁBUA DAS MARÉS": "TABUAS", "": "OUTRA"}
FORA_NOMES = {"SQUAT": "Squat, Interaction and Manoeuvring (fora da base)", "PNA": "PNA (volume não identificado)",
              "NCA": "Miguens (volume não identificado)", "NCA2": "Miguens vol. II (fora da base)",
              "TABUAS": "Tábuas das Marés (fora da base)", "OUTRA": "Sem referência identificável"}


def cod_planilha(m):
    k = m.strip().upper()
    if k in PLAN_COD:
        return PLAN_COD[k]
    return k if k in CAT else ""


def cmd_importar(a):
    resp, linhas = ler_planilha()
    itens = parse_edital(linhas)
    gab = parse_gabaritos()
    con = conectar()
    con.execute("DELETE FROM edital")
    con.executemany("INSERT INTO edital VALUES(:id,:materia,:numero,:titulo,:pai,:nivel,:ordem,:caminho)", itens)
    # questões dos Simulados Práticos: preserva a classificação já feita se o texto não mudou
    antigas = {r[0]: r[1:] for r in con.execute("SELECT id, texto, edital, edital_score, edital_alt, edital_fonte "
                                                "FROM questao WHERE origem='SP'")}
    con.execute("DELETE FROM questao WHERE origem='SP'")
    con.execute("DELETE FROM resposta WHERE origem='planilha'")
    st = collections.Counter()
    for r in resp:
        qid = f"SP{r['simulado']:03d}-{r['questao']:02d}"
        g = gab.get((r["simulado"], r["questao"]), {})
        obra = g.get("obra", "")
        if not obra or obra.endswith("*") or obra.endswith("?"):
            cp = cod_planilha(r["materia"])
            if cp and not cp.endswith("?"):
                obra = cp
            elif not obra:
                obra = cp or "*"
        if obra.endswith("*") or obra.endswith("?"):
            obra = FORA.get(r["materia"].strip().upper()) or FORA.get(obra.rstrip("*?")) or "OUTRA"
        st["com gabarito" if g else "sem gabarito"] += 1
        old = antigas.get(qid)
        keep = old if old and old[0] == g.get("texto", "") else (None,) * 5
        con.execute("INSERT INTO questao VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (qid, "SP", r["simulado"], r["questao"], g.get("texto", ""), g.get("gabarito"),
                     g.get("referencia", ""), g.get("comentario", ""), obra, r["materia"], g.get("secao", ""),
                     g.get("paginas", ""), *keep[1:]))
        stv = norm(r["status"])
        if "anulad" in stv or "sem efeito" in stv or r["acerto"] is None:
            st["anulada/sem efeito"] += 1
            continue
        con.execute("INSERT INTO resposta(questao,origem,ordem,data,resposta,acerto,status_revisao,nota,obs,slide) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (qid, "planilha", r["simulado"] + r["questao"] / 100, None, None, max(0.0, min(1.0, r["acerto"])),
                     r["status"], r["nota"], r["obs"], r["slide"]))
    con.execute("INSERT OR REPLACE INTO meta VALUES('importado_em', ?)", (datetime.datetime.now().isoformat(timespec="seconds"),))
    con.commit()
    print(f"Edital: {len(itens)} itens. Respostas da planilha: {len(resp)} ({dict(st)}).")
    c = collections.Counter(r[0] for r in con.execute("SELECT obra FROM questao WHERE origem='SP'"))
    print("Obras:", ", ".join(f"{k} {v}" for k, v in c.most_common()))


# ---------------------------------------------------------------- classificação no Anexo 2-A
def cmd_classificar(a):
    import numpy as np
    from fastembed import TextEmbedding
    from search import EMB_MODEL
    con = conectar()
    itens = con.execute("SELECT id, materia, titulo, caminho, nivel FROM edital WHERE nivel > 0").fetchall()
    emb = TextEmbedding(EMB_MODEL, cache_dir=str(BASE / "indice" / "modelos"))

    def vet(textos):
        v = np.array(list(emb.embed(textos, batch_size=32)), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    ids = [i for i, *_ in itens]
    E = vet([c for _, _, _, c, _ in itens])
    nivel_item = np.array([n for *_, n in itens])
    mapa = {k: v for k, v in json.load(open(BASE / "desempenho" / "obra_edital.json", encoding="utf-8")).items()
            if not k.startswith("_")}

    def mascara(obra):
        raizes = mapa.get(obra) or ([materia_da_obra(obra)] if materia_da_obra(obra) else None)
        if not raizes:
            return np.ones(len(ids), bool)
        return np.array([any(i == r or i.startswith(r + ".") for r in raizes) for i in ids])

    # vetores das questões ficam em cache (o texto não muda entre importações)
    cache_f = BASE / "desempenho" / "vetores_questoes.npz"
    cache = dict(np.load(cache_f)) if cache_f.exists() else {}
    # sem --refazer, a classificação dos agentes é mantida, salvo se o item ficou fora da obra (obra corrigida depois)
    pos = {i: k for k, i in enumerate(ids)}
    todas = con.execute("SELECT id, texto, referencia, obra, edital, edital_fonte FROM questao WHERE texto != ''").fetchall()
    qs = []
    for qid, t, r, obra, ed, fonte in todas:
        if not a.refazer and fonte == "agente" and ed in pos and mascara_cache(obra, mascara)[pos[ed]]:
            continue
        qs.append((qid, t, r, obra))
    print(len(qs), "questões a classificar por semelhança (as demais mantêm a classificação dos agentes)")
    falta = [q for q in qs if q[0] not in cache]
    for k in range(0, len(falta), 256):
        lote = falta[k:k + 256]
        for (qid, *_), v in zip(lote, vet([consulta(t, r) for _, t, r, _ in lote])):
            cache[qid] = v
        print(f"  vetores {min(k + 256, len(falta))}/{len(falta)}")
    if falta:
        np.savez(cache_f, **cache)
    masks, scores = {}, {}
    secoes = dict(con.execute("SELECT id, secao FROM questao"))
    # semelhança por palavras do título do item (o modelo de embeddings erra jargão raro: "poleame", "marés"...)
    tok_item = [raizes_palavras(t) for _, _, t, _, _ in itens]
    df = collections.Counter(w for ts in tok_item for w in ts)
    idf = {w: math.log(len(itens) / df[w]) for w in df}
    for qid, texto, ref, obra in qs:
        if obra not in masks:
            masks[obra] = mascara(obra)
        tq = raizes_palavras(consulta(texto, ref))
        lex = np.array([sum(idf[w] for w in ts if w in tq) / (sum(idf[w] for w in ts) or 1) for ts in tok_item])
        s = cache[qid] @ E.T + 0.12 * lex - 0.004 * nivel_item  # leve preferência pelo item mais geral no empate
        scores[qid] = np.where(masks[obra], s, -9)
    # "voto do capítulo": as questões de um mesmo capítulo da obra caem nos mesmos itens do edital. Os itens do topo do
    # capítulo (soma dos votos) ganham um bônus; a questão ainda pode escolher outro item se a semelhança for bem maior.
    grupos = collections.defaultdict(list)
    for qid, _, _, obra in qs:
        sec = secoes.get(qid) or ""
        if sec.startswith(("Cap", "Seção", "Regra", "Item")):
            grupos[(obra, sec.split(".")[0] if sec.startswith("Item") else sec)].append(qid)
    bonus = {}
    for g, qids in grupos.items():
        if len(qids) < 3:
            continue
        votos = np.zeros(len(ids))
        for q in qids:
            t = np.argsort(-scores[q])[:3]
            votos[t] += [3, 2, 1]
        for q in qids:
            bonus[q] = 0.05 * votos / votos.max()
    for qid, _, _, obra in qs:
        m = masks[obra]
        s = scores[qid] + bonus.get(qid, 0)
        top = np.argsort(-s)[:3]
        fonte = "obra" if m.sum() == 1 else ("obra+capítulo" if qid in bonus else "obra+embedding") if obra in mapa \
            else "embedding"
        con.execute("UPDATE questao SET edital=?, edital_score=?, edital_alt=?, edital_fonte=? WHERE id=?",
                    (ids[top[0]], float(s[top[0]]), ",".join(ids[t] for t in top[1:] if s[t] > -9), fonte, qid))
    con.commit()
    print(collections.Counter(r[0] for r in con.execute("SELECT edital_fonte FROM questao WHERE texto != ''")))


def candidatos(con, obra, mapa):
    raizes = mapa.get(obra) or ([materia_da_obra(obra)] if materia_da_obra(obra) else list(MATERIAS))
    return con.execute("SELECT id, caminho FROM edital WHERE nivel > 0 AND (" +
                       " OR ".join("id = ? OR id LIKE ?" for _ in raizes) + ") ORDER BY ordem",
                       [x for r in raizes for x in (r, r + ".%")]).fetchall()


def cmd_exportar_classificacao(a):
    """Lotes para agentes classificarem cada questão num item do edital (só entre os itens que a obra cobre)."""
    con = conectar()
    mapa = {k: v for k, v in json.load(open(BASE / "desempenho" / "obra_edital.json", encoding="utf-8")).items()
            if not k.startswith("_")}
    qs = con.execute("SELECT id, obra, referencia, texto, gabarito, edital FROM questao WHERE texto != '' "
                     "AND (edital_fonte IS NULL OR edital_fonte != 'agente') ORDER BY obra, id").fetchall()
    titulo = dict(con.execute("SELECT id, titulo FROM edital"))
    por_obra = collections.defaultdict(list)
    for q in qs:
        por_obra[q[1]].append(q)
    # obras com um só item candidato não precisam de agente
    unicos = {o for o in por_obra if len(candidatos(con, o, mapa)) == 1}
    obras = sorted((o for o in por_obra if o not in unicos), key=lambda o: -len(por_obra[o]))
    alvo = sum(len(por_obra[o]) for o in obras) / a.lotes
    lotes, atual, n = [], [], 0
    for o in obras:  # obras grandes são divididas para equilibrar os lotes
        qs_o = por_obra[o]
        while qs_o:
            cabe = max(1, int(alvo - n))
            atual.append((o, qs_o[:cabe])); n += len(qs_o[:cabe]); qs_o = qs_o[cabe:]
            if n >= alvo * 0.98 and len(lotes) < a.lotes - 1:
                lotes.append(atual); atual, n = [], 0
    if atual:
        lotes.append(atual)
    pasta = BASE / "desempenho" / "classificar"
    pasta.mkdir(exist_ok=True)
    for k, lote in enumerate(lotes, 1):
        partes = []
        for o, qs_o in lote:
            nome = CAT.get(o, {}).get("referencia") or FORA_NOMES.get(o, o)
            partes.append(f"# OBRA {o} – {nome[:110]}\n\n## Itens candidatos (escolha só entre estes)\n" +
                          "\n".join(f"{'  ' * (i.count('.') - 1)}- {i} {titulo[i][:90]}"
                                    for i, _ in candidatos(con, o, mapa)) + "\n\n## Questões\n")
            for qid, _, ref, texto, gab, ed in qs_o:
                t = re.sub(r"\s+", " ", consulta(texto, "")).strip()
                alt = ""
                if gab:
                    m = re.search(r"\(" + gab.lower() + r"\)\s*(.{0,160})", texto or "", re.S)
                    alt = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
                partes.append(f"[{qid}] ref: {ref[:70]} || {t[:260]} || R: {alt[:100]}")
        (pasta / f"lote_{k}.md").write_text("\n".join(partes), encoding="utf-8")
        print(f"lote {k}: {sum(len(x[1]) for x in lote)} questões, obras {', '.join(o for o, _ in lote)}")
    print("Obras com item único (sem agente):", ", ".join(sorted(unicos)))


def cmd_importar_classificacao(a):
    con = conectar()
    ids = {r[0] for r in con.execute("SELECT id FROM edital")}
    n, ruins = 0, []
    for f in sorted((BASE / "desempenho" / "classificar").glob("resultado_*.jsonl")):
        for l in f.read_text(encoding="utf-8").splitlines():
            l = l.strip()
            if not l:
                continue
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                ruins.append(l[:80]); continue
            if r.get("edital") not in ids:
                ruins.append(f"{r.get('id')} -> {r.get('edital')}"); continue
            n += con.execute("UPDATE questao SET edital=?, edital_score=?, edital_alt=?, edital_fonte='agente' WHERE id=?",
                             (r["edital"], {"alta": 0.9, "media": 0.7, "média": 0.7, "baixa": 0.5}.get(
                                 str(r.get("confianca", "")).lower(), 0.7), r.get("alt") or "", r["id"])).rowcount
    con.commit()
    print(n, "classificações de agentes gravadas;", len(ruins), "inválidas", ruins[:10])


PARADAS = set("para pela pelo pelos pelas como entre sobre seus suas com sem dos das nos nas uma umas uns que the and with from navio navios".split())


def raizes_palavras(t):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", norm(t)) if w not in PARADAS}


_MASC = {}


def mascara_cache(obra, f):
    if obra not in _MASC:
        _MASC[obra] = f(obra)
    return _MASC[obra]


def consulta(texto, ref):
    """Texto usado para classificar: o enunciado sem o 'De acordo com o livro X (autor – ed.)', que só diz a obra."""
    t = re.sub(r"(?i)(de acordo com|segundo|conforme|according to)[^,:]{0,160}?\)\s*,?", " ", texto or "")
    return t[:1200] + "\n" + (ref or "")


def materia_da_obra(obra):
    c = CAT.get(obra)
    if not c:
        return None
    m = re.match(r"(I|II|III|IV|V|VI|VII)\b", c.get("materia_2A") or "")
    return m.group(1) if m else None


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("importar")
    c = sp.add_parser("classificar"); c.add_argument("--refazer", action="store_true")
    c = sp.add_parser("exportar-classificacao"); c.add_argument("--lotes", type=int, default=9)
    sp.add_parser("importar-classificacao")
    sp.add_parser("calcular")
    c = sp.add_parser("registrar-ia"); c.add_argument("numeros", nargs="*", help="simulados IA (vazio = todos)")
    sp.add_parser("tudo")
    a = p.parse_args()
    a.refazer = getattr(a, "refazer", False)
    a.numeros = getattr(a, "numeros", [])
    if a.cmd in ("importar", "tudo"):
        cmd_importar(a)
    if a.cmd in ("registrar-ia", "tudo"):
        cmd_registrar_ia(a)  # questões aprovadas dos simulados gerados pela IA (origem 'IA')
    if a.cmd in ("importar-classificacao", "tudo"):
        cmd_importar_classificacao(a)  # classificação dos agentes (desempenho\classificar\resultado_*.jsonl)
    if a.cmd in ("classificar", "tudo"):
        cmd_classificar(a)  # o resto (e o que ficou fora da obra) por semelhança de texto
    if a.cmd == "exportar-classificacao":
        cmd_exportar_classificacao(a)
    if a.cmd in ("calcular", "tudo"):
        from dominio import calcular
        calcular(conectar())
