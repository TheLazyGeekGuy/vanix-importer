# Usage and configuration

Run `python3 import_library.py --help`. On Windows, use `py -3` instead of `python3`.
The packaged `.pyz` accepts exactly the same arguments.

| Option | Meaning |
| --- | --- |
| `--source PATH` | Source file or directory; repeat for multiple sources. Required unless a config supplies sources. |
| `--library PATH` | Destination User Library directory. Omit only when unique existing-library discovery is appropriate. |
| `--output PATH` | Fresh run directory for staging, reports and exports. Must not overlap sources or destination. |
| `--config FILE` | JSON settings, with relative paths resolved beside this file. CLI values take precedence. |
| `--clean-banks` | Consolidate complete identical banks in the target without importing sources; cannot be combined with source arguments. |
| `--prepare-only` | Convert, deduplicate, audit and validate; do not install. |
| `--resume RUN_DIRECTORY` | Install a prepared run for its saved destination. |
| `--validation auto` | Portable validation; also native validation when Node and a bundle are available. Default. |
| `--validation portable` | Python-only conservative voice-preset validation. |
| `--validation native` | Require portable checks and the optional native vendor validation. |
| `--validator-bundle FILE` | JavaScript bundle from the user's own VANIX installation. |
| `--node EXECUTABLE` | Optional Node.js executable/path. |
| `--process-check off` | Disable standalone detection only for a separate offline destination unused by any application. |

## JSON example

```json
{
  "sources": ["./banks", "./more-banks.zip"],
  "library": "./VANIX User Library",
  "validation": "auto"
}
```

The relative destination above is an example, not a vendor install location.
Replace it with the actual User Library to install into VANIX. Windows JSON paths
can use forward slashes (`D:/Banks`) or escaped backslashes (`D:\\Banks`).
Accepted keys: `sources`, `library`, `output`, `validation`, `validator_bundle`, `node`.
Use a new output directory each time or omit it for a timestamped default.

## User directories

| OS | Default run-data parent |
| --- | --- |
| macOS | `~/Library/Application Support/vanix-importer` |
| Windows | `%LOCALAPPDATA%/vanix-importer` |
| Linux | `$XDG_DATA_HOME/vanix-importer`, falling back to `~/.local/share/vanix-importer` |

Library discovery checks existing candidate locations only. Windows/Linux candidate
locations are heuristics, not vendor-certified locations. Explicit paths take
precedence. Environment overrides: `VANIX_LIBRARY`, `VANIX_IMPORTER_HOME`,
`VANIX_VALIDATOR_BUNDLE`, `VANIX_NODE`.

## Installation and recovery

1. Close VANIX and any host using it.
2. Run the import or prepare it first using `--prepare-only --library PATH`.
3. If prepared separately, install with `--resume RUN_DIRECTORY` after quitting.
4. Inspect the printed report and the original bank names in VANIX.

A prepared run is bound to its destination. On another computer, import its
exported `library/` directory as a new source instead of resuming saved absolute
paths. Source, output and destination trees must be separate.

The installation archives the previous `Presets` directory and the existing index
and preference files in a sibling `Library Archives/before-import-*` directory.
The archive path is recorded in `import-report.json`. Keep it for rollback.
To restore manually, close VANIX and its hosts, preserve the current files, then
restore the archived preset directory together with its matching index/preference
files. No automatic archive deletion is performed.

## Reports

- `import-report.json`: counts, destination, validation and activation results.
- `converted-*/report.json`: raw-source conversions, skips and limitations.
- `library/catalogue.jsonl`: alias groups, source hashes and provenance.
- `library/catalogue.csv`: a readable index.
- `library/independent-audit.json`: direct source/representative comparison.
- `library/validation-gates.json`: validation level and accepted export count.
- `library/bank-merges.json`: original/retired bank names and reference mappings after cleanup.

Reports are local operational data and can reveal original paths or metadata.
