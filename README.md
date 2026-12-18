<!-- koa-multilingual-v6-20261129:begin -->
> **Référence de développement multilingue :** [Architecture multilingue du dépôt](docs/MULTILINGUE_ARCHITECTURE.md). Elle décrit le fonctionnement cible achevé et prévaut sur les anciennes orientations linguistiques. Les [adaptations et vérifications du code](docs/CODE_A_METTRE_A_JOUR_MULTILINGUE.md) sont suivies séparément. Les états de version, preuves historiques, verrous et contrats d’exécution propriétaires restent inchangés.
<!-- koa-multilingual-v6-20261129:end -->

# LevelUpDiag for MediKristal

**Version:** `1.3.0` | **Default target:** MediKristal `2.9.0` | **Runtime dependency:** Python `3.10+` standard library | **Default mode:** read-only diagnostics.

This standalone diagnostic suite orchestrates MediKristal's own validators and provides additional independent checks for contracts, runtime behavior, migrations, packaging, provenance, reproducibility and delivery claims. It does **not** certify clinical validity or regulatory readiness; the exercised medical data and pathways are synthetic engineering fixtures.

## Windows application and target selection

Double-click `LevelUpDiag-MediKristal.pyw` or open `RUN_LEVELUPDIAG_UI.bat`. The GUI accepts an extracted checkout or a ZIP archive and offers `baseline`, `software`, `delivery`, `corpus`, `release` and `deep` campaigns, progress, findings and evidence browsing. The GUI prefers the installed MediKristal 2.9 directory when available, then the historical locations. Select the installed directory for real corpus receipt checks.

The Tkinter interface uses Python's standard library. ZIP extraction is temporary and validates traversal paths; evidence is copied to `levelupdiag_zip_runs/`.

## Command-line usage

```bash
python levelupdiag.py --target /path/to/MediKristal doctor
python levelupdiag.py --target /path/to/MediKristal run baseline
python levelupdiag.py --target /path/to/MediKristal run software
python levelupdiag.py --target /path/to/MediKristal run delivery
python levelupdiag.py --target /path/to/MediKristal run corpus
python levelupdiag.py --target /path/to/MediKristal run release
python run_medikristal_zip.py /path/to/MediKristal.zip release
```

Reports are stored in `.levelupdiag/runs/<run-id>/` for checkouts or under `levelupdiag_zip_runs/` for ZIP runs.

## Historical engineering observations

The earlier source/diagnostic pair passed the source-manifest and lock/SBOM checks, and 22 diagnostic self-tests pass. MediKristal synthetic tests pass (73/73), while its measured 87.24% global coverage is **below** the configured 90% release threshold. The supplied source snapshot has no wheel/signature receipt, so the full delivery/release gate is **not qualified**. See [the dated engineering report](SUITE_VALIDATION.md).

## MediKristal 2.9 profile

[Read the current 2.9 profile](docs/MEDIKRISTAL_2_9_PROFILE.md). The new `corpus` campaign verifies local receipt and digest consistency using MK45; release/deep also include it. It does not rerun imports.

## Historical MediKristal 2.2 profile

[Read the 2.2 profile](docs/MEDIKRISTAL_2_2_PROFILE.md) for the versions, isolation and expected evidence. Run **software** on the 2.2 ZIP or extracted directory to include **MK35**, the independent unified episode exercise. Install the target’s locked runtime and test dependencies in the interpreter launching the suite.

## Campaign boundaries

| Campaign | Additional checks |
| --- | --- |
| `baseline` | Diagnostic integrity, repo/contract identity and hygiene |
| `software` | Application tests, JavaScript syntax, FastAPI smoke, unified synthetic episode, migrations |
| `delivery` | Manifest, wheel, SBOM, provenance and deployment structure |
| `corpus` | Local corpus bridge receipt and digest verification (MK45) |
| `release` | Corpus receipts, regeneration in an isolated copy and current delivery-claims coherence |
| `deep` | Alias for `release` |

Dedicated MediKristal levels cover: identity/layout (MK10), contracts/traceability (MK20), API smoke (MK30), unified episode (MK35), migration cycles (MK40), corpus bridge evidence (MK45), packaging/provenance (MK50), regeneration (MK60), delivery claims (MK70) and static deployment configuration (MK80).

## Final-system interoperability

[Engineering qualification boundary (FC-18 and FC-20)](docs/FINAL_SYSTEM_VALIDATION_BOUNDARY.md) documents the two-sided source-lock, source-manifest and runtime-capability checks. Clinical and regulatory approval remain outside the diagnostic tool.

## Verdict and safety

`PASS`, `WARN`, `FAIL`, `SKIP`, `BLOCKED`, `PARTIAL`, `ERROR`, `INFRA_ERROR` and `CONFIG_ERROR` retain their distinct meanings. Missing required evidence must never be promoted to success.

No network calls or dependency installation occur by default, and the target checkout is not intentionally modified. Python runs disable bytecode/cache writes, migrations use disposable SQLite files, and generators execute on temporary copies. Docker is not implicitly launched by a static deployment check.

**Out of scope:** live multi-process PostgreSQL qualification, a real Docker deployment, exhaustive security testing, partner FHIR/Kristal qualification, load testing, clinical validation and medical regulatory approval.
