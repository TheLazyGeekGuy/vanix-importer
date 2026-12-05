# Publication plan

Whole-bank cleanup: add a pure exact-bank grouping operation, rewrite only generated
catalogues/outputs, audit collection alias mappings, and reuse native validation and
backed-up activation. Add --clean-banks to the existing CLI and preserve the enabled
cleanup policy in library state. Test equal banks, context/order/multiplicity variants,
preferences, live-edit guards and reimport behavior before applying to the real library.

1. Isolate reviewed runtime modules from operational data and earlier Git history.
2. Write neutral English usage, format, identity, privacy and development guidance.
3. Adapt synthetic tests and add tracked-content/privacy gates.
4. Run tests/build, inspect artifacts and create a neutral-author initial commit.
5. Create a private staging repository and verify the exact remote commit/tree.
6. Keep local library analysis and owner-specific tracking outside this repository.
