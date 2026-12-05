# VANIX Importer

Batch-convert supported Yamaha AN1x-family libraries into VANIX voice presets,
keep original bank names, assign native English categories and consolidate
duplicate sounds within each bank.

The repository contains **source code, documentation and synthetic tests only**.
Bring your own libraries. No presets, factory banks, vendor application, vendor
JavaScript bundle or user-library data are included.

## Requirements

- Python 3.10 or later; standard library only.
- macOS, Windows or Linux for the importer. Execution has been checked on macOS;
  Windows/Linux path and process handling have automated tests, but real-machine
  qualification remains open.
- Optional: Node.js and the JavaScript bundle from your own VANIX installation
  for additional native validation. Python-only validation works without either.

This describes the importer's portability, not VANIX availability on every OS.
The importer is an independent utility, not an official Yamaha or VANIX product.

## Quick start

Export and validate without installing anything:

```sh
python3 import_library.py --source "./banks" --output "./export-001" --prepare-only
```

To install, close VANIX and all hosts using it, then specify its **User Library**
folder, not the `Presets` subfolder:

```sh
python3 import_library.py --source "./banks" --library "/path/to/VANIX/User Library"
```

On Windows:

```powershell
py -3 import_library.py --source "D:\Banks" --library "C:\path\to\VANIX\User Library"
```

Repeat `--source` to process several files or folders in one run. ZIP files are
examined recursively. Unsupported files and conversion warnings are inventoried.
If the destination is omitted, only one unambiguous **existing** VANIX library is
auto-detected; otherwise specify `--library` explicitly.

## Configuration

Copy [examples/import.example.json](examples/import.example.json), edit its paths,
then run:

```sh
python3 import_library.py --config "./my-import.json"
```

Relative configuration paths resolve beside the configuration file. Command-line
options override configuration values. See [all options and paths](docs/usage.md).

## Banks, categories and duplicates

- Original collection names and IDs remain bank names. Names such as `Bass & Lead`
  or `Pads` can already be present in source libraries.
- Native VANIX category identifiers go in `metadata.categories`; their English
  labels go in `metadata.tags`. Classification does not rename banks.
- Equal sounds are consolidated **within each bank**. A sound shared by different
  banks remains in each collection. Use `--clean-banks` to explicitly merge whole
  banks with equal complete sound inventories. Matching names alone are not evidence
  of matching sounds. Once enabled by cleanup, later imports also consolidate complete
  identical banks; changed banks and partial overlaps remain separate.
- SHA-256 selects comparison buckets; actual canonical bytes must match before
  a merge. Synthesis parameters, patterns, system context, message order and unknown
  fields are retained. A separately implemented comparator checks every group.

The comparison ignores only explicitly documented descriptive fields and MIDI
device/voice-location bookkeeping. It does not measure audio similarity.
See [identity and bank behavior](docs/deduplication.md).

To clean an existing library without importing new sources:

```sh
python3 import_library.py --clean-banks --library "/path/to/VANIX/User Library"
```

Cleanup keeps one original bank name and the exact retained preset documents.
Retired names and metadata remain in the catalogue and backup. Preset and bank
references in favorites, recents and ordering lists are remapped.

## Supported inputs and fidelity

The decoders recognize supported AN1xEdit `.an1`, `.lib` and `.anp` layouts,
AN1x SysEx, SysEx carried in standard MIDI files, supported AN200/PLG-AN
`.an2`/`.ans` layouts, selected legacy bank containers, native voice `.vanixpreset`
documents and ZIP archives. A familiar extension is not a guarantee of support.

AN200/PLG conversions are adaptations: some oscillator, FM, Free EG, modulation,
gate-time and effect features have no exact AN1x equivalent. Warnings are retained
in preset comments and reports. Valid files do not establish hardware/audio
equivalence. Incomplete voices and corrupt data are reported, not invented.
See [formats and limitations](docs/formats.md).

## Validation and backups

Every run keeps conversion reports, exports, source hashes and an independent
comparison audit. Portable validation checks the supported voice-document schema,
checksums, IDs, text and synthesis payloads. Optional native validation runs the
validator from the user's installed vendor bundle; that bundle is not distributed.
The report distinguishes portable and native validation.

Before installation, existing presets, indexes and preferences are archived outside
the scanned preset folder. Compatible IDs, user notes, favorites and recents are
preserved. Changed sounds, revisions or user notes detected after preparation abort
installation. The process check detects the standalone application, not every host.
Read [installation and recovery](docs/usage.md#installation-and-recovery).

## Packaging and development

```sh
python3 build_importer.py
python3 -m unittest discover -s tests
```

The build produces a single `.pyz` and a portable ZIP with ordinary Python sources
and platform launchers. A `.pyz` is an archive of Python modules, executed by Python;
it is not a platform-specific binary. Generated artifacts are not tracked.
See [development and release checks](docs/development.md).

Local run reports can contain source paths and original metadata. Do not attach
them to a public issue without redacting them. See [privacy](docs/privacy.md).

## License

The importer is licensed under the [MIT License](LICENSE).
Vendor trademarks and user-supplied libraries retain their own
rights; this utility does not grant redistribution rights to presets.
