# Roboflow pcb-board-component v2 — acquisition checklist

**Status:** PAUSED (re-checked 2026-12-19) — no local ZIP and no `ROBOFLOW_API_KEY` in this environment.  
**Do not paste API keys into chat.** Set the key only in your local shell or `.env` (gitignored).  
**Report:** `qa-reports/phase8c/ACQUISITION-VALIDATION-REPORT.md`

## Authorized source (do not substitute)

| Field | Value |
|---|---|
| Workspace / project | `pcbboard` / `pcb-board-component` |
| Version | **2** (2024-04-17) |
| URL | https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2 |
| Published license (Universe) | **CC BY 4.0** — re-check on the page before download; the CLI flag alone does **not** prove the license |
| Attribution | Cite `pcbboard` / Roboflow Universe as required by CC BY |
| Export format | **YOLOv8** (TXT + YAML) |

## Pre-flight (already checked here)

- [x] No matching ZIP under the project or `Downloads`
- [x] `ROBOFLOW_API_KEY` absent from process environment
- [x] No `ROBOFLOW_API_KEY=` entry in project `.env`
- [x] `data/vision` empty of labelled train/val/test pairs (layout + templates only)
- [x] Import script present: `scripts/phase8c_import_roboflow_pcbboard.py`

## Option A — Manual ZIP (no key in chat)

1. Open the dataset URL above while logged into Roboflow.
2. Confirm the page still shows **License: CC BY 4.0** for version **2**.
3. Download → choose **YOLOv8** → save the zip locally (example name: `pcb-board-component.v2i.yolov8.zip`).
4. Tell the agent only the **full path** to that zip (not credentials), e.g.  
   `C:\Users\<you>\Downloads\pcb-board-component.v2i.yolov8.zip`
5. Agent will run (you can also run it yourself):

```powershell
cd "C:\Users\MohamedSouli\OneDrive - Regnology Germany GmbH\Desktop\PDS project"
.\backend\.venv\Scripts\python.exe scripts\phase8c_import_roboflow_pcbboard.py `
  --i-reviewed-cc-by-4.0 `
  --zip "PATH\TO\your-yolov8.zip" `
  --clear-dest
.\backend\.venv\Scripts\python.exe scripts\phase8c_dataset_quality.py
.\backend\.venv\Scripts\python.exe scripts\phase8c_training_readiness.py
```

## Option B — Local API key (never paste into chat)

In **your** PowerShell (same machine), set the key then ask the agent to continue with `--download`:

```powershell
$env:ROBOFLOW_API_KEY = "<set locally — do not send this to chat>"
.\backend\.venv\Scripts\pip.exe install roboflow
.\backend\.venv\Scripts\python.exe scripts\phase8c_import_roboflow_pcbboard.py `
  --i-reviewed-cc-by-4.0 `
  --download `
  --clear-dest
```

Optional: add `ROBOFLOW_API_KEY=...` to gitignored `.env` and restart the terminal so the agent shell inherits it — still never paste the value into chat.

## After import — validation expected

- `data/vision/PROVENANCE.json` (source URL, CC-BY-4.0, attribution, class remap)
- `data/vision/boards.json` (board ids from Roboflow stem before `.rf.`)
- `data/vision/IMPORT_LEDGER.json`
- Quality gates report under `qa-reports/phase8c/`
- Training remains **BLOCKED** until gates pass (and ultralytics/weights if required)

## License honesty

`--i-reviewed-cc-by-4.0` is an **operator attestation**, not a legal proof. Always re-verify the license badge on the Universe page at download time and keep attribution.
