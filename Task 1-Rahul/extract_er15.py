# /// script
# requires-python = ">=3.10"
# dependencies = ["pydantic>=2,<3"]
# ///

import argparse
import hashlib
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ARTICLE = "4-815-911-0155"
# An empty unit denotes a unitless number. None denotes a text field.
FIELDS = {
    "Load Data": ("load", {
        "division": ("division", ""),
        "direction_of_rotation": ("direction of rotation", None),
        "working_position": ("working position", None),
        "height": ("height", "mm"),
        "center_hole": ("center hole", "mm"),
        "weight": ("weight", "kg"),
    }),
    "Table top": ("table_top", {
        "diameter": ("diameter", "mm"),
        "boring_pattern": ("boring pattern", None),
    }),
    "Accuracies": ("accuracies", {
        "runout_of_centre_bore": ("runout of centre bore", "mm"),
        "runout_of_table_top_face": ("runout of table top face", "mm"),
        "parallelism_table_top_housing": ("parallelism table top / housing", "mm"),
        "indexing_accuracy": ("indexing accuracy in arc sec", "arcsec"),
    }),
    "Indexing time": ("indexing", {
        "indexing_time_ts": ("indexing time ts", "s"),
        "dwell_time_th": ("dwell time th", "s"),
    }),
    "Allowed loading data": ("allowed_loading", {
        "rotating_diameter": ("rotating diameter", "mm"),
        "mass_moment_of_inertia": ("mass moment of inertia", "kgm²"),
        "additional_tangential_moment": ("additional tangential moment", "Nm"),
    }),
    "Drive Data": ("drive", {
        "drive_arrangement": ("drive arrangement", ""),
        "motor_brand": ("motor brand", None),
        "type_drive_data": ("type", None),
        "motor_speed": ("motor speed n1", "min-1"),
        "design": ("design", None),
        "voltage_frequency": ("voltage, frequency", None),
        "power": ("power", "kW"),
        "current": ("current", "A"),
        "protection_class": ("protection class", None),
        "brake_voltage_moment": ("brake voltage, moment", None),
    }),
    "Gearbox": ("gearbox", {
        "type_gearbox": ("type", None),
        "gear_reduction": ("gear reduction", ""),
        "speed_n2": ("motor speed n2", ""),
    }),
    "Sensors": ("sensors", {
        "position_switch": ('switch "motor off" and', None),
        "plug": ("plug", None),
    }),
    "Additional assemblies": ("additional_assemblies", {
        "centring_ring": ("centering ring", None),
    }),
}


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Evidence(StrictModel):
    page: int = Field(ge=1)
    section: str
    label: str
    rows: list[str] = Field(min_length=1)


class Accepted(StrictModel):
    status: Literal["accepted"] = "accepted"
    value: str = Field(min_length=1)
    value_type: Literal["number", "text"]
    unit: str | None = None
    modifier: str | None = None
    evidence: Evidence


class Withheld(StrictModel):
    status: Literal["flagged", "missing"]
    reason: str
    evidence: list[Evidence]


class Extraction(StrictModel):
    source: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    article_number: Literal["4-815-911-0155"]
    counts: dict[str, int]
    fields: dict[str, Annotated[Accepted | Withheld, Field(discriminator="status")]]


def normalize(evidence: Evidence, unit: str | None) -> Accepted | Withheld:
    # In the ER15 layout, the value column sits between the two labels.
    raw = " ".join(" ".join(row[47:86] for row in evidence.rows).split())
    if unit is None:
        if raw:
            return Accepted(value=raw, value_type="text", evidence=evidence)
        return Withheld(status="missing", reason="missing_value", evidence=[evidence])

    match = re.fullmatch(r"(?:(Ø|±|i=)\s*)?([+-]?\d+(?:[,.]\d+)?)\s*(\S*)", raw)
    if not match:
        return Withheld(status="flagged", reason="unexpected_format", evidence=[evidence])
    prefix, number, found_unit = match.groups()
    expected_prefix = {"indexing accuracy in arc sec": "±", "gear reduction": "i="}.get(evidence.label)
    if prefix != expected_prefix and not (prefix in (None, "Ø") and evidence.label in {
        "diameter", "rotating diameter", "center hole"
    }):
        return Withheld(status="flagged", reason="unexpected_format", evidence=[evidence])
    if found_unit != ('"' if unit == "arcsec" else unit):
        return Withheld(status="flagged", reason="unexpected_unit", evidence=[evidence])
    modifier = {"±": "plus_minus", "Ø": "diameter"}.get(prefix)
    if evidence.label == "weight" and evidence.rows[0].startswith("Gewicht ca."):
        modifier = "approximate"
    return Accepted(
        value=number.replace(",", "."), value_type="number", unit=unit or None,
        modifier=modifier, evidence=evidence,
    )


def extract(layout: str, source: str, digest: str) -> Extraction:
    if not re.search(r"^Artikel-Nr\. Index\s+" + re.escape(ARTICLE) + r"\s", layout, re.M):
        raise ValueError(f"Expected article {ARTICLE} in the PDF header")

    rows: dict[tuple[str, str], list[Evidence]] = {}
    seen_sections = set()
    for page, content in enumerate(layout.split("\f"), 1):
        section = None
        lines = content.splitlines()
        for index, line in enumerate(lines):
            if "Erstelldatum / date of build:" in line:
                break
            label = re.split(r" {2,}", line[86:].strip(), maxsplit=1)[0]
            if label in FIELDS and not line[47:86].strip():
                section = label
                seen_sections.add(section)
                continue
            if section is None or label not in {label for label, _ in FIELDS[section][1].values()}:
                continue

            evidence_rows = [line]
            # shortcut: ER15 prints the motor model above its label. Revisit for other PDF layouts.
            if (section, label) == ("Drive Data", "type") and re.fullmatch(
                r" {47,}[A-Z0-9]+ +[0-9]+", lines[index - 1]
            ):
                evidence_rows.insert(0, lines[index - 1])
            for continuation in lines[index + 1:]:
                if not continuation[47:86].strip():
                    break
                sensor_tail = section == "Sensors" and continuation[86:].strip() == '"table top in position"'
                if not sensor_tail and (continuation[:47].strip() or continuation[86:].strip()):
                    break
                evidence_rows.append(continuation)

            rows.setdefault((section, label), []).append(
                Evidence(page=page, section=section, label=label, rows=evidence_rows)
            )

    if not seen_sections:
        raise ValueError("No ER15 technical sections found in the PDF")

    fields = {}
    for section, (group, properties) in FIELDS.items():
        for key, (label, unit) in properties.items():
            matches = rows.get((section, label), [])
            if len(matches) == 1:
                result = normalize(matches[0], unit)
            elif matches:
                result = Withheld(status="flagged", reason="ambiguous", evidence=matches)
            else:
                result = Withheld(status="missing", reason=f"Missing {section} / {label}", evidence=[])
            fields[f"{group}.{key}"] = result

    counts = dict.fromkeys(("accepted", "flagged", "missing"), 0)
    counts.update(Counter(record.status for record in fields.values()))
    return Extraction(source=source, sha256=digest, article_number=ARTICLE, counts=counts, fields=fields)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract the ER15 product specifications to JSON.")
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        pdf = args.pdf.read_bytes()
        layout = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
            input=pdf, capture_output=True, check=True,
        ).stdout.decode("utf-8")
        result = extract(layout, args.pdf.name, hashlib.sha256(pdf).hexdigest())
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"PDF extraction failed: {error.stderr.decode(errors='replace')}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"{result.source} (article {result.article_number}): "
        f"{result.counts['accepted']} accepted, {result.counts['flagged']} flagged, "
        f"{result.counts['missing']} missing",
        file=sys.stderr,
    )
    for key, record in result.fields.items():
        if isinstance(record, Withheld):
            reason = record.reason.replace("_", " ")
            print(f"{record.status.capitalize()}: {key} ({reason})", file=sys.stderr)
    print(result.model_dump_json(indent=2, exclude_none=True))


if __name__ == "__main__":
    main()
