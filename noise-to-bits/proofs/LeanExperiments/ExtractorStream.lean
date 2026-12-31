/-
  Von Neumann's extractor on a whole stream of bits.

  `Extractor.lean` treats one pair. Here the input is `m` pairs, `2 * m` bits,
  all independent and all `true` with the same probability `p`. The extractor
  runs over the pairs in order and the output is the list of bits it emits.
  That list has a variable length, from 0 to `m`.

  The model is a sum over every possible input. `runs fairPairs m` lists every
  run of `m` pairs once, a run's weight is the product of its bit weights, and
  the probability of an output is the total weight of the runs that produce
  it. The recursion used in the proofs is a theorem about that sum, not a
  definition.

  What is proved, for `0 < p < 1`:

    * two output strings of the same length are equally likely;
    * given that the output has length `k` (any `k ≤ m`), each string of `k`
      bits has probability `1 / 2^k`. That is the law of `k` fair coin flips
      that are independent of each other;
    * the output probabilities add up to 1.

  What this does not say. It is about ideal bits: exactly independent, with a
  bias that never changes. Those are assumptions, not findings, and nothing
  here is about our recordings. If a real source drifts, or its bits are
  correlated, these theorems do not apply to it. "Independent" here means the
  emitted bits are independent of each other. Nothing is said about
  independence from another device. The number of bits emitted is random and
  does depend on `p`; only the bits given that number are fair.
-/

import LeanExperiments.Extractor
import LeanExperiments.ManyEggs

namespace NoiseRng

/-! ### The model -/

/-- The sum of a rational-valued function over a list. -/
def sumQ {α : Type} (f : α → Rat) : List α → Rat
  | [] => 0
  | a :: rest => f a + sumQ f rest

/-- The probability of a string of independent bits with bias `p`. -/
def bitsWeight (p : Rat) : List Bool → Rat
  | [] => 1
  | b :: t => bitWeight p b * bitsWeight p t

/-- The probability of a run of independent pairs. -/
def runWeight (p : Rat) : List (Bool × Bool) → Rat
  | [] => 1
  | x :: r => pairWeight p x * runWeight p r

/-- Run the extractor over the pairs in order and keep the bits it emits. -/
def extract (r : List (Bool × Bool)) : List Bool :=
  r.filterMap fun x => vonNeumann x.1 x.2

/-- The probability of an event about `m` pairs: the total weight of the runs
    in it. -/
def streamProb (p : Rat) (m : Nat) (event : List (Bool × Bool) → Bool) : Rat :=
  sumQ (fun r => if event r then runWeight p r else 0) (runs fairPairs m)

/-- The probability that `m` pairs emit exactly the string `u`. -/
def outProb (p : Rat) (m : Nat) (u : List Bool) : Rat :=
  streamProb p m fun r => extract r == u

/-- The probability that `m` pairs emit exactly `k` bits. -/
def lenProb (p : Rat) (m k : Nat) : Rat :=
  streamProb p m fun r => (extract r).length == k

/-- The probability of the string `u`, given that the output has its length. -/
def outCond (p : Rat) (m : Nat) (u : List Bool) : Rat :=
  outProb p m u / lenProb p m u.length

/-! ### The model is the intended one -/

/-- `runs fairPairs m` is every run of `m` pairs, each listed once. -/
theorem streamRuns_complete (m : Nat) :
    (∀ r : List (Bool × Bool), r ∈ runs fairPairs m ↔ r.length = m) ∧
      (runs fairPairs m).Nodup :=
  ⟨fun r => by simp [mem_runs, fairPairs_complete.1], runs_nodup _ fairPairs_complete.2 m⟩

/-- The weight of `m` pairs is the product of the weights of their `2 * m`
    bits. -/
theorem runWeight_eq_bits (p : Rat) (r : List (Bool × Bool)) :
    runWeight p r = bitsWeight p (r.flatMap fun x => [x.1, x.2]) := by
  induction r with
  | nil => rfl
  | cons x r ih =>
    simp only [runWeight, pairWeight, List.flatMap_cons, List.cons_append, List.nil_append,
      bitsWeight, ih, Rat.mul_assoc]

theorem runWeight_nonneg (p : Rat) (h0 : 0 ≤ p) (h1 : p ≤ 1) (r : List (Bool × Bool)) :
    0 ≤ runWeight p r := by
  induction r with
  | nil => simp only [runWeight]; decide
  | cons x r ih => exact Rat.mul_nonneg (pairWeight_nonneg p h0 h1 x) ih

/-! ### Sums -/

theorem sumQ_append {α : Type} (f : α → Rat) (xs ys : List α) :
    sumQ f (xs ++ ys) = sumQ f xs + sumQ f ys := by
  induction xs with
  | nil => simp only [List.nil_append, sumQ]; grind
  | cons a t ih => simp only [List.cons_append, sumQ, ih]; grind

theorem sumQ_mul {α : Type} (c : Rat) (f : α → Rat) (xs : List α) :
    sumQ (fun a => c * f a) xs = c * sumQ f xs := by
  induction xs with
  | nil => simp only [sumQ]; grind
  | cons a t ih => simp only [sumQ, ih]; grind

theorem sumQ_nonneg {α : Type} (f : α → Rat) (h : ∀ a, 0 ≤ f a) (xs : List α) :
    0 ≤ sumQ f xs := by
  induction xs with
  | nil => simp only [sumQ]; decide
  | cons a t ih => have := h a; simp only [sumQ]; grind

theorem sumQ_congr {α : Type} (f g : α → Rat) (xs : List α) (h : ∀ a ∈ xs, f a = g a) :
    sumQ f xs = sumQ g xs := by
  induction xs with
  | nil => rfl
  | cons a t ih =>
    simp only [sumQ]
    rw [h a (by simp), ih fun b hb => h b (by simp [hb])]

theorem sumQ_const {α : Type} (c : Rat) (xs : List α) :
    sumQ (fun _ => c) xs = (xs.length : Rat) * c := by
  induction xs with
  | nil => simp only [sumQ, List.length_nil]; grind
  | cons a t ih => simp only [sumQ, ih, List.length_cons]; grind

/-- A sum over runs of `m + 1` pairs splits on the first pair. -/
theorem sumQ_runs_succ (f : List (Bool × Bool) → Rat) (m : Nat) :
    sumQ f (runs fairPairs (m + 1)) =
      sumQ (fun r => f ((false, false) :: r)) (runs fairPairs m) +
      sumQ (fun r => f ((false, true) :: r)) (runs fairPairs m) +
      sumQ (fun r => f ((true, false) :: r)) (runs fairPairs m) +
      sumQ (fun r => f ((true, true) :: r)) (runs fairPairs m) := by
  rw [runs]
  generalize runs fairPairs m = R
  induction R with
  | nil => simp only [List.flatMap_nil, sumQ]; grind
  | cons r R ih =>
    rw [List.flatMap_cons, sumQ_append, ih]
    simp only [fairPairs, List.map_cons, List.map_nil, sumQ]
    grind

/-- **The recursion on pairs**, for any event. Conditioning on the first pair
    multiplies the probability of the rest by that pair's weight. -/
theorem streamProb_succ (p : Rat) (m : Nat) (e : List (Bool × Bool) → Bool) :
    streamProb p (m + 1) e =
      pairWeight p (false, false) * streamProb p m (fun r => e ((false, false) :: r)) +
      pairWeight p (false, true) * streamProb p m (fun r => e ((false, true) :: r)) +
      pairWeight p (true, false) * streamProb p m (fun r => e ((true, false) :: r)) +
      pairWeight p (true, true) * streamProb p m (fun r => e ((true, true) :: r)) := by
  have h : ∀ x : Bool × Bool,
      sumQ (fun r => if e (x :: r) then runWeight p (x :: r) else 0) (runs fairPairs m) =
        pairWeight p x * streamProb p m (fun r => e (x :: r)) := by
    intro x
    rw [streamProb, ← sumQ_mul]
    apply sumQ_congr
    intro r _
    simp only [runWeight]
    split
    · rfl
    · rw [Rat.mul_zero]
  rw [streamProb, sumQ_runs_succ, h, h, h, h]

theorem streamProb_false (p : Rat) (m : Nat) : streamProb p m (fun _ => false) = 0 := by
  rw [streamProb, sumQ_congr _ (fun _ => 0) _ (by simp), sumQ_const, Rat.mul_zero]

/-- The weights of all runs add up to 1. -/
theorem streamProb_all (p : Rat) : ∀ m, streamProb p m (fun _ => true) = 1
  | 0 => by simp only [streamProb, runs, sumQ, runWeight, ite_true]; grind
  | m + 1 => by
    rw [streamProb_succ]
    simp only [streamProb_all p m, pairWeight, bitWeight]
    grind

theorem streamProb_nonneg (p : Rat) (h0 : 0 ≤ p) (h1 : p ≤ 1) (m : Nat)
    (e : List (Bool × Bool) → Bool) : 0 ≤ streamProb p m e := by
  apply sumQ_nonneg
  intro r
  have := runWeight_nonneg p h0 h1 r
  grind

/-! ### The extractor, one pair at a time -/

theorem extract_ff (r : List (Bool × Bool)) : extract ((false, false) :: r) = extract r := rfl
theorem extract_tt (r : List (Bool × Bool)) : extract ((true, true) :: r) = extract r := rfl
theorem extract_ft (r : List (Bool × Bool)) :
    extract ((false, true) :: r) = false :: extract r := rfl
theorem extract_tf (r : List (Bool × Bool)) :
    extract ((true, false) :: r) = true :: extract r := rfl

theorem extract_length_le (r : List (Bool × Bool)) : (extract r).length ≤ r.length :=
  List.length_filterMap_le _ _

theorem outProb_zero (p : Rat) (u : List Bool) :
    outProb p 0 u = if u = [] then 1 else 0 := by
  cases u <;> simp [outProb, streamProb, runs, sumQ, runWeight, extract] <;> grind

theorem lenProb_zero (p : Rat) (k : Nat) : lenProb p 0 k = if k = 0 then 1 else 0 := by
  cases k <;> simp [lenProb, streamProb, runs, sumQ, runWeight, extract] <;> grind

/-- To emit nothing, every pair must be dropped. -/
theorem outProb_succ_nil (p : Rat) (m : Nat) :
    outProb p (m + 1) [] = (1 - 2 * (p * (1 - p))) * outProb p m [] := by
  have n : ∀ (b : Bool) (t : List Bool), (b :: t == []) = false := fun _ _ => rfl
  simp only [outProb, streamProb_succ, extract_ff, extract_tt, extract_ft, extract_tf, n,
    streamProb_false, pairWeight, bitWeight]
  grind

/-- To emit `b :: u`, either the first pair is dropped and the rest emit
    `b :: u`, or the first pair emits `b` and the rest emit `u`. The factor
    `p * (1 - p)` does not depend on `b`. -/
theorem outProb_succ_cons (p : Rat) (m : Nat) (b : Bool) (u : List Bool) :
    outProb p (m + 1) (b :: u) =
      (1 - 2 * (p * (1 - p))) * outProb p m (b :: u) + p * (1 - p) * outProb p m u := by
  cases b <;>
    simp only [outProb, streamProb_succ, extract_ff, extract_tt, extract_ft, extract_tf,
      List.cons_beq_cons, beq_self_eq_true, Bool.true_and, Bool.false_and,
      show (true == false) = false from rfl, show (false == true) = false from rfl,
      streamProb_false, pairWeight, bitWeight] <;>
    grind

theorem lenProb_succ_zero (p : Rat) (m : Nat) :
    lenProb p (m + 1) 0 = (1 - 2 * (p * (1 - p))) * lenProb p m 0 := by
  have n : ∀ a : Nat, (a + 1 == 0) = false := fun _ => rfl
  simp only [lenProb, streamProb_succ, extract_ff, extract_tt, extract_ft, extract_tf,
    List.length_cons, n, streamProb_false, pairWeight, bitWeight]
  grind

theorem lenProb_succ_succ (p : Rat) (m k : Nat) :
    lenProb p (m + 1) (k + 1) =
      (1 - 2 * (p * (1 - p))) * lenProb p m (k + 1) + 2 * (p * (1 - p)) * lenProb p m k := by
  have n : ∀ a : Nat, (a + 1 == k + 1) = (a == k) := fun a => by
    rw [Bool.eq_iff_iff]; simp
  simp only [lenProb, streamProb_succ, extract_ff, extract_tt, extract_ft, extract_tf,
    List.length_cons, n, pairWeight, bitWeight]
  grind

/-! ### Every string of one length is equally likely -/

/-- The exact form, with the denominator cleared. It holds for every `p`. -/
theorem two_pow_mul_outProb (p : Rat) : ∀ (m : Nat) (u : List Bool),
    (2 : Rat) ^ u.length * outProb p m u = lenProb p m u.length
  | 0, u => by
    rw [outProb_zero, lenProb_zero]
    cases u with
    | nil => simp only [List.length_nil, ite_true, Rat.pow_zero]; grind
    | cons b t => simp [Rat.mul_zero]
  | m + 1, [] => by
    have h := two_pow_mul_outProb p m []
    simp only [List.length_nil, Rat.pow_zero, Rat.one_mul] at h ⊢
    rw [outProb_succ_nil, lenProb_succ_zero, h]
  | m + 1, b :: t => by
    have h1 := two_pow_mul_outProb p m (b :: t)
    have h2 := two_pow_mul_outProb p m t
    simp only [List.length_cons, Rat.pow_succ] at h1 ⊢
    rw [outProb_succ_cons, lenProb_succ_succ, ← h1, ← h2]
    grind

theorem two_pow_pos (k : Nat) : (0 : Rat) < 2 ^ k := Rat.pow_pos (by decide)

/-- **Equally likely.** `m` pairs emit exactly `u` and exactly `v` with the
    same probability whenever `u` and `v` have the same length. No condition
    on `p` is needed; at `p = 0` or `p = 1` both sides are 0 unless the
    strings are empty. -/
theorem outProb_eq_of_length_eq (p : Rat) (m : Nat) (u v : List Bool)
    (h : u.length = v.length) : outProb p m u = outProb p m v := by
  have hu := two_pow_mul_outProb p m u
  have hv := two_pow_mul_outProb p m v
  rw [h, ← hv] at hu
  have hp := two_pow_pos v.length
  generalize (2 : Rat) ^ v.length = c at hu hp
  have hc : c ≠ 0 := by grind
  grind

/-- **The exact form.** `P(output = u) = P(length = k) / 2^k`. -/
theorem outProb_eq (p : Rat) (m : Nat) (u : List Bool) :
    outProb p m u = lenProb p m u.length / 2 ^ u.length := by
  have h := two_pow_mul_outProb p m u
  have hp := two_pow_pos u.length
  generalize (2 : Rat) ^ u.length = c at h hp ⊢
  have hc : c ≠ 0 := by grind
  grind

/-! ### Which lengths can occur -/

theorem lenProb_nonneg (p : Rat) (h0 : 0 ≤ p) (h1 : p ≤ 1) (m k : Nat) : 0 ≤ lenProb p m k :=
  streamProb_nonneg p h0 h1 m _

theorem outProb_nonneg (p : Rat) (h0 : 0 ≤ p) (h1 : p ≤ 1) (m : Nat) (u : List Bool) :
    0 ≤ outProb p m u :=
  streamProb_nonneg p h0 h1 m _

/-- For `0 < p < 1`, every length from 0 to `m` has positive probability. -/
theorem lenProb_pos (p : Rat) (h0 : 0 < p) (h1 : p < 1) : ∀ m k : Nat, k ≤ m →
    0 < lenProb p m k := by
  have hr : 0 < p * (1 - p) := Rat.mul_pos h0 (by grind)
  have hq : 0 < 1 - 2 * (p * (1 - p)) := by
    have a : 0 < p * p := Rat.mul_pos h0 h0
    have b : 0 < (1 - p) * (1 - p) := Rat.mul_pos (by grind) (by grind)
    grind
  intro m
  induction m with
  | zero =>
    intro k hk
    obtain rfl : k = 0 := by omega
    rw [lenProb_zero]; decide
  | succ m ih =>
    intro k hk
    cases k with
    | zero => rw [lenProb_succ_zero]; exact Rat.mul_pos hq (ih 0 (by omega))
    | succ k =>
      rw [lenProb_succ_succ]
      have a := Rat.mul_nonneg (Rat.le_of_lt hq)
        (lenProb_nonneg p (Rat.le_of_lt h0) (Rat.le_of_lt h1) m (k + 1))
      have b := Rat.mul_pos (show 0 < 2 * (p * (1 - p)) by grind) (ih k (by omega))
      grind

/-- `m` pairs never emit more than `m` bits. -/
theorem lenProb_eq_zero (p : Rat) (m k : Nat) (h : m < k) : lenProb p m k = 0 := by
  rw [lenProb, streamProb, sumQ_congr _ (fun _ => 0), sumQ_const, Rat.mul_zero]
  intro r hr
  have h1 := ((streamRuns_complete m).1 r).1 hr
  have h2 := extract_length_le r
  have h3 : ((extract r).length == k) = false := by simp; omega
  simp [h3]

/-! ### Given the length, the output is fair and independent bits -/

/-- **Fair given the length.** For `0 < p < 1`, given that `m` pairs emit
    `k ≤ m` bits, each string of `k` bits has probability `1 / 2^k`. -/
theorem outCond_eq (p : Rat) (h0 : 0 < p) (h1 : p < 1) (m : Nat) (u : List Bool)
    (h : u.length ≤ m) : outCond p m u = 1 / 2 ^ u.length := by
  have hl := lenProb_pos p h0 h1 m u.length h
  have hp := two_pow_pos u.length
  rw [outCond, outProb_eq]
  generalize lenProb p m u.length = l at hl
  generalize (2 : Rat) ^ u.length = c at hp
  have hl' : l ≠ 0 := by grind
  have hc : c ≠ 0 := by grind
  grind

/-- Independent bits with `p = 1/2` give each string probability `1 / 2^k`. -/
theorem bitsWeight_half (u : List Bool) : bitsWeight (1 / 2) u = 1 / 2 ^ u.length := by
  induction u with
  | nil => simp only [bitsWeight, List.length_nil, Rat.pow_zero]; grind
  | cons b t ih =>
    have hb : bitWeight (1 / 2) b = 1 / 2 := by cases b <;> simp only [bitWeight] <;> grind
    have hp := two_pow_pos t.length
    simp only [bitsWeight, List.length_cons, Rat.pow_succ, ih, hb]
    generalize (2 : Rat) ^ t.length = c at hp
    have hc : c ≠ 0 := by grind
    grind

/-- **Fair and independent.** Given its length, the output has the law of
    independent fair bits: its probability is the product, over its bits, of
    1/2 each. The input bias `p` has disappeared. -/
theorem outCond_is_fair_bits (p : Rat) (h0 : 0 < p) (h1 : p < 1) (m : Nat) (u : List Bool)
    (h : u.length ≤ m) : outCond p m u = bitsWeight (1 / 2) u := by
  rw [outCond_eq p h0 h1 m u h, bitsWeight_half]

/-! ### The outputs form a probability distribution -/

/-- The strings of length `k` together have the probability of the length `k`. -/
theorem sum_outProb_length (p : Rat) (m k : Nat) :
    sumQ (outProb p m) (allBits k) = lenProb p m k := by
  rw [sumQ_congr _ (fun _ => lenProb p m k / 2 ^ k), sumQ_const, allBits_length]
  · have hp := two_pow_pos k
    have hcast : ((2 ^ k : Nat) : Rat) = (2 : Rat) ^ k := by simp
    rw [hcast]
    generalize (2 : Rat) ^ k = c at hp
    have hc : c ≠ 0 := by grind
    grind
  · intro u hu
    rw [outProb_eq, (mem_allBits k u).1 hu]

theorem sum_lenProb_succ (p : Rat) (m : Nat) : ∀ n,
    sumQ (lenProb p (m + 1)) (List.range (n + 1)) =
      (1 - 2 * (p * (1 - p))) * sumQ (lenProb p m) (List.range (n + 1)) +
        2 * (p * (1 - p)) * sumQ (lenProb p m) (List.range n)
  | 0 => by simp [List.range_succ, sumQ, lenProb_succ_zero]; grind
  | n + 1 => by
    rw [List.range_succ, sumQ_append, sumQ_append, sum_lenProb_succ p m n]
    rw [List.range_succ (n := n), sumQ_append]
    simp only [sumQ, lenProb_succ_succ]
    grind

theorem sum_lenProb_lt (p : Rat) : ∀ m n, m < n → sumQ (lenProb p m) (List.range n) = 1
  | m, 0, h => by omega
  | 0, n + 1, _ => by
    induction n with
    | zero => simp [List.range_succ, sumQ, lenProb_zero]; grind
    | succ n ih =>
      rw [List.range_succ, sumQ_append, ih (by omega)]
      simp [sumQ, lenProb_zero]; grind
  | m + 1, n + 1, h => by
    rw [sum_lenProb_succ, sum_lenProb_lt p m (n + 1) (by omega), sum_lenProb_lt p m n (by omega)]
    grind

/-- The probabilities of the lengths 0 to `m` add up to 1. -/
theorem sum_lenProb (p : Rat) (m : Nat) : sumQ (lenProb p m) (List.range (m + 1)) = 1 :=
  sum_lenProb_lt p m (m + 1) (by omega)

/-- **Total 1.** Adding `P(output = u)` over every string `u` of every length
    from 0 to `m` gives 1. -/
theorem sum_outProb (p : Rat) (m : Nat) :
    sumQ (fun k => sumQ (outProb p m) (allBits k)) (List.range (m + 1)) = 1 := by
  rw [sumQ_congr _ (lenProb p m) _ fun k _ => sum_outProb_length p m k, sum_lenProb]

/-- Strings longer than `m`, the ones left out of `sum_outProb`, have
    probability 0. -/
theorem outProb_eq_zero (p : Rat) (m : Nat) (u : List Bool) (h : m < u.length) :
    outProb p m u = 0 := by
  rw [outProb_eq, lenProb_eq_zero p m _ h, Rat.div_def, Rat.zero_mul]

/-- The main facts about a stream in a single statement. -/
theorem extractor_stream (p : Rat) (h0 : 0 < p) (h1 : p < 1) (m : Nat) :
    (∀ u v : List Bool, u.length = v.length → outProb p m u = outProb p m v) ∧
      (∀ u : List Bool, 2 ^ u.length * outProb p m u = lenProb p m u.length) ∧
      (∀ k ≤ m, 0 < lenProb p m k) ∧
      (∀ u : List Bool, u.length ≤ m → outCond p m u = 1 / 2 ^ u.length) ∧
      sumQ (fun k => sumQ (outProb p m) (allBits k)) (List.range (m + 1)) = 1 :=
  ⟨outProb_eq_of_length_eq p m, two_pow_mul_outProb p m, lenProb_pos p h0 h1 m,
    outCond_eq p h0 h1 m, sum_outProb p m⟩

end NoiseRng
