r"""Orquestração de um simulado gerado por IA (F6). A skill "simulado" chama estes comandos; os agentes fazem o resto.

  materias                       lista as matérias/fontes disponíveis (para interpretar o pedido)
  novo --n N [--materias ...] [--fontes ...] [--semente S]
       [--secao 2.26 | --paginas 58-67 | --de "título" [--ate "título seguinte"]]   (estes exigem uma obra em --fontes)
                                 cria questoes\simulados_gerados\NNN, seleciona páginas e divide em lotes de até 10
                                 questões (pacote_K.md) para os agentes geradores; grava pedido.json
  juntar NNN                     une questoes_K.json em questoes.json (ids IA-NNN-01…), equilibra as letras do
                                 gabarito e roda o validador
  status NNN                     mostra o andamento (lotes, validação, verificação)
  finalizar NNN [--saida DIR]    gera os PDFs (só questões aprovadas) e copia para a pasta de saída
Uso: .venv\Scripts\python.exe scripts\simulado.py <comando> ...
"""
import argparse, collections, json, math, random, re, shutil, subprocess, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PY = sys.executable
SIM = BASE / "questoes" / "simulados_gerados"
SAIDA_PADRAO = BASE.parent / "Pilot 2027" / "Simulados" / "Simulados IA"
CAT = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))
ALVO_LETRAS = {"a": .16, "b": .20, "c": .22, "d": .24, "e": .18}
LOTE = 10


def run(args):
    r = subprocess.run([PY, *args], cwd=BASE, capture_output=True, text=True, encoding="utf-8",
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"})
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def cmd_materias(_):
    por = collections.defaultdict(list)
    for c in CAT:
        if c["codigo"] != "TPPM-PT":
            por[c["materia_2A"]].append(c)
    for m in sorted(por):
        print(f"\n{m}")
        for c in por[m]:
            print(f"  {c['codigo']:10} {re.sub(r'\s*\(.*\)', '', c['materia']):28} {c['referencia'][:80]}")
    print("\nAceita em --materias: código (TUG), matéria (MESQUITA), algarismo do Anexo 2-A (II) ou parte do nome (Meteorologia).")


def proximo_numero():
    nums = [int(p.name) for p in SIM.glob("[0-9][0-9][0-9]") if p.is_dir()]
    return f"{max(nums, default=0) + 1:03d}"


MARC = re.compile(r"<!-- p\.(\d+)(?: impressa=(\S+))? -->")
MAX_PAGINAS_TRECHO = 40


def _limpa(linha):
    return re.sub(r"^[\s#*_|>]+", "", linha)


def _inicios(md, padrao):
    """Posições (início de linha) cujas linhas, sem marcação markdown, casam com o padrão."""
    out, pos = [], 0
    for linha in md.split("\n"):
        if re.match(padrao, _limpa(linha), re.I):
            out.append(pos)
        pos += len(linha) + 1
    return out


def localizar_trecho(md, secao=None, de=None, ate=None):
    """Devolve (ini, fim) no texto da fonte. Entre várias ocorrências (sumário, corpo, títulos repetidos), fica com o
    trecho mais longo que não passe de MAX_PAGINAS_TRECHO páginas: no sumário o trecho até a seção seguinte é curtíssimo."""
    cap = re.fullmatch(r"\s*(?:cap[ií]tulo|cap\.?|chapter|ch\.?)\s*(\d+)\s*", secao or "", re.I)
    if cap:
        return localizar_capitulo(md, int(cap.group(1)))
    if secao:
        s = secao.strip().rstrip(".")
        partes = s.split(".")
        ini_pat = re.escape(s) + r"\.?(\s|$|\*)"
        prox = []  # seção seguinte no mesmo nível e nos níveis acima (2.26 -> 2.27 ou 3)
        for k in range(len(partes), 0, -1):
            if partes[k - 1].isdigit():
                prox.append(".".join(partes[:k - 1] + [str(int(partes[k - 1]) + 1)]))
        fim_pat = r"(" + "|".join(re.escape(p) for p in prox) + r")\.?(\s|$|\*)" if prox else None
    else:
        ini_pat = re.escape(de.strip()).replace(r"\ ", r"\s+")
        fim_pat = re.escape(ate.strip()).replace(r"\ ", r"\s+") if ate else None
    inicios = _inicios(md, ini_pat)
    if not inicios and not secao:  # texto no meio da linha
        inicios = [m.start() for m in re.finditer(ini_pat, md, re.I)]
    if not inicios:
        return None
    fins = _inicios(md, fim_pat) if fim_pat else []
    if fim_pat and not fins and not secao:
        fins = [m.start() for m in re.finditer(fim_pat, md, re.I)]
    return _melhor(md, inicios, fins)


def localizar_capitulo(md, n):
    """Capítulo inteiro. O título "Chapter N" não serve (repete-se no cabeçalho de cada página e no sumário), então:
    1) fontes com rótulo capítulo-página (NORMAMs, Miguens, Arte Naval): as páginas rotuladas "N-x";
    2) senão, do início da seção N.1 ao início da seção N+1.1 (recuando até o título do capítulo, se vier logo antes).
    Sem seções numeradas (ex.: SBG), devolve None: use --de/--ate ou --paginas a partir do sumário."""
    ms = list(MARC.finditer(md))
    idx = [k for k, m in enumerate(ms) if m.group(2) and re.fullmatch(rf"{n}-\d+", m.group(2))]
    if len(idx) >= 2:
        grupos = [[idx[0]]]  # maior sequência contínua (o sumário também pode ter rótulo "N-x")
        for k in idx[1:]:
            (grupos[-1].append(k) if k - grupos[-1][-1] <= 3 else grupos.append([k]))
        g = max(grupos, key=len)
        return ms[g[0]].start(), (ms[g[-1] + 1].start() if g[-1] + 1 < len(ms) else len(md))
    a = localizar_trecho(md, f"{n}.1")
    if not a:
        return None
    b = localizar_trecho(md, f"{n + 1}.1")
    fim = b[0] if b and b[0] > a[0] else None
    if fim is None:  # último capítulo: até o fim da última seção n.x encontrada
        k, ultimo = 1, a
        while (t := localizar_trecho(md, f"{n}.{k + 1}")) and t[0] > ultimo[0]:
            k, ultimo = k + 1, t
        fim = ultimo[1]
    ini = a[0]
    antes = [x for x in _inicios(md[:ini], rf"(chapter|cap[ií]tulo)\s+{n}\b") if ini - x < 6000]
    if antes:
        ini = antes[-1]
    if len(MARC.findall(md[ini:fim])) > 80:
        return None
    return ini, fim


def _melhor(md, inicios, fins, min_paginas=0):
    melhor = None
    for i in inicios:
        f = next((x for x in fins if x > i + 5), None)
        if f is None:  # sem fim encontrado: vai até o fim da página seguinte
            mk = [m.start() for m in MARC.finditer(md) if m.start() > i]
            f = mk[1] if len(mk) > 1 else len(md)
        n = len(MARC.findall(md[i:f]))
        if n > MAX_PAGINAS_TRECHO or n < min_paginas:
            continue
        if melhor is None or (f - i) > (melhor[1] - melhor[0]):
            melhor = (i, f)
    return melhor


def blocos_do_trecho(cod, ini=None, fim=None, paginas=None):
    """Blocos do pacote (um por página do PDF) só com o texto do trecho pedido."""
    f = next(c for c in CAT if c["codigo"] == cod)
    md = (BASE / "fontes" / f"{cod}.md").read_text(encoding="utf-8")
    ms = list(MARC.finditer(md))
    if paginas:
        p0, p1 = paginas
        ini = next((m.start() for m in ms if int(m.group(1)) >= p0), len(md))
        fim = next((m.start() for m in ms if int(m.group(1)) > p1), len(md))
    blocos, sel = [], []
    for k, m in enumerate(ms):
        a, b = max(m.end(), ini), min(ms[k + 1].start() if k + 1 < len(ms) else len(md), fim)
        txt = md[a:b].strip() if a < b else ""
        if len(txt) < 80:
            continue
        p, lab = int(m.group(1)), m.group(2)
        blocos.append(f"## {cod} – PDF p.{p}{' (impressa ' + lab + ')' if lab else ''}\n"
                      f"- Obra: {f['referencia']}\n- Matéria: {f['materia']} | Anexo 2-A: {f['materia_2A']} | "
                      f"Idioma: {f.get('idioma')}\n\n{txt}\n")
        sel.append({"fonte": cod, "pdf": p, "impressa": lab})
    return blocos, sel


def novo_restrito(a, pasta):
    """--secao / --paginas / --de [--ate]: o pacote é o trecho pedido de UMA obra (sem sorteio de páginas)."""
    if not a.fontes or len(a.fontes) != 1:
        sys.exit("Com --secao, --paginas ou --de, informe exatamente uma obra em --fontes (ex.: --fontes N311).")
    cod = a.fontes[0].upper()
    if not any(c["codigo"] == cod for c in CAT) or not (BASE / "fontes" / f"{cod}.md").exists():
        sys.exit(f"Obra {cod} não está na base (veja: simulado.py materias).")
    if a.paginas:
        p0, _, p1 = a.paginas.partition("-")
        blocos, sel = blocos_do_trecho(cod, paginas=(int(p0), int(p1 or p0)))
        desc = f"PDF p.{a.paginas}"
    else:
        md = (BASE / "fontes" / f"{cod}.md").read_text(encoding="utf-8")
        pedidos = a.secao or [None]
        trechos = []
        for sec in pedidos:
            t = localizar_trecho(md, sec, a.de, a.ate)
            if not t:
                sys.exit(f"Não achei {'a seção ' + sec if sec else repr(a.de)} em fontes\\{cod}.md. Tente "
                         "--de \"título exato\" [--ate \"título seguinte\"] ou --paginas INI-FIM (páginas do PDF).")
            trechos.append(t)
        trechos.sort()
        unidos = [list(trechos[0])]  # seções vizinhas (2.4 e 2.5) viram um trecho só
        for i, f in trechos[1:]:
            if i <= unidos[-1][1] + 5:
                unidos[-1][1] = max(unidos[-1][1], f)
            else:
                unidos.append([i, f])
        blocos, sel = [], []
        for i, f in unidos:
            b, s_ = blocos_do_trecho(cod, i, f)
            blocos += b
            sel += s_
        if a.secao:
            desc = ("seções " if len(pedidos) > 1 else "seção ") + " e ".join(pedidos)
        else:
            desc = f"de “{a.de}”" + (f" até “{a.ate}”" if a.ate else "")
    if not blocos:
        sys.exit("O trecho encontrado não tem texto útil.")
    pags = [s["pdf"] for s in sel]
    inicio_txt = " ".join(_limpa(l) for l in blocos[0].split("\n\n", 1)[1].strip().split("\n")[:3])
    titulo = re.sub(r"\s+", " ", re.sub(r"[*_]", "", inicio_txt)).strip()[:70]
    pasta.mkdir(parents=True, exist_ok=True)
    nl = max(1, math.ceil(a.n / LOTE))
    por_pag = max(1, math.ceil(a.n / max(1, len(blocos) // nl * nl)) + 1)
    cab = ("# Pacote\n"
           f"RESTRITO a {cod}, {desc} (PDF p.{pags[0]}–{pags[-1]}; começa em: “{titulo}”). "
           "Use SÓ o texto abaixo (e a base, para conferir). Cada bloco traz a página do PDF, a página impressa e a referência.\n"
           "Pedido do usuário: só este trecho (o texto abaixo já foi cortado nele). Cubra todas as suas partes. "
           f"MAIS DE UMA QUESTÃO POR PÁGINA É PERMITIDA AQUI: até {por_pag} por página, sempre sobre passagens diferentes.\n")
    (pasta / "pacote.md").write_text(cab + "\n---\n" + "\n---\n".join(blocos), encoding="utf-8")
    (pasta / "selecao.json").write_text(json.dumps({"fontes": [cod], "paginas": sel, "restricao": desc},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    palavras = sum(len(b.split()) for b in blocos)
    print(f"Trecho: {cod} {desc}, PDF p.{pags[0]}–{pags[-1]} ({len(blocos)} págs., {palavras} palavras), começa em “{titulo}”")
    if palavras < 60 * a.n:
        print(f"ATENÇÃO – trecho curto ({palavras} palavras para {a.n} questões): espere detalhes repetidos entre questões.")
    return desc


def cmd_novo(a):
    num = proximo_numero()
    pasta = SIM / num
    restrito = None
    if a.secao or a.paginas or a.de:
        restrito = novo_restrito(a, pasta)
    else:
        args = ["scripts/selecionar_trechos.py", "--n", str(a.n), "--saida", str(pasta)]
        if a.materias:
            args += ["--materias", *a.materias]
        if a.fontes:
            args += ["--fontes", *a.fontes]
        if a.semente is not None:
            args += ["--semente", str(a.semente)]
        rc, out = run(args)
        if rc:
            print(out)
            sys.exit("Falha na seleção de páginas.")
    sel = json.loads((pasta / "selecao.json").read_text(encoding="utf-8"))
    blocos = (pasta / "pacote.md").read_text(encoding="utf-8").split("\n---\n")
    cab, blocos = blocos[0], blocos[1:]
    # lotes de até LOTE questões; as páginas são distribuídas em rodízio para cada lote ter várias fontes
    nl = max(1, math.ceil(a.n / LOTE))
    lotes = [[] for _ in range(nl)]
    for i, b in enumerate(blocos):
        lotes[i % nl].append(b)
    qtd = [a.n // nl + (1 if k < a.n % nl else 0) for k in range(nl)]
    for k, (bl, q) in enumerate(zip(lotes, qtd), 1):
        (pasta / f"pacote_{k}.md").write_text(
            f"# Pacote do lote {k} – gerar {q} questões (há {len(bl)} páginas candidatas"
            + ("" if restrito else "; descarte as fracas") + ")\n"
            + cab.split("\n", 1)[1] + "\n---\n" + "\n---\n".join(bl), encoding="utf-8")
    pedido = {"numero": num, "n": a.n, "materias": a.materias, "fontes": a.fontes, "fontes_resolvidas": sel["fontes"],
              "restricao": restrito,
              "lotes": [{"lote": k, "questoes": q, "paginas": len(bl)} for k, (bl, q) in enumerate(zip(lotes, qtd), 1)]}
    (pasta / "pedido.json").write_text(json.dumps(pedido, ensure_ascii=False, indent=1), encoding="utf-8")
    nao = [m for m in (a.materias or []) if not run(["scripts/selecionar_trechos.py", "--n", "1", "--materias", m,
                                                     "--saida", str(pasta / "_teste")])[0] == 0]
    shutil.rmtree(pasta / "_teste", ignore_errors=True)
    print(f"Simulado {num}: {a.n} questões, fontes {', '.join(sel['fontes'])}" + (f", restrito a {restrito}" if restrito else ""))
    for l in pedido["lotes"]:
        print(f"  lote {l['lote']}: {l['questoes']} questões, {l['paginas']} páginas -> {pasta / ('pacote_%d.md' % l['lote'])}")
    if nao:
        print("ATENÇÃO – matérias sem fonte na base (não serão cobertas):", ", ".join(nao))
    print(f"PASTA={pasta}")


def balancear(qs, rnd):
    """Redistribui as letras do gabarito (permutando alternativas, comentários e distratores) quando a distribuição
    está desequilibrada ou há 3+ letras iguais seguidas. Não mexe em questões cujo texto cita outras letras."""
    n = len(qs)
    alvo = []
    for l, p in ALVO_LETRAS.items():
        alvo += [l] * round(p * n)
    while len(alvo) < n:
        alvo.append(rnd.choice("bcd"))
    alvo = alvo[:n]
    for _ in range(200):
        rnd.shuffle(alvo)
        if not re.search(r"(.)\1\1", "".join(alvo)):
            break
    atual = "".join(q["gabarito"].lower() for q in qs)
    cont = collections.Counter(atual)
    desequilibrado = re.search(r"(.)\1\1", atual) or any(abs(cont[l] - ALVO_LETRAS[l] * n) > max(1, .1 * n) for l in "abcde")
    if not desequilibrado:
        return 0
    mud = 0
    for q, novo in zip(qs, alvo):
        g = q["gabarito"].lower()
        if g == novo:
            continue
        txt = json.dumps([q["comentario"], q["distratores"], q["enunciado"]], ensure_ascii=False)
        if re.search(r"\((?:[a-e])\)|alternativa [a-e]\b", txt, re.I):
            continue  # o texto referencia letras: não permutar
        troca = {g: novo, novo: g}
        for campo in ("alternativas", "comentario", "distratores"):
            q[campo] = {troca.get(k, k): v for k, v in q[campo].items()}
        q["gabarito"] = novo
        mud += 1
    return mud


def cmd_juntar(a):
    pasta = SIM / a.numero
    qs = []
    for f in sorted(pasta.glob("questoes_*.json"), key=lambda p: int(re.findall(r"\d+", p.stem)[0])):
        qs += json.loads(f.read_text(encoding="utf-8"))
    if not qs:
        sys.exit("Nenhum questoes_K.json encontrado.")
    rnd = random.Random(int(a.numero))
    tipo_ordem = {}
    rnd.shuffle(qs)  # mistura lotes e fontes
    mud = balancear(qs, rnd)
    for i, q in enumerate(qs, 1):
        q["id"] = f"IA-{a.numero}-{i:02d}"
        q["verificacao"] = q.get("verificacao") or {"status": "pendente", "resposta_verificador": None, "divergencias": []}
    (pasta / "questoes.json").write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    rc, out = run(["scripts/validar_questoes.py", str(pasta / "questoes.json")])
    print(f"{len(qs)} questões unidas em {pasta / 'questoes.json'} ({mud} gabaritos permutados para equilibrar as letras)")
    print(out)
    sys.exit(rc)


def cmd_status(a):
    pasta = SIM / a.numero
    ped = json.loads((pasta / "pedido.json").read_text(encoding="utf-8"))
    print(f"Simulado {a.numero}: pedido {ped['n']} questões; fontes {', '.join(ped['fontes_resolvidas'])}")
    for l in ped["lotes"]:
        f = pasta / f"questoes_{l['lote']}.json"
        print(f"  lote {l['lote']}: {'gerado (%d)' % len(json.loads(f.read_text(encoding='utf-8'))) if f.exists() else 'pendente'}")
    f = pasta / "questoes.json"
    if f.exists():
        qs = json.loads(f.read_text(encoding="utf-8"))
        c = collections.Counter(q["verificacao"]["status"] for q in qs)
        print(f"  unidas: {len(qs)}; verificação: {dict(c)}")
    pdfs = list(pasta.glob("*.pdf"))
    print(f"  PDFs: {', '.join(p.name for p in pdfs) or 'nenhum'}")


def cmd_finalizar(a):
    pasta = SIM / a.numero
    rc, out = run(["gerador_pdf/render.py", str(pasta)])
    print(out)
    if rc:
        sys.exit("Falha ao gerar os PDFs.")
    saida = Path(a.saida) if a.saida else SAIDA_PADRAO
    saida.mkdir(parents=True, exist_ok=True)
    for f in pasta.glob(f"Simulado_IA_{a.numero}_*.pdf"):
        shutil.copy2(f, saida / f.name)
        print("Copiado:", saida / f.name)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("materias")
    p = sp.add_parser("novo")
    p.add_argument("--n", type=int, required=True)
    p.add_argument("--materias", nargs="*")
    p.add_argument("--fontes", nargs="*")
    p.add_argument("--semente", type=int)
    p.add_argument("--secao", nargs="+", help="só esta(s) seção(ões) da obra em --fontes (ex.: 2.26; 2.4 2.5; \"Capítulo 3\")")
    p.add_argument("--paginas", help="só estas páginas do PDF da obra em --fontes (ex.: 58-67)")
    p.add_argument("--de", help="trecho que começa no título/texto indicado (ex.: \"Managing pressure\")")
    p.add_argument("--ate", help="...e termina antes deste título/texto (com --de)")
    for c in ("juntar", "status", "finalizar"):
        p = sp.add_parser(c)
        p.add_argument("numero")
        if c == "finalizar":
            p.add_argument("--saida")
    a = ap.parse_args()
    {"materias": cmd_materias, "novo": cmd_novo, "juntar": cmd_juntar, "status": cmd_status, "finalizar": cmd_finalizar}[a.cmd](a)


if __name__ == "__main__":
    main()
