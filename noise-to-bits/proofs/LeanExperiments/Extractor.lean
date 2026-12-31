/-
  Von Neumann's extractor as a distribution.

  Take two independent bits with the same bias: each is `true` with
  probability `p`. The four pairs then have the product weights below.
  `vonNeumann` turns `01` into `false`, `10` into `true`, and drops the rest.
  When `0 < p < 1`, a bit that comes out is exactly fair.

  What this does not say. It covers one pair from one source. It assumes the
  two bits are independent and share one bias; it does not test that. It says
  nothing about how the output relates to any other node.
-/

import Init.Data.Rat.Lemmas
import LeanExperiments.NoiseRng

namespace NoiseRng

/-- The probability of one bit, when `true` has probability `p`. -/
def bitWeight (p : Rat) : Bool → Rat
  | true => p
  | false => 1 - p

/-- The probability of a pair of independent bits with the same bias. -/
def pairWeight (p : Rat) (x : Bool × Bool) : Rat := bitWeight p x.1 * bitWeight p x.2

/-- The probability of an event: add the weights of the pairs in it.
    `fairPairs` is the list of all four pairs. -/
def pairProb (p : Rat) (event : Bool × Bool → Bool) : Rat :=
  fairPairs.foldr (fun x s => (if event x then pairWeight p x else 0) + s) 0

/-- The probability that the extractor emits the bit `out`. -/
def emitProb (p : Rat) (out : Bool) : Rat :=
  pairProb p fun x => vonNeumann x.1 x.2 == some out

/-- The probability that the extractor emits anything. -/
def emitAnyProb (p : Rat) : Rat :=
  pairProb p fun x => (vonNeumann x.1 x.2).isSome

/-- The probability of `out`, given that something was emitted. -/
def emitCond (p : Rat) (out : Bool) : Rat := emitProb p out / emitAnyProb p

/-- `fairPairs` lists every pair, once. -/
theorem fairPairs_complete : (∀ x : Bool × Bool, x ∈ fairPairs) ∧ fairPairs.Nodup := by
  constructor
  · rintro ⟨a, b⟩; cases a <;> cases b <;> decide
  · decide

/-- The four weights sum to 1. -/
theorem pairProb_all (p : Rat) : pairProb p (fun _ => true) = 1 := by
  simp only [pairProb, fairPairs, List.foldr, pairWeight, bitWeight, ite_true]
  grind

/-- The weights are nonnegative when `p` is a probability. With
    `pairProb_all`, they form a probability distribution. -/
theorem pairWeight_nonneg (p : Rat) (h0 : 0 ≤ p) (h1 : p ≤ 1) (x : Bool × Bool) :
    0 ≤ pairWeight p x := by
  have hb : ∀ b, 0 ≤ bitWeight p b := by
    intro b; cases b <;> simp only [bitWeight] <;> grind
  exact Rat.mul_nonneg (hb _) (hb _)

/-- Each output bit is emitted with probability `p * (1 - p)`. -/
theorem emitProb_eq (p : Rat) (out : Bool) : emitProb p out = p * (1 - p) := by
  cases out <;>
    simp [emitProb, pairProb, fairPairs, vonNeumann, pairWeight, bitWeight] <;> grind

/-- `false` and `true` are emitted equally often, for any `p`. -/
theorem emit_balanced (p : Rat) : emitProb p false = emitProb p true := by
  rw [emitProb_eq, emitProb_eq]

/-- Something is emitted with probability `2 * p * (1 - p)`. -/
theorem emitAnyProb_eq (p : Rat) : emitAnyProb p = 2 * (p * (1 - p)) := by
  simp [emitAnyProb, pairProb, fairPairs, vonNeumann, pairWeight, bitWeight]
  grind

/-- The pair is dropped with the remaining probability. -/
theorem dropProb_eq (p : Rat) :
    pairProb p (fun x => (vonNeumann x.1 x.2).isNone) = 1 - 2 * (p * (1 - p)) := by
  simp [pairProb, fairPairs, vonNeumann, pairWeight, bitWeight]
  grind

/-- For `0 < p < 1` each output has positive probability. At `p = 0` or
    `p = 1` the extractor never emits, so the side condition is needed. -/
theorem emitProb_pos (p : Rat) (h0 : 0 < p) (h1 : p < 1) (out : Bool) :
    0 < emitProb p out := by
  rw [emitProb_eq]
  exact Rat.mul_pos h0 (by grind)

/-- **The extractor is fair.** For independent bits with one bias `p`,
    `0 < p < 1`, a bit that is emitted is `false` or `true` with probability
    1/2 each. This is conditional on a bit coming out: the pair is dropped
    with probability `1 - 2 * p * (1 - p)`. -/
theorem vonNeumann_fair (p : Rat) (h0 : 0 < p) (h1 : p < 1) (out : Bool) :
    emitCond p out = 1 / 2 := by
  have hpos := emitProb_pos p h0 h1 out
  rw [emitProb_eq] at hpos
  rw [emitCond, emitProb_eq, emitAnyProb_eq]
  generalize p * (1 - p) = q at hpos
  have hq : q ≠ 0 := by grind
  grind

/-- Everything about one pair in a single statement. -/
theorem vonNeumann_distribution (p : Rat) (h0 : 0 < p) (h1 : p < 1) :
    emitProb p false = emitProb p true ∧
      (∀ out, emitProb p out = p * (1 - p) ∧ 0 < emitProb p out) ∧
      ∀ out, emitCond p out = 1 / 2 :=
  ⟨emit_balanced p, fun out => ⟨emitProb_eq p out, emitProb_pos p h0 h1 out⟩,
    vonNeumann_fair p h0 h1⟩

/-- Without the side condition the extractor can emit nothing at all. -/
theorem never_emits_at_ends : emitAnyProb 0 = 0 ∧ emitAnyProb 1 = 0 := by
  rw [emitAnyProb_eq, emitAnyProb_eq]; constructor <;> grind

end NoiseRng
