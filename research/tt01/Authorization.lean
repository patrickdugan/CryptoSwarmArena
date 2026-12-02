/- Standalone specification. This file has not been kernel-checked in this runtime. -/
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

end TT01
