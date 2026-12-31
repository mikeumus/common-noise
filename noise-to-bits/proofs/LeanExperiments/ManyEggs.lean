/-
  Many eggs at once.

  `NoiseRng` and `Variance` treat one trial of fair bits. This file treats `N`
  independent trials together. Independence is modelled by the product space:
  every list of `N` bitstrings of length `n`, each counted once. For `n = 200`
  the network numerator `stoufferNum`, the sum over eggs of (ones - 100), has

    * total 0 over that space, so its mean is 0,
    * total square `50 * N * (number of outcomes)`, so its variance is `50 * N`.

  The proof adds one egg at a time. When a new egg with value `x` joins a run
  whose total is `t`, `(x + t)^2 = x^2 + 2 * x * t + t^2`, and the middle term
  cancels when summed over the new egg because the values `x` total 0.

  Fair, independent bits are the assumption here, not a finding. Nothing in
  this file is about recorded data, and nothing here says the numerator is
  normally distributed.
-/

import LeanExperiments.Variance

namespace NoiseRng

/-! ### Sums over a list of outcomes of any type -/

/-- The sum of an integer-valued function over a list. -/
def total {α : Type} (f : α → Int) : List α → Int
  | [] => 0
  | a :: rest => f a + total f rest

theorem total_append {α : Type} (f : α → Int) (xs ys : List α) :
    total f (xs ++ ys) = total f xs + total f ys := by
  induction xs with
  | nil => simp [total]
  | cons a t ih => simp only [List.cons_append, total, ih]; omega

theorem total_eq_sumZ (f : List Bool → Int) (xs : List (List Bool)) :
    total f xs = sumZ f xs := by
  induction xs with
  | nil => rfl
  | cons a t ih => simp only [total, sumZ, ih]

/-! ### The product space -/

/-- Every list of `N` outcomes drawn from `A`: the outcomes of `N` independent
    trials, when each entry of `A` is equally likely. -/
def runs {α : Type} (A : List α) : Nat → List (List α)
  | 0 => [[]]
  | N + 1 => (runs A N).flatMap fun r => A.map fun a => a :: r

theorem length_flatMap_cons {α : Type} (A : List α) (R : List (List α)) :
    (R.flatMap fun r => A.map fun a => a :: r).length = R.length * A.length := by
  induction R with
  | nil => simp
  | cons r R ih =>
    simp only [List.flatMap_cons, List.length_append, ih, List.length_map, List.length_cons,
      Nat.succ_mul]
    omega

theorem runs_length {α : Type} (A : List α) : ∀ N, (runs A N).length = A.length ^ N
  | 0 => by simp [runs]
  | N + 1 => by rw [runs, length_flatMap_cons, runs_length A N, Nat.pow_succ]

/-- `runs A N` holds exactly the lists of length `N` with entries from `A`. -/
theorem mem_runs {α : Type} (A : List α) : ∀ (N : Nat) (r : List α),
    r ∈ runs A N ↔ r.length = N ∧ ∀ a ∈ r, a ∈ A
  | 0, r => by
    cases r <;> simp [runs]
  | N + 1, r => by
    cases r with
    | nil => simp [runs]
    | cons b t =>
      simp only [runs, List.mem_flatMap, List.mem_map, List.cons.injEq, List.length_cons,
        List.mem_cons, forall_eq_or_imp, Nat.add_right_cancel_iff]
      constructor
      · rintro ⟨s, hs, a, ha, rfl, rfl⟩
        have := (mem_runs A N s).1 hs
        exact ⟨this.1, ha, this.2⟩
      · rintro ⟨hl, hb, ht⟩
        exact ⟨t, (mem_runs A N t).2 ⟨hl, ht⟩, b, hb, rfl, rfl⟩

/-- `allBits n` holds exactly the bitstrings of length `n`. -/
theorem mem_allBits : ∀ (n : Nat) (b : List Bool), b ∈ allBits n ↔ b.length = n
  | 0, b => by cases b <;> simp [allBits]
  | n + 1, b => by
    cases b with
    | nil => simp [allBits]
    | cons h t =>
      cases h <;> simp [allBits, mem_allBits n]

/-- No run is listed twice, so counting over `runs A N` is a uniform count. -/
theorem runs_nodup {α : Type} (A : List α) (hA : A.Nodup) : ∀ N, (runs A N).Nodup
  | 0 => by simp [runs]
  | N + 1 => by
    have hR := runs_nodup A hA N
    rw [runs]
    generalize runs A N = R at hR
    induction R with
    | nil => simp
    | cons r R ih =>
      rw [List.nodup_cons] at hR
      rw [List.flatMap_cons, List.nodup_append]
      refine ⟨?_, ih hR.2, ?_⟩
      · rw [List.Nodup, List.pairwise_map]
        exact hA.imp fun h e => h (List.cons.inj e).1
      · intro x hx y hy e
        simp only [List.mem_map, List.mem_flatMap] at hx hy
        obtain ⟨a, _, rfl⟩ := hx
        obtain ⟨s, hs, a', _, rfl⟩ := hy
        exact hR.1 ((List.cons.inj e).2 ▸ hs)

theorem allBits_nodup : ∀ n, (allBits n).Nodup
  | 0 => by simp [allBits]
  | n + 1 => by
    have hR := allBits_nodup n
    rw [allBits]
    generalize allBits n = R at hR
    induction R with
    | nil => simp
    | cons r R ih =>
      rw [List.nodup_cons] at hR
      rw [List.flatMap_cons, List.nodup_append]
      refine ⟨by simp, ih hR.2, ?_⟩
      intro x hx y hy e
      subst e
      simp only [List.mem_cons, List.not_mem_nil, or_false, List.mem_flatMap] at hx hy
      obtain ⟨s, hs, h⟩ := hy
      have : r = s := by
        rcases hx with rfl | rfl <;> rcases h with h | h <;> simp_all
      exact hR.1 (this ▸ hs)

/-! ### Adding one trial -/

/-- Put each entry of `A` in front of one fixed run `r`. -/
theorem total_cons_map {α : Type} (g : α → Int) (r : List α) (A : List α) :
    total (total g) (A.map fun a => a :: r) = total g A + A.length * total g r := by
  induction A with
  | nil => simp [total]
  | cons a A ih => simp only [List.map_cons, total, ih, List.length_cons]; grind

theorem total_sq_cons_map {α : Type} (g : α → Int) (r : List α) (A : List α) :
    total (fun s => total g s * total g s) (A.map fun a => a :: r) =
      total (fun a => g a * g a) A + 2 * total g A * total g r +
        A.length * (total g r * total g r) := by
  induction A with
  | nil => simp [total]
  | cons a A ih => simp only [List.map_cons, total, ih, List.length_cons]; grind

theorem total_step {α : Type} (g : α → Int) (A : List α) (h0 : total g A = 0)
    (R : List (List α)) :
    total (total g) (R.flatMap fun r => A.map fun a => a :: r) =
      A.length * total (total g) R := by
  induction R with
  | nil => simp [total]
  | cons r R ih =>
    rw [List.flatMap_cons, total_append, total_cons_map, ih, h0]
    simp only [total]; grind

theorem total_sq_step {α : Type} (g : α → Int) (A : List α) (h0 : total g A = 0)
    (R : List (List α)) :
    total (fun s => total g s * total g s) (R.flatMap fun r => A.map fun a => a :: r) =
      A.length * total (fun s => total g s * total g s) R +
        R.length * total (fun a => g a * g a) A := by
  induction R with
  | nil => simp [total]
  | cons r R ih =>
    rw [List.flatMap_cons, total_append, total_sq_cons_map, ih, h0]
    simp only [total, List.length_cons]; grind

/-- If one trial's value has mean 0, so does the sum over `N` independent
    trials. -/
theorem runs_mean_zero {α : Type} (g : α → Int) (A : List α) (h0 : total g A = 0) :
    ∀ N, total (total g) (runs A N) = 0
  | 0 => by simp [runs, total]
  | N + 1 => by rw [runs, total_step g A h0, runs_mean_zero g A h0 N, Int.mul_zero]

/-- If one trial's value has mean 0 and mean square `v`, the sum over `N`
    independent trials has mean square `v * N`. Both sides are multiplied by
    the number of outcomes, so nothing is divided. -/
theorem runs_variance {α : Type} (g : α → Int) (A : List α) (v : Int)
    (h0 : total g A = 0) (h2 : total (fun a => g a * g a) A = v * A.length) :
    ∀ N : Nat, total (fun r => total g r * total g r) (runs A N) =
      v * N * ((runs A N).length : Int)
  | 0 => by simp [runs, total]
  | N + 1 => by
    rw [runs, total_sq_step g A h0, runs_variance g A v h0 h2 N, h2, length_flatMap_cons]
    simp only [Int.natCast_mul, Int.natCast_add, Int.cast_ofNat_Int]
    grind

/-! ### Trials of `n` fair bits -/

/-- One trial: twice the deviation from the mean `n / 2` totals 0. -/
theorem total_twiceDev : ∀ n : Nat, total (twiceDev n) (allBits n) = 0
  | 0 => by decide
  | n + 1 => by
    have key : ∀ xs : List (List Bool),
        total (twiceDev (n + 1)) (xs.flatMap fun t => [false :: t, true :: t]) =
          2 * total (twiceDev n) xs := by
      intro xs
      induction xs with
      | nil => simp [total]
      | cons h t ih =>
        rw [List.flatMap_cons, total_append, ih]
        simp only [total, twiceDev_false, twiceDev_true]; omega
    rw [allBits, key, total_twiceDev n]; rfl

theorem runs_allBits_length (n N : Nat) : (runs (allBits n) N).length = (2 ^ n) ^ N := by
  rw [runs_length, allBits_length]

/-- `N` independent trials of `n` fair bits: the summed deviation has mean 0. -/
theorem many_trials_mean_zero (n N : Nat) :
    total (total (twiceDev n)) (runs (allBits n) N) = 0 :=
  runs_mean_zero _ _ (total_twiceDev n) N

/-- `N` independent trials of `n` fair bits: the sum of `2 * ones - n` has mean
    square `n * N`, so the sum of `ones - n / 2` has variance `n * N / 4`. -/
theorem many_trials_variance (n N : Nat) :
    total (fun r => total (twiceDev n) r * total (twiceDev n) r) (runs (allBits n) N) =
      n * N * ((2 : Int) ^ n) ^ N := by
  have h := runs_variance (twiceDev n) (allBits n) n (total_twiceDev n)
    (by rw [total_eq_sumZ, allBits_length]; simpa [sumSqDev] using sumSqDev_formula n) N
  rw [runs_allBits_length] at h
  simpa using h

/-! ### The network numerator for 200-bit eggs -/

/-- The value `stoufferNum` takes on a run: count the ones in each egg, then
    combine the counts. -/
def networkNum (run : List (List Bool)) : Int := stoufferNum (run.map popcount)

theorem foldl_deviation (eggs : List Nat) : ∀ s : Int,
    eggs.foldl (fun s o => s + deviation o) s = s + total deviation eggs := by
  induction eggs with
  | nil => simp [total]
  | cons o t ih => intro s; simp only [List.foldl_cons, ih, total]; omega

/-- `stoufferNum` is the plain sum of the deviations from 100. -/
theorem stoufferNum_eq_total (eggs : List Nat) : stoufferNum eggs = total deviation eggs := by
  rw [stoufferNum, foldl_deviation]; omega

theorem networkNum_eq_total (run : List (List Bool)) :
    networkNum run = total (fun b => deviation (popcount b)) run := by
  rw [networkNum, stoufferNum_eq_total]
  induction run with
  | nil => rfl
  | cons b t ih => simp only [List.map_cons, total, ih]

theorem gcp_total_deviation :
    total (fun b => deviation (popcount b)) (allBits gcpTrialBits) = 0 := by
  have h := total_twiceDev gcpTrialBits
  have s := sumZ_scale 2 (twiceDev gcpTrialBits) (fun b => deviation (popcount b))
    (by intro b; simp only [twiceDev, deviation, gcpTrialBits]; omega) (allBits gcpTrialBits)
  rw [total_eq_sumZ] at h ⊢
  omega

/-- The space of network outcomes: `N` eggs, each 200 fair bits. -/
def networkRuns (N : Nat) : List (List (List Bool)) := runs (allBits gcpTrialBits) N

/-- `networkRuns N` is every list of `N` bitstrings of length 200, and by
    `networkRuns_nodup` each appears once. -/
theorem mem_networkRuns (N : Nat) (r : List (List Bool)) :
    r ∈ networkRuns N ↔ r.length = N ∧ ∀ b ∈ r, b.length = gcpTrialBits := by
  simp only [networkRuns, mem_runs, mem_allBits]

theorem networkRuns_nodup (N : Nat) : (networkRuns N).Nodup :=
  runs_nodup _ (allBits_nodup _) N

theorem networkRuns_length (N : Nat) :
    (networkRuns N).length = (2 ^ gcpTrialBits) ^ N :=
  runs_allBits_length _ N

/-- **Mean 0.** Over all outcomes of `N` independent fair eggs, the network
    numerator totals 0. This is about the average over the whole space. It
    does not say that any one second's numerator is 0. -/
theorem network_mean_zero (N : Nat) : total networkNum (networkRuns N) = 0 := by
  rw [show networkNum = total (fun b => deviation (popcount b)) from
    funext networkNum_eq_total]
  exact runs_mean_zero _ _ gcp_total_deviation N

/-- **Variance `50 * N`.** Over all outcomes of `N` independent fair eggs, the
    squared network numerator totals `50 * N` times the number of outcomes.
    This is why the network score divides by `sqrt(50 * N)`. It assumes the
    eggs are independent and fair, and it does not say the score is normally
    distributed. -/
theorem network_variance (N : Nat) :
    total (fun r => networkNum r * networkNum r) (networkRuns N) =
      50 * N * ((networkRuns N).length : Int) := by
  rw [show networkNum = total (fun b => deviation (popcount b)) from
    funext networkNum_eq_total]
  refine runs_variance _ _ 50 gcp_total_deviation ?_ N
  rw [total_eq_sumZ, gcp_variance_is_50, allBits_length]
  simp

end NoiseRng
