# Tutorial data

The measurements used by [the five tutorials](../README.md). Every number the
tutorials print — peak counts, scores, fitted widths, weight fractions — came
from running the steps on exactly these files, so you can follow along and
compare against the same result.

| Folder | Tutorials | Sample | Scan |
|---|---|---|---|
| [`mixture-al2o3-tio2-nacl/`](mixture-al2o3-tio2-nacl) | 1 and 4 | α-Al₂O₃ + TiO₂ + NaCl, equal masses | Cu Kα₁, 24.000–131.535° 2θ, 0.015° step, 7170 points |
| [`cpd-1e/`](cpd-1e) | 2 | CPD-1e: α-Al₂O₃ + CaF₂ + ZnO | Cu Kα (unstripped), 5.00–150.00° 2θ, 0.02° step, 7251 points |
| [`cpd-y2o3/`](cpd-y2o3) | 3 | CPD Y₂O₃, the instrumental-width standard | Cu Kα (unstripped), 5.00–150.00° 2θ, 0.02° step, 7251 points |
| [`insitu-al2o3-nacl/`](insitu-al2o3-nacl) | 5 | α-Al₂O₃ + NaCl heated in situ | 16 scans, 200–500 °C in 20 °C steps, 24.000–80.685° 2θ, 0.015° step |

## File formats

`.xy` files are two columns, 2θ and counts, with no header — the format Araucaria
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

`CPD-1E.RAW` and `CPD-Y2O3.RAW` are two of the **standard data sets of the IUCr
Commission on Powder Diffraction's round robin on quantitative phase analysis**,
circulated to participants in January 1998 and still published on the round
robin's [data kit page](https://www.iucr.org/__data/iucr/powder/QARR/data-kit.htm).
The files here are byte-for-byte the ones distributed there, in the Bruker RAW
conversion the organisers provide. The round robin is reported by Madsen,
Scarlett, Cranswick & Lwin, *J. Appl. Cryst.* **34** (2001) 409–426.

**CPD-1e** is one of eight corundum / fluorite / zincite mixtures making up
Sample 1 of that study. Its composition as prepared is 55.12% corundum, 29.62%
fluorite and 15.25% zincite by mass, which is what makes it a useful test: the
phase that is hard to identify in it is not a trace of anything, it is nearly a
third of the specimen.

**CPD Y₂O₃** is not one of the mixtures. The organisers added it for
participants who needed to determine instrumental peak widths on their own
equipment. Note what that does *not* make it: it is not the source of the
Caglioti coefficients Araucaria ships, which were fitted from a NIST Si standard
measured on the authors' diffractometer, and it is not a width standard for
anyone whose data came from another machine. Tutorial 3 uses it as a clean
single-phase pattern to learn profile fitting on.

Both were collected on the same instrument under the conditions the organisers
state for the whole set: a Philips PW3020 goniometer with a PW3710 controller,
17.3 cm radius; a copper long-fine-focus tube at 40 kV and 40 mA; flat-plate
Bragg-Brentano reflection geometry with the sample back-packed and unspun; 1°
divergence and scatter slits, a 0.3 mm receiving slit, incident- and
diffracted-beam Soller slits; a diffracted-beam curved graphite monochromator
and a proportional counter; 5 to 150° 2θ in 0.02° steps at 3 s per step. The
monochromator passes both Kα components, which is why these two patterns are
unstripped Kα.

The three-phase mixture and the in-situ series are laboratory measurements from
the Laboratory of Crystallography and Structural Characterization of Materials
(LCCEM) at UFABC, prepared as teaching examples.

These files are here so the tutorials can be reproduced. If you use any of them
in published work, cite the source of the specimen rather than this repository.
