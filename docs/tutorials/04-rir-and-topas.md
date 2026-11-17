# 4. Semi-quantitative analysis and Rietveld handover

**Starting point.** The end of [tutorial 1](01-phase-identification.md): the
1:1:1 Al₂O₃ / TiO₂ / NaCl mixture with all three phases confirmed and all 63
peaks explained.

**Data.** [`data/mixture-al2o3-tio2-nacl/X.xy`](data/mixture-al2o3-tio2-nacl/X.xy),
the same file as tutorial 1.

**What you learn.** How to get weight fractions without a Rietveld refinement,
how far to trust them, and how to hand the same analysis to TOPAS-Academic when
you need better.

---

## Part A — Weight fractions by the RIR method

### Step 1 — Load the confirmed phases

Tab 3, RIR section, **Load Confirmed Phases**. One row per phase appears, with
the measured intensity of that phase's strongest line filled in from your
pattern, an RIR value of 1.00 as a placeholder, and an empty weight column.

The intensity is read where the match actually put the line, with the refined
cell scaling applied. That matters: a phase matched at a scaled cell but read
at the published one is looked for in the wrong place, and at high angle the
error easily exceeds the peak width.

### Step 2 — Compute the RIR values from the structures

**Compute RIR from Structures**. This is the step that makes the method usable
without a card index.

The reference intensity ratio is conventionally taken from a table: the
intensity of a phase's strongest line in a 1:1 mixture with corundum. Instead
of looking it up, the program computes it from each phase's own deposited
crystal structure — the same structure the search matched — using the same
wavelength, scattering factors and thermal treatment throughout, so every
constant cancels in the ratio.

It also replaces the peak heights in the intensity column with **integrated
areas**. That is not a refinement, it is a correction: I/Ic is defined on
integrated intensities, and pairing a computed ratio with a peak height is
wrong in a way that gets worse the more a phase is broadened. On this mixture
the halite is hand-ground and carries microstrain, so the same area arrives as
a lower peak; using heights puts the composition 7.6 points from nominal where
areas land within 2.8.

And the intensity is read from **several lines**, not one. I/Ic is defined on a
phase's strongest line, but corundum has three lines within 4% of one another,
so which one is "strongest" is a matter of fractions of a per cent, while the
measured ratios between them never match the calculated ones that closely.
The program therefore measures each phase's strongest clean lines — up to six,
each at least a quarter of the strongest, none sharing its integration window
with a line of another confirmed phase — and scales their summed area by the
strongest line's calculated share. Hover an intensity to see which lines went
into it. Rutile shows why the overlap test matters: its strongest line, at
27.44°, sits 0.07° from halite's 111, so only its lines at 54.28° and 36.05°
are used.

The table then reads:

| phase | intensity | RIR | weight |
|---|---|---|---|
| Al₂O₃ | 668.4 | **1.012** | 35.90% |
| Rutile — TiO₂ | 2030.9 | 3.616 | 30.53% |
| NaCl (COD 4300180) | 2958.7 | 4.789 | 33.58% |

against 33.3% each by preparation. The halite row is COD 4300180 although
you confirmed the one listed as Halite — NaCl: it is the best-determined NaCl
entry in the results, and **Confirm the best-determined entry of that phase**
took it instead (see [tutorial 1](01-phase-identification.md)). Both carry the
same structure, and the RIR is the same, 4.789.

### Step 3 — Use the built-in check

**Corundum comes out at 1.012.** By definition it is 1.000: the scale is set
by a corundum standard built into the program — cell, coordinates and
displacement parameters of α-Al₂O₃ at room temperature — so that the same
phase gives the same I/Ic whatever database it was matched against. The 1.012
is the corundum *entry you confirmed* measured against that standard, and it
agreeing to about a percent is a free check that the whole calculation —
structure factors, multiplicities, Lorentz-polarisation, cell volumes — is
behaving.

A percent or two is normal here and tells you something specific: the entry
and the standard are different determinations of the same structure, and this
one's displacement parameters (anisotropic, reduced to their isotropic
equivalent) are somewhat smaller than the standard's, which makes its lines a
little stronger. What would be worth stopping for is a gross deviation — 0.8, or 1.3 —
which means the structure being read is not the one you think it is. Note that
this row does not affect the composition at all: the standard divides every
phase's I/Ic alike, so it cancels in the normalisation.

### Step 4 — Know what you have

Three phases within 3 points of a 1:1:1 preparation is a good semi-quantitative
result, and it took two clicks. But it is semi-quantitative, and the reasons
are worth stating:

- It uses **one line per phase**, so anything that affects that particular
  reflection — preferred orientation above all — goes straight into the answer.
- It assumes the phases you confirmed are all of them. An unidentified or
  amorphous component is invisible and its weight is silently redistributed
  over the phases you did name.
- Microabsorption is not corrected. In a mixture of light and heavy phases that
  alone can shift fractions by several points.

Use it to know whether you have roughly a third of each or roughly a tenth of
one. When you need a number to defend, refine.

You can also override any RIR value by typing over it — for a phase whose
tabulated I/Ic you trust more than a computed one, or to test how sensitive the
answer is to that choice. The weights recalculate as you type.

---

## Part B — Handing the analysis to TOPAS-Academic

### Step 5 — Export

Tab 4, **EXPORT TO TOPAS (.inp)**. Choose a folder. The program gathers each
confirmed phase's CIF, converts it, and writes a refinement input named after
your data file — here `X_Rietveld.inp`, 109 lines.

The file and the refinement shown below were made before the program began
confirming the best-determined entry of each phase, when rutile and halite
came from COD 9007432 and 9008678; an export made now names 9004141 and
4300180 instead. To reproduce the steps below exactly, untick **Confirm the
best-determined entry of that phase** before confirming.

A message confirms it, and says something worth reading:

> The original data file was NOT modified. The CIF file will be generated by
> TOPAS during refinement.

### Step 6 — Read what was written before running it

The file is a starting point, not a finished refinement. It opens with the
phases it contains and the usual refinement bookkeeping:

```
'Input file for Rietveld Refinement
'Created 12-Sep-2026 by Araucaria
'Phases found: Al2O3 [ID 1000032], Rutile - TiO2 [ID 9007432], Halite - NaCl [ID 9008678]
r_wp 0  r_exp 0  r_p 0  gof 0
iters 1000
chi2_convergence_criteria 0.001
do_errors
```

then the data and the instrument, then one `STR` block per phase, each carrying
the cell, the sites and their occupancies straight from the CIF:

```
'Structural information from 1000032.cif
STR(R-3cH, "Al2O3")
    Hexagonal(lpa1 4.760500, lpc1 12.995600)
    MVW(0, 0, 0)
    prm !zAl1_1 0.352160
    prm !xO1_1 0.306680
    site Al1  num_posns 0  x =0;        y =0;   z =zAl1_1;  occ Al+3 1.0000 beq 1
    site O1   num_posns 0  x =xO1_1;    y =0;   z =1/4;     occ O-2 1.0000 beq 1
    scale @ 0.0001
    LVol_FWHM_CS_G_L(1, 100, 0.89, 100, csgc1, 100, cslc1, 100)
    e0_from_Strain( 0.001, sgc1, 0.001, slc1, 0.001)
```

Three things to notice:

**Every coordinate is either a constant or a named parameter, and the space
group decides which.** Corundum's aluminium sits at (0, 0, z): the first two
coordinates are pinned, the third is a parameter. Its oxygen sits at
(x, 0, ¼): only the first is free. Nothing here can drift off its symmetry
element, because the coordinates that are not free are not parameters at all.
Where symmetry ties two coordinates together — rutile's oxygen at (x, x, 0) —
both read from the same parameter, so refining it moves them together:

```
    prm !xO1_2 0.306000
    site O1   num_posns 0  x =xO1_2;  y =xO1_2;  z =0;  occ O 1.0000 beq 1
```

The `!` means fixed, so nothing positional refines until you delete one. That
is deliberate: turning every free coordinate loose from the first cycle is how
a refinement diverges. `num_posns 0` asks TOPAS to fill in each site's
multiplicity, which it writes back into the file — useful the moment you start
refining occupancies and want a stoichiometry you can read.

**The cell line carries the freedoms the crystal system allows.** A cubic
phase gets `Cubic(lpa1 ...)` — one parameter — a monoclinic one
`Monoclinic(lpa1 ..., lpb1 ..., lpc1 ..., lpbe1 ...)`, with α and γ pinned at
90° by the macro itself. The system comes from the symmetry the CIF states,
not from the shape of the cell, which is a distinction worth knowing about:
a monoclinic cell in the ordinary unique-*b* setting looks triclinic to
anything that only reads the numbers, and a monoclinic β that happens to be
90.000° in the deposited file looks orthorhombic. Neither would stop the
refinement running — the first just refines three angles where one is free,
the second silently forbids the one angle that must move.

**The instrument section is a fundamental-parameters description**, with a
monochromator, a goniometer radius, axial divergence and a slit width, rather
than an empirical profile function. The program knows one diffractometer, the
Stoe STADI-P of the LCCEM, and chooses its calibrated block from the data
file name: `Li2CO3_capill05mm_FL.raw` is a 0.5 mm capillary read with the
8 mm detector mask, `Si_trans_FE_FL.raw` a film with the 3 mm holder and the
8 mm detector masks. A comment above the block says which was chosen. The
selector above the export button changes this: *Automatic* writes that block
only for a name that follows the convention, *LCCEM STADI-P* always writes
it, and *My own (template)* writes no calibrated values at all.

**With your own instrument, use the template.** For a file that does not
carry the laboratory's masks (anything measured elsewhere) the export writes a
template instead: the goniometer radius, the monochromator angle, the axial
lengths, the slit width and the zero error are commented lines, each with a
note on where to find the value and a `<…>` to replace. Uncomment them and fill
them in before refining; on a different machine all of them change, and so
does the width of the emission line, which `CuKa1(0.0001)` reads from your
`cuka1.lam`. The laboratory's file carries the width measured on the STADI-P
(0.29 mÅ for Cu), against about 0.50 in the one TOPAS ships with, a difference
that would otherwise be refined away as microstrain.

The calibrated blocks call four macros (`SS`, `SS_Capillary`, `Film_Thickness`,
`Film_Absorption`) kept in the laboratory's `lccem_stadip.inc`. Leave *Write the
STADI-P macros into the .inp* off where that include is installed; tick it to
write the definitions into the file, as `LCCEM_…` macros, so it runs anywhere.

**Size and strain are refined from the fundamental-parameters shape**, through
`LVol_FWHM_CS_G_L` and `e0_from_Strain`, rather than by fitting an empirical
TCHZ profile. Commented-out absorption corrections for capillary and
transmission geometry are included for you to enable if they apply; for a
capillary there are two, the cylindrical intensity correction and the
convergent-beam capillary aberration of Coelho & Rowles (2017), with the
focal length calibrated for the tube. Enable one of them, not both.

### Step 7 — Refine

Open the file in TOPAS-Academic and work up in the usual order: background and
scale first, then cell parameters, then peak shape, then coordinates and
thermal parameters only if the data support them.

**The exported file runs as written.** Given to TOPAS 8 unedited, it converges
in under a second:

```
 21  Time  0.79  Rwp  19.072  -0.000
--- 0.792 seconds ---
Errors calculated
```

with `r_wp 19.07`, `gof 3.27`, and a weight fraction on each phase:

| phase | weight from the unedited export |
|---|---|
| Al₂O₃ | 38.76 ± 0.21 % |
| TiO₂ rutile | 33.59 ± 0.18 % |
| NaCl halite | 27.65 ± 0.16 % |

**Do not read those weights as the answer.** An Rwp of 19% says the calculated
pattern does not describe the measurement yet, which is what you should expect
when nothing but scale and background has been released. The run proves the
export is valid input, not that the refinement is finished.

### Step 8 — Work it up, then compare

The refinement reported in the paper was worked up from an export of the same
three phases made with the current program (corundum COD 1000032, rutile
9004141, halite 4300180). The instrument block was left at its calibrated
values, the Stoe STADI-P with Cu Kα₁ and the 8 mm holder mask, and the
powder-layer thickness was fixed at 0.15 mm, a value the data cannot decide:
the Rwp is flat between 0.10 and 0.15 mm. Released in stages — background,
scale, zero point and cell parameters first, then the absorption (μt) of the
transmission specimen, then size and strain, and finally an order-8
spherical-harmonics texture correction on halite — it reaches:

```
r_wp 7.36    r_exp 5.82    r_p 5.55    gof 1.26    Durbin-Watson 0.69
```

with these cells and weights:

| phase | refined cell (Å) | weight |
|---|---|---|
| Al₂O₃ | a 4.758683(25), c 12.991084(99) | 36.78 ± 0.34 % |
| TiO₂ rutile | a 4.593502(30), c 2.958579(26) | 32.97 ± 0.32 % |
| NaCl halite | a 5.641089(30) | 30.25 ± 0.33 % |

The cells land close to their literature values — which is why, back in
[tutorial 1](01-phase-identification.md), the search-match cell column asked
almost nothing of the three phases, −0.01% to −0.03% — and the refined zero
point is 0.0172(2)°.

Now the comparison is worth making:

| phase | prepared | RIR (Part A) | Rietveld (gof 1.26) |
|---|---|---|---|
| Al₂O₃ | 33.3% | 35.90% | 36.78 ± 0.34% |
| TiO₂ | 33.3% | 30.53% | 32.97 ± 0.32% |
| NaCl | 33.3% | 33.58% | 30.25 ± 0.33% |

**Both routes land within 3.5 points of the prepared composition on every
phase, and neither is the closer one throughout.** The refinement is nearer
for rutile, the two-click RIR estimate for corundum and halite. Where they
disagree most, rutile and halite, the phases differ most in how strongly they
absorb and in how their crystallites pack and orient, which a single pattern
cannot fully separate — the same effects that make the refinement's texture
correction worth carrying.

That is the calibration to carry away. RIR is not a poor substitute for
Rietveld; on a well-identified mixture it is close enough to answer "is this
roughly a third of each?" immediately. What Rietveld adds is the uncertainty,
the cell parameters, and the ability to defend the number.

---

## When it does not go like this

**The weight column stays at 0.0%.** An intensity is zero or blank. The
strongest line of that phase was not found in your pattern — check that the
phase is really there and that its main reflection is inside your scanned
range.

**A weight is obviously wrong for one phase only.** Suspect preferred
orientation on that phase's strongest line, or an overlap that inflated its
intensity. Overriding that phase's RIR does not fix an intensity problem.

**The export writes nothing.** The phases need CIFs. Entries added from a local
`.str` file, or COD entries with no structure stored, have nothing to convert.
