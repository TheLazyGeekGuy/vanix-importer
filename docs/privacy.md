# Privacy and publication boundaries

## Repository contents

Publish only the allowlisted source, English documentation/examples and synthetic
tests. Do not add presets, banks, application bundles, proprietary vendor assets,
user-library indexes/preferences, source archives or local run reports.
Generated `.pyz`/ZIP artifacts are build outputs, not tracked input data.

There is no network upload, telemetry or preset download in the importer. All
conversion and optional vendor validation runs locally. Optional native validation
uses the bundle supplied by the user; that code is not redistributed.

## Local reports

Runtime reports intentionally record source paths, aliases and metadata to make
imports auditable and recoverable. Those reports are not anonymized. Do not commit
them or share them publicly without reviewing and redacting them. Likewise, keep
local configuration with personal paths outside the source repository.

## Git and release checks

The repository's commit author uses a neutral project identity. Hosting services
still associate repository ownership and pushes with their account; anonymous
file contents do not make a hosting account anonymous.

Before a public mirror, run the publication tests, review tracked files and
history, and inspect archive entries. Never copy an operational workspace or its
Git history wholesale. Use a license expressly selected by the owner; do not
assume a license for user-supplied libraries.
