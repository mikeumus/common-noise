/-
  Hashing a weak source into nearly fair bits, when its bits may be related.

  Von Neumann's trick (`ExtractorStream.lean`) needs independent bits. Here the
  bits may depend on each other. The only assumption about the source is that no
  single string is too likely: every string has probability at most `q`.

  Main results.

    * `leftover_hash`: hash the source with a randomly chosen member of a family
      in which two different inputs rarely collide. For every yes/no test `E` of
      the seed and the output together, the chance of passing differs from its
      chance under perfectly fair bits by some `d` with `(2 d)² ≤ M q`, where `M`
      is the number of possible outputs. This is the leftover hash lemma
      (Impagliazzo, Levin and Luby 1989), a known result.
    * `matrix_universal`: multiplying by a random matrix of bits, modulo 2, is
      such a family. The `m` output bits are `m` random parities of the input.
    * `related_bits_hash`: if each new bit can be guessed with probability at
      most `g`, whatever all earlier bits were, then `n` such bits can be hashed
      to `m` bits with `(2 d)² ≤ 2^m g^n`.
    * `vonNeumann_fails_on_related_bits`: a source of individually fair but
      related bits on which von Neumann's trick gives unfair output.

  What this does not say. `q` and `g` are assumptions about the source. Nothing
  here shows that a real device satisfies them, and nothing here is about our
  recordings. The seed must be uniform, and independent of the source. The seed is
  long here, `m * n` bits. It may be public and it stays good, because the test may
  look at it; the result is about one use of one block.
-/

import LeanExperiments.ExtractorStream

namespace NoiseRng

/-! ### Sums -/

theorem sumQ_add {α : Type} (f g : α → Rat) (xs : List α) :
    sumQ (fun a => f a + g a) xs = sumQ f xs + sumQ g xs := by
  induction xs with
  | nil => simp only [sumQ]; grind
  | cons a t ih => simp only [sumQ, ih]; grind

theorem sumQ_zero {α : Type} (xs : List α) : sumQ (fun _ => 0) xs = 0 := by
  rw [sumQ_const, Rat.mul_zero]

theorem sumQ_le {α : Type} (f g : α → Rat) (xs : List α) (h : ∀ a ∈ xs, f a ≤ g a) :
    sumQ f xs ≤ sumQ g xs := by
  induction xs with
  | nil => exact Rat.le_refl
  | cons a t ih =>
    have h1 := h a (by simp)
    have h2 := ih fun b hb => h b (by simp [hb])
    simp only [sumQ]; grind

theorem sumQ_comm {α β : Type} (f : α → β → Rat) (xs : List α) (ys : List β) :
    sumQ (fun a => sumQ (f a) ys) xs = sumQ (fun b => sumQ (fun a => f a b) xs) ys := by
  induction xs with
  | nil => simp only [sumQ, sumQ_zero]
  | cons a t ih => simp only [sumQ, ih, sumQ_add]

/-- 1 for true, 0 for false. -/
def ind (b : Bool) : Rat := if b then 1 else 0

/-- Summing over the outputs picks out the one that occurs. -/
theorem sumQ_pick {β : Type} [DecidableEq β] (g : β → Rat) (b : β) : ∀ (B : List β), B.Nodup →
    sumQ (fun y => ind (decide (b = y)) * g y) B = if b ∈ B then g b else 0
  | [], _ => by simp [sumQ]
  | y :: B, h => by
    rw [List.nodup_cons] at h
    rw [sumQ, sumQ_pick g b B h.2]
    simp only [List.mem_cons, ind]
    by_cases e : b = y
    · subst e; simp only [h.1, decide_true, ite_true, ite_false, true_or]; grind
    · simp only [e, decide_false, false_or]; grind

/-- Cauchy and Schwarz for a plain sum. -/
theorem sumQ_sq_le {α : Type} (f : α → Rat) (xs : List α) :
    sumQ f xs * sumQ f xs ≤ (xs.length : Rat) * sumQ (fun a => f a * f a) xs := by
  have key : ∀ c, 0 ≤ sumQ (fun a => f a * f a) xs - 2 * c * sumQ f xs
      + (xs.length : Rat) * (c * c) := by
    intro c
    have h := sumQ_nonneg (fun a => (f a - c) * (f a - c)) (fun a => by
      rcases (Rat.le_total : 0 ≤ f a - c ∨ f a - c ≤ 0) with x | x
      · exact Rat.mul_nonneg x x
      · have := Rat.mul_nonneg (show 0 ≤ -(f a - c) by grind) (show 0 ≤ -(f a - c) by grind)
        grind) xs
    have e : (fun a => (f a - c) * (f a - c))
        = fun a => f a * f a + ((-(2 * c)) * f a + c * c) := by funext a; grind
    rw [e, sumQ_add, sumQ_add, sumQ_mul, sumQ_const] at h; grind
  cases xs with
  | nil => simp only [sumQ, Rat.mul_zero]; exact Rat.le_refl
  | cons a t =>
    have hk : (0 : Rat) < ((a :: t).length : Rat) := by
      have : 0 < (a :: t).length := by simp
      exact_mod_cast this
    generalize ((a :: t).length : Rat) = k at *
    generalize sumQ f (a :: t) = s at *
    generalize sumQ (fun a => f a * f a) (a :: t) = Q at *
    have h1 := Rat.mul_nonneg (Rat.le_of_lt hk) (key (s * k⁻¹))
    have h2 := Rat.mul_inv_cancel k (Rat.ne_of_gt hk)
    have h3 : k * (Q - 2 * (s * k⁻¹) * s + k * (s * k⁻¹ * (s * k⁻¹)))
        = k * Q - s * s := by
      generalize k⁻¹ = i at *; grind
    rw [h3] at h1; grind

/-! ### The leftover hash lemma -/

section general
variable {α β σ : Type} [DecidableEq α] [DecidableEq β]

/-- How many seeds make `x` and `x'` collide. -/
def collisions (S : List σ) (h : σ → α → β) (x x' : α) : Rat :=
  sumQ (fun s => ind (decide (h s x = h s x'))) S

/-- Two different inputs collide for at most a fraction `1 / M` of the seeds. -/
def Universal (A : List α) (B : List β) (S : List σ) (h : σ → α → β) : Prop :=
  ∀ x ∈ A, ∀ x' ∈ A, x ≠ x' → (B.length : Rat) * collisions S h x x' ≤ (S.length : Rat)

/-- The average score of the seed and the hashed source. -/
def hashScore (A : List α) (S : List σ) (h : σ → α → β) (w : α → Rat) (G : σ → β → Rat) : Rat :=
  sumQ (fun s => sumQ (fun x => w x * G s (h s x)) A) S / (S.length : Rat)

/-- The average score when the output is replaced by a fair draw from `B`. -/
def fairScore (B : List β) (S : List σ) (G : σ → β → Rat) : Rat :=
  sumQ (fun s => sumQ (G s) B / (B.length : Rat)) S / (S.length : Rat)

/-- The chance that the seed and the hashed source pass the test `E`. -/
def hashProb (A : List α) (S : List σ) (h : σ → α → β) (w : α → Rat) (E : σ → β → Bool) : Rat :=
  sumQ (fun s => sumQ (fun x => w x * ind (E s (h s x))) A) S / (S.length : Rat)

/-- The same chance when the output is replaced by a fair draw from `B`. -/
def fairProb (B : List β) (S : List σ) (E : σ → β → Bool) : Rat :=
  sumQ (fun s => sumQ (fun y => ind (E s y)) B / (B.length : Rat)) S / (S.length : Rat)

/-- The chance of output `y` under seed `s`. -/
def outAt (A : List α) (h : σ → α → β) (w : α → Rat) (s : σ) (y : β) : Rat :=
  sumQ (fun x => w x * ind (decide (h s x = y))) A

omit [DecidableEq α] in
/-- Averages over outputs are averages over inputs. -/
theorem sum_outAt (A : List α) {B : List β} (hB : B.Nodup) (h : σ → α → β) (w : α → Rat) (s : σ)
    (hm : ∀ x ∈ A, h s x ∈ B) (g : β → Rat) :
    sumQ (fun y => outAt A h w s y * g y) B = sumQ (fun x => w x * g (h s x)) A := by
  have e : (fun y => outAt A h w s y * g y)
      = fun y => sumQ (fun x => w x * (ind (decide (h s x = y)) * g y)) A := by
    funext y
    rw [outAt, Rat.mul_comm, ← sumQ_mul]
    exact sumQ_congr _ _ _ fun x _ => by grind
  rw [e, sumQ_comm]
  refine sumQ_congr _ _ _ fun x hx => ?_
  rw [sumQ_mul, sumQ_pick g _ B hB, ite_eq_left (hm x hx)]

/-- The chance that two draws from the source collide, added over all seeds. -/
theorem sum_outAt_sq {A : List α} {B : List β} {S : List σ} {h : σ → α → β} {w : α → Rat} {q : Rat}
    (hA : A.Nodup) (hB : B.Nodup) (hB0 : 0 < (B.length : Rat)) (hm : ∀ s ∈ S, ∀ x ∈ A, h s x ∈ B)
    (hU : Universal A B S h) (w0 : ∀ x, 0 ≤ w x) (w1 : sumQ w A = 1) (wq : ∀ x ∈ A, w x ≤ q) :
    sumQ (fun s => sumQ (fun y => outAt A h w s y * outAt A h w s y) B) S
      ≤ (S.length : Rat) * (q + (B.length : Rat)⁻¹) := by
  have n0 : (0 : Rat) ≤ (S.length : Rat) := by exact_mod_cast Nat.zero_le _
  have i0 : 0 ≤ (B.length : Rat)⁻¹ := Rat.le_of_lt (Rat.inv_pos.mpr hB0)
  have e1 : ∀ s ∈ S, sumQ (fun y => outAt A h w s y * outAt A h w s y) B
      = sumQ (fun x => sumQ (fun x' => w x * (w x' * ind (decide (h s x' = h s x)))) A) A := by
    intro s hs
    rw [sum_outAt A hB h w s (hm s hs) (outAt A h w s)]
    exact sumQ_congr _ _ _ fun x _ => by rw [sumQ_mul]; rfl
  have e2 : sumQ (fun s => sumQ (fun y => outAt A h w s y * outAt A h w s y) B) S
      = sumQ (fun x => w x * sumQ (fun x' => w x' * collisions S h x' x) A) A := by
    rw [sumQ_congr _ _ S e1, sumQ_comm]
    refine sumQ_congr _ _ _ fun x _ => ?_
    rw [sumQ_comm, ← sumQ_mul]
    refine sumQ_congr _ _ _ fun x' _ => ?_
    rw [sumQ_mul, sumQ_mul]; rfl
  rw [e2]
  have b1 : ∀ x ∈ A, sumQ (fun x' => w x' * collisions S h x' x) A
      ≤ (S.length : Rat) * (q + (B.length : Rat)⁻¹) := by
    intro x hx
    have step : sumQ (fun x' => w x' * collisions S h x' x) A
        ≤ sumQ (fun x' => (S.length : Rat) * (ind (decide (x = x')) * w x')
            + (S.length : Rat) * (B.length : Rat)⁻¹ * w x') A := by
      refine sumQ_le _ _ _ fun x' hx' => ?_
      by_cases e : x = x'
      · subst e
        have : collisions S h x x = (S.length : Rat) := by
          simp only [collisions, decide_true, ind, ite_true]; rw [sumQ_const, Rat.mul_one]
        rw [this]
        have := Rat.mul_nonneg (Rat.mul_nonneg n0 i0) (w0 x)
        simp only [decide_true, ind, ite_true]; grind
      · have c := Rat.mul_le_mul_of_nonneg_left (hU x' hx' x hx (Ne.symm e)) i0
        have c2 : collisions S h x' x ≤ (S.length : Rat) * (B.length : Rat)⁻¹ := by
          rw [← Rat.mul_assoc, Rat.mul_comm (B.length : Rat)⁻¹, Rat.mul_inv_cancel _
            (Rat.ne_of_gt hB0), Rat.one_mul] at c
          rw [Rat.mul_comm (S.length : Rat)]; exact c
        have := Rat.mul_le_mul_of_nonneg_left c2 (w0 x')
        simp only [e, decide_false, ind]; grind
    refine Rat.le_trans step ?_
    rw [sumQ_add, sumQ_mul, sumQ_mul, sumQ_pick w x A hA, ite_eq_left hx, w1]
    have := Rat.mul_le_mul_of_nonneg_left (wq x hx) n0
    grind
  refine Rat.le_trans (sumQ_le _ _ _ fun x hx => Rat.mul_le_mul_of_nonneg_left (b1 x hx) (w0 x)) ?_
  have : (fun x => w x * ((S.length : Rat) * (q + (B.length : Rat)⁻¹)))
      = fun x => ((S.length : Rat) * (q + (B.length : Rat)⁻¹)) * w x := by
    funext x; exact Rat.mul_comm _ _
  rw [this, sumQ_mul, w1, Rat.mul_one]; exact Rat.le_refl

/-- The leftover hash lemma for a score `G` between 0 and 1. -/
theorem leftover_hash_score {A : List α} {B : List β} {S : List σ} {h : σ → α → β} {w : α → Rat} {q : Rat}
    (hA : A.Nodup) (hB : B.Nodup) (hB0 : 0 < (B.length : Rat)) (hS0 : 0 < (S.length : Rat))
    (hm : ∀ s ∈ S, ∀ x ∈ A, h s x ∈ B) (hU : Universal A B S h) (w0 : ∀ x, 0 ≤ w x)
    (w1 : sumQ w A = 1) (wq : ∀ x ∈ A, w x ≤ q) (G : σ → β → Rat)
    (hG : ∀ s y, 0 ≤ G s y ∧ G s y ≤ 1) :
    (2 * (hashScore A S h w G - fairScore B S G)) * (2 * (hashScore A S h w G - fairScore B S G))
      ≤ (B.length : Rat) * q := by
  have sq := sum_outAt_sq hA hB hB0 hm hU w0 w1 wq
  have hMi := Rat.mul_inv_cancel _ (Rat.ne_of_gt hB0)
  have hni := Rat.mul_inv_cancel _ (Rat.ne_of_gt hS0)
  -- the signed difference from fair, one output at a time
  let sg : σ → β → Rat := fun s y => 2 * G s y - 1
  let e : σ → β → Rat := fun s y => outAt A h w s y - (B.length : Rat)⁻¹
  have sg2 : ∀ s y, sg s y * sg s y ≤ 1 := by
    intro s y
    have ⟨g0, g1⟩ := hG s y
    have := Rat.mul_nonneg g0 (show 0 ≤ 1 - G s y by grind)
    simp only [sg]; grind
  have row : ∀ s ∈ S, sumQ (fun y => sg s y * e s y) B
      = 2 * (sumQ (fun x => w x * G s (h s x)) A
          - sumQ (fun y => G s y) B / (B.length : Rat)) := by
    intro s hs
    have a1 := sum_outAt A hB h w s (hm s hs) (fun y => G s y)
    have a2 := sum_outAt A hB h w s (hm s hs) (fun _ => 1)
    have a3 : sumQ (fun x => w x * 1) A = 1 := by
      rw [sumQ_congr _ w A (fun x _ => Rat.mul_one _), w1]
    have x : (fun y => sg s y * e s y) = fun y => 2 * (outAt A h w s y * G s y)
        + ((-1) * (outAt A h w s y * 1) + ((-(2 * (B.length : Rat)⁻¹)) * G s y
        + (B.length : Rat)⁻¹)) := by
      funext y; simp only [sg, e]; grind
    rw [x]
    simp only [sumQ_add, sumQ_mul, sumQ_const]
    rw [a1, a2, a3, hMi, Rat.div_def]; grind
  have all : sumQ (fun s => sumQ (fun y => sg s y * e s y) B) S
      = (S.length : Rat) * (2 * (hashScore A S h w G - fairScore B S G)) := by
    rw [sumQ_congr _ _ S row]
    have x : (fun s => 2 * (sumQ (fun x => w x * G s (h s x)) A
          - sumQ (fun y => G s y) B / (B.length : Rat)))
        = fun s => 2 * sumQ (fun x => w x * G s (h s x)) A
          + (-2) * (sumQ (fun y => G s y) B / (B.length : Rat)) := by funext s; grind
    rw [x, sumQ_add, sumQ_mul, sumQ_mul, hashScore, fairScore, Rat.div_def, Rat.div_def]
    generalize sumQ (fun s => sumQ (fun x => w x * G s (h s x)) A) S = P
    generalize sumQ (fun s => sumQ (fun y => G s y) B / (B.length : Rat)) S = Q
    generalize (S.length : Rat)⁻¹ = i at *
    generalize (S.length : Rat) = n at *
    grind
  -- Cauchy and Schwarz twice
  have cs1 := sumQ_sq_le (fun s => sumQ (fun y => sg s y * e s y) B) S
  have cs2 : ∀ s ∈ S, sumQ (fun y => sg s y * e s y) B * sumQ (fun y => sg s y * e s y) B
      ≤ (B.length : Rat) * sumQ (fun y => outAt A h w s y * outAt A h w s y) B - 1 := by
    intro s hs
    have c := sumQ_sq_le (fun y => sg s y * e s y) B
    have sq_nonneg : ∀ r : Rat, 0 ≤ r * r := by
      intro r
      rcases (Rat.le_total : 0 ≤ r ∨ r ≤ 0) with x | x
      · exact Rat.mul_nonneg x x
      · have := Rat.mul_nonneg (show 0 ≤ -r by grind) (show 0 ≤ -r by grind)
        grind
    have le : sumQ (fun y => sg s y * e s y * (sg s y * e s y)) B
        ≤ sumQ (fun y => e s y * e s y) B := by
      refine sumQ_le _ _ _ fun y _ => ?_
      have h1 : sg s y * e s y * (sg s y * e s y) = (sg s y * sg s y) * (e s y * e s y) := by grind
      have := Rat.mul_le_mul_of_nonneg_right (sg2 s y) (sq_nonneg (e s y))
      rw [h1]; grind
    have c := Rat.le_trans c (Rat.mul_le_mul_of_nonneg_left le (Rat.le_of_lt hB0))
    have x : (fun y => e s y * e s y)
        = fun y => outAt A h w s y * outAt A h w s y
          + ((-(2 * (B.length : Rat)⁻¹)) * (outAt A h w s y * 1)
          + (B.length : Rat)⁻¹ * (B.length : Rat)⁻¹) := by
      funext y; simp only [e]; grind
    have a2 := sum_outAt A hB h w s (hm s hs) (fun _ => 1)
    have a3 : sumQ (fun x => w x * 1) A = 1 := by
      rw [sumQ_congr _ w A (fun x _ => Rat.mul_one _), w1]
    rw [x] at c
    simp only [sumQ_add, sumQ_mul, sumQ_const] at c
    rw [a2, a3] at c
    refine Rat.le_trans c ?_
    generalize sumQ (fun y => outAt A h w s y * outAt A h w s y) B = Q
    generalize (B.length : Rat)⁻¹ = i at *
    generalize (B.length : Rat) = M at *
    have : M * (Q + (-(2 * i) * 1 + i * (M * i))) = M * Q - 1 := by
      rw [hMi]; grind
    rw [this]; exact Rat.le_refl
  have cs3 := sumQ_le _ _ S cs2
  have x3 : (fun s => (B.length : Rat) * sumQ (fun y => outAt A h w s y * outAt A h w s y) B - 1)
      = fun s => (B.length : Rat) * sumQ (fun y => outAt A h w s y * outAt A h w s y) B + (-1) := by
    funext s; grind
  rw [x3, sumQ_add, sumQ_mul, sumQ_const] at cs3
  rw [all] at cs1
  have c4 := Rat.mul_le_mul_of_nonneg_left sq (Rat.le_of_lt hB0)
  generalize 2 * (hashScore A S h w G - fairScore B S G) = d at *
  generalize sumQ (fun s => sumQ (fun y => outAt A h w s y * outAt A h w s y) B) S = Z at *
  generalize sumQ (fun s => sumQ (fun y => sg s y * e s y) B * sumQ (fun y => sg s y * e s y) B) S
    = Y at *
  generalize (B.length : Rat)⁻¹ = i at *
  generalize (B.length : Rat) = M at *
  generalize (S.length : Rat) = n at *
  have c5 : Y ≤ n * (M * q) := by
    have : M * (n * (q + i)) = n * (M * q) + n := by grind
    rw [this] at c4; grind
  have c6 := Rat.mul_le_mul_of_nonneg_left c5 (Rat.le_of_lt hS0)
  have c7 : (n * n) * (d * d) ≤ (n * n) * (M * q) := by
    have h1 : n * d * (n * d) = (n * n) * (d * d) := by grind
    have h2 : n * (n * (M * q)) = (n * n) * (M * q) := by grind
    rw [h1] at cs1; rw [h2] at c6; exact Rat.le_trans cs1 c6
  exact Rat.le_of_mul_le_mul_left c7 (Rat.mul_pos hS0 hS0)

/-- **The leftover hash lemma**, for every test of the seed and the output. -/
theorem leftover_hash {A : List α} {B : List β} {S : List σ} {h : σ → α → β} {w : α → Rat} {q : Rat}
    (hA : A.Nodup) (hB : B.Nodup) (hB0 : 0 < (B.length : Rat)) (hS0 : 0 < (S.length : Rat))
    (hm : ∀ s ∈ S, ∀ x ∈ A, h s x ∈ B) (hU : Universal A B S h) (w0 : ∀ x, 0 ≤ w x)
    (w1 : sumQ w A = 1) (wq : ∀ x ∈ A, w x ≤ q) (E : σ → β → Bool) :
    (2 * (hashProb A S h w E - fairProb B S E)) * (2 * (hashProb A S h w E - fairProb B S E))
      ≤ (B.length : Rat) * q :=
  leftover_hash_score hA hB hB0 hS0 hm hU w0 w1 wq (fun s y => ind (E s y)) fun s y => by
    simp only [ind]; split <;> decide +kernel

end general

/-! ### A concrete family: random parities -/

/-- The parity of the input bits picked out by `r`. -/
def parity : List Bool → List Bool → Bool
  | a :: r, b :: x => (a && b) ^^ parity r x
  | _, _ => false

/-- One parity for each row: multiplication by a matrix of bits, modulo 2. -/
def matrixHash (R : List (List Bool)) (x : List Bool) : List Bool := R.map fun r => parity r x

theorem sumQ_flatMap_cons {α : Type} (f : List α → Rat) (A : List α) (R : List (List α)) :
    sumQ f (R.flatMap fun r => A.map fun a => a :: r)
      = sumQ (fun r => sumQ (fun a => f (a :: r)) A) R := by
  have m : ∀ (r : List α) (A : List α), sumQ f (A.map fun a => a :: r)
      = sumQ (fun a => f (a :: r)) A := by
    intro r A; induction A with
    | nil => rfl
    | cons a t ih => simp only [List.map_cons, sumQ, ih]
  induction R with
  | nil => rfl
  | cons r R ih => rw [List.flatMap_cons, sumQ_append, ih, m]; rfl

theorem sumQ_allBits_succ (f : List Bool → Rat) (n : Nat) : sumQ f (allBits (n + 1))
    = sumQ (fun t => f (false :: t) + f (true :: t)) (allBits n) := by
  rw [allBits]
  generalize allBits n = R
  induction R with
  | nil => rfl
  | cons r R ih => rw [List.flatMap_cons, sumQ_append, ih]; simp only [sumQ]; grind

private theorem bit_same : ∀ a u v : Bool,
    ind (decide (((false && a) ^^ u) = ((false && a) ^^ v)))
      + ind (decide (((true && a) ^^ u) = ((true && a) ^^ v))) = 2 * ind (decide (u = v)) := by decide +kernel

theorem bit_differ : ∀ a b u v : Bool, a ≠ b →
    ind (decide (((false && a) ^^ u) = ((false && b) ^^ v)))
      + ind (decide (((true && a) ^^ u) = ((true && b) ^^ v))) = 1 := by decide +kernel

/-- A random parity separates two different strings exactly half the time. -/
theorem parity_collisions : ∀ (n : Nat) (x x' : List Bool), x.length = n → x'.length = n → x ≠ x' →
    2 * sumQ (fun r => ind (decide (parity r x = parity r x'))) (allBits n) = 2 ^ n
  | 0, x, x', h, h', ne => by
    rw [List.length_eq_zero_iff] at h h'; exact absurd (h.trans h'.symm) ne
  | n + 1, a :: x, b :: x', h, h', ne => by
    have hx : x.length = n := by simpa using h
    have hx' : x'.length = n := by simpa using h'
    rw [sumQ_allBits_succ, Rat.pow_succ]
    by_cases e : a = b
    · subst e
      have ih := parity_collisions n x x' hx hx' fun e => ne (by rw [e])
      have : (fun t => ind (decide (parity (false :: t) (a :: x) = parity (false :: t) (a :: x')))
            + ind (decide (parity (true :: t) (a :: x) = parity (true :: t) (a :: x'))))
          = fun t => 2 * ind (decide (parity t x = parity t x')) := by
        funext t; exact bit_same _ _ _
      rw [this, sumQ_mul]; grind
    · have : (fun t => ind (decide (parity (false :: t) (a :: x) = parity (false :: t) (b :: x')))
            + ind (decide (parity (true :: t) (a :: x) = parity (true :: t) (b :: x'))))
          = fun _ => 1 := by
        funext t; exact bit_differ _ _ _ _ e
      rw [this, sumQ_const, allBits_length]; push_cast; grind

/-- `m` independent parities all agree with probability `1 / 2^m`. -/
theorem matrix_collisions (n : Nat) (x x' : List Bool) : ∀ m,
    collisions (runs (allBits n) m) matrixHash x x'
      = (sumQ (fun r => ind (decide (parity r x = parity r x'))) (allBits n)) ^ m
  | 0 => by simp only [collisions, runs, sumQ, matrixHash, List.map_nil, ind, decide_true, ite_true,
      Rat.pow_zero]; grind
  | m + 1 => by
    have ih := matrix_collisions n x x' m
    simp only [collisions] at ih ⊢
    rw [runs, sumQ_flatMap_cons, Rat.pow_succ, ← ih, Rat.mul_comm, ← sumQ_mul]
    refine sumQ_congr _ _ _ fun R _ => ?_
    rw [Rat.mul_comm, ← sumQ_mul]
    refine sumQ_congr _ _ _ fun r _ => ?_
    simp only [matrixHash, List.map_cons, List.cons.injEq, ind, decide_eq_true_eq]
    by_cases h1 : parity r x = parity r x' <;>
      by_cases h2 : (R.map fun r => parity r x) = R.map fun r => parity r x' <;>
      simp only [h1, h2, and_true, and_false, ite_true, ite_false] <;> grind

theorem cast_two_pow (k : Nat) : ((2 ^ k : Nat) : Rat) = 2 ^ k := by push_cast; rfl

theorem mul_pow' (a b : Rat) : ∀ m : Nat, (a * b) ^ m = a ^ m * b ^ m
  | 0 => by simp only [Rat.pow_zero]; grind
  | m + 1 => by rw [Rat.pow_succ, Rat.pow_succ, Rat.pow_succ, mul_pow' a b m]; grind

theorem matrix_universal (n m : Nat) :
    Universal (allBits n) (allBits m) (runs (allBits n) m) matrixHash := by
  intro x hx x' hx' ne
  rw [matrix_collisions, allBits_length, runs_length, allBits_length, cast_two_pow, ← mul_pow',
    parity_collisions n x x' ((mem_allBits n x).mp hx) ((mem_allBits n x').mp hx') ne]
  push_cast; exact Rat.le_refl

/-- Hashing any source of `n` bits whose strings all have probability at most `q`
    to `m` bits. No independence is assumed. -/
theorem parity_hash (n m : Nat) (w : List Bool → Rat) (q : Rat) (w0 : ∀ x, 0 ≤ w x)
    (w1 : sumQ w (allBits n) = 1) (wq : ∀ x ∈ allBits n, w x ≤ q)
    (E : List (List Bool) → List Bool → Bool) :
    let d := hashProb (allBits n) (runs (allBits n) m) matrixHash w E
      - fairProb (allBits m) (runs (allBits n) m) E
    2 * d * (2 * d) ≤ 2 ^ m * q := by
  have pos : ∀ k : Nat, (0 : Rat) < 2 ^ k := two_pow_pos
  have h := leftover_hash (S := runs (allBits n) m) (h := matrixHash) (allBits_nodup n)
    (allBits_nodup m) (by rw [allBits_length, cast_two_pow]; exact pos m)
    (by rw [runs_length, allBits_length, ← Nat.pow_mul, cast_two_pow]; exact pos _)
    (fun R hR x _ => (mem_allBits m _).mpr (by
      rw [matrixHash, List.length_map]; exact ((mem_runs _ m R).mp hR).1))
    (matrix_universal n m) w0 w1 wq E
  rw [allBits_length, cast_two_pow] at h
  exact h

/-! ### Bits that depend on their past -/

/-- The probability of a string when `c past` is the chance that the next bit is
    `true`. Strings are written newest bit first. Every source of bits has this
    form, because `c` may use the whole past. -/
def chance (c : List Bool → Rat) : List Bool → Rat
  | [] => 1
  | b :: past => (if b then c past else 1 - c past) * chance c past

/-- Whatever came before, the next bit can be guessed with probability at most `g`. -/
def GuessAtMost (g : Rat) (c : List Bool → Rat) : Prop := ∀ past, c past ≤ g ∧ 1 - c past ≤ g

section source
variable {g : Rat} {c : List Bool → Rat}

theorem step_bounds (hc : GuessAtMost g c) (h1 : g ≤ 1) (b : Bool) (past : List Bool) :
    0 ≤ (if b then c past else 1 - c past) ∧ (if b then c past else 1 - c past) ≤ g := by
  have := hc past
  cases b <;> simp only [ite_true, Bool.false_eq_true, ite_false] <;> constructor <;> grind

theorem chance_nonneg (hc : GuessAtMost g c) (h1 : g ≤ 1) : ∀ x, 0 ≤ chance c x
  | [] => by simp only [chance]; decide
  | b :: past => Rat.mul_nonneg (step_bounds hc h1 b past).1 (chance_nonneg hc h1 past)

theorem chance_le (hc : GuessAtMost g c) (h1 : g ≤ 1) : ∀ x, chance c x ≤ g ^ x.length
  | [] => by simp only [chance, List.length_nil, Rat.pow_zero]; exact Rat.le_refl
  | b :: past => by
    have ⟨s0, s1⟩ := step_bounds hc h1 b past
    have a := Rat.mul_le_mul_of_nonneg_left (chance_le hc h1 past) s0
    have g0 : 0 ≤ g ^ past.length := Rat.pow_nonneg (Rat.le_trans s0 s1)
    have b' := Rat.mul_le_mul_of_nonneg_right s1 g0
    rw [chance, List.length_cons, Rat.pow_succ, Rat.mul_comm (g ^ past.length)]
    exact Rat.le_trans a b'

theorem chance_sum (c : List Bool → Rat) : ∀ n, sumQ (chance c) (allBits n) = 1
  | 0 => by simp only [allBits, sumQ, chance]; grind
  | n + 1 => by
    rw [sumQ_allBits_succ, ← chance_sum c n]
    refine sumQ_congr _ _ _ fun t _ => ?_
    simp only [chance, ite_true, Bool.false_eq_true, ite_false]; grind

/-- **Related bits, hashed.** If no bit can be guessed better than `g` from all the
    bits before it, `n` of them hash to `m` bits that no test, even one that sees
    the seed, tells from fair bits by more than `d`, with `(2 d)² ≤ 2^m g^n`. -/
theorem related_bits_hash (hc : GuessAtMost g c) (h1 : g ≤ 1) (n m : Nat)
    (E : List (List Bool) → List Bool → Bool) :
    let d := hashProb (allBits n) (runs (allBits n) m) matrixHash (chance c) E
      - fairProb (allBits m) (runs (allBits n) m) E
    2 * d * (2 * d) ≤ 2 ^ m * g ^ n :=
  parity_hash n m (chance c) (g ^ n) (chance_nonneg hc h1) (chance_sum c n)
    (fun x hx => by rw [← (mem_allBits n x).mp hx]; exact chance_le hc h1 x) E

end source

/-- A source that starts fair and then switches with probability 3/4. -/
def switching : List Bool → Rat
  | [] => 1 / 2
  | true :: _ => 1 / 4
  | false :: _ => 3 / 4

theorem switching_guess : GuessAtMost (3 / 4) switching := by
  intro past
  match past with
  | [] => decide +kernel
  | true :: _ => simp only [switching]; decide +kernel
  | false :: _ => simp only [switching]; decide +kernel

/-- The chance of an event about the first four bits `a b c d`, oldest first. -/
def switchingProb (event : Bool → Bool → Bool → Bool → Bool) : Rat :=
  sumQ (fun x => match x with
    | [d, c, b, a] => if event a b c d then chance switching x else 0
    | _ => 0) (allBits 4)

/-- **Von Neumann's trick fails on related bits.** Each of the four bits is fair by
    itself. When both pairs emit a bit, the two emitted bits are equal three times
    as often as they differ. Fair output would make those equally likely. -/
theorem vonNeumann_fails_on_related_bits :
    (switchingProb (fun a _ _ _ => a) = 1 / 2 ∧ switchingProb (fun _ b _ _ => b) = 1 / 2 ∧
      switchingProb (fun _ _ c _ => c) = 1 / 2 ∧ switchingProb (fun _ _ _ d => d) = 1 / 2) ∧
    switchingProb (fun a b c d => (vonNeumann a b).isSome && vonNeumann a b == vonNeumann c d)
      = 27 / 64 ∧
    switchingProb (fun a b c d => (vonNeumann a b).isSome && (vonNeumann c d).isSome &&
      vonNeumann a b != vonNeumann c d) = 9 / 64 := by decide +kernel

end NoiseRng
