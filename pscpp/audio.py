"""Acervo de gravações: varredura das pastas (metadados, duração, ligação com o tópico de giro) e transcrição local
com o faster-whisper. Os arquivos de áudio são só lidos: nada é copiado, movido, convertido ou apagado."""
import argparse
import datetime
import difflib
import json
import os
import re
import sys
import time
from pathlib import Path

from . import config, db, giros

EXTENSOES = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".webm"}  # .webm: gravado no leitor (navegador)
CORTE_FUZZY = 0.9
RE_NUMERO = re.compile(r"^\s*(\d{1,4})\s*-\s*(.*)$")


def chave(texto):
    """Nome normalizado para comparação: sem acento, maiúsculo, só letras/dígitos separados por um espaço."""
    return " ".join(re.findall(r"[A-Z0-9]+", giros.norm(texto)))


class Ligador:
    """Liga o nome de um arquivo a um tópico de giro (`giro_topico`)."""

    def __init__(self, topicos):
        self.titulos = {int(i): t for i, t in topicos}
        self.por_chave = {}
        for i, t in self.titulos.items():
            self.por_chave.setdefault(chave(t), set()).add(i)
        self.chaves = list(self.por_chave)
        self.cache = {}

    def __call__(self, nome):
        if nome not in self.cache:
            self.cache[nome] = self._ligar(nome)
        return self.cache[nome]

    def _ligar(self, nome):
        k = chave(nome)
        m = RE_NUMERO.match(nome)
        resto = chave(m[2]) if m else k
        for c in (k, resto):
            ids = self.por_chave.get(c)
            if ids and len(ids) == 1:
                return next(iter(ids))
        if m and int(m[1]) in self.titulos and compativel(resto, chave(self.titulos[int(m[1])])):
            return int(m[1])
        perto = difflib.get_close_matches(resto, self.chaves, n=2, cutoff=CORTE_FUZZY)
        if perto and len(self.por_chave[perto[0]]) == 1:
            r0 = difflib.SequenceMatcher(None, resto, perto[0]).ratio()
            if len(perto) == 1 or r0 - difflib.SequenceMatcher(None, resto, perto[1]).ratio() >= 0.02:
                return next(iter(self.por_chave[perto[0]]))
        return None


RE_MM = re.compile(r"^MM\s+(\d{1,4})\b", re.I)
RE_REV = re.compile(r"^Rev\s*\d+\s*(?:-\s*Resto\s*-\s*)?(.*?)(?:\s+R\d{8})?\s*$", re.I)
ALIAS_MANUAL = {"LEI 2180": "L2180", "LISTA DE AUXILIO RADIO": "LAR", "LAR": "LAR", "AIS": "A1106",
                "IMO1106 AIS": "A1106", "IMO1045 ESCADA": "A1045", "ESCADA": "A1045", "LESTA E RLESTA": "LESTA",
                "AVISO AOS NAV": "AVNAV", "CARTA DE CORRENTE": "CORRMARE"}


def aliases(con):
    """Nome normalizado → código da obra: prefixo dos títulos dos tópicos de giro ("Arte Naval - Cap 8" → AN),
    os códigos do catálogo e uns poucos nomes fixos."""
    cont = {}
    for titulo, obra in con.execute("SELECT titulo, obra FROM giro_topico WHERE obra IS NOT NULL"):
        p = chave(re.split(r"\s+-\s+|\s+x\s+|-\s", titulo)[0])
        cont.setdefault(p, {}).setdefault(obra, 0)
        cont[p][obra] += 1
    al = {k: max(v, key=v.get) for k, v in cont.items() if k}
    try:
        for c in json.load(open(config.CATALOGO, encoding="utf-8")):
            al[chave(c["codigo"])] = c["codigo"]
    except OSError:
        pass
    al.update({chave(k): v for k, v in ALIAS_MANUAL.items()})
    return al


def obra_do_nome(texto, al):
    """Obra pelo nome: o texto inteiro, depois tirando palavras do fim ("Arte Naval CAP 12" → AN)."""
    pal = chave(texto).split()
    for n in range(len(pal), 0, -1):
        o = al.get(" ".join(pal[:n]))
        if o:
            return o
    return None


def slides_da_planilha(caminho=None):
    """{nº do slide: matéria} da aba Matérias (anotação manual dos mapas mentais); {} se não der para ler."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(caminho or config.PLANILHA, read_only=True, data_only=True)
        ws = wb["Matérias"]
        out = {}
        for r in ws.iter_rows(min_row=9, values_only=True):
            if isinstance(r[1], (int, float)) and r[2]:
                out[int(r[1])] = str(r[2]).strip()
        wb.close()
        return out
    except Exception:
        return {}


def vincular(nome, topico, obra_topico, al, slides):
    """(obra, vinculo, slide) de uma gravação."""
    if topico:
        return obra_topico.get(topico), "topico", None
    m = RE_MM.match(nome)
    if m:
        sl = int(m[1])
        mat = slides.get(sl)
        return (obra_do_nome(mat, al) if mat else None), "mapa_mental", sl
    m = RE_REV.match(nome)
    if m:
        return obra_do_nome(m[1], al), "revisao", None
    o = obra_do_nome(nome, al)
    return o, ("obra" if o else None), None


def compativel(resto, titulo):
    """O nome "NNN - Sigla - assunto" usa o número do tópico; confere que o assunto não é de outra obra."""
    if not resto or not titulo:
        return False
    a, b = resto.split()[0], titulo.split()[0]
    if a.startswith(b) or b.startswith(a) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.7:
        return True
    return difflib.SequenceMatcher(None, resto, titulo).ratio() >= 0.45


def duracao(caminho):
    """Segundos de áudio lidos do cabeçalho (mutagen); None se ilegível."""
    import mutagen
    try:
        f = mutagen.File(caminho)
        return float(f.info.length) if f is not None and f.info.length else None
    except Exception:
        return None


def listar(pastas):
    """(caminho, bytes, mtime) de cada áudio sob as pastas."""
    pilha = [str(p) for p in pastas]
    while pilha:
        d = pilha.pop()
        try:
            entradas = list(os.scandir(d))
        except OSError:
            continue
        for e in entradas:
            try:
                if e.is_dir(follow_symlinks=False):
                    pilha.append(e.path)
                elif os.path.splitext(e.name)[1].lower() in EXTENSOES:
                    st = e.stat()
                    yield e.path, st.st_size, st.st_mtime
            except OSError:
                continue


def varrer(con, pastas=None, ler_duracao=duracao):
    pastas = pastas or config.obter(con, "pastas_audio")
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    ligar = Ligador(con.execute("SELECT id, titulo FROM giro_topico"))
    obra_topico = dict(con.execute("SELECT id, obra FROM giro_topico"))
    al, slides = aliases(con), slides_da_planilha()
    antes = {r[0]: (r[1], r[2], r[3], r[4], r[5]) for r in
             con.execute("SELECT caminho, bytes, mtime, topico, obra, vinculo FROM gravacao")}
    novos = atualizados = 0
    vistos = set()
    for caminho, tam, mtime in listar(pastas):
        vistos.add(caminho)
        p = Path(caminho)
        topico = ligar(p.stem)
        obra, vinc, slide = vincular(p.stem, topico, obra_topico, al, slides)
        velho = antes.get(caminho)
        if velho and velho[0] == tam and velho[1] == mtime:
            if velho[2:] != (topico, obra, vinc):
                con.execute("UPDATE gravacao SET topico = ?, obra = ?, vinculo = ?, slide = ? WHERE caminho = ?",
                            (topico, obra, vinc, slide, caminho))
            continue
        con.execute("INSERT INTO gravacao(caminho, pasta, nome, bytes, mtime, duracao_s, topico, visto_em, obra, vinculo, slide) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(caminho) DO UPDATE SET pasta=excluded.pasta, "
                    "nome=excluded.nome, bytes=excluded.bytes, mtime=excluded.mtime, duracao_s=excluded.duracao_s, "
                    "topico=excluded.topico, visto_em=excluded.visto_em, obra=excluded.obra, vinculo=excluded.vinculo, "
                    "slide=excluded.slide",
                    (caminho, str(p.parent), p.name, tam, mtime, ler_duracao(caminho), topico, agora, obra, vinc, slide))
        if velho:
            atualizados += 1
        else:
            novos += 1
        if (novos + atualizados) % 200 == 0:
            con.commit()
    sumidos = [c for c in antes if c not in vistos]
    con.executemany("DELETE FROM gravacao WHERE caminho = ?", [(c,) for c in sumidos])
    con.commit()
    total, segundos, ligados, obras, sem_duracao = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(duracao_s), 0), COUNT(topico), COUNT(obra), SUM(duracao_s IS NULL) FROM gravacao").fetchone()
    return {"novos": novos, "atualizados": atualizados, "removidos": len(sumidos), "total": total,
            "horas": round(segundos / 3600, 1), "ligados": ligados, "com_obra": obras, "sem_duracao": sem_duracao or 0}


def copiar_gemeas(con, caminho=None):
    """Cópias idênticas (mesmo nome e tamanho) em outras pastas herdam a transcrição já feita
    (só as de `caminho`, se dado)."""
    filtro = "AND o.caminho = ?" if caminho else ""
    n = con.execute(f"""
        INSERT INTO transcricao(caminho, modelo, idioma, texto, segmentos, segundos_processamento, criado_em)
        SELECT g.caminho, t.modelo, t.idioma, t.texto, t.segmentos, 0, t.criado_em
        FROM gravacao g JOIN gravacao o ON o.nome = g.nome AND o.bytes = g.bytes AND o.caminho <> g.caminho
        JOIN transcricao t ON t.caminho = o.caminho
        WHERE NOT EXISTS (SELECT 1 FROM transcricao x WHERE x.caminho = g.caminho) {filtro}
        GROUP BY g.caminho""", (caminho,) if caminho else ()).rowcount
    con.commit()
    return n


RE_GIRO_SEGUINTE = re.compile(r"^(?:MM\b.*\b[FG]\s*-?\s*0*[1-9]\d*\b|Rev\s*\d+)", re.I)


def giro_seguinte(nome):
    """Gravação de giro 2..N: mapa mental "MM … G 1" (G/F ≥ 1) ou revisão "Rev N". É o mesmo conteúdo do giro
    inicial reduzido ao que não foi lembrado; não é transcrita (o usuário transcreve só as gravações completas)."""
    return bool(RE_GIRO_SEGUINTE.match(Path(nome or "").stem))


def pendentes(con):
    """Uma gravação por grupo de cópias idênticas sem transcrição, na ordem de prioridade: tópicos da agenda
    (dia mais cedo), outros tópicos ligados, depois o resto do mais curto para o mais longo. Giros 2..N
    (`giro_seguinte`) e as reservadas por um transcritor remoto ficam de fora."""
    garantir_reserva(con)
    return [r[0] for r in con.execute("""
        WITH ag AS (SELECT topico, MIN(dia) AS dia FROM agenda
                    WHERE calculado_em = (SELECT MAX(calculado_em) FROM agenda) GROUP BY topico),
        feitas AS (SELECT DISTINCT COALESCE(o.nome, o.caminho) AS nome, o.bytes
                   FROM transcricao t JOIN gravacao o ON o.caminho = t.caminho),
        fila AS (SELECT g.caminho, g.duracao_s, ag.dia,
                        CASE WHEN g.vinculo = 'secao' THEN -1 WHEN ag.dia IS NOT NULL THEN 0 WHEN g.topico IS NOT NULL THEN 1 ELSE 2 END AS grupo,
                        ROW_NUMBER() OVER (PARTITION BY COALESCE(g.nome, g.caminho), g.bytes
                            ORDER BY ag.dia IS NULL, g.topico IS NULL, g.caminho) AS n
                 FROM gravacao g
                 LEFT JOIN ag ON ag.topico = g.topico
                 LEFT JOIN feitas f ON f.nome = COALESCE(g.nome, g.caminho) AND f.bytes IS g.bytes
                 WHERE f.nome IS NULL)
        SELECT caminho FROM fila WHERE n = 1
          AND caminho NOT IN (SELECT caminho FROM transcricao_reserva WHERE ate > datetime('now'))
        ORDER BY grupo, dia, COALESCE(duracao_s, 1e12), caminho""") if not giro_seguinte(r[0])]


def garantir_reserva(con):
    """Reserva de uma gravação por um transcritor remoto (GPU em outro computador), para o lote local não
    pegar a mesma. Expira sozinha se o remoto sumir."""
    con.execute("CREATE TABLE IF NOT EXISTS transcricao_reserva(caminho TEXT PRIMARY KEY, quem TEXT, ate TEXT)")


def reservar_proxima(con, quem="remoto", minutos=120):
    """Próxima gravação da fila (mesma ordem de `pendentes`), reservada por `minutos`; None se a fila acabou."""
    garantir_reserva(con)
    for caminho in pendentes(con):
        if not os.path.exists(caminho):
            continue
        con.execute("INSERT OR REPLACE INTO transcricao_reserva VALUES (?, ?, datetime('now', ?))",
                    (caminho, quem, f"+{int(minutos)} minutes"))
        con.commit()
        return caminho
    return None


def salvar_transcricao(con, caminho, modelo, idioma, lista, gasto):
    """Grava a transcrição (segmentos [início, fim, texto]) e copia para as cópias idênticas."""
    con.execute("INSERT OR REPLACE INTO transcricao(caminho, modelo, idioma, texto, segmentos, "
                "segundos_processamento) VALUES (?,?,?,?,?,?)",
                (caminho, modelo, idioma, " ".join(s[2] for s in lista),
                 json.dumps(lista, ensure_ascii=False), round(gasto, 1)))
    garantir_reserva(con)
    con.execute("DELETE FROM transcricao_reserva WHERE caminho = ?", (caminho,))
    copiar_gemeas(con, caminho)
    con.commit()


def carregar_modelo(modelo):
    import truststore
    truststore.inject_into_ssl()
    from faster_whisper import WhisperModel
    config.MODELOS_WHISPER.mkdir(parents=True, exist_ok=True)
    threads = int(os.environ.get("PSCPP_WHISPER_THREADS") or max(2, (os.cpu_count() or 4) // 3))
    return WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=threads,
                        download_root=str(config.MODELOS_WHISPER))


def transcrever(con, max_minutos=60, modelo="small", limite_arquivos=None, aviso=print):
    inicio = time.monotonic()
    garantir_reserva(con)
    copiar_gemeas(con)
    fila = pendentes(con)
    if limite_arquivos:
        fila = fila[:limite_arquivos]
    feitos, segundos_audio, falhas = 0, 0.0, []
    if not fila:
        return {"feitos": 0, "horas_audio": 0, "minutos": 0, "falhas": [], "restantes": 0}
    whisper = carregar_modelo(modelo)
    for caminho in fila:
        if time.monotonic() - inicio >= max_minutos * 60:
            break
        if not os.path.exists(caminho):
            continue
        t0 = time.monotonic()
        try:
            segs, info = whisper.transcribe(caminho, language="pt", vad_filter=True, beam_size=1)
            lista = [[round(s.start, 2), round(s.end, 2), s.text.strip()] for s in segs]
        except Exception as e:
            falhas.append((caminho, str(e)))
            continue
        gasto = time.monotonic() - t0
        salvar_transcricao(con, caminho, modelo, info.language, lista, gasto)
        feitos += 1
        segundos_audio += info.duration or 0
        if aviso:
            aviso(f"  {Path(caminho).name}: {info.duration / 60:.1f} min de áudio em {gasto / 60:.1f} min")
    return {"feitos": feitos, "horas_audio": round(segundos_audio / 3600, 2),
            "minutos": round((time.monotonic() - inicio) / 60, 1), "falhas": falhas,
            "restantes": len(pendentes(con))}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m pscpp.audio")
    sp = p.add_subparsers(dest="cmd", required=True)
    v = sp.add_parser("varrer")
    v.add_argument("pastas", nargs="*")
    t = sp.add_parser("transcrever")
    t.add_argument("--max-minutos", type=float, default=60)
    t.add_argument("--modelo", default="small")
    t.add_argument("--limite-arquivos", type=int)
    a = p.parse_args(argv)
    con = db.conectar()
    if a.cmd == "varrer":
        t0 = time.monotonic()
        r = varrer(con, a.pastas or None)
        print(f"{r['total']} gravações, {r['horas']} h ({r['novos']} novas, {r['atualizados']} atualizadas, "
              f"{r['removidos']} removidas); {r['ligados']} ligadas a tópicos, {r['com_obra']} a uma obra; {r['sem_duracao']} sem duração; "
              f"{time.monotonic() - t0:.1f} s")
    else:
        r = transcrever(con, a.max_minutos, a.modelo, a.limite_arquivos)
        print(f"{r['feitos']} transcritas ({r['horas_audio']} h de áudio) em {r['minutos']} min; "
              f"{len(r['falhas'])} falhas; {r['restantes']} pendentes")
        for c, e in r["falhas"]:
            print("  falha:", c, "-", e)


if __name__ == "__main__":
    main()
