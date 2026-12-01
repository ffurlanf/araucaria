# Tutorial data

The measurements used by [the five tutorials](../README.md). Every number the
tutorials print — peak counts, scores, fitted widths, weight fractions — came
from running the steps on exactly these files, so you can follow along and
compare against the same result.

| Folder | Tutorials | Sample | Scan |
|---|---|---|---|
| [`mixture-al2o3-tio2-nacl/`](mixture-al2o3-tio2-nacl) | 1, 2 and 4 | α-Al₂O₃ + TiO₂ + NaCl, equal masses | Cu Kα₁, 24.000–131.535° 2θ, 0.015° step, 7170 points |
| [`corundum-a13-b77/`](corundum-a13-b77) | 3 | Corundum reference sample A13-B77, single-phase α-Al₂O₃ | Cu Kα (unstripped), 20.000–120.002° 2θ, 0.00998° step, 10017 points |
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

`Al2O3_A13-B77_D8Focus_20-120.raw` (Bruker RAW1.01) is a measurement of the corundum reference sample
A13-B77, a well-crystallised α-Al₂O₃ supplied by Bruker, made on the Bruker D8
Focus of the Multi-User Experimental Central (CEM) of UFABC: Bragg–Brentano
reflection geometry with a 200.5 mm goniometer radius; a copper tube with a
nickel filter for the Cu Kβ line; a 0.6 mm divergence slit with a knife-edge
close to the sample surface, an 8 mm anti-scatter slit and 2.5° primary and
secondary Soller slits; a LynxEye detector; 20 to 120° 2θ in 0.01° steps, 187 s per step. The
nickel filter leaves both Cu Kα components, which is why the pattern is
unstripped Kα — the header carries the wavelengths and the program selects
**Cu Kα (1.54184 Å, weighted avg)** by itself. Tutorial 3 uses it as a clean single-phase pattern to learn profile
fitting on, and as the line-width standard of this instrument.

The three-phase mixture and the in-situ series are laboratory measurements from
the Laboratory of Crystallography and Structural Characterization of Materials
(LCCEM) at UFABC, prepared as teaching examples.

These files are here so the tutorials can be reproduced. If you use any of them
in published work, cite the source of the specimen rather than this repository.
