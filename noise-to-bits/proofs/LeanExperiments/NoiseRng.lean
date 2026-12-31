/-
  Turning Common Noise into a GCP-compatible egg.

  A Global Consciousness Project egg reports, once each UTC second, how many
  of 200 fresh bits were ones. The network statistic is Stouffer's combination
  of the per-egg deviations from 100. Common Noise already counts ones in 200
  bits from a local hardware generator (`common_noise.py`, `BYTES = 25`). The
  radio noise floor is stored beside that count and is not a count.

  This file proves the two facts that split those roles:

  * under the uniform measure on bitstrings, a trial of `n` bits has mean
    `n / 2`. For `n = 200` that is 100, and the total deviation from 100 is 0.
  * two nodes that threshold one shared noise-floor reading always agree.
    Two independent fair bits agree half the time. A shared floor is therefore
    not two eggs.

  A biased but independent local source is a different object. Von Neumann's
  extractor turns it into a fair bit: emit 0 on 01, 1 on 10, and drop 00 and
  11. For any i.i.d. bias `p` the two kept patterns have the same probability.
-/

namespace NoiseRng

def gcpTrialBits : Nat := 200

def popcount : List Bool → Nat
  | [] => 0
  | b :: t => popcount t + if b then 1 else 0

theorem popcount_le_length (b : List Bool) : popcount b ≤ b.length := by
  induction b with
  | nil => simp [popcount]
  | cons h t ih =>
    simp only [popcount, List.length_cons]
    split
    · omega
    · omega

/-- Every bitstring of length `n`. The head bit is `false`, then `true`. -/
def allBits : Nat → List (List Bool)
  | 0 => [[]]
  | n + 1 => (allBits n).flatMap fun t => [false :: t, true :: t]

def sumOf (f : List Bool → Nat) : List (List Bool) → Nat
  | [] => 0
  | b :: rest => f b + sumOf f rest

theorem sumOf_append (f : List Bool → Nat) (xs ys : List (List Bool)) :
    sumOf f (xs ++ ys) = sumOf f xs + sumOf f ys := by
  induction xs with
  | nil => simp [sumOf]
  | cons h t ih => simp [sumOf, ih, Nat.add_assoc]

theorem length_pairs (xs : List (List Bool)) :
    (xs.flatMap fun t => [false :: t, true :: t]).length = 2 * xs.length := by
  induction xs with
  | nil => simp
  | cons _ t ih =>
    simp only [List.flatMap_cons, List.length_append, ih]
    simp
    omega

theorem allBits_length : ∀ n, (allBits n).length = 2 ^ n
  | 0 => by simp [allBits]
  | n + 1 => by
    simp only [allBits, length_pairs, allBits_length n, Nat.pow_succ]
    omega

theorem popcount_false (t : List Bool) : popcount (false :: t) = popcount t := by
  simp [popcount]

theorem popcount_true (t : List Bool) : popcount (true :: t) = popcount t + 1 := by
  simp [popcount]

theorem sumOf_pairs (xs : List (List Bool)) :
    sumOf popcount (xs.flatMap fun t => [false :: t, true :: t]) =
      2 * sumOf popcount xs + xs.length := by
  induction xs with
  | nil => simp [sumOf]
  | cons h t ih =>
    rw [List.flatMap_cons, sumOf_append]
    have hpair : sumOf popcount [false :: h, true :: h] = popcount h + (popcount h + 1) := by
      simp [sumOf, popcount_false, popcount_true]
    have hsum : sumOf popcount (h :: t) = popcount h + sumOf popcount t := by
      simp [sumOf]
    rw [hpair, ih, List.length_cons, hsum]
    omega

/-- Sum of the ones-counts over every bitstring of length `n`. -/
def sumPop (n : Nat) : Nat := sumOf popcount (allBits n)

theorem sumPop_succ (n : Nat) : sumPop (n + 1) = 2 * sumPop n + 2 ^ n := by
  simp [sumPop, allBits, sumOf_pairs, allBits_length]

theorem sumPop_zero : sumPop 0 = 0 := by
  simp [sumPop, allBits, sumOf, popcount]

private theorem two_pow_succ (n : Nat) : 2 * 2 ^ n = 2 ^ (n + 1) := by
  simp [Nat.pow_succ, Nat.mul_comm]

private theorem step_algebra (n : Nat) :
    2 * ((n + 1) * 2 ^ n) + 2 ^ (n + 1) = (n + 2) * 2 ^ (n + 1) := by
  have hmul : 2 * ((n + 1) * 2 ^ n) = (n + 1) * 2 ^ (n + 1) := by
    calc
      2 * ((n + 1) * 2 ^ n) = (n + 1) * (2 * 2 ^ n) := by rw [Nat.mul_left_comm]
      _ = (n + 1) * 2 ^ (n + 1) := by rw [two_pow_succ]
  rw [hmul]
  simpa [Nat.one_mul] using (Nat.add_mul (n + 1) 1 (2 ^ (n + 1))).symm

/-- Closed form: the ones-counts of the `2^n` strings sum to `n * 2^(n-1)`. -/
theorem sumPop_formula : ∀ n, sumPop n = n * 2 ^ (n - 1)
  | 0 => by decide
  | n + 1 => by
    rw [sumPop_succ, sumPop_formula n]
    cases n with
    | zero => decide
    | succ n =>
      have hsub : (n + 1) - 1 = n := by omega
      simp only [hsub]
      exact step_algebra n

/-- Twice the sum of the ones-counts equals `n` times the number of strings.
    That is the statement "the mean ones-count is `n / 2`", with the
    denominator cleared. -/
theorem twice_sumPop (n : Nat) : 2 * sumPop n = n * 2 ^ n := by
  cases n with
  | zero => decide
  | succ n =>
    rw [sumPop_formula]
    calc
      2 * ((n + 1) * 2 ^ n) = (n + 1) * (2 * 2 ^ n) := by rw [Nat.mul_left_comm]
      _ = (n + 1) * 2 ^ (n + 1) := by rw [two_pow_succ]

/-- A GCP trial of 200 bits has cleared mean 100: `2 * (sum of ones-counts)
    = 200 * 2^200`, so the average count is 100 and the average deviation
    from 100 is 0. -/
theorem gcp_cleared_mean :
    2 * sumPop gcpTrialBits = gcpTrialBits * 2 ^ gcpTrialBits :=
  twice_sumPop gcpTrialBits

theorem gcp_mean_is_100 : gcpTrialBits / 2 = 100 := by decide

def deviation (ones : Nat) : Int := (ones : Int) - 100

/-- Numerator of a Stouffer combination of egg deviations. The denominator
    is `sqrt(50 * N)`, which core Lean has no square root for. `gcp_cleared_mean`
    is the one-egg case of "expected numerator = 0". -/
def stoufferNum (eggs : List Nat) : Int :=
  eggs.foldl (fun s o => s + deviation o) 0

/-- What one second of a node may be. Only an `egg` joins the network score.
    A radio floor is the covariate Common Noise keeps beside the count. -/
inductive Second where
  | egg (ones : Nat) (h : ones ≤ gcpTrialBits)
  | radioFloor (dbm : Int)

def countsAsEgg : Second → Prop
  | .egg _ _ => True
  | .radioFloor _ => False

theorem radio_floor_is_not_an_egg (dbm : Int) : ¬ countsAsEgg (.radioFloor dbm) := by
  simp [countsAsEgg]

theorem egg_from_bits (b : List Bool) (h : b.length = gcpTrialBits) :
    countsAsEgg (.egg (popcount b) (by rw [← h]; exact popcount_le_length b)) := by
  simp [countsAsEgg]

/-
  Shared air versus two eggs.

  `fairPairs` is the four outcomes of two independent fair bits: they agree
  in 2 of 4. `sharedPairs` is two nodes thresholding one shared floor: they
  agree in both outcomes.
-/

def countAgree : List (Bool × Bool) → Nat
  | [] => 0
  | (a, b) :: t => (if a == b then 1 else 0) + countAgree t

def fairPairs : List (Bool × Bool) :=
  [(false, false), (false, true), (true, false), (true, true)]

theorem fair_agree : countAgree fairPairs = 2 := by decide

theorem fair_len : fairPairs.length = 4 := by decide

inductive Floor where
  | quiet
  | loud
  deriving DecidableEq

/-- A louder floor (the Common Noise reading, closer to zero) maps to `true`. -/
def floorBit : Floor → Bool
  | .quiet => false
  | .loud => true

def sharedPairs : List (Bool × Bool) :=
  [(floorBit .quiet, floorBit .quiet), (floorBit .loud, floorBit .loud)]

theorem shared_agree : countAgree sharedPairs = 2 := by decide

theorem shared_len : sharedPairs.length = 2 := by decide

/-- Cross-multiplied agreement counts. Two fair bits give `2 * 2`; two nodes
    on one shared floor give `2 * 4`. The rates `2/4` and `2/2` differ. -/
theorem shared_floor_is_not_two_eggs :
    countAgree fairPairs * sharedPairs.length ≠
      countAgree sharedPairs * fairPairs.length := by
  simp [fair_agree, fair_len, shared_agree, shared_len]

/-
  Von Neumann extractor. `01` becomes `false`, `10` becomes `true`, and the
  two equal pairs are dropped. For an i.i.d. bit of any bias `p`,
  `P(01) = p(1-p) = (1-p)p = P(10)`, so a bit that comes out is fair.
-/

def vonNeumann : Bool → Bool → Option Bool
  | false, true => some false
  | true, false => some true
  | _, _ => none

theorem vonNeumann_balanced (p : Rat) : p * (1 - p) = (1 - p) * p :=
  Rat.mul_comm p (1 - p)

end NoiseRng
