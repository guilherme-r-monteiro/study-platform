r"""Painel de desempenho PSCPP – servidor local (só na sua máquina: http://127.0.0.1:8765).

Uso (na pasta Base_PSCPP):  .venv\Scripts\python.exe painel\servidor.py   (ou dê dois cliques em abrir_painel.bat)
Lê desempenho\desempenho.sqlite (gerado por scripts\desempenho.py tudo). Não altera a planilha.
A fase seguinte (responder questões aqui e gravar o resultado) entra como novas rotas /api/... neste mesmo servidor.
"""
import gzip, json, sqlite3, sys, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE = Path(__file__).resolve().parents[1]
DB = BASE / "desempenho" / "desempenho.sqlite"
PASTA = Path(__file__).resolve().parent
PORTA = 8765


def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def linhas(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args)]


def api_painel(q):
    c = con()
    dom = linhas(c, "SELECT * FROM dominio")
    meta = dict(c.execute("SELECT chave, valor FROM meta").fetchall())
    serie = linhas(c, """SELECT q.simulado, COUNT(*) n, AVG(r.acerto) taxa FROM resposta r JOIN questao q ON q.id = r.questao
                         WHERE r.origem = 'planilha' GROUP BY q.simulado ORDER BY q.simulado""")
    fontes = dict(c.execute("SELECT COALESCE(edital_fonte, 'sem'), COUNT(*) FROM questao GROUP BY 1").fetchall())
    revisar = linhas(c, """SELECT status_revisao s, COUNT(*) n FROM resposta WHERE acerto < 1 GROUP BY 1""")
    return {"meta": meta, "dominio": dom, "serie": serie, "classificacao": fontes, "revisao": revisar}


def api_questoes(q):
    nivel, chave = q.get("nivel", [""])[0], q.get("chave", [""])[0]
    c = con()
    if nivel == "edital":
        filtro, args = "(q.edital = ? OR q.edital LIKE ?)", (chave, chave + ".%")
    elif nivel == "obra":
        filtro, args = "q.obra = ?", (chave,)
    elif nivel == "capitulo":
        obra, sec = chave.split("|", 1)
        filtro, args = "q.obra = ? AND COALESCE(NULLIF(q.secao, ''), 'sem capítulo') = ?", (obra, sec)
    else:
        return {"questoes": []}
    rows = linhas(c, f"""SELECT q.id, q.simulado, q.numero, q.obra, q.secao, q.paginas, q.referencia, q.edital,
            q.edital_fonte, e.titulo edital_titulo, r.acerto, r.status_revisao, r.nota, r.obs, r.slide, r.origem,
            substr(q.texto, 1, 260) inicio
            FROM questao q JOIN resposta r ON r.questao = q.id LEFT JOIN edital e ON e.id = q.edital
            WHERE {filtro} ORDER BY r.ordem DESC""", args)
    return {"questoes": rows}


def api_questao(q):
    c = con()
    r = c.execute("SELECT id, texto, gabarito, referencia, comentario, edital, edital_alt, edital_fonte FROM questao "
                  "WHERE id = ?", (q.get("id", [""])[0],)).fetchone()
    return dict(r) if r else {}


ROTAS = {"/api/painel": api_painel, "/api/questoes": api_questoes, "/api/questao": api_questao}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def enviar(self, corpo, tipo, status=200):
        # compacta: nesta máquina, respostas grandes em localhost às vezes são cortadas (conexão reiniciada)
        gz = "gzip" in (self.headers.get("Accept-Encoding") or "") and len(corpo) > 2000
        if gz:
            corpo = gzip.compress(corpo, 6)
        self.send_response(status)
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ROTAS:
            try:
                dados = ROTAS[u.path](parse_qs(u.query))
                return self.enviar(json.dumps(dados, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:  # mostra o erro no navegador em vez de derrubar o servidor
                return self.enviar(json.dumps({"erro": str(e)}).encode(), "application/json", 500)
        nome = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        f = (PASTA / nome).resolve()
        if PASTA not in f.parents or not f.is_file():
            return self.enviar(b"nao encontrado", "text/plain", 404)
        tipo = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}.get(f.suffix, "application/octet-stream")
        self.enviar(f.read_bytes(), tipo + "; charset=utf-8")


if __name__ == "__main__":
    if not DB.exists():
        sys.exit("Rode antes: .venv\\Scripts\\python.exe scripts\\desempenho.py tudo")
    s = ThreadingHTTPServer(("127.0.0.1", PORTA), H)
    url = f"http://127.0.0.1:{PORTA}/"
    print("Painel em", url, "(Ctrl+C para parar)")
    if "--sem-navegador" not in sys.argv:
        webbrowser.open(url)
    s.serve_forever()
