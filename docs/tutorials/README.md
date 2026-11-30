# Araucaria tutorials

Five worked examples, each one a complete analysis from a real measurement to a
result you can check. They are meant to be followed in front of the program,
and they are separate from [the manual](../MANUAL.md): the manual describes
every control, these describe what to do with them.

Every number printed in these tutorials was produced by running the steps as
written. If your screen shows something different, that is worth stopping on —
each tutorial says what the common causes are.

| | Tutorial | What you learn | Data |
|---|---|---|---|
| 1 | [Identifying the phases in a mixture](01-phase-identification.md) | The whole path from a raw file to confirmed phases | [Al₂O₃ / TiO₂ / NaCl, 1:1:1](data/mixture-al2o3-tio2-nacl) |
| 2 | [When a phase refuses to surface](02-minor-phase.md) | Iterative search, composition filters, why a real phase can rank seventh | [Al₂O₃ / TiO₂ / NaCl, 1:1:1](data/mixture-al2o3-tio2-nacl) |
| 3 | [Crystallite size and microstrain](03-size-and-strain.md) | Profile fitting, the instrument function, Williamson-Hall | [Corundum A13-B77 on a D8 Focus](data/corundum-a13-b77) |
| 4 | [Semi-quantitative analysis and Rietveld handover](04-rir-and-topas.md) | RIR from the structures, exporting to TOPAS-Academic | [Al₂O₃ / TiO₂ / NaCl, 1:1:1](data/mixture-al2o3-tio2-nacl) |
| 5 | [Following a reaction in situ](05-in-situ-series.md) | Loading a series, the temperature map, tracking a reflection | [Al₂O₃ / NaCl heated 200–500 °C](data/insitu-al2o3-nacl) |

**The measurements are in the repository.** Every file the tutorials use is in
[`data/`](data/README.md), which also lists what each one is and how it was
measured. Nothing has to be downloaded separately except the reference
database.

## Before you start

You need a reference database. Either download the pre-built one linked from
the [README](../../README.md) — it comes as a single zip archive; unzip it
first — and point the program at the `.sqlite` file with **Add Database**
in the Phase ID tab, or build your own with **Incremental Update from COD**,
which takes hours. Tutorials 1 to 4 cannot be done without one; tutorial 5
can, since it never searches.

Tutorials 1 and 4 are two halves of the same session: 4 starts where 1 stops,
with the three phases confirmed. The others stand alone.

## A note on the numbers

These tutorials quote scores, ranks and fitted values from real runs, and they
also say where the program's answer is uncertain or where its assumptions
break. That is deliberate. A tutorial that only shows the case that works
teaches you nothing about the day it does not.
