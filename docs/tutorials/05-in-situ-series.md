# 5. Following a reaction in situ

**Sample.** An Al₂O₃ / NaCl mixture measured at sixteen temperatures from
200 °C to 500 °C in 20 °C steps, one scan per temperature, 24° to 80.7° 2θ.

**Data.** [`data/insitu-al2o3-nacl/`](data/insitu-al2o3-nacl) — sixteen `.xy`
files, `CS_t200C.xy` through `CS_t500C.xy`.

**What you learn.** How to load a series so the program knows the temperatures,
how to see the whole run at once, and how to pull a quantitative trend out of
one reflection.

**No reference database is needed for this tutorial.** Nothing here searches.

---

## Step 1 — Name the files so the series axis exists

This step happens before the program does. The temperature or time of each scan
has to be in its filename, because that is where the x axis of every plot in
this tutorial comes from:

```
CS_t200C.xy   CS_t220C.xy   CS_t240C.xy   ...   CS_t500C.xy
```

Recognised forms include `400C`, `t400`, `673K`, `30min`, `time30min`. A file
named only `scan_007.xy` gives the program nothing to plot against, and the
series falls back to scan order.

## Step 2 — Load the whole series at once

Tab 1, **Add Files**, select one scan. Because the others share its numbering
pattern, you are asked whether to load just that file or the whole detected
series. Take the series: sixteen datasets appear in the file table, each
labelled with its own temperature.

Confirm the radiation once for the batch.

## Step 3 — See the run as one picture

Tab 6, **Plot Map**. Every scan is drawn as one row of a two-dimensional map,
2θ across, temperature up, intensity as colour.

![In-situ map of the heating series](img/t05_insitu_map.png)

This is the view that tells you what kind of experiment you have. Read it for
three things:

- **A reflection that leans** as it climbs the map is a lattice expanding or
  contracting.
- **A reflection that fades out, or one that appears**, is a phase
  transforming.
- **A reflection that stays put and stays bright** is a phase doing nothing,
  which is useful as an internal reference.

On this sample every reflection leans and none disappears. That already tells
you what the analysis should be: this is thermal expansion, not a
transformation, and the number to extract is a peak *position* against
temperature.

The **Normalise** option scales each scan to its own maximum, which is what you
want when the overall intensity drifts during a run and you care about relative
changes rather than absolute ones.

## Step 4 — Choose the reflections to follow

Below the map, the **Kinetic / Thermal Extraction** section takes up to three
targets. Click a reflection on the map and its 2θ is copied into the next free
target box, or type the angle.

Pick reflections that belong unambiguously to one phase, are strong enough to
fit at every temperature, and are not overlapped by a neighbour. For this
sample:

- **Target 1: 31.70°** — the NaCl reflection
- **Target 2: 43.35°** — the corundum reflection

Set the **window** wide enough to contain the reflection at *every* temperature
including wherever it drifts to, and narrow enough to exclude its neighbours.
Here 0.8° covers a drift of about half a degree with room to spare.

One target follows one phase. A sample with two things happening needs two
targets, not one window covering both.

## Step 5 — Extract

**Extract Peak Evolution**. Each scan is fitted inside the window and the
integrated area and refined position are plotted against temperature.

![Peak position and area against temperature](img/t05_peak_evolution.png)

The dashed lines are position, the solid lines area. Both reflections move
steadily to lower angle. Corundum's area stays within 6% of its first value;
halite's drifts down by about 10% up to 440 °C, as its atoms vibrate more with
temperature, and scatters between 73% and 84% over the last three scans. Neither
shows a step, in position or in area: that is the picture of two lattices
expanding, not of a phase changing.

## Step 6 — Turn the shift into a number

Position against temperature is thermal expansion. From the extracted values:

| | NaCl (31.7°) | corundum (43.35°) |
|---|---|---|
| 2θ at 200 °C | 31.4307° | 43.2996° |
| 2θ at 500 °C | 30.8792° | 43.1775° |
| shift | −0.5515° | −0.1221° |
| d-spacing change | +1.741% | +0.269% |
| apparent linear expansion | 58.0 × 10⁻⁶ /°C | **9.0 × 10⁻⁶ /°C** |

Corundum's 9.0 × 10⁻⁶ /°C is essentially its textbook value, which is the
check that the whole chain — wavelength, fitting, temperature assignment — is
sound. NaCl expands about 6.5 times faster, which is the physics of the
experiment and the reason a mixture like this makes a good demonstration.

Call it *apparent* expansion. A single reflection cannot separate a genuine
lattice change from sample displacement or a zero-point error, both of which
also move peaks. What makes the corundum number trustworthy here is that it
agrees with the known value while the NaCl in the same scans moves six times
further; an instrumental artefact would move both alike.

**Export Kinetics Data (.csv)** writes the extracted table for plotting
elsewhere.

## Step 7 — When to use the kinetics analysis, and when not to

**Analyse Transformation Kinetics** converts the extracted areas into a
transformed fraction α, normalised between the first and last scan, and reports
characteristic temperatures — onset at α = 0.05, half at 0.50, end at 0.95 —
or, for an isothermal series labelled in minutes, an Avrami fit.

**On this dataset it is the wrong tool, and it will still produce numbers.**
Run it here and it reports both reflections as a "disappearing phase" with an
onset near 205 °C, because the areas drift downward by 5–16% across the run.
That drift is beam and sample effects, not a transformation. Nothing in this
sample transforms.

This is worth internalising: α is defined by normalising the area between the
first and last scan, so it always runs from 0 to 1 whether or not anything
happened. The tool cannot tell you that the transformation is real. The map in
step 3 can — a reflection that genuinely disappears, or one that appears where
there was none, is unmistakable there. Look at the map first, and use the
kinetics analysis only when it shows you something to analyse.

---

## When it does not go like this

**The x axis is scan number, not temperature.** The filenames do not carry a
recognisable value. Rename them and reload.

**One point is wildly off the trend.** Open that scan on its own and look at
the window. Usually the fit caught a neighbouring reflection, and a narrower
window fixes it. On this series the area at 480 °C dips sharply for the NaCl
reflection while its position stays on the trend — worth a look at that scan
before drawing anything from the areas.

**The area trend is noisy but the position trend is clean.** That is normal.
Position is far more robust than area: it depends on where the peak is, not on
how much of it the fit captured.
