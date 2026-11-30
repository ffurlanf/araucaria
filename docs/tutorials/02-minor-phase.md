# 2. When a phase refuses to surface

**Sample.** The same laboratory powder as [tutorial 1](01-phase-identification.md):
α-Al₂O₃, TiO₂ (rutile) and NaCl in equal masses, 1:1:1. Cu Kα₁, 24° to 131.5° 2θ.

**Data.** [`data/mixture-al2o3-tio2-nacl/X.xy`](data/mixture-al2o3-tio2-nacl/X.xy)

**The problem.** Two of the three phases come out at the top immediately. The
third does not, and no amount of re-running the same search will change that.

**What you learn.** Why a genuinely present phase can rank seventh, and the three
things that fix it.

---

## The starting point

Load, subtract the background (which also finds the peaks — **63** at the
default 5σ), extract, and search, exactly as in tutorial 1. The search takes
about two seconds and returns 100 candidates:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Al₂O₃ | 46.1% | −0.03% |
| 2 | Rutile — TiO₂ | 45.2% | −0.02% |
| 3 | Ba₂FeReO₆ | 38.7% | −0.73% |
| 4 | EuNbO₃ | 37.7% | −0.80% |
| 5 | SrSnO₃ | 37.6% | −1.00% |
| 6 | BaLaMnInO₆ | 36.6% | −0.91% |
| **7** | **Halite — NaCl** | **36.4%** | −0.01% |

Halite is there. It is seventh, behind four phases that are not in the sample.

Note what it is not: a trace. Halite is a third of this specimen by mass, as
much as either of the two phases above it, and it still ranks below four
perovskites. A phase can be plentiful and still be hard to identify — how much
of it is present and how distinctive its pattern is are two different
questions.

## Why this happens

Look at the Cell column. The two phases at the top need almost nothing, −0.02%
and −0.03%. The four strangers need −0.73% to −1.00%: each of them fits only
after its cell has been squeezed by nearly a per cent.

The search is allowed to scale each candidate's cell by up to 1.5% to absorb the
difference between a reference measured at some other temperature or
composition and your specimen. That freedom is what makes the search work at all
on real samples, and it is also what lets an unrelated compound be stretched
onto a handful of lines.

Halite is a cubic phase with eleven reflections in this scan, and for a
high-symmetry phase with few lines the cell parameter carries most of the
identifying information. Eleven reflections and a free lattice parameter do not
distinguish NaCl from a dozen other phases that can be made to fit. This is not
a defect that can be tuned away. It is the information content of the
measurement. What you can do is add information the pattern alone does not
carry.

## Fix 1 — Work the mixture iteratively

Confirm Al₂O₃, then search again. Only the peaks it does not explain are
searched.

> 29 of 63 peaks explained · halite now rank 4, score 43.0%

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Rutile — TiO₂ | 44.7% | −0.02% |
| 2 | Ba₂FeReO₆ | 43.5% | −0.73% |
| 3 | LaFeO₃ | 43.1% | +1.00% |
| 4 | Halite — NaCl | 43.0% | — |

Better, and this costs nothing but two clicks. But halite is still fourth,
behind two perovskites that fit the thirty-four remaining peaks about as well as
it does — at −0.73% and +1.00% of cell adjustment, where halite needs none. The
score alone does not settle it; the Cell column does.

**A warning about iterating.** Confirm only phases you actually believe. If you
confirm whatever sits at the top each round, a wrong phase absorbs peaks that
belonged to a real one, and the search never recovers. Nor is more iteration
always better: once only halite's eleven peaks are left, a third search ranks it
fourteenth, behind perovskites whose cell adjustments say they were fitted to
the peaks rather than found in them. Confirm from the list in which the phase
first stood out.

## Fix 2 — Tell the search what the sample contains

This is the strongest lever, and it is one line of typing. In **Include
Elements**, the syntax is:

- **comma is and** — `Ti, O` keeps only phases containing both
- **`|` is or** — `Al|Ti|Na` keeps a phase containing any of the three
- **minus is not** — `Ti, O, -Fe` requires Ti and O, forbids Fe

The words `and`, `or` and `not` work in place of the symbols. A hint line under
the two boxes says so, and hovering either box spells it out.

For a mixture whose phases share no element, the alternation is what you want.
Type `Al|Ti|Na` and search again:

| rank | phase | score |
|---|---|---|
| 1 | Al₂O₃ | 46.1% |
| 2 | Rutile — TiO₂ | 45.2% |
| 3 | TiVO₄ | 41.4% |
| **4** | **Halite — NaCl** | **36.4%** |

Seventh to fourth, with the three real phases in the top four, from one line of
input. The one intruder, TiVO₄, contains one of the three elements and needs
+0.27%.

If you are confident about the phase you are hunting, name its elements alone.
`Na, Cl` returns 25 candidates with halite first; apart from Na₆MnCl₈ (31.7%),
the leading ones are NaCl entries scoring 36.1% to 36.4%.

This filter does more than trim the list afterwards. It restricts which entries
are retrieved from the search index in the first place, so the whole retrieval
budget is spent on entries that can be accepted. Naming elements makes a minor
phase *more* likely to be found, not less.

## Fix 3 — Do not allow more cell scaling than you need

**Max cell scaling** defaults to 1.5%. If your specimen was measured at room
temperature against room-temperature references, it does not need that much.
Set it to 0.3% and the candidates that only fit after a large adjustment
disappear.

Here that removes the four strangers above halite, Ba₂FeReO₆, EuNbO₃, SrSnO₃
and BaLaMnInO₆, which all needed −0.73% or more. It is not enough on its own:
halite moves only from seventh to sixth, because phases that fit within 0.3%
take their places — TiVO₄ at +0.27%, MnV(Co₂Si)₂ at +0.18% and SrLaTa₂(NO)₃ at
−0.14%. It pays off combined with Fix 1: confirm Al₂O₃, search again at 0.3%,
and the two perovskites ahead of halite, at −0.73% and +1.00%, are gone with
the rest.

| rank | phase | score |
|---|---|---|
| 1 | Rutile — TiO₂ | 44.7% |
| **2** | **Halite — NaCl** | **43.0%** |
| 3 | TiVO₄ | 40.1% |

It is not free — if the sample really is far from the reference conditions,
tightening this loses the phase entirely. Use it when you know the cells should
agree.

---

## What to take away

A phase ranking low is not the same as a phase being absent. Before concluding
anything, check whether it is in the list at all and where.

The three levers, and the combination worth knowing, by how much they gave on
this sample:

| lever | halite's rank |
|---|---|
| nothing | 7 |
| tighter cell scaling alone | 6 |
| confirm Al₂O₃ first | 4 |
| element filter `Al\|Ti\|Na` | 4 |
| confirm Al₂O₃ *and* tighter scaling | 2 |
| element filter `Na, Cl` | 1 |

They combine. Nothing stops you from confirming the phases you are sure of
*and* naming the elements you expect.
