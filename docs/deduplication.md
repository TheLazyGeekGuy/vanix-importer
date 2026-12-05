# Banks, categories and identity

## Bank identity

Original collection IDs and names are retained. Sources containing individual
voices are grouped into stable logical source collections. Native categories
remain metadata; they do not become new collection names.

A descriptive name such as `Bass & Lead` may be an actual source-library title.
Two equal names may also represent different files, containers or context blocks.
The importer does not infer a duplicate from the name.

## Sound comparison

The conservative identity includes synthesis parameters, complete pattern/system
context, MIDI frame order and repetitions, and unknown fields. Unknown extensions
disable ordinary MIDI normalization and keep a literal sound representation.

Explicitly descriptive names, authors, comments, categories, tags and timestamps
are excluded from sound identity, as are documented collection/origin identifiers,
voice-name/category bytes and MIDI device/voice-location bookkeeping. Source
metadata and all aliases remain recorded separately in the catalogue.

SHA-256 selects a bucket. Actual canonical bytes must then match, so a matching
digest alone cannot authorize a merge. A second implementation, with its own
raw-byte parser and direct structural comparison, checks every source against its
exported representative. These are separate code paths, not an external audit or
an audio-equivalence test.

## Scope and explicit whole-bank cleanup

Deduplication is scoped to the original collection ID. Equal sounds in the same
bank consolidate; equal sounds across different banks remain separately accessible.
Whole duplicate banks with distinct original collection IDs remain separate unless
the user enables cleanup:

```sh
python3 import_library.py --clean-banks --library "/path/to/VANIX/User Library"
```

Cleanup compares complete multisets of exported conservative sound identities and
checks the same equivalence with the independent comparator. One original name is
kept, preferring descriptive names over numeric labels, then using favorite coverage
and stable tie-breaking. Names are never changed into category labels. Partial
overlaps, changed context/order and unknown-setting differences are not merged.

All retired documents remain in the pre-install archive. Their names/metadata and
bank aliases remain in the generated catalogue and `bank-merges.json`. Retained
preset documents keep their metadata and sound. Favorites, recents, start-page order
and bank order are remapped. Every active preset is guarded against intervening
changes, including copies about to be retired.

Cleanup enables the same complete-bank check on subsequent imports, preventing
identical full-bank reimports from recreating retired libraries. Historical alias
IDs alone never authorize merging a changed bank; full contents are compared again.

Different context blocks or their ordering remain conservative variants even if
the raw voice parameters happen to match. Do not remove such variants based only
on a label, a voice-only digest or an unverified expectation of audio similarity.
