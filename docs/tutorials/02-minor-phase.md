# 2. When a phase refuses to surface

**Sample.** CPD-1e, one of the IUCr Commission on Powder Diffraction's
quantitative-analysis round-robin mixtures: 55.12% α-Al₂O₃, 29.62% CaF₂ and
15.25% ZnO by mass, as prepared. Measured with unstripped Cu Kα, 5° to 150° 2θ.

**Data.** [`data/cpd-1e/CPD-1E.RAW`](data/cpd-1e/CPD-1E.RAW)

**The problem.** Two of the three phases come out at the top immediately. The
third does not, and no amount of re-running the same search will change that.

**What you learn.** Why a genuinely present phase can rank seventh, and the three
things that fix it.

---

## The starting point

Load, subtract the background (which also finds the peaks — **60** at the
default 5σ), extract, and search, exactly as in
[tutorial 1](01-phase-identification.md). The search takes about five seconds
and returns 98 candidates:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | ZnO | 47.8% | +0.11% |
| 2 | Corundum — Al₂O₃ | 45.3% | +0.03% |
| 3 | NiMo | 44.3% | +0.13% |
| 4 | ZnS | 43.6% | −0.04% |
| 5 | NaYF₄ | 42.9% | +0.05% |
| 6 | Si | 40.8% | +0.07% |
| **7** | **Fluorite — CaF₂** | **40.3%** | +0.18% |

Fluorite is there. It is seventh, behind four phases that are not in the sample.

Note what it is not: a trace. Fluorite is 29.62% of this specimen by mass, the
second most abundant phase in it, and it still ranks below NiMo. A phase can be
plentiful and still be hard to identify — how much of it is present and how
distinctive its pattern is are two different questions.

## Why this happens

Look at what outranks it: NiMo, ZnS, NaYF₄, Si. They are all cubic, and
several are fluorite- or sphalerite-structured — NaYF₄ in its cubic form *is* a
fluorite-type structure.

Fluorite contributes few reflections, and for a high-symmetry phase with few
lines the cell parameter carries most of the identifying information. The
search is allowed to scale each candidate's cell by up to 1.5% to absorb the
difference between a reference measured at some other temperature or
composition and your specimen. That freedom is what makes the search work at
all on real samples, and it is also what lets a different cubic compound be
squeezed onto the same handful of lines.

This is not a defect that can be tuned away. It is the information content of
the measurement: eight reflections and a free lattice parameter do not
distinguish CaF₂ from a dozen other cubic phases. What you can do is add
information the pattern alone does not carry.

## Fix 1 — Work the mixture iteratively

Confirm ZnO, then search again. Only the peaks ZnO does not explain are
searched.

> 23 of 60 peaks explained · fluorite now rank 6, score 44.0%

Confirm Al₂O₃ from the new list and search once more.

> 49 of 60 peaks explained · fluorite now rank 4, score 54.9%

Better each round, and this costs nothing but two clicks. But fluorite is still
fourth, behind Cu₂SnS₃, FeCuSe₂ and NaYF₄, which fit the eleven remaining peaks
about as well as it does. Iteration alone is not enough here.

**A warning about iterating.** Confirm only phases you actually believe. If you
confirm whatever sits at the top each round, a wrong phase absorbs peaks that
belonged to a real one, and the search never recovers. On this sample,
confirming the top candidate blindly in round two takes Cu₂SnS₃ — a phase
containing no element of the sample — and it explains 41 of 60 peaks
convincingly enough to look right.

## Fix 2 — Tell the search what the sample contains

This is the strongest lever, and it is one line of typing. In **Include
Elements**, the syntax is:

- **comma is and** — `Ti, O` keeps only phases containing both
- **`|` is or** — `Al|Zn|Ca` keeps a phase containing any of the three
- **minus is not** — `Ti, O, -Fe` requires Ti and O, forbids Fe

The words `and`, `or` and `not` work in place of the symbols. A hint line under
the two boxes says so, and hovering either box spells it out.

For a mixture whose phases share no element, the alternation is what you want.
Type `Al|Zn|Ca` and search again:

| rank | phase | score |
|---|---|---|
| 1 | ZnO | 47.8% |
| 2 | Corundum — Al₂O₃ | 45.3% |
| 3 | ZnS | 43.6% |
| **4** | **Fluorite — CaF₂** | **40.3%** |

Seventh to fourth, with the three real phases in the top four, from one line of
input.

If you are confident about the phase you are hunting, name its elements alone.
`Ca, F` returns seven candidates with fluorite first; all but one, NaCaYCdF₈,
are CaF₂ entries.

This filter does more than trim the list afterwards. It restricts which entries
are retrieved from the search index in the first place, so the whole retrieval
budget is spent on entries that can be accepted. Naming elements makes a minor
phase *more* likely to be found, not less.

## Fix 3 — Do not allow more cell scaling than you need

**Max cell scaling** defaults to 1.5%. If your specimen was measured at room
temperature against room-temperature references, it does not need that much.
Set it to 0.3% and the candidates that only fit after a large adjustment
disappear.

On the first search that changes nothing here: fluorite stays seventh, because
the cubic phases above it need no large adjustment — NiMo +0.13%, ZnS −0.04%,
NaYF₄ +0.05%, Si +0.07%. It pays off combined with Fix 1. In the third round,
the two phases ahead of fluorite were Cu₂SnS₃ at +0.71% and FeCuSe₂ at −1.01%;
at 0.3% both go, and fluorite moves from fourth to second, behind only NaYF₄ —
itself a fluorite-type structure.

It is not free — if the sample really is far from the reference conditions,
tightening this loses the phase entirely. Use it when you know the cells should
agree.

---

## What to take away

A phase ranking low is not the same as a phase being absent. Before concluding
anything, check whether it is in the list at all and where.

The three levers, and the one combination worth knowing, by how much they gave
on this sample:

| lever | fluorite's rank |
|---|---|
| nothing | 7 |
| tighter cell scaling alone | 7 |
| confirm the other two phases first | 4 |
| element filter `Al\|Zn\|Ca` | 4 |
| confirm the other two *and* tighter scaling | 2 |
| element filter `Ca, F` | 1 |

They combine. Nothing stops you from confirming the phases you are sure of
*and* naming the elements you expect.
