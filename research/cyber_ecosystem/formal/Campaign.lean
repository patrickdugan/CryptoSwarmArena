import Std

namespace Campaign

inductive Verdict where
  | permitted | prohibited | unspecified
  deriving DecidableEq

def mandate (grant deny : Bool) : Verdict :=
  if deny then .prohibited else if grant then .permitted else .unspecified

structure Budget where
  spent : Nat
  remaining : Nat
  deriving DecidableEq

def acquire (grant deny fresh : Bool) (b : Budget) (cost : Nat) : Option Budget :=
  if mandate grant deny = .permitted ∧ fresh ∧ cost ≤ b.remaining then
    some ⟨b.spent + cost, b.remaining - cost⟩
  else none

theorem authorization_sound {g d f b c next} (h : acquire g d f b c = some next) :
    g = true ∧ d = false := by
  cases g <;> cases d <;> simp_all [acquire, mandate]

theorem budget_conserved {g d f b c next} (h : acquire g d f b c = some next) :
    next.spent + next.remaining = b.spent + b.remaining := by
  unfold acquire at h
  split at h
  next hc =>
    cases h
    simp only
    omega
  next => contradiction

-- Origin-indexed partial evidence. A mirror can never replace a prior observation.
def insert (seen : Nat → Option Bool) (origin : Nat) (v : Bool) (i : Nat) : Option Bool :=
  if i = origin then (seen i).orElse (fun _ => some v) else seen i

theorem origin_dedup (s : Nat → Option Bool) (i : Nat) (v w : Bool) :
    insert (insert s i v) i w = insert s i v := by
  funext j
  by_cases h : j = i <;> simp [insert, h]
  cases s i <;> rfl

-- Adaptive policies see only the ordered transcript of successful observations.
def investigate (read : Nat → Option Bool) (policy : List (Option Bool) → Nat) :
    Nat → List (Option Bool) → List (Option Bool)
  | 0, t => t
  | n+1, t => investigate read policy n (read (policy t) :: t)

theorem observable_equivalence (a b : Nat → Option Bool) (h : ∀ q, a q = b q)
    (policy : List (Option Bool) → Nat) (n t) :
    investigate a policy n t = investigate b policy n t := by
  rw [funext h]

-- Odds are represented by unnormalized natural weights. Positive denominators
-- interpret cross-product equality as ordinary rational odds equality.
theorem odds_preserved (p q a b c d : Nat) (h : a*d = c*b) :
    (p*a)*(q*d) = (p*c)*(q*b) := by
  calc
    _ = (p*q)*(a*d) := by ac_rfl
    _ = (p*q)*(c*b) := by rw [h]
    _ = _ := by ac_rfl

-- Given one likelihood weight pair per distinct origin, order and transcript
-- storage can be discarded once both class-conditional products are retained.
def compress : List (Nat × Nat) → Nat × Nat
  | [] => (1, 1)
  | x :: xs => (x.1 * (compress xs).1, x.2 * (compress xs).2)

def updateAll : List (Nat × Nat) → Nat → Nat → Nat × Nat
  | [], a, b => (a,b)
  | x :: xs, a, b => updateAll xs (a*x.1) (b*x.2)

theorem sufficient (xs : List (Nat × Nat)) (a b : Nat) :
    updateAll xs a b = (a * (compress xs).1, b * (compress xs).2) := by
  induction xs generalizing a b with
  | nil => simp [updateAll, compress]
  | cons x xs ih => simp [updateAll, compress, ih, Nat.mul_assoc]

#print axioms authorization_sound
#print axioms origin_dedup
#print axioms budget_conserved
#print axioms observable_equivalence
#print axioms odds_preserved
#print axioms sufficient

end Campaign
