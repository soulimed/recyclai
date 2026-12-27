# BOM Data Format — Phase 3

## Supported files

| Format | Extension | Notes |
|---|---|---|
| Excel | `.xlsx` | First sheet, header row required |
| CSV | `.csv` | UTF-8 (BOM ok) or Latin-1; delimiter sniffed |

Unsupported formats are rejected (not silently ignored).

## Auto-detected columns

| Field | Accepted header aliases |
|---|---|
| Part number | Part Number, MPN, Reference, Component, Manufacturer Part Number, PN, … |
| Manufacturer | Manufacturer, Vendor, Brand, Supplier, Mfr, Mfg |
| Quantity | Quantity, Qty, Count, Number |
| Description | Description, Component Description, Item Description, Desc |
| Reference designator | Reference Designator(s), Designator(s), RefDes, Ref |

When multiple headers match the same field, detection is **ambiguous** — supply manual `column_mapping`.

## Manual mapping (API)

JSON form field `column_mapping`:

```json
{
  "part_number": "MPN",
  "manufacturer": "Vendor",
  "quantity": "Qty",
  "description": "Item Description",
  "reference_designators": "RefDes"
}
```

Unset keys fall back to auto-detection.

## Validation (rows never silently dropped)

| Condition | Status |
|---|---|
| Empty row | `invalid` |
| Missing part number | `invalid` |
| Invalid / negative quantity | `invalid` |
| Missing manufacturer | `warning` (kept) |
| Duplicate manufacturer+part | `duplicate` (kept; reported) |

## Synthetic test fixture

`backend/tests/fixtures/synthetic_bom.csv` — labelled synthetic data for automated tests only.
