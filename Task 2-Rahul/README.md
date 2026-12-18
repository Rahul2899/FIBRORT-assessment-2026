# Task 2 — Map ER15 specifications

This fallback populates the supplied AAS template from the 33 accepted fields in Task 1. It matches each input by section and property name and writes values and available units into the existing Technical Data submodel.

```sh
python3 'Task 2-Rahul/map_aas.py' Fibro_4-815-911-0155.json 'Task 1-Rahul/er15_specifications.json' > 'Task 2-Rahul/er15_aas.json'
```

The centring ring is stored as text to preserve the PDF's `Ø 170 k6` fit designation. The source does not print a unit for gearbox output speed, so the mapper leaves it unspecified. The completed AAS JSON is the input to Task 3.
