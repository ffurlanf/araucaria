# 1. Identifying the phases in a mixture

**Sample.** A laboratory powder made from equal masses of α-Al₂O₃, TiO₂ and
NaCl, measured with Cu Kα₁ from 24° to 131.5° 2θ in 0.015° steps. You know
three phases are present; the program does not.

**Data.** [`data/mixture-al2o3-tio2-nacl/X.xy`](data/mixture-al2o3-tio2-nacl/X.xy)

**Result to aim for.** All three identified, and every detected peak accounted
for.

**Time.** About five minutes.

---

## Step 1 — Load the pattern

Tab 1, **Add Files**, and pick the data file. A **Confirm Radiation** dialog
appears unless the file states its own wavelength; leave it at Cu Kα₁ and
accept.

Two things are set automatically from the data and are worth glancing at,
because everything downstream depends on them:

- **Tab 1, Wavelength.** Every d-spacing, every search and every size
  calculation uses it. A pattern searched with the wrong wavelength finds
  nothing and gives no hint why.
- **Tab 2, Peak Detection, Range (2θ).** Loading sets it to the measured span,
  here 24 to 131.6°. If you narrow it, everything outside is invisible from
  then on.

## Step 2 — Subtract the background

Tab 2, **Apply SNIP Background**. That one click does three things: it
estimates the background, switches the fit method to Cubic Spline, and turns
on **Apply Subtraction to Plot** for you — so the pattern you see from then on
is the subtracted one. Untick that box if you want the raw pattern back; it
also governs what peak finding, the RIR intensities and the TOPAS export use.

SNIP estimates the background by repeatedly replacing each channel with the
lesser of itself and the mean of two channels equally far to either side. Sharp
features cannot survive that and are clipped away; broad ones remain. The
iteration count sets what counts as "sharp": too few leaves peak tails in the
background and under-subtracts, too many starts eating a genuine amorphous
halo. The default is a reasonable start for a crystalline powder.

Look at the estimated curve on the plot before moving on. It should pass under
the peaks, not through them.

## Step 3 — Find the peaks

Tab 2, **Find Peaks Automatically**. With the default sensitivity of 100 this
pattern yields **55 peaks**.

Sensitivity is a prominence threshold in counts, so it is absolute, not
relative. That has a consequence worth knowing now rather than later: at low
angle, where the pattern is intense, counting noise alone can exceed a low
threshold and produce spurious peaks; at high angle, where intensities are
small, real weak reflections can fall below it. If you drag the slider you will
see both ends move. Somewhere between "obviously too many" and "obviously too
few" there is a wide plateau where the answer does not change, and anywhere in
that plateau is fine.

## Step 4 — Search

Tab 3. Click **Extract Peaks** to pull the 55 peaks into the table, then
**Run Search (All Peaks)**. It takes about two seconds against a
529,000-entry database.

The top of the list reads:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Rutile — TiO₂ | 48.2% | +0.05% |
| 2 | Al₂O₃ | 47.8% | +0.03% |
| 3 | Ba₂FeReO₆ | 39.8% | −0.65% |
| 4 | Halite — NaCl | 39.7% | +0.05% |

Two of the three phases are first and second, the third is fourth, and one
stranger sits between them. That is a normal, good result — not a failure.

**Where those two numbers come from.** They are the second and third columns of
the Possible Matches table, and neither is explained anywhere on screen, so:

The **score** is one percentage combining five quantities: how closely the
matched reflections agree in position, how closely they agree in intensity, how
much of the candidate's own diffracted intensity your peaks account for, how
much of your pattern the candidate explains, and penalties for strong lines the
candidate predicts where you measured nothing and for strong peaks of yours it
leaves unexplained. Coverage is additionally corrected for coincidence, because
with enough experimental peaks a fixed share of any candidate's reflections
lands inside some matching window by chance — 28% of them, for a 145-peak
pattern at a 0.10° tolerance — which would otherwise flatter a high-symmetry
phase with few lines.

Two things follow from that, and both matter more than the number itself.
**It is a ranking device, not a probability**: 48.2% does not mean 48% certain,
and a correct identification routinely scores in the forties. And **scores are
not comparable between runs**: extract more peaks and every score falls, since
each phase then accounts for a smaller share of the pattern. Here, widening the
peak range from 44 peaks to 55 took corundum from 55.0% to 47.8% without
changing a thing about the identification. Compare candidates within one list;
never across two.

**Read the Cell column as well as the score.** It is how much the entry's unit
cell had to be stretched or squeezed to fit your data — the search refines one
uniform scaling per candidate, and reports it as a percentage. The three real
phases need +0.03% to +0.05%, all the same sign and size, which is the
signature of a small shared instrumental offset rather than anything about the
phases. The interloper needs −0.65%, twenty times more. A candidate that only
fits after a large adjustment is weaker evidence than its score alone suggests.

## Step 5 — Confirm, one phase at a time

Select **Al₂O₃** and click **Confirm Phase**. Three things happen: its
reflections appear as tick marks under the pattern, the peaks it explains turn
grey in the Extracted Peaks table, and a message reports how much of the
pattern is now accounted for.

> 24 of 55 peaks explained

A moment passes before that verdict appears. The program is computing the
phase's complete reflection list from its crystal structure, including
reflections far too weak to be stored in the reference database, and it waits
for that rather than answering from the stored subset.

Now click **Run Search (All Peaks)** again. The search is not repeated on the
whole pattern: only the peaks Al₂O₃ does not explain are searched. This is what
lets a mixture be taken apart one phase at a time, and it matters — searching
all peaks at once favours chemically complex candidates that clip a few
reflections from every phase over the simple phases actually present.

Confirm **rutile** from the new list:

> 45 of 55 peaks explained

Search once more and confirm **halite**:

> Success! All 55 extracted peaks have been explained by the confirmed phases.

That message is the finish line. Nothing is left over, so there is no evidence
of a fourth phase.

## Step 6 — Look at the plot

Each confirmed phase has its own colour, a row of tick marks below the pattern,
and a label. Check that every strong peak has a tick under it and that no
phase has a row of ticks with nothing above them.

The labels can be dragged, given a border, or given an opaque background from
the controls beneath the plot — useful when tick rows crowd them. Ticks are
drawn only across the range you actually measured, so a reference pattern that
extends past your scan does not trail marks over empty axis.

---

## When it does not go like this

**A phase you know is present is not in the list.** Go to
[tutorial 2](02-minor-phase.md); it is about exactly this.

**Everything scores badly.** Check the wavelength first, then the background.
A background that cuts into the peaks lowers every intensity unevenly, and
intensity is part of the score.

**The right phase is there but the cell column reads close to the maximum.**
The limit, not your data, chose the answer. Raise **Max cell scaling** and see
whether the value settles somewhere inside the new range.

**Far too many peaks, many of them noise.** Raise the sensitivity. You do not
need every peak; you need the ones that are real.

---

Next: [semi-quantitative analysis on this same mixture](04-rir-and-topas.md),
which continues from here with the three phases confirmed.
