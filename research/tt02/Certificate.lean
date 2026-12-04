import Std

namespace TT02

-- Applies to any finite width. The public observation predicate and label are parameters.
def candidates (width : Nat) (observed : Fin (2^width) → Bool) :=
  (List.finRange (2^width)).filter observed

def accepts (width : Nat) (observed label : Fin (2^width) → Bool) (answer : Bool) : Bool :=
  let worlds := candidates width observed
  !worlds.isEmpty && worlds.all (fun w => label w == answer)

theorem sound {width : Nat} {observed label : Fin (2^width) → Bool} {answer : Bool}
    {actual : Fin (2^width)} (h : accepts width observed label answer = true)
    (consistent : observed actual = true) : label actual = answer := by
  have mem : actual ∈ candidates width observed := by
    exact List.mem_filter.mpr ⟨List.mem_ofFn.mpr ⟨actual, rfl⟩, consistent⟩
  have all := (Bool.and_eq_true_iff.mp h).2
  simpa using List.all_eq_true.mp all actual mem

theorem empty_rejected {width : Nat} {observed label : Fin (2^width) → Bool} {answer : Bool}
    (empty : candidates width observed = []) : accepts width observed label answer = false := by
  simp [accepts, empty]

end TT02
#print axioms TT02.sound
#print axioms TT02.empty_rejected
