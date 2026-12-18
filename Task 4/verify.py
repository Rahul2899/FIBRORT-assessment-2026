import base64
import json
from urllib.request import urlopen


def read(resource: str, identifier: str) -> dict:
    # BaSyx repository routes use unpadded Base64URL identifiers.
    key = base64.urlsafe_b64encode(identifier.encode()).decode().rstrip("=")
    with urlopen(f"http://127.0.0.1:8090/{resource}/{key}", timeout=10) as response:
        return json.load(response)


shell_id = "urn:fibro:aas:4-815-911-0155:0"
submodel_id = f"{shell_id}/submodels/technical_data/0"
shell = read("shells", shell_id)
if shell["id"] != shell_id or not any(
    key["value"] == submodel_id for ref in shell["submodels"] for key in ref["keys"]
):
    raise SystemExit("Shell or TechnicalData reference did not match")

submodel = read("submodels", submodel_id)
areas, = (item for item in submodel["submodelElements"] if item["idShort"] == "TechnicalPropertyAreas")
table, = (area for area in areas["value"] if any(
    title["text"] == "Table top" for title in area["displayName"]
))
diameter, = (item for item in table["value"] if item["idShort"] == "diameter")
unit, = (item["value"] for item in diameter["qualifiers"] if item["type"] == "Unit")
if submodel["id"] != submodel_id or str(diameter["value"]) != "410" or unit != "mm":
    raise SystemExit(f"Unexpected TechnicalData or tabletop diameter: {diameter['value']} {unit}")

print(f"Verified live shell {shell['idShort']}, TechnicalData, tabletop diameter 410 mm")
