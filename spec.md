# Source-only publication specification

## AN200 scene overlay correction

Apply the AN200 overlay controls to their named AN1x scene fields, using the
documented zero-based byte addresses rather than a shifted block. VCO balance
attenuates only VCO2 below center and VCO1 above center; center retains both
original levels. Ring modulation, unrelated controls and source bytes must not
change. The linear balance taper remains an explicit approximation, not a
measured hardware law. Regression coverage must include every mapped field,
both balance extremes/center/intermediate values and packaged conversion.
Keep public source, tests, commit messages and release content independent of
unrelated private projects or internal tracker references.

## Explicit whole-bank cleanup

The cleanup command merges only banks with equal multisets of complete conservative
sound identities, verified by the independent comparator too. Keep one original
bank name, exact retained preset documents and all retired metadata in the archive
and catalogue. Remap preset and bank references in preferences. Snapshot guards
must reject every intervening active-file change. Preserve same-name variants and
partial bank overlaps. Record collection aliases so future imports do not recreate
identical retired banks; changed banks must remain variants. No preset data enters Git.

Ship a portable importer with original bank names, native English categories,
conservative within-bank deduplication and audited installation. Keep conversion
validity separate from hardware/audio fidelity.

All source identifiers, prose, documentation and examples are English, except
deliberate Unicode test data. Sources and destinations are user parameters.
No real preset/bank files, vendor application/bundle, personal paths, operational
reports or identifying Git-author metadata may enter the published history.

Acceptance: synthetic tests pass; tracked-content checks pass; isolated source and
packaged execution pass; clean local commit equals the staged forge's remote
commit; public hosting and licensing remain separate actions.
