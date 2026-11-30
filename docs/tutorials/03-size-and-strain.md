# 3. Crystallite size and microstrain

**Sample.** A corundum reference sample (A13-B77), well-crystallised α-Al₂O₃
supplied by Bruker, measured on the Bruker D8 Focus of the Multi-User
Experimental Central (CEM) of UFABC: Bragg–Brentano geometry, 200.5 mm
goniometer radius, 0.6 mm divergence slit with a knife-edge close to the sample
surface, 8 mm anti-scatter slit, 2.5° primary and secondary Soller slits, a
nickel filter for Cu Kβ and a LynxEye detector. Unstripped Cu Kα, from 20° to
100° 2θ in 0.0057° steps. A single-phase standard is the right thing to learn
on, because you can tell immediately when something has gone wrong.

**Data.** [`data/corundum-a13-b77/Al2O3_A13-B77_D8Focus.xy`](data/corundum-a13-b77/Al2O3_A13-B77_D8Focus.xy)

**What you learn.** How a measured peak width becomes a crystallite size, why
the instrument has to be subtracted before it means anything, and what the
unstripped Kα₂ does to the answer if it is not handled.

---

## Step 1 — Identify the phase first

Size and strain are reported per phase, so the microstructure tab needs to know
which reflection belongs to what. Load the pattern — it is a `.xy` file, so
**Confirm Radiation** asks for the wavelength: choose **Cu Kα (1.54184 Å,
weighted avg)**, because this pattern still carries the Kα₂ of every reflection
— and run the identification of [tutorial 1](01-phase-identification.md): SNIP,
find peaks, extract, search, confirm.

Al₂O₃ comes first at 52.4%, with the next candidate at 23.1%, and after
confirming it:

> Success! All 20 extracted peaks have been explained by the confirmed phases.

The status bar says the phase was confirmed as **Al₂O₃ [ID 1000032]**, a 1990
refinement with displacement parameters, rather than the row you selected
(ID 1010914, from 1925, with none): the same phase, better determined.

**Note the peak count.** Detection finds 20 maxima. The Kα₂ of each reflection
is there in the pattern, but with the radiation set to the Kα weighted average
the program recognises each companion and does not report it; had you chosen
Cu Kα₁ instead, the same pattern would have given 40, half of them companions.
The Kβ line needs no handling here either. Neither a filter nor a monochromator
removes it entirely — this pattern was collected through a nickel filter — so a
residue of a fraction of a per cent can place a satellite of every strong
reflection at lower angle. **Skip Kβ satellites** in Tab 2 is on by default and
skips only what that residue can explain; the program measures it under the
strongest reflections, here 0.57% of their height, and finds no peak at a
satellite position, so it skips nothing.

## Step 2 — Set the instrument function

Tab 5, section 3. The three Caglioti coefficients describe how wide a peak your
diffractometer produces for a specimen with no size or strain broadening at
all:

    FWHM² = U·tan²θ + V·tanθ + W

Everything the microstructure analysis reports is what is left after that
width is removed, so these three numbers are not a detail — they set the whole
scale of the answer. The defaults shipped with the program came from a NIST Si
standard measured on a Stoe STADI-P, fitted on symmetric widths (Step 3
explains). **They are almost certainly not yours.**

Use **Fit U,V,W from a Standard...**, point it at a line-broadening standard
measured on your own diffractometer, and let it fit. Watch the status line
beneath the fields: it warns when the parabola goes negative over part of your
angular range, which means the coefficients cannot describe an instrument there
and any size you extract in that range is meaningless.

**The standard has to be a different measurement from the one you are
analysing, made on the same diffractometer.** Fitting the instrument function
from the pattern whose broadening you are about to extract is circular: it
guarantees that nothing is left over, whatever the specimen. Here there is only
one pattern, so the corundum is the standard and the specimen at once, and
nothing can be left over by construction. That is what this tutorial is for: the
procedure, how to read the plot, and how much the answer depends on the function
you use (Step 6 shows it). The numbers become a result the day you supply both a
specimen and a standard from your own machine.

Run **Fit U,V,W from a Standard...** on this pattern, with **Symmetric widths**
ticked. It fits the standard's peaks automatically, each with its Kα₂ companion
and leaving the companions out as peaks of their own, and reports:

> Fitted to 18 peaks over 25.6–89.0° 2θ, whose symmetric widths run 0.0516–0.0797°.
> U = +0.005075 V = −0.001394 W = +0.002817 — rms 0.0015°

Accept them. They are the function of this D8 Focus under these slits, and they
are not the program's defaults (0.001223, 0.002649, 0.000345).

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

Compare three ways of fitting the same reflections: as free profiles, with the
companion coupled, and on a pattern whose Kα₂ was first removed with **Apply
Kα2 Stripping**. The full widths:

| 2θ | free profiles | companion coupled | Kα₂ stripped | free − coupled |
|---|---|---|---|---|
| 25.55° | 0.0621 | 0.0601 | 0.0595 | +3.3% |
| 35.11° | 0.0604 | 0.0591 | 0.0594 | +2.3% |
| 43.31° | 0.0603 | 0.0602 | 0.0605 | +0.0% |
| 52.50° | 0.0629 | 0.0637 | 0.0634 | −1.2% |
| 57.44° | 0.0648 | 0.0652 | 0.0652 | −0.6% |
| 61.24° | 0.0651 | 0.0651 | 0.0648 | −0.0% |
| 76.79° | 0.0721 | 0.0703 | 0.0722 | +2.6% |

On this standard the three agree closely. The reflections are about 0.06° wide,
as wide as the 0.06° by which the two components of the doublet are apart at
25° 2θ, so the pair is nearly resolved even at low angle and a free profile
finds the line's own width almost as well as a coupled one: it is 3% wider at
25.6° and 2% at 35.1°.

That is the easy case. The inflation grows as the lines broaden compared with
the separation — a nanocrystalline sample, a wide-slit pattern — because the
pair then merges and a single free profile spans both components. The
low-angle points are the ones with the smallest 4·sinθ, and they anchor the
Williamson-Hall intercept, which is the crystallite size, so on a broad pattern
getting them wrong biases the size directly. A check that does not need the
numbers: fitted with the companion coupled, width against angle follows the
smooth Caglioti form, where free profiles on merged doublets leave a bump at low
angle that no instrument function can reproduce.

If you would rather work on a stripped pattern, use **Apply Kα2 Stripping** in
Tab 2 first; the program then sees no doublet and fits single profiles, as it
should.

**The peaks also lean, and that is the instrument too.** The fitted profile
has its own width on each side of the maximum, and on a laboratory pattern the
low-angle side is usually the wider one below 90° 2θ, most at the lowest
angles — on this corundum by 14% of the full width at 25.6°, 8% at 35.1° and
4% by 57.5°; on the Al₂O₃/TiO₂/NaCl mixture of tutorial 1, 29% at 25.6°,
falling to 6% by 64°. That is axial divergence, with a share of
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

Fit the strongest isolated reflections, spread over the scan — twelve here,
from 25.6° to 90.7° 2θ — assign them all to Al₂O₃ and use **Analyse** in
section 2. The plot is β·cosθ against 4·sinθ, one series per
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
this corundum, that is the expected outcome, and seeing it is how you know the
instrument function is set correctly. With the function of Step 2 the result is

> Al₂O₃: Size: N/A | Strain: 0.002 ± 0.003 % (χ²red = 10.8)

Of the twelve fitted reflections only three are wider than the instrument at
all, the others being no broader than the function fitted from them, so the
intercept is not resolved from zero: the crystallites are too large for their
size to broaden these peaks, at least about 1200 nm, and a strain of up to about
0.009% would go unnoticed.

**Now set the defaults back** (0.001223, 0.002649, 0.000345), which belong to
another instrument, and analyse the same twelve widths again:

> Al₂O₃: Size: 324 ± 24 nm | Strain: −0.011 ± 0.002 % (χ²red = 7.1)

Same pattern, same fits — and now it has 324 nm crystallites and a negative
microstrain, which no physical strain can be. Both numbers are the difference
between two instruments, nothing in the sample.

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
the correlation exceeds 0.95. On this corundum it does: the three reflections
wider than the instrument span only 35.1–61.3° 2θ (r = −0.98).

---

## When it does not go like this

**Every size comes out implausibly small.** The instrument function is too
narrow — most likely the defaults, from someone else's diffractometer. Fit your
own.

**Sizes are enormous or negative, or the strain comes out negative.** The
instrument function is wider than your peaks. Same fix — on the corundum of this
tutorial, the program's defaults alone turned a standard into 324 nm
crystallites with a strain of −0.011%.

**A warning that the Caglioti parabola is negative over part of the range.**
Those coefficients cannot describe an instrument there. Refit from a standard;
do not use the numbers from that range.

**Widths jump around with no pattern.** Check the fits one by one on the plot.
A fit that latched onto a shoulder or a neighbouring reflection is usually
obvious once you look.
