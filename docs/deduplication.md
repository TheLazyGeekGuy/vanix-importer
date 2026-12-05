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

## Scope and known limitation

Deduplication is scoped to the original collection ID. Equal sounds in the same
bank consolidate; equal sounds across different banks remain separately accessible.
Whole duplicate banks with distinct original collection IDs are currently kept.
This preserves memberships and names but can leave duplicate library entries.
Collection consolidation requires a separate explicit migration with alias and
preference remapping; it is not implemented by the current import command.

Different context blocks or their ordering remain conservative variants even if
the raw voice parameters happen to match. Do not remove such variants based only
on a label, a voice-only digest or an unverified expectation of audio similarity.
