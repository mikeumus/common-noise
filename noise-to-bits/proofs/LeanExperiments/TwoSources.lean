/-
  Mixing two devices.

  Take the bits of two devices in any fixed order and hash them together, as in
  `ShortKey.lean`. The main results:

    * `two_sources_short_key`: if each bit of the first device can be guessed with
      chance at most `g`, and each bit of the second with chance at most `h`, whatever
      all earlier bits of BOTH devices were, then `a` bits of the first and `b` of the
      second hash to `m` bits with `(2 d)² ≤ 2^m g^a h^b`.
    * `broken_second_source`: take `h = 1`. The second device may then do anything: be
      stuck, copy the first device's past, or be run by an attacker who reads it. The
      bound is the one the first device has alone. Adding a device never hurts it.
    * `two_sources_key_reuse`: the same for many blocks and one key.
    * `copycat_xor`: the simpler mix, comparing the two bits (XOR), has no such safety.
      If the second device repeats what the first just said, every output is zero, though
      the first device is perfectly fair.
    * `copycat_hash`: the same pair of devices, hashed, still gives nearly fair bits.

  The conditions. "Whatever all earlier bits of both devices were" is a promise about
  the two together, and testing each alone does not show it. Neither device may see the
  key, and the published outputs must not reach them. The order of the bits is fixed
  beforehand. The mathematics is standard, and nothing here is about our recordings.
-/

import LeanExperiments.KeyReuse

namespace NoiseRng

theorem one_pow_rat : ∀ n : Nat, (1 : Rat) ^ n = 1
  | 0 => Rat.pow_zero _
  | n + 1 => by rw [Rat.pow_succ, one_pow_rat n, Rat.mul_one]

/-! ### A limit that depends on whose turn it is -/

/-- `own i` says that bit number `i` comes from the first device. The next bit can be
    guessed with chance at most `g` if it is the first device's, and at most `h` if it
    is the second's, whatever came before from either. -/
def MixedGuess (own : Nat → Bool) (g h : Rat) (c : List Bool → Rat) : Prop :=
  ∀ past, c past ≤ (if own past.length then g else h) ∧ 1 - c past ≤ (if own past.length then g else h)

/-- How many of the first `n` bits have `own`. -/
def count (own : Nat → Bool) : Nat → Nat
  | 0 => 0
  | n + 1 => count own n + if own n then 1 else 0

theorem count_add_count_not (own : Nat → Bool) : ∀ n, count own n + count (fun i => !own i) n = n
  | 0 => rfl
  | n + 1 => by
    have := count_add_count_not own n
    cases e : own n <;> simp only [count, e, Bool.not_true, Bool.not_false, ite_true, Bool.false_eq_true, ite_false] <;> omega

section mixed
variable {own : Nat → Bool} {g h : Rat} {c : List Bool → Rat}

/-- A mixed source is a source: every bit has a limit of 1. -/
theorem mixed_is_source (hc : MixedGuess own g h c) (g1 : g ≤ 1) (h1 : h ≤ 1) : GuessAtMost 1 c := by
  intro past
  have := hc past
  split at this <;> constructor <;> grind

theorem mixed_chance_le (hc : MixedGuess own g h c) (g1 : g ≤ 1) (h1 : h ≤ 1) (g0 : 0 ≤ g) (h0 : 0 ≤ h) :
    ∀ x, chance c x ≤ g ^ count own x.length * h ^ count (fun i => !own i) x.length
  | [] => by simp only [chance, List.length_nil, count, Rat.pow_zero]; grind
  | b :: past => by
    have ih := mixed_chance_le hc g1 h1 g0 h0 past
    have s0 := (step_bounds (mixed_is_source hc g1 h1) Rat.le_refl b past).1
    have s1 : (if b then c past else 1 - c past) ≤ if own past.length then g else h := by
      have := hc past
      cases b <;> simp only [ite_true, Bool.false_eq_true, ite_false] <;> grind
    have a := Rat.mul_le_mul_of_nonneg_left ih s0
    have r0 : 0 ≤ g ^ count own past.length * h ^ count (fun i => !own i) past.length :=
      Rat.mul_nonneg (Rat.pow_nonneg g0) (Rat.pow_nonneg h0)
    have b' := Rat.mul_le_mul_of_nonneg_right s1 r0
    refine Rat.le_trans a (Rat.le_trans b' ?_)
    cases e : own past.length <;>
      simp only [List.length_cons, count, e, Bool.not_true, Bool.not_false, ite_true, Bool.false_eq_true, ite_false,
        Nat.add_zero, Rat.pow_succ] <;> grind

/-- **Two devices, hashed together with a short key.** -/
theorem two_sources_short_key (hc : MixedGuess own g h c) (g1 : g ≤ 1) (h1 : h ≤ 1) (g0 : 0 ≤ g) (h0 : 0 ≤ h)
    {n m N : Nat} (hN : N + 1 = n + m) (E : List Bool → List Bool → Bool) :
    let d := hashProb (allBits n) (allBits N) (windowHash m) (chance c) E
      - fairProb (allBits m) (allBits N) E
    2 * d * (2 * d) ≤ 2 ^ m * (g ^ count own n * h ^ count (fun i => !own i) n) :=
  short_key_hash hN (chance c) _ (chance_nonneg (mixed_is_source hc g1 h1) Rat.le_refl) (chance_sum c n)
    (fun x hx => by
      have := mixed_chance_le hc g1 h1 g0 h0 x
      rwa [(mem_allBits n x).mp hx] at this) E

/-- **The second device may do anything.** Its bits may even be chosen by someone who
    has seen every earlier bit. The first device's own guarantee is untouched. -/
theorem broken_second_source (hc : MixedGuess own g 1 c) (g1 : g ≤ 1) (g0 : 0 ≤ g)
    {n m N : Nat} (hN : N + 1 = n + m) (E : List Bool → List Bool → Bool) :
    let d := hashProb (allBits n) (allBits N) (windowHash m) (chance c) E
      - fairProb (allBits m) (allBits N) E
    2 * d * (2 * d) ≤ 2 ^ m * g ^ count own n := by
  have := two_sources_short_key hc g1 Rat.le_refl g0 (by decide) hN E
  rwa [one_pow_rat, Rat.mul_one] at this

theorem pow_le_pow_of_le_one (g0 : 0 ≤ g) (g1 : g ≤ 1) (a : Nat) : ∀ k, g ^ (a + k) ≤ g ^ a
  | 0 => Rat.le_refl
  | k + 1 => by
    have := Rat.mul_le_mul_of_nonneg_left g1 (Rat.pow_nonneg (n := a + k) g0)
    rw [← Nat.add_assoc, Rat.pow_succ]
    exact Rat.le_trans (by rwa [Rat.mul_one] at this) (pow_le_pow_of_le_one g0 g1 a k)

/-- **Two devices, one key, many blocks.** Every run of `n` bits has at least `a` from
    the first device. The second may do anything. -/
theorem two_sources_key_reuse {d : Rat} (hc : MixedGuess own g 1 c) (g1 : g ≤ 1) (g0 : 0 ≤ g)
    {n m N a : Nat} (hN : N + 1 = n + m) (ha : ∀ s, a ≤ count (fun i => own (i + s)) n) (d0 : 0 ≤ d)
    (hd : 2 ^ m * g ^ a ≤ 2 * d * (2 * d)) (k : Nat) (F : List Bool → List (List Bool) → Rat)
    (hF : ∀ t ys, 0 ≤ F t ys ∧ F t ys ≤ 1) :
    Within (k * d)
      (average (allBits N) fun t =>
        blocksScore (allBits n) (windowHash m) (nextBlock c) t k [] (F t))
      (average (allBits N) fun t => fairBlocks (allBits m) k (F t)) := by
  have hc' : ∀ past : List (List Bool),
      MixedGuess (fun i => own (i + past.flatten.length)) g 1 fun t => c (t ++ past.flatten) := by
    intro past t
    have := hc (t ++ past.flatten)
    rwa [List.length_append] at this
  exact key_reuse (allBits_nodup n) (allBits_nodup m)
    (by rw [allBits_length, cast_two_pow]; exact two_pow_pos m)
    (by rw [allBits_length, cast_two_pow]; exact two_pow_pos N)
    (fun t _ x _ => (mem_allBits m _).mpr (windowHash_length m t x))
    (window_universal hN)
    (fun past => chance_nonneg (mixed_is_source (hc' past) g1 Rat.le_refl) Rat.le_refl)
    (fun past => chance_sum _ n)
    (q := g ^ a) (fun past x hx => by
      have b := mixed_chance_le (hc' past) g1 Rat.le_refl g0 (by decide) x
      rw [(mem_allBits n x).mp hx, one_pow_rat, Rat.mul_one] at b
      obtain ⟨e, he⟩ := Nat.exists_eq_add_of_le (ha past.flatten.length)
      rw [he] at b
      exact Rat.le_trans b (pow_le_pow_of_le_one g0 g1 a e))
    d0 (by rw [allBits_length, cast_two_pow]; exact hd) k [] F hF

end mixed

/-! ### Why not just compare the two bits? -/

/-- The devices take turns. The first is a fair coin. The second repeats the bit the
    first has just given. -/
def copycat (past : List Bool) : Rat :=
  if past.length % 2 = 0 then 1 / 2 else if past.head? = some true then 1 else 0

/-- Compare the bits two by two: one if they differ, zero if they match. -/
def xorPairs : List Bool → List Bool
  | b :: a :: rest => (a != b) :: xorPairs rest
  | _ => []

/-- **Comparing can fail completely.** With a copycat, every string that can happen
    gives only zeros. -/
theorem copycat_xor : ∀ (n : Nat) (x : List Bool), x.length = 2 * n → chance copycat x ≠ 0 →
    xorPairs x = List.replicate n false
  | 0, [], _, _ => rfl
  | n + 1, [], hl, _ => by simp at hl
  | n + 1, [_], hl, _ => by simp at hl; omega
  | 0, _ :: _, hl, _ => by simp at hl
  | n + 1, b :: a :: rest, hl, h => by
    have hr : rest.length = 2 * n := by simp only [List.length_cons] at hl; omega
    have hodd : (a :: rest).length % 2 ≠ 0 := by simp only [List.length_cons]; omega
    have h2 : chance copycat rest ≠ 0 := by
      intro z; apply h; simp only [chance, z, Rat.mul_zero]
    have e : a = b := by
      cases a <;> cases b <;> try rfl
      all_goals exfalso; apply h; simp only [chance, copycat, hodd, List.head?_cons]; grind
    rw [xorPairs, copycat_xor n rest hr h2, e, bne_self_eq_false, List.replicate_succ]

theorem copycat_mixed : MixedGuess (fun i => i % 2 == 0) (1 / 2) 1 copycat := by
  intro past
  by_cases e : past.length % 2 = 0
  · simp only [copycat, e, ite_true, beq_self_eq_true]; decide +kernel
  · have e' : (past.length % 2 == 0) = false := by simpa using e
    simp only [copycat, e, e', ite_false, Bool.false_eq_true]
    split <;> decide +kernel

theorem count_even : ∀ n, count (fun i => i % 2 == 0) (2 * n) = n
  | 0 => rfl
  | n + 1 => by
    have a : (2 * n % 2 == 0) = true := by simp
    have b : ((2 * n + 1) % 2 == 0) = false := by simp
    rw [show 2 * (n + 1) = 2 * n + 1 + 1 by omega, count, count, count_even n, a, b]; simp

/-- **Hashing survives the same copycat.** `n` bits from each device give `m` bits with
    `(2 d)² ≤ 2^m / 2^n`, exactly as if the copycat were not there. -/
theorem copycat_hash {n m N : Nat} (hN : N + 1 = 2 * n + m) (E : List Bool → List Bool → Bool) :
    let d := hashProb (allBits (2 * n)) (allBits N) (windowHash m) (chance copycat) E
      - fairProb (allBits m) (allBits N) E
    2 * d * (2 * d) ≤ 2 ^ m * (1 / 2) ^ n := by
  have := broken_second_source copycat_mixed (by decide +kernel) (by decide +kernel) hN E
  rwa [count_even] at this

/-- Comparing is safe when the devices really are independent: a fair bit compared with
    any independent bit is fair. -/
theorem xor_fair_of_independent (q : Rat) : 1 / 2 * (1 - q) + (1 - 1 / 2) * q = 1 / 2 := by grind

end NoiseRng
