r"""F3 – Monta o conjunto de teste a partir dos Gabaritos Comentados.

Para cada questão: enunciado (com alternativas), gabarito oficial, referência citada, e o mapeamento da referência
para um código da base (ou "fora da base"), com as páginas citadas.
Saída: questoes\teste\questoes.jsonl (local, fora do git) e um resumo na tela.
Uso: .venv\Scripts\python.exe scripts\teste_extrair.py
"""
import collections, json, re, sys, unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")


def n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


# (padrão sobre o texto normalizado da referência + enunciado, código) – a ordem importa (mais específico primeiro)
NORMAM_ANTIGA = {1: "N201", 2: "N202", 8: "N204", 9: "N302", 12: "N311", 17: "N601", 22: "N112", 26: "N602"}  # F7

MAPA = [
    # F7 – obras ingeridas depois (os padrões específicos vêm antes dos genéricos, ex.: escada antes de SOLAS)
    (r"ripeam|colreg|regulamento internacional para evitar abalroamento", "COLREG"),
    (r"arte naval|fonseca", "AN"),
    (r"bridge team management|\bbtm\b", "BTM"),
    (r"shiphandling for the mariner|shftm|sftm|shfm|macelrevey", "SFTM"),
    (r"naval shiphandling|crenshaw|\bnsh\b", "NSH"),
    (r"rebocadores portuarios|fragoso|cajaty", "REB"),
    (r"usuario navegante|meteorologia e oceanografia|valgas|\blobo\b", "METOC"),
    (r"standard mari\w* communication|\bsmcp\b|a\.?\s*918", "SMCP"),
    (r"bridge procedures guide|\bbpg\b", "BPG"),  # antes do CIS: "ICS" aqui é a International Chamber of Shipping
    (r"codigo internacional de sinais|international code of signals|\bcis\b|\bics\b|flags table", "CIS"),
    (r"radioperador|\berog\b", "EROG"),
    (r"2\.?596|rlesta", "RLESTA"),
    (r"9\.?537|\blesta\b", "LESTA"),
    (r"2\.?180|tribunal maritimo|lei (do )?tm\b", "L2180"),
    (r"portaria\D{0,15}(37|156)", "P37"),  # a Portaria 156/2004 foi substituída pela 37/2022
    (r"complementar\D{0,10}97|\blc ?97\b", "LC97"),
    (r"circ\.?\s*1228|adverse weather|tempo adverso", "MSC1228"),
    (r"a\.?\s*1106|\bais\b", "A1106"),
    (r"msc\.?\s*530|ecdis", "MSC530"),
    (r"a\.?\s*1108", "A1108"),
    (r"a\.?\s*1045", "A1045"),
    (r"circ\.?\s*1428", "MSC1428"),
    (r"circ\.?\s*1495", "MSC1495"),
    (r"pilot transfer|transbordo de pratico|v/23", "SOLASV23"),
    (r"fal\.?\s*6|ship/port interface", "FAL14"),
    (r"carta\s*12\.?000|\b12\.?000\b", "C12000"),
    (r"avisos? aos navegantes", "AVNAV"),
    (r"lista de farois", "FAROIS"),
    (r"auxilios.radio|\blar\b", "LAR"),
    (r"cartas?.piloto", "CPILOTO"),
    (r"correntes? de mare", "CORRMARE"),
    (r"catalogo de cartas", "CATCARTAS"),
    (r"\broteiro\b", "ROTEIRO"),
    (r"cerimonial", "N112"),
    (r"normam[- ]?202", "N202"), (r"normam[- ]?201", "N201"), (r"normam[- ]?204", "N204"),
    (r"normam[- ]?302", "N302"), (r"normam[- ]?311", "N311"), (r"normam[- ]?601", "N601"),
    (r"normam[- ]?602", "N602"), (r"normam[- ]?112", "N112"),
    (r"tug use in port|hensen.*tug|\btup\b", "TUG"),
    (r"estabilidade dos rebocadores", "ER"),
    (r"principles of naval architecture|\bpna\b", "PNA?"),
    (r"practical ship hydrodynamics|bertram", "PSH1"),
    (r"marine pilotage|nayak", "TPPM"),
    (r"ship resistance and flow|larsson", "SRF"),
    (r"manobrabilidade do navio|seculo 21", "MN21"),
    (r"acao das ondas|principios de hidrodinamica", "ONDAS"),
    (r"msc\.?\s*137|standards for ship manoeuvrability", "MSC137"),
    (r"circ\.?\s*1053|explanatory notes", "MSC1053"),
    (r"a\.?\s*601|manoeuvring information", "IMO-PDMI"),
    (r"mooring and anchoring|\bclark\b", "MAS"),
    (r"ship dimensions|pianc.*dmi", "PIANC-DMI"),
    (r"bridge procedures guide|\bbpg\b", "BPG"),
    (r"\bsolas\b", "SOLAS"),
    (r"navegacao integrada|stumpf", "NI"),
    (r"normam[- ]?511", "N511"),
    (r"msc\.?\s*192|performance standards for radar", "MSC192"),
    (r"circ\.?\s*738|dp operator", "MSC738"),
    (r"key dp personnel", "DP-COP"),
    (r"circ\.?\s*1580|dynamic positioning", "MSC1580"),
    (r"normam[- ]?501", "N501"),
    (r"14\.?813", "L14813"),
    (r"salvamar|busca e salvamento", "SAR"),
    (r"12\.?815|lei dos portos", "L12815"),
    (r"a\.?\s*960|training and certification and on operational procedures for maritime pilots", "A960"),
    (r"md35|glossario das forcas armadas", "MD35"),
    (r"politica nacional de defesa|\bpnd\b", "PND"),
    (r"12\.?481|politica maritima nacional", "D12481"),
    (r"2\.?256", "D2256"),
    (r"7\.?642|\bpem\b", "L7642"),
    (r"7\.?652|propriedade maritima", "L7652"),
    (r"9\.?432|transporte aquaviario", "L9432"),
    (r"miguens|ciencia e a arte", "NCA?"),
    (r"nocoes basicas|ynoue", "METNOC"),
    (r"pianc.*117|hydro.?meteo", "MET-PIANC"),
    (r"normam[- ]?701", "N701"),
    (r"planejamento portuario", "PPORT"),
    (r"pianc.*121|harbou?r approach", "PIANC-CH"),
    (r"normam[- ]?224|folga dinamica", "N224"),
    (r"circ\.?\s*1598|fatigue|fadiga", "MSC1598"),
    (r"beautiful game|livingstone", "SBG"),
    (r"direitos humanos|dudh", "DUDH"),
    (r"2\.?508|marpol", "MARPOL?"),
    (r"economia maritima|stopford", "ECONOM"),
    (r"direito processual maritimo|matusalem|pimenta", "DPM"),
]


def nca_chapters():
    md = (BASE / "fontes" / "NCA3.md").read_text(encoding="utf-8")
    return {int(c) for c in re.findall(r"impressa=(\d+)-\d+", md) if int(c) >= 30}  # vol. III: caps. 34 a 47


def mapear(ref, enun):
    """A referência do gabarito manda; o enunciado só é usado quando a referência está vazia."""
    if ref.strip():
        return _mapear(ref, "")
    return "sem-referencia*"  # inferir pelo enunciado errou na amostra (ex.: EROG/BTM tomados por SOLAS/ONDAS)


def _mapear(ref, enun):
    t = n(ref + " " + enun[:400])
    m = re.search(r"normam\s*[-–]?\s*0?(\d{1,2})\b", t)  # numeração antiga (até 2023)
    if m and int(m.group(1)) in NORMAM_ANTIGA:
        return NORMAM_ANTIGA[int(m.group(1))]
    for pat, cod in MAPA:
        if re.search(pat, t):
            if cod == "PNA?":
                if re.search(r"controlab|vol(ume)?\.? ?iii|\bv\. ?iii", t):
                    return "PNA3"
                if re.search(r"resist|propuls|vol(ume)?\.? ?ii\b|vibra", t):
                    return "PNA2"
                return "PNA?*"
            if cod == "NCA?":
                m = re.search(r"cap(itulo|\.)?\s*(\d+)", n(ref))
                return "NCA3" if m and int(m.group(2)) in NCA_CAPS else "NCA1" if m and int(m.group(2)) <= NCA1_ULTIMO_CAP else "NCA-vol2*"
            if cod == "MARPOL?":
                return "MARPOL-VI" if re.search(r"anexo vi\b|annex vi\b", t) else "MEPC201" if "anexo v" in t else "D2508"
            return cod
    return "*"


def paginas(ref):
    r = n(ref)
    pags = []
    for m in re.finditer(r"(?:pag(?:ina)?s?|pgs?|p)\.?\s*((?:\d+(?:-\d+)?\s*(?:,|e|a|/)?\s*)+)", r):
        for x in re.findall(r"\d+-\d+|\d+", m.group(1)):
            pags.append(x)
    return pags[:6]


def edicao(ref):
    m = re.search(r"(\d)\s*(?:ª|a|st|nd|rd|th)?\s*(?:ed|edicao|edition)", n(ref))
    return int(m.group(1)) if m else None


NCA_CAPS = nca_chapters()
NCA1_ULTIMO_CAP = 15  # Miguens vol. I: caps. 1 a 15 (conferir em fontes\NCA1.md)
QS = re.compile(r"\n\s*Quest[ãa]o\s+(\d+)\s*[–-]\s*")


def main():
    out, stats = [], collections.Counter()
    for f in sorted((BASE / "questoes" / "gabaritos").glob("GC*.md")):
        txt = f.read_text(encoding="utf-8")
        txt = re.sub(r"<!-- p\.\d+ -->|\n\s*\d+\s*\n\s*GABARITO COMENTADO N[°ºo] ?\d+\s*\n", "\n", txt)
        parts = QS.split(txt)
        for i in range(1, len(parts) - 1, 2):
            qn, body = int(parts[i]), parts[i + 1]
            m = re.search(r"Gabarito:\s*(?:Alternativa|Letra)?\s*\(?([A-Ea-e])\b", body)
            if not m:
                stats["sem gabarito"] += 1
                continue
            enun = body[:m.start()].strip()
            rest = body[m.end():]
            r = re.search(r"Refer[êe]ncia\s*:\s*(.*?)\n(.*?)\n", rest)
            ref = ""
            if r:
                ref = r.group(1).strip() or r.group(2).strip()
            cod = mapear(ref, enun)
            item = {"id": f"{f.stem}-Q{qn:02d}", "gc": f.stem, "questao": qn, "enunciado": enun, "gabarito": m.group(1).upper(),
                    "referencia": ref[:300], "codigo": cod, "paginas": paginas(ref), "edicao": edicao(ref + " " + enun[:300]),
                    "comentario": rest[:3000]}
            out.append(item)
            stats["fora da base" if cod.endswith("*") else "na base"] += 1
    (BASE / "questoes" / "teste" / "questoes.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out), encoding="utf-8")
    print(len(out), "questões;", dict(stats))
    c = collections.Counter(x["codigo"] for x in out)
    print("Por código:", ", ".join(f"{k} {v}" for k, v in c.most_common()))
    semref = [x for x in out if x["codigo"] == "*"]
    print("\nAmostra de referências não mapeadas:")
    for x in collections.Counter(n(x["referencia"])[:60] for x in semref).most_common(45):
        print("  ", x[1], x[0])


if __name__ == "__main__":
    main()
