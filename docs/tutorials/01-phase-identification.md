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

Nothing to click: applying SNIP also finds the peaks. This pattern yields
**63 peaks**. **Find Peaks Automatically** in Tab 2 repeats the detection
whenever you change its settings.

The threshold is set in units of counting noise, not in counts. A peak is kept
only if it rises above the base it stands on by five standard deviations
(**Threshold: Noise-based**, 5σ), and for detector counts the standard
deviation of a count is its square root, so the program knows how noisy each
point is without being told. That matters because a fixed number of counts
means different things across one pattern: where the background is high, noise
alone can clear it; where it is low, genuine weak reflections fall short of it.
Measured in units of the noise, the same setting suits the intense low-angle
end and the weak high-angle end at once. Here every one of the 63 peaks turns
out to belong to one of the three phases.

Lower the σ and weaker peaks appear, but so does noise: at 3σ this pattern
gives 77 peaks, three of them belonging to no phase. A reflection too weak for
5σ that you can see is real is better added by hand with **Manual Peak Edit**.

## Step 4 — Search

Tab 3. Click **Extract Peaks** to pull the 63 peaks into the table, then
**Run Search (All Peaks)**. It takes about two seconds against a
529,000-entry database.

The top of the list reads:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Rutile — TiO₂ | 56.8% | −0.02% |
| 2 | Al₂O₃ | 55.0% | — |
| 3 | Halite — NaCl | 50.6% | — |
| 4 | Bromargyrite — AgBr | 45.4% | +0.10% |
| 5 | Sr₈CaCu₄(ReO₈)₃ | 43.0% | +0.06% |
| 6 | BePd | 42.3% | +0.25% |

The three phases of the mixture take the first three places. The list does not
say where they end, though: the entries below them are not in the sample, and
nothing marks the boundary. The next two steps find it. It does not always go
this smoothly either; [tutorial 2](02-minor-phase.md) is about a pattern where
a wrong phase comes first.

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
**It is a ranking device, not a probability**: 55.0% does not mean 55% certain,
and a correct identification in a mixture routinely scores between 40 and 60%. And **scores are
not comparable between runs**: extract more peaks and every score falls, since
each phase then accounts for a smaller share of the pattern. Here, widening the
peak range from 46 peaks to 63 took corundum from 56.4% to 55.0% without
changing a thing about the identification. Compare candidates within one list;
never across two.

**Read the Cell column as well as the score.** It is how much the entry's unit
cell had to be stretched or squeezed to fit your data — the search refines one
uniform scaling per candidate, and reports it as a percentage. The three real
phases need almost nothing, −0.02% at most (a dash means less than 0.005%):
their reference cells already fit. The three strangers after them need +0.06%
to +0.25%.
A candidate that only fits after a large adjustment is weaker evidence than its
score alone suggests.

## Step 5 — Confirm, one phase at a time

Select **Al₂O₃** and click **Confirm Phase**. Three things happen: its
reflections appear as tick marks under the pattern, the peaks it explains turn
grey in the Extracted Peaks table, and a message reports how much of the
pattern is now accounted for.

> 29 of 63 peaks explained

The status bar also says the phase was confirmed as **Al₂O₃ [ID 1000032]**
rather than the row you selected, ID 2300448. That is deliberate. COD holds
corundum dozens of times over, and the search, ranking on peak positions,
cannot tell those entries apart, but they are not equally good: one is a 1928
determination with no displacement parameters. Of those listed, 1000032, a 1990
refinement with displacement parameters and a reported R factor, is the best
determined. The peaks do not care which you confirm, but what is computed later from the structure —
the I/Ic values in [tutorial 4](04-rir-and-topas.md), the weak reflections, the
TOPAS export — does. The same happens to rutile and halite below. Untick
**Confirm the best-determined entry of that phase**, under the buttons, to
confirm exactly the row you select.

A moment passes before that verdict appears. The program is computing the
phase's complete reflection list from its crystal structure, including
reflections far too weak to be stored in the reference database, and it waits
for that rather than answering from the stored subset.

Now click **Run Search (All Peaks)** again. The search is not repeated on the
whole pattern: only the 34 peaks Al₂O₃ does not explain are searched. This is
what lets a mixture be taken apart one phase at a time, and it matters —
searching all peaks at once favours chemically complex candidates that clip a
few reflections from every phase over the simple phases actually present.
The two phases that remain are now first and second, further ahead of the rest
than before:

| rank | phase | score | cell |
|---|---|---|---|
| 1 | Rutile — TiO₂ | 57.5% | −0.02% |
| 2 | Halite — NaCl | 51.3% | — |
| 3 | Sr₈CaCu₄(ReO₈)₃ | 45.9% | +0.05% |
| 4 | Bromargyrite — AgBr | 45.7% | +0.10% |

Select rutile and watch the strip under the pattern: its row reads *explains
20 of 34 unexplained*. Confirm it:

> 52 of 63 peaks explained

Then confirm **halite** from the same list — no need to search again:

> Success! All 63 extracted peaks have been explained by the confirmed phases.

A third search, with only halite's eleven peaks left, also puts halite first, at
63.4%. It is not needed here, and searching again after every confirmation is
not always a gain: the fewer peaks are left, the more unrelated cells can be
made to fit them. [Tutorial 2](02-minor-phase.md) shows that going wrong.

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

**A phase you know is present is not in the list, or a wrong one is above it.**
Go to [tutorial 2](02-minor-phase.md); it is about exactly this.

**Everything scores badly.** Check the wavelength first, then the background.
A background that cuts into the peaks lowers every intensity unevenly, and
intensity is part of the score.

**The right phase is there but the cell column reads close to the maximum.**
The limit, not your data, chose the answer. Raise **Max cell scaling** and see
whether the value settles somewhere inside the new range.

**Far too many peaks, many of them noise.** Raise the σ. You do not need every
peak; you need the ones that are real. (With **Noise-based** unticked the
threshold is a fixed number of counts instead, set by **Sensitivity**.)

---

Next: [semi-quantitative analysis on this same mixture](04-rir-and-topas.md),
which continues from here with the three phases confirmed.
