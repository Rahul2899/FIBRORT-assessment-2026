"""Task 2 - Fill the AAS template with the values extracted in Task 1.

Steps:
  1. load the AAS template and specs.json (Task 1 output)
  2. for every property in the TechnicalData submodel, look up the same name in specs.json
  3. write the value (as text, converted to the property's valueType) and the unit
  4. save as a new file - the template itself is not changed
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "Fibro_4-815-911-0155.json"
SPECS = ROOT / "task1_technical_data_extraction" / "specs.json"
OUTPUT = Path(__file__).resolve().parent / "Fibro_4-815-911-0155_completed.json"

# 1. Load both files
aas = json.loads(TEMPLATE.read_text(encoding="utf-8"))
specs = json.loads(SPECS.read_text(encoding="utf-8"))

# specs.json is grouped by section -> make one flat lookup: {"height": {...}, "weight": {...}, ...}
values = {name: item for section in specs.values() for name, item in section.items()}


def convert(value, value_type):
    """Convert a value to the text form of the AAS valueType: 220 -> "220", 0.03 -> "0.03"."""
    if value_type == "xs:integer":
        return str(int(value))
    if value_type == "xs:double":
        return str(float(value))
    return str(value)


# 2. Walk through the submodel: list of areas -> collection per area -> properties
technical_data = aas["submodels"][0]
for area in technical_data["submodelElements"][0]["value"]:
    for prop in area["value"]:
        name = prop["idShort"]
        spec = values.get(name)
        if spec is None:  # not in the PDF -> leave the template value, do not invent one
            print("No value in PDF for:", name)
            continue

        # 3a. Value: if the text does not fit a number type (e.g. "Ø 170 k6" for xs:integer),
        #     use the number and keep the full printed text in the description
        value = spec["value"]
        if prop["valueType"] != "xs:string" and isinstance(value, str):
            value = re.search(r"\d+(?:[.,]\d+)?", value).group().replace(",", ".")
            prop["description"] = [{"language": "en", "text": f"As printed in the PDF: {spec['raw']}"}]
            print(f"{name}: '{spec['raw']}' -> {value} (full text kept in description)")
        prop["value"] = convert(value, prop["valueType"])

        # 3b. Unit: fill the existing Unit qualifier (only if the PDF prints a unit)
        for qualifier in prop.get("qualifiers", []):
            if qualifier["type"] == "Unit" and spec.get("unit"):
                qualifier["value"] = spec["unit"]

# 4. Save as a new file
OUTPUT.write_text(json.dumps(aas, indent=2, ensure_ascii=False), encoding="utf-8")
print("Saved:", OUTPUT.name)
