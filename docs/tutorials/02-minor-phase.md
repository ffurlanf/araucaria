# 2. When the wrong phase comes first

**Sample.** The laboratory mixture of α-Al₂O₃ and NaCl of the heating series in
[tutorial 5](05-in-situ-series.md), here the scan recorded at 500 °C. Cu Kα₁,
24° to 80.7° 2θ.

**Data.** [`data/insitu-al2o3-nacl/CS_t500C.xy`](data/insitu-al2o3-nacl/CS_t500C.xy)

**The problem.** The mixture has two phases. Confirm the first, search what is
left, and the top of the new list is a gold telluride.

**What you learn.** Why a phase that is not in the sample can score highest, how
to notice it, and the things that settle the matter.

---

## The starting point

Load, subtract the background (which also finds the peaks — **18** at the
default 5σ), extract, and search, exactly as in
[tutorial 1](01-phase-identification.md):

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Corundum — Al₂O₃ | 58.5% | +0.26% |
| **2** | **Halite — NaCl** | **50.9%** | −0.07% |
| 3 | AgSbSe₂ | 48.9% | — |
| 4 | NdSe | 48.0% | −0.05% |
| 5 | DyAs | 46.8% | +0.10% |

Both phases are there, first and second. The Cell column already carries some
physics. Corundum needs +0.26% because the specimen is at 500 °C and the
reference is not. Halite expands several times more than corundum and yet needs
almost nothing, because COD also holds halite structures refined at high
temperature, and the search found one of those.

Now confirm corundum, which explains 12 of the 18 peaks, and search again:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Calaverite — Te₂Au | 59.7% | −0.20% |
| **2** | **Halite — NaCl** | **56.8%** | −0.08% |
| 3 | BaLaInIrO₆ | 56.2% | −0.03% |
| 4 | SrZrO₃ | 55.1% | −0.24% |
| 5 | Sr₂TaInO₆ | 54.8% | +0.19% |

There is no gold in this sample.

## Why this happens

Only six peaks are left. Halite is a cubic phase with few reflections, and six
lines do not distinguish NaCl from every other compound that has lines near the
same six positions, least of all when each candidate may adjust its cell. The
first five scores lie within five points of one another, which is the list
saying that it cannot tell.

This is not a defect that can be tuned away. It is the information content of
the measurement. What you can do is add information the pattern alone does not
carry.

## What a wrong confirmation costs

Suppose you confirm calaverite because it is at the top:

> 17 of 18 peaks explained

It looks almost finished, and that is the trap. Search the one remaining peak
and the list opens with SiO₂, LiBr and GaPO₄; halite is no longer in it at all,
because its peaks have been given away. **Confirm only phases you actually
believe.** A wrong phase absorbs the peaks of a real one, and the search does
not recover by itself. If you have done it, **Clear Confirmed Phases** and start
again.

## Fix 1 — Confirm from the list in which the phase stood out

Halite was second in the *first* search, when all 18 peaks were judging it, and
only corundum was above it. You do not need the second search. Confirm corundum
and then halite from that first list:

> Success! All 18 extracted peaks have been explained by the confirmed phases.

Searching again after each confirmation helps when the peaks of a strong phase
hide a weak one. It stops helping when few peaks are left.

## Fix 2 — Tell the search what the sample contains

This is the strongest lever, and it is one line of typing. In **Include
Elements**, the syntax is:

- **comma is and** — `Ti, O` keeps only phases containing both
- **`|` is or** — `Al|Ti|Na` keeps a phase containing any of the three
- **minus is not** — `Ti, O, -Fe` requires Ti and O, forbids Fe

The words `and`, `or` and `not` work in place of the symbols. A hint line under
the two boxes says so, and hovering either box spells it out.

If you are confident about the phase you are hunting, name its elements alone.
With corundum confirmed, `Na, Cl` returns 21 candidates:

| rank | phase | score | cell |
|---|---|---|---|
| **1** | **Halite — NaCl** | **56.8%** | −0.08% |
| 2 | Na₂VPCl₂O₅ | 20.1% | +0.57% |
| 3 | NaScCl₄ | 16.7% | −1.04% |

The score of halite has not changed. What changed is the distance to the next
candidate, from less than a point to more than thirty-six.

For a mixture whose phases share no element, use the alternation: `Al|Na` on the
first search gives corundum and halite, first and second, with the third
candidate eleven points below. If you only know what is *not* there, say that:
`-Te` is enough to put halite back at the top, though with BaLaInIrO₆ right
behind it. Ticking **No other elements than those included** goes further and
drops every phase that contains anything else.

This filter does more than trim the list afterwards. It restricts which entries
are retrieved from the search index in the first place, so the whole retrieval
budget is spent on entries that can be accepted. Naming elements makes a minor
phase *more* likely to be found, not less.

## Fix 3 — Use the cell scaling deliberately

**Max cell scaling** defaults to 1.5%. Lowering it removes candidates that fit
only after an adjustment. In the second search, 0.1% removes calaverite, which
needs −0.20%, and halite comes first.

It is not free. On the *first* search of this same pattern, setting it to 0
loses corundum entirely, because at 500 °C its cell really is 0.26% larger than
the reference, and halite falls to third. Tighten it when you know that the
specimen and the references were measured under the same conditions; leave it
alone, or raise it, when you know they were not.

---

## What to take away

The top of the list is a proposal. Before confirming it, ask three things: could
these elements be in the sample, how far below is the next candidate, and how
many peaks were left to judge by.

| what you do after confirming Al₂O₃ | halite's rank |
|---|---|
| search again | 2 |
| cell scaling limited to 0.1% | 1 |
| exclude tellurium, `-Te` | 1 |
| name the elements, `Na, Cl` | 1 |
| confirm calaverite first | not in the list |

They combine. Nothing stops you from confirming the phases you are sure of
*and* naming the elements you expect.
