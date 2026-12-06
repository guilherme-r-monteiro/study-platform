"""Ranking do que GRAVAR: livro › capítulo › item (› subitens citados), pelos simulados, com peso maior nos recentes.

Aba "Gravar": os capítulos em ordem de prioridade. Logo abaixo de cada capítulo vêm os seus itens (linhas recuadas,
que dá para recolher no botão "−" à esquerda), também em ordem de prioridade.
Aba "Itens": só os itens, todos juntos, em ordem de prioridade.
Coluna "Matéria Nova / Antiga": tipo dos tópicos da planilha de giros do mesmo capítulo (ou do livro, se o capítulo
não tem tópico); "Nova e Antiga" quando há tópicos dos dois tipos.

1. Questões: todas as do curso (SP) dos simulados com respostas suas (95 a 223), fora as inválidas.
   - Livro e capítulo: classificação dos agentes (q.obra, q.secao). Em leis e convenções sem capítulo (RIPEAM, CIS,
     SMCP, leis) a unidade de topo é a regra, o artigo ou o item citado; sem número fica em "— (sem número)".
   - Item: o número citado na referência do gabarito ("Sec. 3.2.5", "item 2.4", "Regra 13", "art. 5"), cortado em
     dois níveis (3.2.5 → item 3.2). Os números completos estão na coluna "Subitens citados".
     Só ~30% das questões (mais nos simulados recentes) citam número; as demais contam só no capítulo.
   - Uma questão que cita dois itens conta nos dois.
2. Peso por recência, linear: o simulado mais antigo (95) vale 1 e cada simulado seguinte vale 1 a mais (223 vale 129).
3. Desempenho ponderado = (Σ peso·acerto + K·ref) / (Σ peso + K). K = 2 questões de peso médio. ref = desempenho do
   capítulo (para um item), do livro (para um capítulo), e o do livro é suavizado para o seu geral. Poucas questões
   não decidem sozinhas.
4. Importância = questões ponderadas pela recência = Σ peso / peso médio. Uma questão do 223 conta ~2 e uma do 95
   conta ~0; o total geral é igual ao número de questões.
5. % gravado = parte do texto já gravada (gravado = azul nos PPTs ∪ ouvido nas gravações ∪ gravado no leitor):
   - seções da bibliografia cujo número começa pelo do item ou do capítulo ("3.2", "3.2.1"…; as seções sem número
     logo abaixo herdam o número); ou, quando o livro não tem seções numeradas,
   - as seções da bibliografia mais parecidas com as questões (busca da base, dentro do mesmo livro).
   A coluna "Base do %" diz qual valeu. "sem texto na base" = o livro não está nos PPTs (conta como 0% gravado).
6. Prioridade = (1 − desempenho) × questões ponderadas × (1 − % gravado)
   = erros esperados no que ainda não está gravado. Ordem: prioridade decrescente.
   Muitas questões, desempenho baixo e nada gravado sobem; o que já está todo gravado desce.
   Para ver só o desempenho, ordene pela coluna "Desempenho ponderado" (crescente).

Uso:  .venv\\Scripts\\python.exe scripts\\ranking_gravar_itens.py [saida.xlsx]
Só lê o banco.
"""
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pscpp import config, desempenho  # noqa: E402
from ranking_regravar import RE_CAP, RE_LISTA, _lista  # noqa: E402

K_QUESTOES = 2
NIVEIS = 2
RE_NUM_SEC = re.compile(r"(?i)^\s*(?:cap[ií]tulo|chapter|cap\.?|se[cç][aã]o|section|sec\.?|item|regra|rule|art(?:igo)?\.?|§)?"
                        r"\s*(\d+(?:\.\d+)*)(?![\d/])")
RE_SECAO_E_ITEM = re.compile(r"(?i)^\s*(regra|rule|art|item|§|anexo|annex)")
RE_PRIMEIRO_NUM = re.compile(r"(\d+)")


def numeros(ref):
    """Números de item citados na referência, na ordem, sem repetir."""
    out = []
    for c, i in RE_CAP.findall(ref or ""):
        out.append((int(c), int(i)))
    for m in RE_LISTA.finditer(ref or ""):
        for lo, hi in _lista(m.group(1)):
            out += [lo] if lo == hi else [lo, hi]
    return list(dict.fromkeys(out))


def rotulo_numero(obra):
    if obra in ("COLREG", "RIPEAM"):
        return "Regra"
    if re.match(r"^(L\d|D\d|LC\d|MD\d|RLESTA|LESTA|DUDH)", obra or ""):
        return "Art."
    return "Item"


def fmt(n):
    return ".".join(map(str, n))


def chave_num(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")) or (10 ** 6,)


def secoes_numeradas(con):
    """obra → [(número herdado, id)]: seção sem número herda o da última numerada do mesmo arquivo."""
    out = defaultdict(list)
    atual = {}
    for sid, arq, obra, tit in con.execute("SELECT id, arquivo, obra, titulo FROM biblio_secao ORDER BY arquivo, ordem"):
        m = RE_NUM_SEC.match(tit or "")
        if m:
            atual[arq] = tuple(int(x) for x in m.group(1).split("."))
        out[obra].append((atual.get(arq), sid))
    return out


def main(saida):
    con = sqlite3.connect(f"file:{config.DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    qs = {r["id"]: dict(r) for r in con.execute("""SELECT id, obra, secao, simulado, referencia FROM questao
             WHERE origem = 'SP' AND obra IS NOT NULL AND obra != ''
               AND id NOT IN (SELECT questao FROM questao_invalida)""")}
    resp = defaultdict(list)
    for qid, ac in con.execute(f"""SELECT r.questao, r.acerto FROM resposta r JOIN questao q ON q.id = r.questao
                                   WHERE q.origem = 'SP' {desempenho.DE_SIMULADO}"""):
        resp[qid].append(ac or 0.0)
    qs = {i: q for i, q in qs.items() if i in resp}
    s0 = min(q["simulado"] for q in qs.values())
    s_max = max(q["simulado"] for q in qs.values())
    peso = {i: q["simulado"] - s0 + 1 for i, q in qs.items()}
    w_medio = sum(peso.values()) / len(peso)
    K = K_QUESTOES * w_medio

    # questão → capítulo e itens
    caps = defaultdict(set)            # (obra, cap) → questões
    itens = defaultdict(set)           # (obra, cap, item) → questões
    subitens = defaultdict(set)
    for q in qs.values():
        cap = (q["secao"] or "").strip() or "—"
        ns = numeros(q["referencia"])
        if RE_SECAO_E_ITEM.match(cap):         # "Regra 8", "Art. 5": a "seção" dos agentes já é o item
            if not ns and RE_PRIMEIRO_NUM.search(cap):
                ns = [(int(RE_PRIMEIRO_NUM.search(cap).group(1)),)]
            cap = "—"
        if cap == "—":
            # livro sem capítulos (RIPEAM, CIS, SMCP, leis): a unidade de topo é a regra/artigo/item citado
            if not ns:
                caps[(q["obra"], "— (sem número)")].add(q["id"])
            for item in dict.fromkeys(n[:NIVEIS] for n in ns):
                c = f"{rotulo_numero(q['obra'])} {item[0]}"
                caps[(q["obra"], c)].add(q["id"])
                if len(item) > 1:
                    itens[(q["obra"], c, item)].add(q["id"])
                    subitens[(q["obra"], c, item)].update(fmt(n) for n in ns if n[:NIVEIS] == item and len(n) > NIVEIS)
            continue
        mc = RE_PRIMEIRO_NUM.search(cap)
        ncap = int(mc.group(1)) if mc else None
        caps[(q["obra"], cap)].add(q["id"])
        for item in dict.fromkeys(n[:NIVEIS] for n in ns):
            if ncap is not None and item == (ncap,):     # "Seção 1" + "Sec. 1": é o próprio capítulo
                continue
            c = cap
            # item de outro capítulo citado na mesma referência ("Cap. 5 … Cap. 4, Sec. 4.2")
            if ncap is not None and len(item) > 1 and item[0] != ncap and \
                    re.search(rf"(?i)\bcap[a-zíi.]*\s*0?{item[0]}\b", q["referencia"] or ""):
                c = f"Cap {item[0]}"
                caps[(q["obra"], c)].add(q["id"])
            itens[(q["obra"], c, item)].add(q["id"])
            subitens[(q["obra"], c, item)].update(fmt(n) for n in ns if n[:NIVEIS] == item and len(n) > NIVEIS)

    def soma(ids):
        sw = sa = 0.0
        for i in ids:
            for a in resp[i]:
                sw += peso[i]
                sa += peso[i] * a
        return sw, sa

    def suave(ids, ref):
        sw, sa = soma(ids)
        return (sa + K * ref) / (sw + K)

    sw, sa = soma(peso)
    p_geral = sa / sw
    por_obra = defaultdict(set)
    for (o, _), ids in caps.items():
        por_obra[o] |= ids
    d_obra = {o: suave(ids, p_geral) for o, ids in por_obra.items()}

    numsec = secoes_numeradas(con)
    qsec = defaultdict(list)
    for qid, sid in con.execute("SELECT questao, secao FROM questao_secao"):
        qsec[qid].append(sid)
    sec = {sid: (o, ch or 0, gv or 0) for sid, o, ch, gv in con.execute("SELECT id, obra, chars, gravado FROM biblio_secao")}
    sec_topicos = defaultdict(set)
    for t, s in con.execute("SELECT topico, secao FROM topico_secao"):
        sec_topicos[s].add(t)
    top_grav = {t for t, in con.execute("SELECT DISTINCT topico FROM gravacao_unica WHERE topico IS NOT NULL")}
    nome_top = {i: t for i, t in con.execute("SELECT id, titulo FROM giro_topico")}
    tipos_cap, tipos_obra = defaultdict(set), defaultdict(set)
    for o, c, tp in con.execute("SELECT obra, capitulo, tipo FROM giro_topico WHERE obra IS NOT NULL AND tipo IS NOT NULL"):
        tipos_cap[(o, c)].add(tp)
        tipos_obra[o].add(tp)

    def tipo(o, c):
        """Matéria Nova/Antiga pelos tópicos da planilha do mesmo capítulo; sem tópico no capítulo, pelos do livro."""
        ts = tipos_cap.get((o, c)) or tipos_obra.get(o)
        if not ts:
            return "— (livro sem tópico na planilha)"
        return next(iter(ts)) if len(ts) == 1 else "Nova e Antiga"

    def cobertura(obra, alvo, ids, nome_alvo):
        secs = [s for n, s in numsec.get(obra, []) if n and alvo and n[:len(alvo)] == alvo] if alvo else []
        base = nome_alvo
        if not secs:
            secs = sorted({s for i in ids for s in qsec.get(i, []) if sec[s][0] == obra})
            base = "seções parecidas com as questões" if secs else "sem texto na base"
        tot = sum(sec[s][1] for s in secs)
        gv = sum(sec[s][2] for s in secs)
        tops = sorted({t for s in secs for t in sec_topicos.get(s, ())})
        return (gv / tot if tot else 0.0), base, tot, tops

    def linha(nivel, o, c, item, ids, ref):
        sw, sa = soma(ids)
        d = (sa + K * ref) / (sw + K)
        if item:
            g, base, chars, tops = cobertura(o, item, ids, "número do item")
        else:
            mc = RE_PRIMEIRO_NUM.search(c)
            g, base, chars, tops = cobertura(o, (int(mc.group(1)),) if mc else None, ids, "número do capítulo / regra / artigo")
        n_w = sum(peso[i] for i in ids) / w_medio
        return {
            "nivel": nivel, "tipo": tipo(o, c), "livro": desempenho.obra_nome(o) or o, "cap": c, "item": fmt(item) if item else "",
            "sub": ", ".join(sorted(subitens.get((o, c, item), ()), key=chave_num))[:200] if item else "",
            "n": len(ids), "n_w": n_w, "n_rec": sum(1 for i in ids if qs[i]["simulado"] > s_max - 10),
            "d": d, "g": g, "p": (1 - d) * n_w * (1 - g),
            "acertos": sum(sum(resp[i]) for i in ids), "resp": sum(len(resp[i]) for i in ids), "ref": ref,
            "ultimo": max(qs[i]["simulado"] for i in ids), "base": base, "chars": chars,
            "tops": "; ".join(f"{t}{' 🎙' if t in top_grav else ''} {nome_top.get(t, '')[:40]}" for t in tops[:4]),
            "ids": sorted(ids, key=lambda i: -peso[i])}

    capitulos = []
    for (o, c), ids in caps.items():
        lc = linha(0, o, c, None, ids, d_obra[o])
        d_cap = suave(ids, d_obra[o])
        lc["filhos"] = sorted((linha(1, o, c, it, iids, d_cap) for (o2, c2, it), iids in itens.items() if o2 == o and c2 == c),
                              key=lambda x: (-x["p"], x["d"]))
        capitulos.append(lc)
    capitulos.sort(key=lambda x: (-x["p"], x["d"]))
    escrever(capitulos, qs, peso, resp, saida)
    return capitulos


def escrever(capitulos, qs, peso, resp, saida):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    cab = ["#", "Livro", "Matéria Nova / Antiga", "Capítulo", "Item", "Subitens citados", "Questões", "Questões ponderadas pela recência",
           "Questões nos últimos 10 simulados", "Desempenho ponderado", "% gravado", "Prioridade", "Acertos", "Respostas",
           "Desempenho de referência", "Último simulado", "Base do %", "Texto (caracteres)",
           "Tópicos da planilha ligados (🎙 = tem gravação)"]
    larg = [7, 32, 14, 12, 8, 28, 9, 11, 11, 12, 9, 10, 9, 10, 12, 9, 24, 11, 70]

    def cabecalho(ws, cab, larg):
        ws.append(cab)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0F2440")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, w in enumerate(larg, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "F2"

    def valores(num, x):
        return [num, x["livro"], x["tipo"], x["cap"], x["item"], x["sub"], x["n"], x["n_w"], x["n_rec"], x["d"], x["g"], x["p"],
                x["acertos"], x["resp"], x["ref"], x["ultimo"], x["base"], x["chars"], x["tops"]]

    def formatar(ws):
        for row in ws.iter_rows(min_row=2):
            for idx in (9, 10, 14):
                row[idx].number_format = "0%"
            row[7].number_format = "0.0"
            row[11].number_format = "0.00"
            row[12].number_format = "0.#"

    wb = Workbook()
    ws = wb.active
    ws.title = "Gravar"
    cabecalho(ws, cab, larg)
    ws.sheet_properties.outlinePr.summaryBelow = False
    negrito = Font(bold=True)
    cinza = Font(color="555555")
    for i, c in enumerate(capitulos, 1):
        ws.append(valores(i, c))
        for cel in ws[ws.max_row]:
            cel.font = negrito
        for j, f in enumerate(c["filhos"], 1):
            ws.append(valores(f"{i}.{j}", f))
            r = ws.max_row
            ws.row_dimensions[r].outlineLevel = 1
            for cel in ws[r]:
                cel.font = cinza
            ws.cell(r, 4).alignment = Alignment(indent=1)
    formatar(ws)
    ws.auto_filter.ref = ws.dimensions

    wi = wb.create_sheet("Itens")
    cabecalho(wi, cab, larg)
    todos = sorted((f for c in capitulos for f in c["filhos"]), key=lambda x: (-x["p"], x["d"]))
    for i, f in enumerate(todos, 1):
        wi.append(valores(i, f))
    formatar(wi)
    wi.auto_filter.ref = wi.dimensions

    wq = wb.create_sheet("Questões")
    cabecalho(wq, ["# do capítulo", "Livro", "Capítulo", "Itens", "Questão", "Simulado", "Peso", "Acerto",
                   "Referência do gabarito (início)"], [8, 30, 12, 14, 12, 9, 6, 8, 100])
    for i, c in enumerate(capitulos, 1):
        its = defaultdict(list)
        for f in c["filhos"]:
            for q in f["ids"]:
                its[q].append(f["item"])
        for qid in c["ids"]:
            rs = resp[qid]
            wq.append([i, c["livro"], c["cap"], ", ".join(its.get(qid, [])), qid, qs[qid]["simulado"], peso[qid],
                       sum(rs) / len(rs), " ".join((qs[qid]["referencia"] or "").split())[:180]])
    for row in wq.iter_rows(min_row=2):
        row[7].number_format = "0%"
    wq.auto_filter.ref = wq.dimensions

    nota = wb.create_sheet("Como ler")
    for l in (__doc__ or "").strip().splitlines():
        nota.append([l])
    nota.column_dimensions["A"].width = 120
    wb.save(saida)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0] if args else Path.home() / "ArquivosMarcelo" / "Claude" / "Ranking_Gravar_Itens_Simulados.xlsx")
    cs = main(saida)
    from collections import Counter
    print(f"{len(cs)} capítulos, {sum(len(c['filhos']) for c in cs)} itens → {saida}")
    print(Counter(c["base"] for c in cs))
    for i, c in enumerate(cs[:30], 1):
        print(f"{i:2d} P={c['p']:5.2f} D={c['d']:.0%} g={c['g']:4.0%} n={c['n']:3d} rec={c['n_rec']:2d} | {c['livro'][:28]:28} | {c['tipo'][:13]:13} | {c['cap'][:10]:10} | {c['base'][:14]}")
        for f in c["filhos"][:2]:
            print(f"      {f['item']:7} P={f['p']:5.2f} D={f['d']:.0%} g={f['g']:4.0%} n={f['n']:3d} {f['sub'][:40]}")
