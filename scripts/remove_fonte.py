"""Remove uma fonte da base.  Uso: .venv\\Scripts\\python.exe scripts\\remove_fonte.py CODIGO"""
import sqlite3, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
cod = sys.argv[1]
con = sqlite3.connect(BASE / "indice" / "base.sqlite")
con.execute("DELETE FROM trechos_fts WHERE rowid IN (SELECT id FROM trechos WHERE codigo=?)", (cod,))
con.execute("DELETE FROM trechos WHERE codigo=?", (cod,))
con.execute("DELETE FROM fontes WHERE codigo=?", (cod,))
con.commit()
(BASE / "fontes" / f"{cod}.md").unlink(missing_ok=True)
print(con.execute("SELECT codigo, paginas, paginas_ocr FROM fontes").fetchall())
