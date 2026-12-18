# Configuration reference

`levelupdiag.config.json` is the committed MediKristal profile. `levelupdiag.config.local.json` may override it recursively.

Core execution keys keep their LevelUpDiag meaning: parallelism, timeouts, output limits, target mutation/network policy, scanning bounds, validators, security patterns and redaction.

Validator declarations may additionally contain an `env` object. Environment entries are merged into the child process environment; this profile uses it to set `PYTHONDONTWRITEBYTECODE=1` for pytest.

The `medikristal` object pins the target profile:

- `expected_project_name` / `expected_version`;
- expected operation/schema/example/chapter/requirement/test counts;
- minimum re-measured global coverage;
- allowed states for external capabilities that must not fabricate availability.

These values are release-profile expectations, not universal LevelUpDiag constants. Update them only with an intentional MediKristal contract/version change.

## 2.2 target pinning

`expected_version` identifies the application package. `expected_v1_contract_version` identifies the preserved v1 OpenAPI contract and defaults to the package version if unset. `require_unified_episode` enables the 2.2 asset, layout and MK35 checks. The [2.2 profile](MEDIKRISTAL_2_2_PROFILE.md) describes the campaign behavior and the explicit legacy override.


## 2.9 profile

See [MEDIKRISTAL_2_9_PROFILE](MEDIKRISTAL_2_9_PROFILE.md). `require_studio`, `expected_episode_version`, `expected_intake_version`, `corpus_bridge_root` (relative to target), `expected_bridge_index_sha256`, and `expected_bridge_counts` are the new pinned profile keys.
