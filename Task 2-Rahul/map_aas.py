import argparse
import json
import sys
from pathlib import Path


def populate(template: dict, specifications: dict) -> int:
    shell, = template["assetAdministrationShells"]
    if shell["idShort"] != f'Fibro_{specifications["article_number"]}':
        raise ValueError("The AAS template and the extraction refer to different articles")

    submodel, = (item for item in template["submodels"] if item["idShort"] == "TechnicalData")
    areas, = (item for item in submodel["submodelElements"] if item["idShort"] == "TechnicalPropertyAreas")
    # Match the section as well as the property so similar measurements stay distinct.
    fields = {}
    for key, record in specifications["fields"].items():
        if record["status"] == "accepted":
            target = (record["evidence"]["section"], key.split(".", 1)[1])
            if target in fields:
                raise ValueError(f"Duplicate extraction target: {target}")
            fields[target] = record

    count = 0
    for area in areas["value"]:
        section, = (label["text"] for label in area["displayName"] if label["language"] == "en")
        for prop in area["value"]:
            target = (section, prop["idShort"])
            record = fields.pop(target, None)
            if record is None:
                raise ValueError(f"No accepted PDF value for {target}")

            value = record["value"]
            if target == ("Additional assemblies", "centring_ring"):
                # The template says integer, but the datasheet gives a diameter and fit (Ø 170 k6).
                prop["valueType"] = "xs:string"
            if prop["valueType"] == "xs:integer":
                int(value)
            elif prop["valueType"] == "xs:double":
                float(value)
            prop["value"] = value

            for qualifier in prop.get("qualifiers", []):
                if qualifier["type"] == "Unit":
                    qualifier["value"] = record["unit"]
            modifier = record.get("modifier")
            if modifier in {"approximate", "plus_minus"}:
                prop.setdefault("qualifiers", []).append({
                    "type": "SourceModifier", "valueType": "xs:string", "value": modifier,
                })
            count += 1
    if fields:
        raise ValueError(f"Accepted PDF facts without a template target: {list(fields)}")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Map accepted ER15 specifications into the AAS template.")
    parser.add_argument("template", type=Path)
    parser.add_argument("specifications", type=Path)
    args = parser.parse_args()
    try:
        template = json.loads(args.template.read_text())
        count = populate(template, json.loads(args.specifications.read_text()))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Mapping failed: {error}\n")
    print(f"Mapped {count} TechnicalData properties", file=sys.stderr)
    print(json.dumps(template, indent=2, ensure_ascii=False))
