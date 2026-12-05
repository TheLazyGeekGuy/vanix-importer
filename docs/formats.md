# Formats and conversion limits

This is a voice-library converter for the AN1x synthesis family, not a universal
converter for every synthesizer preset format.

| Input | Treatment |
| --- | --- |
| AN1xEdit `1.00b` / selected `0.93` layouts | Decode recognized 32/128-voice layouts and supported compact/extended scenes. |
| AN1x SysEx | Validate Yamaha block framing, sizes and checksums; require complete voices. |
| Standard MIDI | Extract SysEx; MIDI notes/controllers alone are not voice presets. |
| AN200 / PLG-AN containers | Adapt supported common-engine voices and associated context; retain feature warnings. |
| Legacy `.lib`, `.anp`, `.b01`, `.b02`, `.s2p` inputs | Inspect contents; decode only recognized layouts/messages. |
| `.vanixpreset` | Accept supported native voice documents; merge with existing library without changing the sound. |
| ZIP | Extract safely into run staging, process recursively, record damaged archive entries. |
| Other formats | Inventory unsupported extensions; do not guess missing parameters. |

Only recognized content is decoded. The extension alone does not establish a
match. Some editor state, host documents and libraries for unrelated instruments
are intentionally unsupported. Native bank documents and unsupported extended
macro/fine/polyphony/LFO fields are rejected by the current validation path.

## Adaptations

AN200 and PLG-AN features can differ from AN1x. The current mappings include common
voice parameters, scenes, supported Free EG data and sequencer information.
Depending on the source, warnings can cover multisaw/oscillator forms, unavailable
FM algorithms, modulation or LFO routing, effect differences, PLG-only destinations
and gate-time clipping. Extended editor scenes can also require adaptation.

Conversion warnings are written into the output's comments and source report.
An accepted file means structural compatibility under the chosen validation;
it does not mean measured or listening-confirmed equivalence to the hardware.
No audio comparison is performed by this importer.

## AN200 scene overlay correction

Scene overlay destinations follow the named controls in Yamaha's
[AN200 MIDI tables 1-10/1-11](https://data.yamaha.com/files/download/other_assets/0/320970/AN200E.pdf)
and [AN1x Data List scene table 1-4](https://data.yamaha.com/files/download/other_assets/5/317965/AN1XE2.PDF).
Filter envelope, noise, filter type/cutoff/resonance and filter-envelope depth
now use their documented offsets; earlier exports could write adjacent controls.
VCO balance adjusts only VCO1/VCO2, preserving ring modulation. Raw 0 selects
VCO1, 64 retains both original levels and 127 selects VCO2. Intermediate balance
uses provisional linear attenuation, with a conversion warning for noncentral
values; this is not a measured hardware response.

The fix affects new conversions. Existing installed presets are not rewritten;
reconverting original AN200 sources is a separate operation. Other documented
AN200/PLG adaptation limits remain.
