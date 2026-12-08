import hashlib

import pytest

from organon.plugins.index_file import REPOSITORY_ROOT
from organon.settings import load_settings
from organon.setup_models import docling_installed, download_docling, models_dir

pytestmark = [pytest.mark.docling, pytest.mark.skipif(not docling_installed(), reason="needs the extra docling")]


def test_print_layout_probe() -> None:
    import platform

    import pypdfium2
    import torch
    import transformers
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline

    home = load_settings().home
    download_docling(home)
    pdf = REPOSITORY_ROOT / "tests" / "fixtures" / "formulas" / "formulas.pdf"
    options = PdfPipelineOptions(do_ocr=False, artifacts_path=models_dir(home) / "docling")
    StandardPdfPipeline.keep_backend = True
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    print("PROBE", torch.__version__, transformers.__version__, torch.backends.cpu.get_cpu_capability())
    print("PROBE", platform.processor())
    for number, page in enumerate(pypdfium2.PdfDocument(str(pdf)), start=1):
        image = page.render(scale=1).to_pil()
        print("PROBE render", number, hashlib.sha256(image.tobytes()).hexdigest()[:16])
    for page in converter.convert(str(pdf)).pages:
        for cluster in page.predictions.layout.clusters:
            box = [round(value) for value in cluster.bbox.as_tuple()]
            print("PROBE", page.page_no, cluster.label.value, round(float(cluster.confidence), 3), box)
