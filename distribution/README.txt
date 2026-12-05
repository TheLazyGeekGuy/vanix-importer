VANIX Importer — portable Python distribution

LICENSE
MIT License; see LICENSE. User-supplied libraries retain their own rights.

REQUIREMENT
Python 3.10 or later. No Python packages, Node.js or VANIX installation are
required for portable conversion/export. Native validation is optional.
The .pyz is a ZIP containing Python modules, executed by Python; it is not
a platform-specific executable. You can instead run importer.py using src/.

QUICK START — export without changing an installed library
macOS / Linux:
  python3 vanix-importer.pyz --source "/path/to/banks" --output "./export-001" --prepare-only
Windows PowerShell / Command Prompt:
  py -3 vanix-importer.pyz --source "D:\Banks" --output ".\export-001" --prepare-only

INSTALL — close VANIX and all hosts using it first
macOS / Linux:
  python3 vanix-importer.pyz --source "/path/to/banks" --library "/path/to/VANIX/User Library"
Windows:
  py -3 vanix-importer.pyz --source "D:\Banks" --library "C:\path\to\VANIX\User Library"
Pass the User Library folder, not its Presets subfolder. Never use your source
folder as the destination. An existing User Library is preserved and backed up.
The source is mandatory. Repeat --source for several folders/files.
If --library is omitted, only an unambiguous EXISTING library is auto-detected.
Candidate Windows/Linux locations are heuristics, not vendor-certified paths;
specify the actual folder whenever detection fails. --prepare-only never installs.
To install a prepared run, include --library during preparation, then use
  python3 vanix-importer.pyz --resume "/path/to/run"
A prepared run is bound to its destination. On another computer, import its
exported library/ folder as a new --source instead of resuming old absolute paths.

CONFIGURATION
Copy config.example.json, edit its sources and library, then run:
  python3 vanix-importer.pyz --config "./my-import.json"
Windows: use py -3 instead of python3. Relative config paths resolve beside the
config file. CLI options override config values. JSON Windows paths use forward
slashes (D:/Banks) or escaped backslashes (D:\\Banks). No private paths are built in.
Keys: sources (array), library, output, validation, validator_bundle, node.
Use a NEW output folder each run, or omit output for automatic dated runs.

VALIDATION
--validation portable: standard-library voice-preset schema and data checks only.
--validation auto: portable checks, plus native validation when Node and a bundle
are found. This is the default. Reports distinguish the two checks explicitly.
--validation native: requires Node.js and the JavaScript bundle from YOUR own
VANIX installation. Supply:
  --validator-bundle "/path/to/vanix-XXXXX.js" --node "/path/to/node"
The vendor's JavaScript is NOT redistributed. Standard macOS installations can
be detected; elsewhere supply the bundle explicitly. Extended macro/fine/polyphony/
LFO settings unsupported by these validators are rejected, never silently skipped.
Portable validation is our conservative implementation, not vendor certification.

DATA AND SAFETY
Original bank names remain. Native English categories/tags are preset metadata.
Deduplication is within original banks; shared sounds remain in each bank.
To explicitly merge complete identical banks without importing sources:
  python3 vanix-importer.pyz --clean-banks --library "/path/to/VANIX/User Library"
One original name remains; retired documents and aliases are archived/catalogued.
References are remapped. Later imports retain this complete-bank cleanup policy.
Partial overlaps and changed banks remain variants, regardless of old alias IDs.
Sources, aliases, warnings, hashes, independent audit and exports are retained.
Existing notes/compatible identities and favorites/recents are preserved.
Before install, existing presets/indexes/preferences are archived under a sibling
Library Archives folder. Changed active sounds/notes abort installation.
The process check detects the standalone VANIX process, not every possible host.
--process-check off is only for a separate offline destination unused by any app.
No audio-equivalence claim is made for AN200/PLG adaptations. Damaged dumps and
unsupported host/instrument data are reported without inventing missing voices.

LOCATIONS AND ENVIRONMENT
Default run data: macOS ~/Library/Application Support/vanix-importer;
Windows %LOCALAPPDATA%/vanix-importer; Linux $XDG_DATA_HOME/vanix-importer
(fallback ~/.local/share/vanix-importer). --output overrides the run location.
Environment: VANIX_LIBRARY, VANIX_IMPORTER_HOME, VANIX_VALIDATOR_BUNDLE, VANIX_NODE.
--help lists all parameters. The launchers pass the same command-line arguments:
run-macos.command, run-linux.sh, run-windows.cmd.

PLATFORM COVERAGE
Executed on macOS, including isolated Python-only bundle installation and native
VANIX validation. Windows/Linux directory and process logic are unit-tested here;
execution on real Windows/Linux machines remains to be qualified. This statement
concerns the importer and does not claim that VANIX itself supports every OS.
