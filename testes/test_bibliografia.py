from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches

from pscpp import bibliografia, db


def _ppt(caminho):
    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[6])
    tf = s.shapes.add_textbox(Inches(0), Inches(0), Inches(8), Inches(6)).text_frame
    linhas = [("Chapter 1", True, None), ("Secao A", True, None), ("lido e gravado", False, "0000FF"),
              ("ainda pendente", False, None), ("Secao B", True, None), ("pulado", False, "808080")]
    for i, (t, negrito, cor) in enumerate(linhas):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = para.add_run()
        r.text = t
        r.font.bold = negrito
        if cor:
            r.font.color.rgb = RGBColor.from_string(cor)
    p.save(caminho)


def test_importa_secoes_e_cores(tmp_path):
    pasta = tmp_path / "ppt"
    (pasta / "25 - BTM").mkdir(parents=True)
    (pasta / "25 - BTM" / "Arquivo Morto").mkdir()
    _ppt(pasta / "25 - BTM" / "BTM.pptx")
    _ppt(pasta / "25 - BTM" / "Arquivo Morto" / "velho.pptx")      # ignorado
    con = db.conectar(tmp_path / "t.sqlite")
    assert bibliografia.importar(con, pasta, aviso=None) == 1
    secs = [tuple(r) for r in con.execute("SELECT obra, capitulo, titulo, azul, cinza, preto FROM biblio_secao ORDER BY ordem")]
    assert secs[0] == ("BTM", "Chapter 1", "Secao A", len("lido e gravado"), 0,
                       len("Chapter 1") + len("Secao A") + len("ainda pendente"))   # títulos seguidos = 1 seção
    assert secs[1][2:5] == ("Secao B", 0, len("pulado"))
    assert bibliografia.importar(con, pasta, aviso=None) == 0          # sem mudança, não reimporta
    assert 'class="c-azul"' in con.execute("SELECT html FROM biblio_paragrafo WHERE texto = 'lido e gravado'").fetchone()[0]
