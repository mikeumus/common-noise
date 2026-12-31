/-
  Prints what each main theorem rests on.   lake env lean Audit.lean
  Every line should list only Lean's three standard axioms: propext, Classical.choice, Quot.sound
  (or fewer). A gap in a proof would show up here as `sorryAx`.
-/
import LeanExperiments
open NoiseRng

#print axioms vonNeumann_fair
#print axioms extractor_stream
#print axioms outCond_is_fair_bits
#print axioms vonNeumann_fails_on_related_bits
#print axioms leftover_hash
#print axioms matrix_universal
#print axioms related_bits_hash
#print axioms window_universal
#print axioms related_bits_short_key
#print axioms key_reuse
#print axioms related_bits_key_reuse
#print axioms two_sources_short_key
#print axioms broken_second_source
#print axioms two_sources_key_reuse
#print axioms copycat_xor
#print axioms copycat_hash
