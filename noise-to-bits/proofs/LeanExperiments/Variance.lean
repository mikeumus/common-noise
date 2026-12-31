/-
  The variance of a Global Consciousness Project trial.

  `NoiseRng` proves that a trial of `n` fair bits has mean `n / 2`. This file
  proves that its variance is `n / 4`, so 50 for 200 bits. That 50 is the
  number under the square root in the network score.

  Everything is a count over all `2^n` bitstrings, so no division is needed.
  Write `x = 2 * (ones) - n` for twice the deviation from the mean. Putting
  one more bit in front turns `x` into `x - 1` or `x + 1`, and
  `(x - 1)^2 + (x + 1)^2 = 2 * x^2 + 2`. So the total of the squares doubles
  and gains 2 for each old string, which gives `n * 2^n`.

  This is about fair bits in the abstract. It says nothing about any
  recorded data.
-/

import LeanExperiments.NoiseRng

namespace NoiseRng

/-- The sum of an integer-valued function over a list of bitstrings. -/
def sumZ (f : List Bool → Int) : List (List Bool) → Int
  | [] => 0
  | b :: rest => f b + sumZ f rest

/-- Twice the deviation of the ones-count from its mean `n / 2`. -/
def twiceDev (n : Nat) (b : List Bool) : Int := 2 * (popcount b : Int) - n

theorem twiceDev_false (n : Nat) (t : List Bool) :
    twiceDev (n + 1) (false :: t) = twiceDev n t - 1 := by
  simp only [twiceDev, popcount_false]; omega

theorem twiceDev_true (n : Nat) (t : List Bool) :
    twiceDev (n + 1) (true :: t) = twiceDev n t + 1 := by
  simp only [twiceDev, popcount_true]; omega

theorem sumZ_sq_pairs (n : Nat) (xs : List (List Bool)) :
    sumZ (fun b => twiceDev (n + 1) b * twiceDev (n + 1) b)
        (xs.flatMap fun t => [false :: t, true :: t]) =
      2 * sumZ (fun b => twiceDev n b * twiceDev n b) xs + 2 * (xs.length : Int) := by
  induction xs with
  | nil => simp [sumZ]
  | cons h t ih =>
    rw [List.flatMap_cons]
    simp only [List.cons_append, List.nil_append, sumZ, ih, twiceDev_false, twiceDev_true,
      List.length_cons]
    grind

/-- The total of `(2 * ones - n)^2` over every bitstring of length `n`. -/
def sumSqDev (n : Nat) : Int := sumZ (fun b => twiceDev n b * twiceDev n b) (allBits n)

theorem sumSqDev_succ (n : Nat) : sumSqDev (n + 1) = 2 * sumSqDev n + 2 * (2 : Int) ^ n := by
  simp only [sumSqDev, allBits, sumZ_sq_pairs, allBits_length]
  simp

/-- "The variance of the ones-count is `n / 4`", with denominators cleared. -/
theorem sumSqDev_formula : ∀ n : Nat, sumSqDev n = n * (2 : Int) ^ n
  | 0 => by decide
  | n + 1 => by
    rw [sumSqDev_succ, sumSqDev_formula n, Int.pow_succ]
    grind

theorem sumZ_scale (c : Int) (f g : List Bool → Int) (h : ∀ b, f b = c * g b) (xs : List (List Bool)) :
    sumZ f xs = c * sumZ g xs := by
  induction xs with
  | nil => simp [sumZ]
  | cons b t ih => simp only [sumZ, ih, h b]; grind

/-- For a GCP trial, the squared deviations from 100 total `50 * 2^200` over the
    `2^200` equally likely strings. So the mean squared deviation is 50. -/
theorem gcp_variance_is_50 :
    sumZ (fun b => deviation (popcount b) * deviation (popcount b)) (allBits gcpTrialBits) =
      50 * (2 : Int) ^ gcpTrialBits := by
  have h := sumSqDev_formula gcpTrialBits
  have s := sumZ_scale 4 (fun b => twiceDev gcpTrialBits b * twiceDev gcpTrialBits b)
    (fun b => deviation (popcount b) * deviation (popcount b))
    (by intro b; simp only [twiceDev, deviation, gcpTrialBits]; grind) (allBits gcpTrialBits)
  rw [sumSqDev, s] at h
  have e : ((gcpTrialBits : Nat) : Int) = 200 := rfl
  rw [e] at h
  generalize (2 : Int) ^ gcpTrialBits = p at h ⊢
  omega

end NoiseRng
