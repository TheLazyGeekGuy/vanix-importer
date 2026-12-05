# Development and release checks

## Run

```sh
python3 import_library.py --help
python3 build_importer.py
python3 -m unittest discover -s tests
```

Run commands from the repository root. Tests generate synthetic documents in
temporary directories; no vendor or user preset fixtures are checked in.
Native-validator tests skip when the optional bundle/Node runtime is unavailable.
Build the package before tests that exercise the generated artifact.

## Layout

- `import_library.py`: end-to-end CLI and configuration.
- `convert_batch.py`, `legacy_formats.py`: input conversion.
- `organize_presets.py`, `dedup_identity.py`, `dedup_audit.py`: bank-preserving
  organization, conservative identity and independent comparison.
- `bank_dedup.py`: explicit whole-bank consolidation, independently checked and
  guarded against live edits, with preset/bank preference remapping.
- `portable_validation.py`, `validate_native.cjs`: Python-only checks and optional
  installed-vendor validation adapter.
- `platform_paths.py`, `library_paths.py`: portable data locations and state.
- `distribution/`, `build_importer.py`: portable launchers, instructions and packaging.
- `examples/`, `tests/`: neutral configuration and generated synthetic cases.

## Release checklist

1. Run the tests and publication-content checks.
2. Verify no real presets, binaries, histories, reports or personal paths are tracked.
3. Build the artifacts and inspect their contents and hashes.
4. Check ordinary source and copied `.pyz` operation outside the checkout.
5. Record the exact commit/artifact hashes and actual platform coverage externally.
6. Include the MIT license; keep rights to user-supplied libraries separate.

Real Windows/Linux execution is an open qualification gate. Their path/process
logic is tested separately from actual operating-system execution. Application
startup, DAW behavior and audio fidelity require their own checks.
