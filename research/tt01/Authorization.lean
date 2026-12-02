import Std

/-
TT-01's authorization specification, checked with the pinned lean-toolchain.

The generic theorems require the actual world to satisfy the evidence. The
finite model enumerates 64 six-bit worlds and checks a unanimous answer over
the candidates compatible with an observation. Its label function is arbitrary.
These proofs concern this Lean model; Python correspondence is checked separately
by finite-world replay and does not follow from the theorems below.
-/
set_option autoImplicit false

namespace TT01

def Certificate {World : Type} (consistent : World → Prop)
    (label : World → Bool) (answer : Bool) : Prop :=
  ∀ w, consistent w → label w = answer

theorem certificate_sound {World : Type} {consistent : World → Prop}
    {label : World → Bool} {answer : Bool} {actual : World}
    (h : Certificate consistent label answer) (hc : consistent actual) :
    label actual = answer := h actual hc

-- true = policy review required; false = simulated allow.
theorem certified_allow_safe {World : Type} {consistent : World → Prop}
    {label : World → Bool} {actual : World}
    (h : Certificate consistent label false) (hc : consistent actual) :
    label actual = false := h actual hc

namespace Finite

abbrev World := Fin 64
abbrev Fact := Fin 6
abbrev Observation := Fact → Option Bool

theorem mem_finRange {n : Nat} (index : Fin n) : index ∈ List.finRange n :=
  List.mem_ofFn.mpr ⟨index, rfl⟩

def factValue (world : World) (fact : Fact) : Bool :=
  world.val.testBit fact.val

def Consistent (observation : Observation) (world : World) : Prop :=
  ∀ fact value, observation fact = some value → factValue world fact = value

def matchesFact (observation : Observation) (world : World) (fact : Fact) : Bool :=
  match observation fact with
  | none => true
  | some value => factValue world fact == value

def consistentB (observation : Observation) (world : World) : Bool :=
  (List.finRange 6).all (matchesFact observation world)

theorem consistentB_iff (observation : Observation) (world : World) :
    consistentB observation world = true ↔ Consistent observation world := by
  simp only [consistentB, List.all_eq_true]
  constructor
  · intro h fact value hv
    have hm := h fact (mem_finRange fact)
    simpa [matchesFact, hv] using hm
  · intro h fact _
    cases hv : observation fact with
    | none => simp [matchesFact, hv]
    | some value => simpa [matchesFact, hv] using h fact value hv

def candidates (observation : Observation) : List World :=
  (List.finRange 64).filter (consistentB observation)

theorem mem_candidates_iff (observation : Observation) (world : World) :
    world ∈ candidates observation ↔ Consistent observation world := by
  simp [candidates, mem_finRange, consistentB_iff]

def checkCertificate (observation : Observation) (label : World → Bool)
    (answer : Bool) : Bool :=
  !(candidates observation).isEmpty &&
    (candidates observation).all (fun world => label world == answer)

theorem checked_certificate (observation : Observation) (label : World → Bool)
    (answer : Bool) (checked : checkCertificate observation label answer = true) :
    Certificate (Consistent observation) label answer := by
  have unanimous : (candidates observation).all (fun world => label world == answer) = true :=
    (Bool.and_eq_true_iff.mp checked).2
  intro world hw
  have hm := (List.all_eq_true.mp unanimous) world ((mem_candidates_iff observation world).mpr hw)
  simpa using hm

theorem checked_answer_sound (observation : Observation) (label : World → Bool)
    (answer : Bool) (actual : World)
    (checked : checkCertificate observation label answer = true)
    (observations_hold : Consistent observation actual) :
    label actual = answer :=
  certificate_sound (checked_certificate observation label answer checked) observations_hold

theorem checked_allow_safe (observation : Observation) (label : World → Bool)
    (actual : World)
    (checked : checkCertificate observation label false = true)
    (observations_hold : Consistent observation actual) :
    label actual = false :=
  checked_answer_sound observation label false actual checked observations_hold

-- The explicit nonempty guard prevents a vacuous certificate.
theorem empty_candidates_rejected (observation : Observation) (label : World → Bool)
    (answer : Bool) (empty : candidates observation = []) :
    checkCertificate observation label answer = false := by
  simp [checkCertificate, empty]

end Finite
end TT01

#print axioms TT01.certificate_sound
#print axioms TT01.certified_allow_safe
#print axioms TT01.Finite.mem_finRange
#print axioms TT01.Finite.consistentB_iff
#print axioms TT01.Finite.mem_candidates_iff
#print axioms TT01.Finite.checked_certificate
#print axioms TT01.Finite.checked_answer_sound
#print axioms TT01.Finite.checked_allow_safe
#print axioms TT01.Finite.empty_candidates_rejected
