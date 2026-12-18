# Task 4 — Run the ER15 pipeline by hand

BaSyx loads the AASX and serves the shell and Technical Data through its API. Run the steps below from the repository root on the Task 4 branch. You need Docker Desktop, `uv`, Python, and Poppler's `pdftotext`.

## 1. Extract the specifications

```sh
run_dir=$(mktemp -d)
uv run 'Task 1-Rahul/extract_er15.py' data/product_technical_data_ER15.pdf > "$run_dir/specifications.json"
```

Expect **33 accepted, 0 flagged, 0 missing**. Open the JSON and find `table_top.diameter`. It has value `410`, unit `mm`, and the original PDF row.

## 2. Fill the AAS template

```sh
mkdir -p "$run_dir/Task 1-Rahul" "$run_dir/task2-AAS"
cp "$run_dir/specifications.json" "$run_dir/Task 1-Rahul/er15_specifications.json"
cp Fibro_4-815-911-0155.json "$run_dir/"
cp task2-AAS/AAS.py "$run_dir/task2-AAS/"
python3 "$run_dir/task2-AAS/AAS.py"
```

Srinivas’s mapper writes `Fibro_4-815-911-0155_completed.json` in the temporary Task 2 directory. This is the FIBRO shell and Technical Data submodel populated from the extracted values.

## 3. Create and reopen the package

```sh
uv run 'Task 3-Rahul/package_aas.py' "$run_dir/task2-AAS/Fibro_4-815-911-0155_completed.json" "$run_dir/er15.aasx"
```

Expect **Verified AASX**. The converter reads the package back and checks the shell and referenced submodel contents.

## 4. Start BaSyx, upload, and retrieve

```sh
docker compose -f 'Task 4/compose.yaml' up -d
curl -fsS http://127.0.0.1:8090/health
```

Wait until the health endpoint returns `{"status":"UP"}`, then upload the package from step 3.

```sh
curl -fsS -F "file=@$run_dir/er15.aasx;type=application/aasx+json" http://127.0.0.1:8090/upload
python3 'Task 4/verify.py'
```

Expect **Verified live shell Fibro_4-815-911-0155, TechnicalData, tabletop diameter 410 mm**. The [local Swagger UI](http://127.0.0.1:8090/swagger) also lets you inspect the API. The Compose setup follows the [BaSyx local setup guide](https://wiki.basyx.org/en/latest/content/user_documentation/basyx_components/go/aas_environment/setup.html).
