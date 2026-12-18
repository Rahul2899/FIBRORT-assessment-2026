# Task 1 — ER15 specification extraction

I extracted **33 technical specifications** from the two-page ER15 datasheet into [structured JSON](er15_specifications.json) for Task 2.

I matched each row by section and label before reading its value. This keeps the **410 mm tabletop diameter** separate from the **2,000 mm allowed rotating diameter**. I normalized values and units, used Pydantic to validate the records, and kept the original PDF rows so each result can be checked against the source. Missing or ambiguous fields are reported for review.

Five tests passed, including checks for a missing row, a wrong unit, and conflicting values.

Run from the repository root with Python, Poppler's `pdftotext`, and the dependencies below.

```sh
python3 -m pip install -r "Task 1-Rahul/requirements.txt"
python3 "Task 1-Rahul/extract_er15.py" data/product_technical_data_ER15.pdf
python3 -B -m unittest discover -s "Task 1-Rahul/tests"
```

The script prints JSON to stdout and a short validation summary to stderr. Flagged or missing fields appear in the summary with their reason.
