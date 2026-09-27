# 3. Crystallite size and microstrain

**Sample.** CPD Y₂O₃, a well-crystallised yttria distributed by the IUCr
Commission on Powder Diffraction with its quantitative-analysis round robin: a
single phase, measured with unstripped Cu Kα from 5° to 150° 2θ. A single-phase
standard is the right thing to learn on, because you can tell immediately when
something has gone wrong.

**Data.** [`data/cpd-y2o3/CPD-Y2O3.RAW`](data/cpd-y2o3/CPD-Y2O3.RAW)

**What you learn.** How a measured peak width becomes a crystallite size, why
the instrument has to be subtracted before it means anything, and what the
unstripped Kα₂ does to the answer if it is not handled.

---

## Step 1 — Identify the phase first

Size and strain are reported per phase, so the microstructure tab needs to know
which reflection belongs to what. Run the identification of
[tutorial 1](01-phase-identification.md) on this pattern: load, SNIP, find
peaks, extract, search, confirm.

Y₂O₃ comes first at 73.5%, and after confirming it:

> Success! All 76 extracted peaks have been explained by the confirmed phases.

**Note the peak count.** Detection finds 77 maxima and reports 76. The one
skipped, at 26.34°, is the Kβ satellite of the strongest reflection. Neither a filter nor a
monochromator — this pattern was collected through a diffracted-beam graphite
monochromator — removes Kβ entirely, so a residue of a few tenths of a percent
still diffracts and places a satellite of every strong reflection at lower
angle. Those satellites belong to no phase and would be reported as
unexplained for ever. **Skip Kβ satellites** in Tab 2 is on by default; untick
it and re-detect if you want to see them. It skips only what the residue can
explain: this satellite stands at 0.20% of its parent, and the program measures
that residue under the strongest reflections, so a weak Y₂O₃ reflection that
merely sits where the satellite of some weaker line would fall is kept.

## Step 2 — Set the instrument function

Tab 5, section 3. The three Caglioti coefficients describe how wide a peak your
diffractometer produces for a specimen with no size or strain broadening at
all:

    FWHM² = U·tan²θ + V·tanθ + W

Everything the microstructure analysis reports is what is left after that
width is removed, so these three numbers are not a detail — they set the whole
scale of the answer. The defaults shipped with the program came from a NIST Si
standard on one particular instrument, fitted on symmetric widths (Step 3
explains). **They are almost certainly not yours.**

Use **Fit U,V,W from a Standard...**, point it at a line-broadening standard
measured on your own diffractometer, and let it fit. Watch the status line
beneath the fields: it warns when the parabola goes negative over part of your
angular range, which means the coefficients cannot describe an instrument there
and any size you extract in that range is meaningless.

**The standard has to be a different measurement from the one you are
analysing, made on the same diffractometer.** Fitting the instrument function
from the pattern whose broadening you are about to extract is circular: it
guarantees that nothing is left over, whatever the specimen. The coefficients
shipped with the program were fitted from a NIST Si standard measured on the
authors' own instrument; this yttria was collected on the round robin's Philips
diffractometer, which is not that instrument. So on this pattern, follow the
steps for the procedure and for how to read the plot, and treat the size and
strain that come out as an exercise rather than as a property of the yttria.
The numbers become a result the day you supply both a specimen and a standard
from your own machine.

## Step 3 — Fit the peaks

Turn on **Interactive Peak Fitting** and click on a peak. The program fits a
pseudo-Voigt in a window around your click and adds a row to the table with the
position, width, area, mixing parameter and a Scherrer size.

Choose peaks that are isolated, strong enough to fit reliably, and spread
across the whole angular range. The spread matters more than the count: a
Williamson-Hall plot built from five well-separated reflections is worth more
than one from twelve crowded into 20°.

**On this pattern the Kα₂ is still present, and the program handles it.**
Because the radiation is a Kα weighted average and you have not stripped it,
each reflection is fitted *together with its own Kα₂ companion*: the
companion's position follows from the wavelength ratio, its intensity from the
Kα₂/Kα₁ ratio, its width and shape from its parent. A reflection costs the same
five parameters as before, and the width that comes out is the reflection's
own.

This is not cosmetic. Fitted as two free peaks instead, the full widths come
out like this:

| 2θ | free profiles | with the companion coupled | difference |
|---|---|---|---|
| 20.52° | 0.1307 | 0.1107 | −15.3% |
| 29.18° | 0.1419 | 0.1098 | −22.6% |
| 33.80° | 0.1516 | 0.1096 | −27.8% |
| 48.56° | 0.1176 | 0.1057 | −10.1% |
| 99.30° | 0.1275 | 0.1285 | +0.8% |
| 118.50° | 0.1472 | 0.1516 | +3.0% |

Below about 40° the doublet is unresolved, so a single free profile spans the
whole pair and its width is inflated by up to 28%. Above 90° the pair separates
and the two treatments agree.

The clearest check that this is right is the shape of the width-against-angle
curve. Fitted with the companion coupled, it falls smoothly to a minimum near
50° and rises again — the Caglioti form. Fitted freely, it has a bump at low
angle, 0.152° at 33.8° against 0.118° at 48.6°, which no instrument function
can produce.

Those low-angle points are the ones with the smallest 4·sinθ, and they anchor
the Williamson-Hall intercept, which is the crystallite size. Getting them
wrong biases the size directly.

If you would rather work on a stripped pattern, use **Apply Kα2 Stripping** in
Tab 2 first; the program then sees no doublet and fits single profiles, as it
should.

**The peaks also lean, and that is the instrument too.** The fitted profile
has its own width on each side of the maximum, and on a laboratory pattern the
low-angle side is usually the wider one below 90° 2θ, most at the lowest
angles — on the Al₂O₃/TiO₂/NaCl mixture of tutorial 1 by 29% of the full width
at 25.6°, falling to 6% by 64°. That is axial divergence, with a share of
specimen transparency — aberrations set by
the slits and the specimen, not by the crystallites, whose broadening is
symmetric. How far a pattern leans changes from one slit setting, holder or
sample thickness to the next, so a standard measured one way and a sample
another carry different amounts of it, and the full width then passes the
difference off as size and strain. **Symmetric widths**, next to the
subtraction model and on by default, measures every peak by its symmetric core
— twice its narrower half-width — in the standard and the sample alike, which
leaves that difference out. On four Si patterns from one diffractometer with
different slits, it brings the widths of the settings together from 27–35%
apart to within 9% over most of the range; analysed against a narrow-slit
instrument function, a wide-slit Si pattern shows 450–520 nm crystallites from
full widths and none from symmetric ones. Keep the option the same when you
fit U, V, W from your standard and when you analyse the sample.

## Step 4 — Assign each peak to its phase

In the fits table, the **Phase** column is a dropdown, pre-filled with the
confirmed phase whose reflection lies nearest. Check it rather than trusting
it, especially in a mixture. The **hkl Dir** column lets you group reflections
by direction if you expect anisotropic broadening; leave it Isotropic to start.

## Step 5 — Run the Williamson-Hall analysis

Section 2, **Analyse**. The plot is β·cosθ against 4·sinθ, one series per
phase, with a weighted straight line through each:

- the **intercept** gives the volume-weighted crystallite size, Kλ/intercept
- the **slope** gives the microstrain

Both come with uncertainties, propagated from the fitted peak widths and, where
the reduced chi-squared of the line exceeds 1, scaled by its square root — the
same convention a Rietveld standard uncertainty follows. If the points scatter
by more than their own error bars, the line's parameters get correspondingly
larger errors. Below 1 the scaling is not applied: the points agreeing with
their error bars better than expected is not a reason to quote a tighter size.

**Fit at least three peaks per phase.** Two reflections define a straight line
exactly, so there is nothing left to estimate an uncertainty from and the
result comes back with no ± at all — the panel says so when that happens. One
reflection gives a Scherrer size and no strain.

The phase names in the results, the plot legend and the per-peak table are the
ones from the **Phase** dropdown, and they follow any renaming you did in the
confirmed-phase list in Tab 3.

## Step 6 — Judge the result before using it

A Williamson-Hall plot is easy to over-read. Three checks:

**Do the points lie on a line?** If they scatter with no trend, the broadening
is not separating into a size term and a strain term, and quoting either is
misleading.

**Is the slope significant compared with its uncertainty?** A slope of
0.0004 ± 0.0009 is a statement that no strain was detected, not a measurement
of small strain.

**Is the intercept above zero by more than its error?** A negative or
zero-within-error intercept means the peaks are no broader than the instrument.
The correct conclusion is that the crystallites are larger than this experiment
can resolve, not that they are enormous. For a well-crystallised standard like
this yttria, that is the expected outcome, and seeing it is how you know the
instrument function is set correctly.

The **Reading the fit** paragraph under the results makes these checks for
you, phase by phase, in words: whether the slope and the intercept are
resolved, what bound each sets when it is not, how the broadening divides
between size and strain across the angles you measured, and whether the points
scatter as their error bars predict. It adds one check worth learning to make
yourself — **leverage**. Slope and intercept are correlated by the angles of
the reflections alone, and when those span only a few degrees the line can
pivot about them, trading size for strain. A slope that is zero within its
error then says little: on synthetic widths, four reflections between 28° and
35° 2θ left a 0.10% strain at 0.10 ± 0.07%, unresolved, where seven reaching
118° with the same uncertainties give 0.100 ± 0.006%. The panel flags it when
the correlation exceeds 0.95.

---

## When it does not go like this

**Every size comes out implausibly small.** The instrument function is too
narrow — most likely the defaults, from someone else's diffractometer. Fit your
own.

**Sizes are enormous or negative.** The instrument function is wider than your
peaks. Same fix.

**A warning that the Caglioti parabola is negative over part of the range.**
Those coefficients cannot describe an instrument there. Refit from a standard;
do not use the numbers from that range.

**Widths jump around with no pattern.** Check the fits one by one on the plot.
A fit that latched onto a shoulder or a neighbouring reflection is usually
obvious once you look.
