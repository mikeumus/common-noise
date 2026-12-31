/-
  One key for many blocks.

  `ShortKey.lean` hashes one block of noise. Here the same key hashes `k` blocks in
  a row, and the blocks may depend on each other. The main results:

    * `key_reuse`: if one block is within `d` of fair, whatever the blocks before it
      were, then `k` blocks hashed with one key are together within `k * d` of fair.
      "Together" means for every test that sees the key and all `k` outputs at once.
    * `related_bits_key_reuse`: the same for one long stream of related bits, cut
      into blocks of `n`, with a key of `n + m - 1` bits.

  The proof replaces the hashed blocks by fair ones, one at a time. Each swap costs
  at most `d`, because the block being swapped is still hard to guess after all
  earlier noise is fixed, and the key is still uniform then.

  The condition that makes it true. The source `w` depends on the earlier noise and
  not on the key. If the key can affect the device, the result does not apply. The
  published outputs depend on the key, so they must not feed back into the device
  either. As before, the guessing chance `g` is an assumption, the key must be uniform,
  the result is known (it is a standard hybrid argument), and nothing here is about
  our recordings.
-/

import LeanExperiments.ShortKey

namespace NoiseRng

/-- `a` and `b` differ by at most `d`. -/
def Within (d a b : Rat) : Prop := a - b ≤ d ∧ b - a ≤ d

theorem Within.trans {d e a b c : Rat} (h : Within d a b) (h' : Within e b c) :
    Within (d + e) a c := by
  obtain ⟨h1, h2⟩ := h; obtain ⟨h3, h4⟩ := h'
  constructor <;> grind

/-- From a bound on squares to a bound on the difference. -/
theorem within_of_sq {d a b : Rat} (d0 : 0 ≤ d)
    (h : 2 * (a - b) * (2 * (a - b)) ≤ 2 * d * (2 * d)) : Within d a b := by
  have key : ∀ x : Rat, x * x ≤ d * d → x ≤ d := by
    intro x hx
    apply Classical.byContradiction
    intro hn
    have hn := Rat.not_le.mp hn
    have := Rat.mul_pos (show 0 < x - d by grind) (show 0 < x + d by grind)
    grind
  constructor <;> apply key <;> grind

section general
variable {α β σ : Type}

/-- The average score of `k` further blocks, all hashed with the key `s`, when the
    noise so far was `past`, newest block first. The next block is `x` with
    probability `w past x`. `F` scores the list of outputs. -/
def blocksScore (A : List α) (h : σ → α → β) (w : List α → α → Rat) (s : σ) :
    Nat → List α → (List β → Rat) → Rat
  | 0, _, F => F []
  | k + 1, past, F =>
    sumQ (fun x => w past x * blocksScore A h w s k (x :: past) fun ys => F (h s x :: ys)) A

/-- The average score of `k` independent fair draws from `B`. -/
def fairBlocks (B : List β) : Nat → (List β → Rat) → Rat
  | 0, F => F []
  | k + 1, F => sumQ (fun y => fairBlocks B k fun ys => F (y :: ys)) B / (B.length : Rat)

/-- The average over all keys. -/
def average (S : List σ) (f : σ → Rat) : Rat := sumQ f S / (S.length : Rat)

theorem average_comm (S : List σ) (A : List α) (w : α → Rat) (f : σ → α → Rat) :
    average S (fun s => sumQ (fun x => w x * f s x) A)
      = sumQ (fun x => w x * average S fun s => f s x) A := by
  simp only [average, Rat.div_def]
  rw [sumQ_comm, Rat.mul_comm, ← sumQ_mul]
  refine sumQ_congr _ _ _ fun x _ => ?_
  rw [sumQ_mul]; grind

/-- Averaging keeps two quantities as close as they were. -/
theorem within_average {A : List α} {w : α → Rat} {f g : α → Rat} {d : Rat} (w0 : ∀ x, 0 ≤ w x)
    (w1 : sumQ w A = 1) (h : ∀ x, Within d (f x) (g x)) :
    Within d (sumQ (fun x => w x * f x) A) (sumQ (fun x => w x * g x) A) := by
  have one : ∀ f g : α → Rat, (∀ x, f x - g x ≤ d) →
      sumQ (fun x => w x * f x) A - sumQ (fun x => w x * g x) A ≤ d := by
    intro f g h
    have := sumQ_le (fun x => w x * f x) (fun x => w x * g x + d * w x) A fun x _ => by
      have := Rat.mul_le_mul_of_nonneg_left (h x) (w0 x)
      grind
    rw [sumQ_add, sumQ_mul, w1] at this; grind
  exact ⟨one f g fun x => (h x).1, one g f fun x => (h x).2⟩

theorem fairBlocks_bounds {B : List β} (hB0 : 0 < (B.length : Rat)) : ∀ (k : Nat) (F : List β → Rat),
    (∀ ys, 0 ≤ F ys ∧ F ys ≤ 1) → 0 ≤ fairBlocks B k F ∧ fairBlocks B k F ≤ 1
  | 0, F, hF => hF []
  | k + 1, F, hF => by
    have ih := fun y => fairBlocks_bounds hB0 k (fun ys => F (y :: ys)) fun ys => hF (y :: ys)
    have i0 := Rat.inv_pos.mpr hB0
    have l := sumQ_nonneg _ (fun y => (ih y).1) B
    have u := sumQ_le _ (fun _ => 1) B fun y _ => (ih y).2
    rw [sumQ_const, Rat.mul_one] at u
    simp only [fairBlocks, Rat.div_def]
    refine ⟨Rat.mul_nonneg l (Rat.le_of_lt i0), ?_⟩
    have := Rat.mul_le_mul_of_nonneg_right u (Rat.le_of_lt i0)
    rwa [Rat.mul_inv_cancel _ (Rat.ne_of_gt hB0)] at this

/-- **One key, many blocks: the errors add.** -/
theorem key_reuse [DecidableEq α] [DecidableEq β] {A : List α} {B : List β} {S : List σ}
    {h : σ → α → β} {w : List α → α → Rat} {q d : Rat}
    (hA : A.Nodup) (hB : B.Nodup) (hB0 : 0 < (B.length : Rat)) (hS0 : 0 < (S.length : Rat))
    (hm : ∀ s ∈ S, ∀ x ∈ A, h s x ∈ B) (hU : Universal A B S h) (w0 : ∀ past x, 0 ≤ w past x)
    (w1 : ∀ past, sumQ (w past) A = 1) (wq : ∀ past, ∀ x ∈ A, w past x ≤ q)
    (d0 : 0 ≤ d) (hd : (B.length : Rat) * q ≤ 2 * d * (2 * d)) :
    ∀ (k : Nat) (past : List α) (F : σ → List β → Rat), (∀ s ys, 0 ≤ F s ys ∧ F s ys ≤ 1) →
      Within (k * d) (average S fun s => blocksScore A h w s k past (F s))
        (average S fun s => fairBlocks B k (F s))
  | 0, past, F, _ => by
    simp only [blocksScore, fairBlocks, Within]
    constructor <;> push_cast <;> grind
  | k + 1, past, F, hF => by
    -- later blocks first: for each value of this block, they cost `k * d`
    have a1 : Within (k * d) (average S fun s => blocksScore A h w s (k + 1) past (F s))
        (average S fun s => sumQ (fun x => w past x *
          fairBlocks B k fun ys => F s (h s x :: ys)) A) := by
      simp only [blocksScore]
      rw [average_comm, average_comm]
      exact within_average (w0 past) (w1 past) fun x =>
        key_reuse hA hB hB0 hS0 hm hU w0 w1 wq d0 hd k (x :: past)
          (fun s ys => F s (h s x :: ys)) fun s ys => hF s _
    -- then this block, which costs `d`
    have a2 := within_of_sq d0 (Rat.le_trans
      (leftover_hash_score hA hB hB0 hS0 hm hU (w0 past) (w1 past) (wq past)
        (fun s y => fairBlocks B k fun ys => F s (y :: ys))
        fun s y => fairBlocks_bounds hB0 k _ fun ys => hF s _) hd)
    have a3 := a1.trans a2
    have e : ((k + 1 : Nat) : Rat) * d = k * d + d := by push_cast; grind
    rw [e]; exact a3

end general

/-! ### One long stream of related bits -/

/-- The chance of the next block `x`, given the earlier blocks, when the bits come from
    the source `c`. -/
def nextBlock (c : List Bool → Rat) (past : List (List Bool)) (x : List Bool) : Rat :=
  chance (fun t => c (t ++ past.flatten)) x

/-- Cutting the stream into blocks changes nothing: the chance of a longer string is
    the chance of the older part times the chance of the newer part after it. -/
theorem chance_append (c : List Bool → Rat) (old : List Bool) : ∀ new : List Bool,
    chance c (new ++ old) = chance (fun t => c (t ++ old)) new * chance c old
  | [] => by simp only [List.nil_append, chance]; grind
  | b :: t => by
    simp only [List.cons_append, chance, chance_append c old t]; grind

/-- **Related bits, one short key, many blocks.** `k` blocks of `n` related bits are
    hashed to `m` bits each with one key of `n + m - 1` bits. If `2^m g^n ≤ (2 d)²`,
    no score of the key and all `k` outputs differs from fair by more than `k * d`. -/
theorem related_bits_key_reuse {g d : Rat} {c : List Bool → Rat} (hc : GuessAtMost g c)
    (h1 : g ≤ 1) {n m N : Nat} (hN : N + 1 = n + m) (d0 : 0 ≤ d)
    (hd : 2 ^ m * g ^ n ≤ 2 * d * (2 * d)) (k : Nat) (F : List Bool → List (List Bool) → Rat)
    (hF : ∀ t ys, 0 ≤ F t ys ∧ F t ys ≤ 1) :
    Within (k * d)
      (average (allBits N) fun t =>
        blocksScore (allBits n) (windowHash m) (nextBlock c) t k [] (F t))
      (average (allBits N) fun t => fairBlocks (allBits m) k (F t)) := by
  have hc' : ∀ past : List (List Bool), GuessAtMost g fun t => c (t ++ past.flatten) :=
    fun _ _ => hc _
  exact key_reuse (allBits_nodup n) (allBits_nodup m)
    (by rw [allBits_length, cast_two_pow]; exact two_pow_pos m)
    (by rw [allBits_length, cast_two_pow]; exact two_pow_pos N)
    (fun t _ x _ => (mem_allBits m _).mpr (windowHash_length m t x))
    (window_universal hN) (fun past => chance_nonneg (hc' past) h1)
    (fun past => chance_sum _ n)
    (q := g ^ n) (fun past x hx => by
      have := chance_le (hc' past) h1 x
      rwa [(mem_allBits n x).mp hx] at this)
    d0 (by rw [allBits_length, cast_two_pow]; exact hd) k [] F hF

end NoiseRng
