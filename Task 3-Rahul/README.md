# Task 3 — Package the completed AAS

Run from the repository root. The input is the completed AAS JSON produced by Srinivas’s Task 2 mapper.

```sh
uv run 'Task 3-Rahul/package_aas.py' task2-AAS/Fibro_4-815-911-0155_completed.json 'Task 3-Rahul/er15.aasx'
```

The converter uses Eclipse BaSyx Python SDK 2.2.0. It reopens the package and verifies that the shell, referenced submodels, and their serialized contents survived the conversion. The AASX is the input to Task 4.
