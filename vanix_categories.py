"""Native VANIX category identifiers and English labels (shipped La/Ra tables)."""
NATIVE_CATEGORIES={
 'ambient':'Ambient','arps':'Arps','basses':'Bass','bells':'Bells','brass':'Brass',
 'chords':'Chords','chromatic-percussion':'Chromatic','combination':'Combination',
 'digital-waves':'Digital Waves','drums':'Drums','ensemble':'Ensemble','ethnic':'Ethnic',
 'guitar':'Guitar','keys':'Keys','leads':'Lead','material-wave':'Material wave',
 'mpe':'MPE','organs':'Organ','pads':'Pad','percussion':'Percussion','piano':'Piano',
 'pipe':'Pipe','plucks':'Plucks','poly':'Poly','reed':'Reed','rhythms':'Sequence',
 'soundfx':'Sound FX','splits-layers':'Splits & Layers','strings':'Strings',
 'synth-comp':'Synth comp','synth-fx':'Synth FX','templates':'Templates',
 'tuned-percussion':'Tuned Percussion','vocal':'Vocal'}
FAMILIES={key:(label.replace(' & ',' and ').replace(' ','_'),label)
          for key,label in NATIVE_CATEGORIES.items()}
