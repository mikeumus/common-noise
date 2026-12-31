/-
  Hashing with a short key.

  `Hashing.lean` turns `n` related bits into `m` nearly fair ones, but its key is a
  whole random matrix, `m * n` bits. Here every row of the matrix is a window of one
  random string: output bit `i` uses key bits `i, i + 1, …, i + n - 1`. The key then
  has `n + m - 1` bits, and the guarantee is exactly the same.

  Such a matrix has constant diagonals (it is a Hankel matrix, a Toeplitz matrix
  with its rows reversed). That this family is universal is a known result
  (Mansour, Nisan and Tiwari 1990; Krawczyk 1994).

  Why it works. Take two different inputs and the first place `j` where they
  differ. Output bit 0 depends on key bit `j`, and no later output bit does. So
  that key bit alone makes output bit 0 collide exactly half the time, whatever the
  rest does. Then repeat for the next output bit.

  The limits are those of `Hashing.lean`: the guessing chance `g` is an assumption
  about the source, the key must be uniform and independent of the source, and the
  result is about one block. Nothing here is about our recordings.
-/

import LeanExperiments.Hashing

namespace NoiseRng

/-- `m` parities of `x`, each with the key shifted along by one. -/
def windowHash : Nat → List Bool → List Bool → List Bool
  | 0, _, _ => []
  | m + 1, t, x => parity t x :: windowHash m t.tail x

theorem windowHash_length : ∀ (m : Nat) (t x : List Bool), (windowHash m t x).length = m
  | 0, _, _ => rfl
  | m + 1, t, x => by rw [windowHash, List.length_cons, windowHash_length m]

/-- An equal first input bit has no effect on whether two parities agree. -/
theorem parity_same_head (a : Bool) (x x' : List Bool) : ∀ t : List Bool,
    (parity t (a :: x) = parity t (a :: x')) ↔ (parity t.tail x = parity t.tail x')
  | [] => by simp [parity]
  | b :: t => by
    simp only [parity, List.tail_cons]
    cases b <;> cases a <;> simp

theorem window_same_head (a : Bool) (x x' : List Bool) : ∀ (m : Nat) (t : List Bool),
    (windowHash m t (a :: x) = windowHash m t (a :: x')) ↔
      (windowHash m t.tail x = windowHash m t.tail x')
  | 0, _ => by simp [windowHash]
  | m + 1, t => by
    simp only [windowHash, List.cons.injEq, parity_same_head, window_same_head a x x' m]

/-- When the first input bits differ, each output bit halves the collisions. -/
theorem window_differ (a b : Bool) (x x' : List Bool) (ne : a ≠ b) : ∀ (m k : Nat),
    2 ^ m * collisions (allBits (k + m)) (windowHash m) (a :: x) (b :: x') = 2 ^ (k + m)
  | 0, k => by
    simp only [collisions, windowHash, decide_true, ind, ite_true]
    rw [sumQ_const, allBits_length, cast_two_pow]
    simp only [Nat.add_zero, Rat.pow_zero]; grind
  | m + 1, k => by
    have ih := window_differ a b x x' ne m k
    have e : collisions (allBits (k + (m + 1))) (windowHash (m + 1)) (a :: x) (b :: x')
        = collisions (allBits (k + m)) (windowHash m) (a :: x) (b :: x') := by
      simp only [collisions]
      rw [← Nat.add_assoc, sumQ_allBits_succ]
      refine sumQ_congr _ _ _ fun t _ => ?_
      simp only [windowHash, List.tail_cons, List.cons.injEq, parity]
      by_cases h : windowHash m t (a :: x) = windowHash m t (b :: x')
      · simp only [h, and_true]
        have := bit_differ a b (parity t x) (parity t x') ne
        simpa [ind] using this
      · simp only [h, and_false, decide_false, ind]; decide +kernel
    rw [e, ← Nat.add_assoc, Rat.pow_succ, Rat.pow_succ, ← ih]; grind

/-- Two different inputs of `n` bits collide for exactly one key in `2^m`. -/
theorem window_collisions (m : Nat) : ∀ (x x' : List Bool) (N : Nat), x.length = x'.length →
    N + 1 = x.length + m → x ≠ x' →
    2 ^ m * collisions (allBits N) (windowHash m) x x' = 2 ^ N
  | [], [], _, _, _, ne => absurd rfl ne
  | a :: x, b :: x', N, hl, hN, ne => by
    have hl' : x.length = x'.length := by simpa using hl
    by_cases e : a = b
    · subst e
      have ne' : x ≠ x' := fun e => ne (by rw [e])
      have hx : 0 < x.length := by
        cases x with
        | nil => cases x' with
          | nil => exact absurd rfl ne'
          | cons _ _ => simp at hl'
        | cons _ _ => simp
      obtain ⟨N', rfl⟩ : ∃ N', N = N' + 1 := ⟨N - 1, by simp at hN; omega⟩
      have ih := window_collisions m x x' N' hl' (by simp at hN; omega) ne'
      have c : collisions (allBits (N' + 1)) (windowHash m) (a :: x) (a :: x')
          = 2 * collisions (allBits N') (windowHash m) x x' := by
        simp only [collisions, window_same_head]
        rw [sumQ_allBits_succ, ← sumQ_mul]
        refine sumQ_congr _ _ _ fun t _ => ?_
        simp only [List.tail_cons]; grind
      rw [c, Rat.pow_succ, ← ih]; grind
    · have h : N = x.length + m := by simp at hN; omega
      rw [h]; exact window_differ a b x x' e m x.length

theorem window_universal {n m N : Nat} (hN : N + 1 = n + m) :
    Universal (allBits n) (allBits m) (allBits N) (windowHash m) := by
  intro x hx x' hx' ne
  have h1 := (mem_allBits n x).mp hx
  have h2 := (mem_allBits n x').mp hx'
  rw [allBits_length, allBits_length, cast_two_pow, cast_two_pow,
    window_collisions m x x' N (h1.trans h2.symm) (by rw [h1]; exact hN) ne]
  exact Rat.le_refl

/-- `parity_hash` with a key of `n + m - 1` bits. -/
theorem short_key_hash {n m N : Nat} (hN : N + 1 = n + m) (w : List Bool → Rat) (q : Rat)
    (w0 : ∀ x, 0 ≤ w x) (w1 : sumQ w (allBits n) = 1) (wq : ∀ x ∈ allBits n, w x ≤ q)
    (E : List Bool → List Bool → Bool) :
    let d := hashProb (allBits n) (allBits N) (windowHash m) w E
      - fairProb (allBits m) (allBits N) E
    2 * d * (2 * d) ≤ 2 ^ m * q := by
  have h := leftover_hash (S := allBits N) (h := windowHash m) (allBits_nodup n)
    (allBits_nodup m) (by rw [allBits_length, cast_two_pow]; exact two_pow_pos m)
    (by rw [allBits_length, cast_two_pow]; exact two_pow_pos N)
    (fun t _ x _ => (mem_allBits m _).mpr (windowHash_length m t x))
    (window_universal hN) w0 w1 wq E
  rw [allBits_length, cast_two_pow] at h
  exact h

/-- **Related bits, hashed with a short key.** The same guarantee as
    `related_bits_hash`, with a key of `n + m - 1` bits instead of `m * n`. -/
theorem related_bits_short_key {g : Rat} {c : List Bool → Rat} (hc : GuessAtMost g c) (h1 : g ≤ 1)
    {n m N : Nat} (hN : N + 1 = n + m) (E : List Bool → List Bool → Bool) :
    let d := hashProb (allBits n) (allBits N) (windowHash m) (chance c) E
      - fairProb (allBits m) (allBits N) E
    2 * d * (2 * d) ≤ 2 ^ m * g ^ n :=
  short_key_hash hN (chance c) (g ^ n) (chance_nonneg hc h1) (chance_sum c n)
    (fun x hx => by rw [← (mem_allBits n x).mp hx]; exact chance_le hc h1 x) E

end NoiseRng
