# /// script
# requires-python = ">=3.10"
# dependencies = ["basyx-python-sdk==2.2.0"]
# ///

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from basyx.aas import model
from basyx.aas.adapter import aasx
from basyx.aas.adapter.json import AASToJsonEncoder, read_aas_json_file


def package(source: Path, output: Path) -> None:
    store = read_aas_json_file(source, failsafe=False)
    shells = [item for item in store if isinstance(item, model.AssetAdministrationShell)]
    if len(shells) != 1:
        raise ValueError("Expected one shell in the AAS JSON")
    shell = shells[0]
    submodels = [ref.resolve(store) for ref in shell.submodel]
    if not any(submodel.id_short == "TechnicalData" for submodel in submodels):
        raise ValueError("The shell must reference the TechnicalData submodel")

    # Replace the output only after the package passes read-back verification.
    with TemporaryDirectory(dir=output.parent) as temp:
        candidate = Path(temp) / output.name
        with aasx.AASXWriter(candidate) as writer:
            writer.write_aas([shell.id], store, aasx.DictSupplementaryFileContainer(), write_json=True)

        restored = model.DictIdentifiableStore()
        with aasx.AASXReader(candidate) as reader:
            reader.read_into(restored, aasx.DictSupplementaryFileContainer())
        restored_shell = restored.get(shell.id)
        restored_submodels = [ref.resolve(restored) for ref in restored_shell.submodel]
        if {item.id for item in restored_submodels} != {item.id for item in submodels}:
            raise ValueError("AASX submodel references did not survive packaging")
        for original in [shell, *submodels]:
            before = json.dumps(original, cls=AASToJsonEncoder, sort_keys=True)
            after = json.dumps(restored.get(original.id), cls=AASToJsonEncoder, sort_keys=True)
            if before != after:
                raise ValueError(f"AAS object changed during packaging: {original.id}")
        candidate.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Package the completed ER15 AAS JSON.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".aasx" or args.source.resolve() == args.output.resolve():
            raise ValueError("Choose a separate .aasx output file")
        package(args.source, args.output)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    print(f"Verified AASX: {args.output}")
