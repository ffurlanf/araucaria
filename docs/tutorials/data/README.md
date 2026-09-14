# Tutorial data

The measurements used by [the five tutorials](../README.md). Every number the
tutorials print — peak counts, scores, fitted widths, weight fractions — came
from running the steps on exactly these files, so you can follow along and
compare against the same result.

| Folder | Tutorials | Sample | Scan |
|---|---|---|---|
| [`mixture-al2o3-tio2-nacl/`](mixture-al2o3-tio2-nacl) | 1 and 4 | α-Al₂O₃ + TiO₂ + NaCl, equal masses | Cu Kα₁, 24.000–131.535° 2θ, 0.015° step, 7170 points |
| [`cpd-1e/`](cpd-1e) | 2 | CPD-1e: α-Al₂O₃ + ZnO + CaF₂ | Cu Kα (unstripped), 5.00–149.98° 2θ, 0.02° step, 7250 points |
| [`cpd-y2o3/`](cpd-y2o3) | 3 | CPD Y₂O₃, single phase | Cu Kα (unstripped), 5.00–150.00° 2θ, 0.02° step, 7251 points |
| [`insitu-al2o3-nacl/`](insitu-al2o3-nacl) | 5 | α-Al₂O₃ + NaCl heated in situ | 16 scans, 200–500 °C in 20 °C steps, 24.000–80.685° 2θ, 0.015° step |

## File formats

`.xy` files are two columns, 2θ and counts, with no header — the format XRD Pro
writes and the one every other program reads. They carry no wavelength, so the
**Confirm Radiation** dialog appears when you load them; the table above says
what to choose.

`.RAW` files are Bruker RAW2 binaries and do state their own wavelength, step
and scan range, so they load without asking.

The sixteen in-situ scans are named `CS_t200C.xy` … `CS_t500C.xy`. That naming
is not cosmetic: the temperature in the filename is where the series axis of
every plot in tutorial 5 comes from. Select any one of them in **Add Files**
and the program offers to load the whole series.

## Provenance

**CPD-1e** is sample 1e of the IUCr Commission on Powder Diffraction's round
robin on quantitative phase analysis — the corundum / fluorite / zincite
mixture series described by Madsen, Scarlett, Cranswick & Lwin, *J. Appl.
Cryst.* **34** (2001) 409–426. Its composition as prepared is 55.12% corundum,
29.62% fluorite and 15.25% zincite by mass, which is what makes it a useful
test: the phase this sample is hard to identify is not a trace of anything, it
is nearly a third of the specimen.

**CPD Y₂O₃** is a well-crystallised yttria measured on the same laboratory
diffractometer, in the same campaign and with the same scan settings as the
CPD-1e pattern above. A Y₂O₃ specimen of this kind is the standard line-fitting
example in Bruker's TOPAS tutorials, where it is given as laboratory X-ray data
with no source cited; that example is a different scan from this one, covering
15–120° rather than 5–150°.

Both patterns are single laboratory measurements made in 1998 on a Bruker
instrument.

The three-phase mixture and the in-situ series are laboratory measurements from
the Laboratory of Crystallography and Structural Characterization of Materials
(LCCEM) at UFABC, prepared as teaching examples.

These files are here so the tutorials can be reproduced. If you use any of them
in published work, cite the source of the specimen rather than this repository.
