# PCB Dataset Quality Gates — Phase 8C

## Command

```bash
python scripts/phase8c_dataset_quality.py
```

Exit code `2` means **BLOCKED**. Reports: `qa-reports/phase8c/dataset-quality-latest.*`

## Default minimum requirements

| Gate | Default |
|---|---|
| Paired image/label samples | ≥ 50 |
| Unique physical boards (`boards.json`) | ≥ 5 |
| Annotated boxes | ≥ 100 |
| Classes with ≥1 box | ≥ 3 |
| `PROVENANCE.json` present | required |
| Board metadata present | required |
| No board leakage across splits | required |
| Annotation integrity | required |
| Exact duplicate image groups | 0 |
| Train and test non-empty | required |

## Metrics reported

- Genuine paired PCB images  
- Unique boards  
- Annotated component boxes  
- Class distribution  
- Invalid annotation issues  
- Duplicate / near-duplicate groups  
- Board-level split distribution  
- Missing provenance  

## Rules

- Do **not** fabricate annotations to pass gates.  
- Synthetic fixtures are **out of scope** for these gates (`data/vision` only).  
- Training with `RECYCLAI_REQUIRE_DATASET_GATES=1` (default) refuses to start when blocked.

## Roboflow pcb-board-component v2

Authorized source: https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2 (CC BY 4.0).

```powershell
.\backend\.venv\Scripts\python.exe scripts\phase8c_import_roboflow_pcbboard.py --i-reviewed-cc-by-4.0 --zip PATH\to\yolov8.zip --clear-dest
# or --download with $env:ROBOFLOW_API_KEY set
```

After import, re-run quality gates. If **board_split_no_leakage** fails, Roboflow’s published split put the same inferred board id in more than one partition — do not train until splits are rebuilt board-aware.
