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


def test_caixa_dentro_de_alternatecontent(tmp_path):
    """Caixa com equação fica em <mc:AlternateContent> (SRF.pptx, caps 7 e 8): o texto tem de ser lido."""
    from lxml import etree
    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[6])
    tf = s.shapes.add_textbox(Inches(0), Inches(0), Inches(8), Inches(6)).text_frame
    r = tf.paragraphs[0].add_run()
    r.text = "Chapter 7"
    r.font.bold = True
    r2 = tf.add_paragraph().add_run()
    r2.text = "texto gravado"
    r2.font.color.rgb = RGBColor.from_string("0000FF")
    sp = s.shapes[0]._element
    arvore = sp.getparent()
    mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    ac = etree.SubElement(arvore, f"{{{mc}}}AlternateContent", nsmap={"mc": mc})
    escolha = etree.SubElement(ac, f"{{{mc}}}Choice", Requires="a14")
    escolha.append(sp)                     # a caixa sai do spTree e vai para dentro do Choice
    etree.SubElement(ac, f"{{{mc}}}Fallback")
    caminho = tmp_path / "eq.pptx"
    p.save(caminho)
    assert len(Presentation(caminho).slides[0].shapes) == 0      # o python-pptx sozinho não vê a caixa
    pars, _ = bibliografia.ler_pptx(caminho)
    assert [x["texto"] for x in pars] == ["Chapter 7", "texto gravado"]
    assert pars[1]["azul"] == len("texto gravado")
