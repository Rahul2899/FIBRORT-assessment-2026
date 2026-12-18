from pathlib import Path

import pdfplumber

# Resolve the PDF relative to this script, so it runs from any working directory
PDF_PATH = Path(__file__).resolve().parent.parent / "data" / "product_technical_data_ER15.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    for page in pdf.pages:
        text = page.extract_text(keep_blank_chars=False)
        print(text)
