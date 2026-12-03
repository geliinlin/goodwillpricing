"""Render the actual downloaded first page and extract PDF text for assertions."""
from pathlib import Path
import sys

from pypdf import PdfReader
import pypdfium2 as pdfium

pdf_path, image_path = map(Path, sys.argv[1:])
with pdfium.PdfDocument(pdf_path) as document:
    page = document[0]
    scale = 1150 / max(page.get_size())
    page.render(scale=scale).to_pil().save(image_path)
print('\n'.join(page.extract_text() for page in PdfReader(pdf_path).pages))
