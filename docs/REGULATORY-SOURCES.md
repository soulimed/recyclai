# Regulatory sources

## Primary

| Source | Role |
|---|---|
| [Regulation (EU) 2024/1252](https://eur-lex.europa.eu/eli/reg/2024/1252/oj) | Critical Raw Materials Act |
| Annex I Section 1 | Strategic Raw Materials (17) |
| Annex II Section 1 | Critical Raw Materials (34) |
| [EUR-Lex CELEX 32024R1252](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1252) | Official consolidated HTML/text |
| [RMIS](https://rmis.jrc.ec.europa.eu/) | Commission Raw Materials Information System |

Retrieval date recorded in seed dataset: **2026-12-18**.

## Seed dataset policy

- Only annex-listed CRM/SRM entries (plus named REE for magnets and individual PGMs for traceability).
- Precious category is a RECYCLAI academic reference layer; gold/silver are **not** claimed as EU CRM/SRM.
- Grade notes (battery grade, metallurgy grade) stored in classification notes when Annex I is more specific than Annex II naming.

## Update policy

When the Commission updates annexes (review by 24 May 2027 and every three years):

1. Add a new `RegulatoryVersion` row.
2. Close previous classifications with `effective_until`.
3. Insert new active classifications.
4. Never silently mutate historical rows.
