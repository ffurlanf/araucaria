# XRD Pro — User Manual

This manual describes every tab, control, and interaction available in XRD Pro. It follows the same left-to-right, top-to-bottom order you'll encounter in the application.

The main window is a single split view: a **7-tab control panel** on the left, and a **4-tab plot panel** on the right, separated by a draggable divider. A status bar at the bottom shows short-lived messages (progress, zoom range, confirmations). There is no menu bar — every action lives in one of the 7 tabs below.

You can drag and drop files onto the window at any time: diffraction data files behave like using "Add Files" (Tab 1), and molecule files (`.mol`/`.xyz`/`.pdb`) behave like "Load 3D Molecule" (Tab 7).

This manual describes what every control does. If you would rather be shown how a complete analysis is carried out, [the tutorials](tutorials/README.md) work five real measurements through from the raw file to a result, and say what to do when the program's first answer is not the right one. Those measurements come with them, in [tutorials/data](tutorials/data/README.md), so the tutorials can be followed step by step on the same files.

---

## Tab 1 — Data & Physics

![The XRD Pro window: the seven-tab control panel on the left, the plot panel on the right.][image-1]

*The whole window, with a three-phase mixture loaded. Every figure in this manual is a real screenshot of the program working on real data — the Al₂O₃/TiO₂/NaCl mixture used as the worked example throughout.*

*Accepted data formats: **Bruker DIFFRAC `.raw`** files are read directly, in both generations that are in circulation — the older `RAW2` and the current `RAW4.00` — with the 2θ range, step, point count and the tube's Kα₁/Kα₂ wavelengths taken from the header. RAW4 files are usually continuous scans, so the step is not a round number (0.0071316° in one measured example) and the last point can overshoot the nominal end of the range by a fraction of a degree; the data are read exactly as recorded rather than trimmed, so nothing measured is discarded. Because a Bruker laboratory instrument is normally run **without** a monochromator, both Kα components reach the detector: the radiation is set to the Kα **weighted average** and the Kα₂/Kα₁ ratio to 0.5, ready for stripping in Tab 2 if you want a pure Kα₁ profile. This is the opposite of the STOE convention below, and it is decided from the file's own magic bytes, not from the `.raw` extension the two formats share. STOE/WinXPOW `.raw` instrument files are also read directly (the counts are decoded from the binary and match WinXPOW's own ASCII export exactly; the scan range, step and wavelength are read from the file header, and the recorded Kα1 wavelength is applied automatically — when every file in the batch names the same known source, the Confirm Radiation dialog is skipped altogether and the choice is reported in the status bar). Note that a STOE header also carries a Kα2 field holding WinXPOW's template value, which says nothing about whether the beam was monochromated — it is deliberately ignored, so a monochromatic Kα1 measurement is never mistaken for a Kα1/Kα2 doublet. Otherwise, two columns of numbers (2θ and intensity) in a plain text file, separated by spaces, tabs, commas or semicolons. Header and comment lines are skipped automatically, extra columns (e.g. the error column of an `.xye`) are ignored, and decimal commas are understood, so a file exported in a Portuguese, Spanish, French or German locale loads without conversion.*

This is where you load your diffraction data and tell the app what radiation was used to collect it.

### Files, Legends, and Colors

- **File table** — one row per loaded dataset, with columns:
  - **Vis** — a checkbox that shows/hides that dataset on the plot. Clicking the column header selects every row at once.
  - **File** — the file name.
  - **Legend** — editable text shown in the plot legend.
  - **Color** — click the button in this column to open a color picker and recolor that dataset's plotted line.
- **Add Files (or Drag & Drop)** — opens a file picker for `.xyd`, `.xy`, `.xye`, `.txt`, `.csv`, `.dat`, `.raw`. If the file(s) you pick share a numeric suffix pattern (e.g. `sample_001.xy`, `sample_002.xy`) with other files in the same folder — typical of an in-situ/temperature series — you'll be asked whether to load only what you selected or the entire detected series. If you already have data loaded, you're asked whether to start a new project (clears the workspace first) or append to what's open. Either way, a **Confirm Radiation** dialog appears before each batch is loaded (cancel it to abort just that load) — unless the files state their own wavelength, as STOE `.raw` files do, in which case that radiation is applied without asking — each batch remembers its own radiation independently, so you can have a Cu-measured file and a Mo-measured file open side by side, each correctly converted. STOE `.raw`/`.xyd` files automatically set the Kα2/Kα1 ratio (Tab 2) to 0.
- **Files kept online-only by cloud storage** are downloaded first, with a progress dialog and a Cancel, before anything reads them. iCloud Drive, Dropbox, Google Drive and OneDrive all leave a placeholder on disk in place of a file you have not opened recently, and the first read of one blocks until the whole file has been fetched. Because that read used to happen on the interface thread, opening such a file froze the window for as long as the download took — long enough that macOS marked the program as not responding, with nothing on screen saying a download was under way. The wait is the same length; it is now visible and interruptible.
- **No busy pointer on macOS.** On Windows and Linux the pointer turns into an hourglass during long operations such as **Compute RIR from Structures**; on macOS it stays an arrow. With Qt 6.11 on macOS 26 and 27, registering Qt's own busy-cursor image with the window server intermittently crashes the whole program — it did so on that very button, before any computation had started, and earlier through the busy cursor the plotting library shows while redrawing. macOS provides no system busy cursor to use instead, so the program does not request one; the buttons and status line still report progress.
- **Remove Selected** — removes the selected dataset and any peaks/fits/RIR rows tied to it. If it was the last dataset, the whole workspace resets.

### Physical Parameters

- **Radiation** — for each of Cu, Mo, Co, and Ag, you can pick either the **Kα1** wavelength alone (1.54056, 0.70930, 1.78896, or 0.55941 Å) or the **Kα weighted average** of Kα1 and Kα2 (1.54184, 0.71073, 1.79026, or 0.56088 Å; λ̄ = (2λ\_Kα1 + λ\_Kα2)/3), plus **User Defined**. Selecting a named source auto-fills the wavelength below and locks it; choose **User Defined** to type your own. Use the weighted-average option if you have *not* stripped Kα2 (Tab 2) and want d-spacings/search-match to account for the small systematic shift the unresolved Kα2 component introduces, without altering the recorded intensity profile itself. See "Peak Detection" in Tab 2 for how this choice also affects automatic peak finding. **This setting is per file**: select a row in the file table (Tab 1) to see and edit that dataset's own radiation — with more than one row selected, a change here applies to all of them at once. Every dataset then converts its own d-spacing/2θ/1Q with its own wavelength everywhere this matters (plotting, peak detection, RIR, TOPAS export, search-match, microstructure).
- **λ (Å)** — wavelength, 0.01–10.0 Å. Editable only when Radiation is "User Defined". Changing it recomputes every d-spacing/1/Q value for the selected dataset(s).
- **X-Axis Mode** — plot the pattern against **2θ**, **d-spacing**, or **1/Q**.

---

## Tab 2 — Analysis Tools

![Tab 2, with a SNIP background applied and peaks located.][image-2]

Signal treatment, background subtraction, and peak detection — everything you do before search-match.

### 1. Signal Treatment

- **Window / Poly** + **Apply Savitzky-Golay Smoothing** — smooths every visible dataset with a Savitzky–Golay filter. Window must be odd and larger than the polynomial order.
- **Kα2/Kα1 Ratio** + **Strip Kα2 (Rachinger Method)** — removes the Kα2 contribution using the Rachinger method, producing a pure-Kα1 intensity profile. Only works for the four named radiations (Cu/Mo/Co/Ag); this becomes the new baseline for further processing. Near strong, narrow peaks you may notice a small non-monotonic "shoulder" immediately after the peak on the high-angle side — this is a known characteristic of the classical point-by-point Rachinger method (present in any software using it), not an error in this implementation; it does not meaningfully affect peak position, and a correct fix would require full Kα1/Kα2 doublet profile fitting rather than this subtraction method. Use **Restore Original Raw Data** if you want to undo stripping and try a different ratio. This is complementary to, not replaced by, the Kα weighted-average radiation option in Tab 1: the weighted average only adjusts the wavelength used for angle/d-spacing conversion and peak search so Kα2 isn't mistaken for a separate peak — it does not change the shape of the recorded profile. If you need an undistorted peak profile (e.g. for FWHM-based crystallite size/strain analysis or peak fitting in Tab 5), strip Kα2 instead of, or in addition to, using the weighted average.
- **Zero-Shift (2θ, °)** + **Apply Zero-Shift Correction** — corrects a constant diffractometer zero-point error or sample-displacement error by shifting the entire 2θ axis (data, background anchors, peaks, and fits) of every visible dataset by the entered amount, in degrees 2θ. A positive value shifts peaks to lower angle (subtracts the offset); a negative value shifts them to higher angle. Determine the correction by comparing an observed peak's position against its known/certified value (e.g. a NIST or internal standard) and entering the difference. Included in **Restore Original Raw Data**.
- **Crop Data (2θ) Min/Max** + **Crop Data Range** — permanently trims all datasets (and any peaks/fits/background points outside the range) to the given 2θ window.
- **Restore Original Raw Data** — reverts visible datasets to exactly what was loaded from disk, discarding smoothing/stripping/cropping and clearing background points.

### 2. Background Subtraction

- **SNIP Window** + **Apply SNIP Background** — automatically estimates a background curve using the SNIP (Statistics-sensitive Non-linear Iterative Peak-clipping) algorithm of Ryan *et al.* (1988, *Nucl. Instrum. Methods Phys. Res. B* **34**, 396–402), switches the fit method to Cubic Spline, and turns on "Apply Subtraction to Plot".

  SNIP works by repeatedly replacing each point with the lower of itself and the average of two points an equal distance to either side, over windows that widen with each iteration. Narrow features — Bragg peaks — cannot survive that comparison and are progressively clipped away, while broad features — the background and any amorphous halo — are left standing, so what remains after the last iteration is an estimate of the background alone. **SNIP Window** sets how many iterations run, which is what decides the narrowest feature treated as background: too few iterations leave peak tails in the background (under-subtraction), too many begin clipping genuinely broad features such as an amorphous halo, subtracting away signal you may want to keep. Values around 20–40 suit typical laboratory scans; increase it for patterns with unusually broad peaks. The estimate is smoothed and then used exactly like a manually fitted background, so you can always inspect the resulting curve on the plot before relying on it.
- **Fit Method** — Cubic Spline, Polynomial, or Linear Spline, used to turn your background anchor points into a continuous curve.
- **Poly Degree** — degree of the polynomial fit (only used when Fit Method is Polynomial).
- **Auto BG Anchors** — places one background point per \~20 windows across the spectrum, at each window's local minimum.
- **Clear All BG Anchors** — removes every background point and turns off subtraction.
- **Manual BG Edit (OFF/ON)** — while ON, click the plot to add/drag a background point, right-click to remove one. Turns off Manual Peak Edit and Interactive Peak Fitting while active.
- **Apply Subtraction to Plot** — switches the displayed pattern between raw and background-subtracted. This also affects peak finding, RIR intensities, and what gets exported to TOPAS.
- **Calculate Crystallinity (%)** — integrates total area vs. background area for each visible dataset that already has a fitted background, and reports the percentage.

### 3. Peak Detection

- **Sensitivity** — the prominence threshold used to auto-detect peaks; lowering it finds more (weaker) peaks. Type an exact value, or drag the slider next to it for a fast visual scan — the slider covers the same 0.1–10000 range on a logarithmic scale (so both very fine and very coarse thresholds stay easy to reach) and updates the detected peaks live as you drag.
- **Range (2θ) Min/Max** — restricts automatic peak search to this window. Loading files sets it to the measured span, so it starts out covering everything you have; appending further files only ever widens it, leaving a window you narrowed on purpose alone. Earlier versions defaulted the upper bound to a fixed 100°, which silently discarded the high-angle end of an ordinary scan: on the Al₂O₃/TiO₂/NaCl example measured to 131.5°, detection found 44 peaks below 100° and never looked above, so 11 real reflections were unavailable to search-match, to the Williamson-Hall fit — where high-angle reflections carry most of the strain information — and to the RIR intensities.

  Worth knowing what including them does to the match scores: they come down. Those 11 reflections are genuine but weak, between 0.4% and 1.9% of the strongest peak, and every candidate is now judged against 55 experimental peaks instead of 44, so each phase of a three-phase mixture accounts for a smaller share of the pattern. On the example the three phases stay at the top of the list while corundum falls from 55.0% to 47.8% and halite from 47.7% to 39.7%. The scores are not comparable between the two ranges, and a lower score here does not mean a worse identification.
- **Show on Plot: Crosses (x) / Values (2θ)** — toggle the peak markers and their numeric 2θ labels independently.
- **Skip Kβ satellites** — on by default. A Kβ filter or monochromator suppresses the tube's Kβ line rather than removing it, so a residue of a few tenths of a percent still diffracts and places a satellite of every strong reflection at *lower* angle (Kβ is the shorter wavelength). Those satellites belong to no phase, so they are reported as unexplained for ever and make a single-phase pattern look like a mixture. A peak is skipped only if it lies within 0.10° of a predicted Kβ position **and** is no more than 20% of its parent's height, so a genuine reflection of comparable strength that happens to fall there is kept; 20% is generous against the few tenths of a percent a working filter leaves. As with the Kα2 filter, this affects automatic detection only — you can still add such a peak by hand. Measured on the CPD Y₂O₃ round-robin pattern: three satellites were skipped out of 77 detected peaks, at 26.34°, 43.63° and 51.67°, and the remaining 74 are then all explained by the single confirmed Y₂O₃ phase. The Al₂O₃/TiO₂/NaCl mixture is unaffected — nothing was skipped and the candidate ranking is identical.
- **Find Peaks Automatically** — runs peak detection (on background-subtracted data if that option is active) within the given range, for all visible datasets. If Tab 1's Radiation is set to a Kα **weighted average**, automatically-detected peaks that fall within 0.10° 2θ of a predicted Kα2 echo of a stronger, already-accepted peak are filtered out, so unstripped Kα2 shoulders aren't picked up as separate reflections. This filter only applies to automatic detection — you can still add such a peak manually if you believe it's real.
- **Clear All Peaks** — removes every detected/manual peak.
- **Manual Peak Edit (OFF/ON)** — while ON, a crosshair (vertical + horizontal guide line) follows the mouse, snapped to the nearest actual data point on whichever visible curve is closest to the cursor — so the crosshair's intersection always shows exactly where a peak marker would land. Click to snap a peak marker onto that point, right-click to remove the nearest one. Mutually exclusive with BG edit and Peak Fitting mode.

---

## Tab 3 — Phase ID & Quant

The core of XRD Pro: turning peaks into identified phases, managing your reference database, and semi-quantitative analysis.

### 1. Extracted Peaks

- **Extract Peaks** — pulls the confirmed peaks of the dataset selected under "Target Dataset" (Search-Match Controls, below) into the table (2θ, d-spacing, intensity, relative intensity %). Rows shaded grey are already explained by a phase confirmed for this dataset and are excluded from the next Run Search — see "Run Search (All Peaks)" below.
- The banner underneath shows whether peaks are ready for search-match.
- **Confirm extracted peaks for Search-Match** — an informational confirmation only; it does not change any data.

  *Which peaks count as explained.* A confirmed phase is judged against its **complete** calculated reflection list, not against the pattern stored in the reference database. The stored pattern deliberately drops reflections below 1.5% of the strongest and keeps at most 200, which keeps a half-million-entry database workable and costs search-match nothing, since scoring rests on the strong lines — but a real measurement resolves reflections far weaker than that, and judging coverage against the truncated list reports a phase's own weak reflections as belonging to something else. Measured on the CPD Y₂O₃ round-robin pattern, a single-phase specimen: of 77 detected peaks, 58 were explained against the stored pattern and 76 against the complete list, and 17 of the 19 that had been left over sit within 0.1° of a genuine Y₂O₃ reflection of 0.19% to 1.70% calculated intensity. The full list is computed from the entry's structure when you confirm it, which is also where the hkl labels on the tick marks come from, so it costs nothing extra; confirmation reports its verdict once that finishes, a moment after the click. An entry whose structure cannot be read falls back to the stored pattern.

### 2. Database Lookup — by formula, mineral name or composition

![Database Lookup: a composition query, with each entry's space group and cell, and the details panel for the selected row.][image-3]

*Searching `Cs, Sn, Cl` with **\# Elements** 3 returns the seven true ternaries, and the two CsSnCl₃ polymorphs — monoclinic P2₁/n and cubic Pm-3m — are told apart in the list itself.*

A fast, simple lookup separate from full search-match — useful when you already know roughly what you're looking for.

- **Search Phase** (text) — finds entries across all loaded databases (up to 100 results), in either of two ways depending on what you type. Press Enter or use **Search Database** to run it.
  - **A formula or mineral name**, matched literally against both fields: `TiO2`, `Rutile`, `Al2O3`.
  - **A composition**, written from element symbols with boolean operators. This is a genuine compositional search, not a text match — the formula is decomposed into real element symbols, so `Cs` does not spuriously match the "CS" in `HgCSNCl` the way a substring search does. On a 527,000-entry COD database, `Cs, Sn, Cl` returns 16 entries where a substring search returns 41, the extra 25 being organics that merely contain the letter pairs.

	(tbl)

	Exclusions are applied after the entries are retrieved rather than in the database query, because the coarse text prefilter over-matches and a negated text filter would discard entries the exact test would have kept.
- **\# Elements** — require exactly this many distinct elements in total, or **Any** for no restriction. This is what separates "contains Cs, Sn and Cl" from "is a caesium tin chloride and nothing else": `Cs, Sn, Cl` alone returns 16 entries; with **3** it returns the 7 true ternaries (CsSnCl₃, Cs₂SnCl₆, CsSn₂Cl₅), and with **5** the single CsBa₂SnS₄Cl.
- **Search Database** — runs the lookup, filling the results table with **Formula**, **Name**, **Space group**, **Cell a, b, c** and **COD ID**. The space group and cell are read from each entry's stored CIF, so the polymorphs can be told apart in the list itself — searching `Cs, Sn, Cl` with **\# Elements** 3 shows at a glance that CsSnCl₃ is deposited both as monoclinic *P2₁/n* (a = 16.10, b = 7.425, c = 5.748 Å, β = 93.2°) and as cubic *Pm-3m* (a = 5.504 Å).
- Selecting a row previews that entry's calculated pattern on the plot and fills the **details panel** beneath the table: formula, mineral name, COD ID, space group, the full cell with all three angles, the cell volume, and how many reflections the calculated pattern holds over what d range. An entry stored without a CIF says so rather than showing blanks — its pattern is still usable.
- **Add Selected to Confirmed** adds the selected entry directly as a confirmed phase, bypassing search-match scoring. Use it when you already know what a phase is and only want its tick marks on the plot.
- Selecting a result row overlays its reference stick pattern (purple lines) on the plot.
- **Add Selected to Confirmed** — adds the selected phase straight to Confirmed Phases, bypassing search-match scoring.



### 3. Search-Match Controls

![Search-match controls and the ranked candidate list.][image-4]

*The three real phases take the top three places. The **Cell** column of the results table shows how far each candidate's unit cell had to be scaled to fit.*

- **Run Search (All Peaks)** — compares the target dataset's extracted peaks against every loaded database within the 2θ tolerance, honoring the include/exclude element filters, and fills the Possible Matches table with scored candidates. Runs in the background; the button shows live progress. If one or more phases are already confirmed for this dataset, the search automatically narrows to only the peaks those phases don't already explain — this is what lets you identify a mineral mixture one phase at a time (find the best match → confirm it → search again for the next phase from what's left), the same iterative approach used by dedicated multi-phase search-match tools. The Extracted Peaks table (below) greys out any peak already explained by a confirmed phase, so you can see at a glance what's left to identify; clearing a confirmed phase makes its peaks searchable again.

  The first search against a database that has no **search index** offers to build one (about a minute per 500,000 patterns, done once and stored inside the database file). The index records each reference pattern's strongest lines by d-spacing, so a search only loads and scores the entries that actually share lines with your data instead of reading every pattern in the database — the same idea as the classic Hanawalt/Fink search indexes used by established search-match software. On a 525,000-entry database this takes a full search from about 92 s to 2.6 s, with identical results. Declining is safe: the search still runs, just without the speedup. Because the index is keyed on d-spacing (which does not depend on wavelength), one index serves searches run with any radiation, and entries added later by Incremental Update are indexed as they arrive.
- **Target Dataset** — which loaded dataset's peaks to search with. It follows what you are working on: whenever exactly one dataset is left visible in the Tab 1 file table — the usual way to isolate one scan of a series — the target switches to it. Peak detection in the Analysis tab acts on the **visible** datasets, so without that link it was possible to detect peaks on the sixth scan of a series while this box still named the first, and Extract Peaks would then report no peaks at all. If the target has none but another dataset does, XRD Pro switches to it when there is only one candidate, and otherwise names the datasets that do have peaks instead of sending you back to the Analysis tab.
- **2θ Tolerance (°)** — matching window, default 0.10°.
- **Max cell scaling (%)** — how far the search may uniformly scale a reference entry's unit cell before comparing it, default 1.5%. A database entry is a structure solved at one particular temperature and composition; the same phase measured hotter, colder, or with a little substitution has a cell scaled by a fraction of a percent, and because that shifts every line by an amount growing as tan θ, no fixed 2θ window can absorb it. The search refines one scale factor per candidate against all of its lines and reports the result in the **Cell** column, as the deviation from that entry's published cell. Judge a hit partly by that number: a phase found at its tabulated cell is stronger evidence than one found only after a large stretch, and a value sitting at the allowed maximum means the limit, not your data, chose the answer — raise the setting and see whether it converges. Setting it to 0 matches strictly at each entry's published cell.

  Worked example: a cubic CsSnCl₃ perovskite measured at 400 K refines to a = 5.594 Å, while the nearest COD entry sits about 1.07% lower. With scaling off, the search returns *no hits at all*; at the 1.5% default it returns the correct phase with the cell column reading +1.07%. In a well-behaved room-temperature mixture the same setting changes very little — an Al₂O₃/TiO₂/NaCl mixture needs only +0.04 to +0.07%, the three phases agreeing in sign and magnitude because what they are absorbing is a small shared instrumental offset rather than anything about the phases themselves.

  **This setting now decides which entries are even considered, not only how they are scored.** Candidate retrieval and the shortlisting step run before the scale refinement, so both have to allow for a scaling they do not yet know; judging every entry at its published cell instead would discard an entry needing a real stretch before the refinement that exists to absorb it could ever run. Measured on the Al₂O₃/TiO₂/NaCl mixture with its measured positions rescaled to emulate a specimen-to-reference cell mismatch, the allowance left at the default: judged at the published cell, a 1% mismatch loses corundum and rutile entirely from the results at any allowance, and both are found once retrieval and shortlisting allow for the scaling. That reach costs something, because more entries then genuinely qualify: for this mixture, with accurate cells, the candidate list roughly doubles. Run end to end on the Al₂O₃/TiO₂/NaCl example at the default settings, the top of the list reads corundum, rutile, TiVO₄, halite — the three phases present, with one rutile-structured interloper that fits after a +0.38% stretch sitting between them, where before halite came third and nothing separated them. The search itself got faster rather than slower, from about 9.7 s to 2.0 s on the 529,000-entry database, because the same work uncovered a scan of every row looking for entries stored without a computed pattern that ran on every search and, on a fully built database where no such entry exists, could only ever return nothing. Set it to what your specimen actually needs rather than leaving it generous — 0 for a routine room-temperature measurement against room-temperature references, the default for ordinary work, higher only when you know the sample is far from the reference conditions, as in a heating series or a solid solution.
- **Include / Exclude Elements** — element symbols to require or forbid in candidate phases. The elements you require also steer which entries the search index shortlists, rather than merely filtering the shortlist afterwards, so naming them makes a search more likely to find a minor phase instead of less.

  The Include box reads the same boolean syntax as the database lookup above, and a hint under the two boxes says so: **comma is and** (`Ti, O` requires both), **`|` is or** (`Al|Zn|Ca` accepts a phase containing any of the three, which is what a mixture whose phases share no element needs), **minus is not** (`Ti, O, -Fe`). The words `and`, `or` and `not` work in place of the symbols. Earlier versions split this box on commas alone, so an alternation arrived as one nonsense token and the search returned no candidates at all with nothing to explain why.

  Worth reaching for on a mixture where a minor phase will not surface. On the CPD-1e three-phase standard (Al₂O₃, ZnO, CaF₂), an unfiltered search put fluorite tenth, behind seven cubic phases that fit its few reflections once the cell was allowed to scale; `Al|Zn|Ca` moves it to fourth with the other two first and second, and `Ca, F` alone returns fluorite first with every listed candidate a CaF₂ entry.

**Database controls** (in the order you'll normally use them):

- **Incremental Update from COD** — the main way to build and grow your local reference database. If nothing is loaded yet, offers to create a new empty database first. Opens an **Update Options** dialog showing your last sync's informational summary (so you can see it's resuming, not starting over) plus:
  - **Entry limit** (0 = unlimited) — how many new/retry entries to process this run.
  - **Batch size** — how many entries are grouped per download/compile cycle.
  - **Parallel workers** — how many entries to process concurrently (caps out around your CPU's core count).

  Each run compares the complete, current list of COD entries against everything already in your database, so nothing new is ever missed regardless of where COD assigns its ID. On a machine with `rsync` available (macOS and Linux; not typically present on Windows), that list comes from a full listing of COD's own file tree -- confirmed directly to cover COD's collection far more completely than the plain web-search query used as a fallback where `rsync` isn't available. This can run for hours unattended. It is safe to stop (**Abort**) and resume later — progress is recorded, and entries that fail to download or compile are automatically retried on the next run (up to 5 attempts each).

  **Why your entry count stays below COD's published total.** After 5 failed attempts an entry is set aside permanently and no longer counted as pending. Expect this to apply to several thousand entries, and it is not a defect: a substantial part of COD consists of bibliographic or cell-only records whose atom-site loop contains no coordinates at all (literally `? ? ? ?`, as in COD 1010768, ullmannite from 1940), sometimes alongside a missing cell edge or an embargo date. Without atomic coordinates there are no structure factors, so no diffraction pattern can be computed and there is nothing searchable to store. In a direct test of 25 such set-aside entries, 24 were of this kind. The completion dialog therefore reports the full balance — entries held locally, COD IDs set aside, and IDs currently published by COD — so the three numbers add up and a gap against COD's own figure is explained rather than looking like a failed sync. The same set-aside count appears after the entry count in the database panel at the top of the tab.
- **Add Database (.sq, .db)** — load one or more existing SQLite databases to search against.
- **Clear DBs** — unloads all databases.
- **Enrich Current DB with XRPD Patterns** — for entries *already* in a loaded database that don't yet have a computed diffraction pattern (e.g. imported from CIFs without one), computes and stores it. Does not fetch anything new from COD. Answering "Yes" to the "Reprocess entries even if they already have XRPD patterns" prompt recomputes every entry regardless of its current state — the main reason to do this is that every calculated pattern now covers 2θ up to 150° (raised from a 90° default that silently discarded every reflection past 90°, confirmed to matter for typical lab scans that go well beyond it), so reprocessing an existing database picks up the wider range. This is a full recompute of every entry and can take a long time on a large database; it's CPU-bound (no network fetch involved) and can be stopped and resumed like any other database operation.
- **Build DB from Local CIF Folder (CSD/ICSD)** — compiles a folder of your own `.cif` files (e.g. from a commercial database export) into a new, searchable XRD Pro database.
- **Check Sync Status** — shows total entries, last processed COD ID, and last sync date for the loaded database.
- **Reset Sync Checkpoint** — clears the informational "last processed ID / last sync date" record shown in Check Sync Status. Since every Incremental Update already compares the complete current COD list against your database, this has no effect on what gets scanned or how long it takes — it's purely a display reset.
- **Abort** — stops whatever database operation (sync, build, or enrich) is currently running. Enabled only while one is active.
- **Check for XRD Pro Updates** — checks GitHub for a newer release of the *application itself*, which is a separate thing from updating the reference database. The button shows the version you are running, and the same check runs quietly once a day at startup, staying silent unless something newer exists. If an update is available you get its release notes and can download the archive for your platform; XRD Pro never replaces itself while running — you quit, unzip, and swap the installation, which keeps a failed update from leaving you with no working install. Your databases, settings and workspace live outside the application and are untouched by an update.

### 4. Search-Match Results and Confirmed Phases

- **About XRD Pro** — the laboratory's logo and site, who wrote the program, the MIT licence it is released under, what to cite if you publish work that used it, and where to report a bug. It also prints a short diagnostic block — version, whether you are running a packaged build or the source, operating system, Python and Qt versions, and the databases loaded with their entry counts — and copies it to the clipboard with one button, because that is the part of a bug report that is tedious to assemble and useless to omit. On macOS the same dialog is under **XRD Pro → About XRD Pro** in the application menu, where a Mac user looks for it; elsewhere this button is the only route, since the program has no menu bar.
- **Possible Matches** table — every scored candidate is listed individually, with nothing hidden or pre-grouped. It has three columns, and the two numeric ones carry most of the information: **Match Score**, which combines agreement in position and in intensity of the matched lines, how much of the candidate's own intensity and of your pattern each accounts for, penalties for strong lines predicted but absent and for strong peaks left unexplained, and a correction for the matches expected by chance; and **Cell**, the uniform cell scaling refined for that candidate, d(sample) = s × d(reference), shown as (s − 1) in per cent. Hover either heading for the same explanation in the program. Read the score as a ranking device rather than a probability — a correct identification often sits in the forties — and only within one search, since extracting more peaks lowers every score. Read the Cell column beside it: several phases sharing a small offset of one sign usually means an instrumental displacement, whereas a candidate that fits only after a large adjustment is weaker evidence than its score suggests. Widen the panel — by dragging the divider between the controls and the plot — and all three columns widen with it, the name column taking most of the new space and the two numeric ones a share of it, so a long "Mineral — Formula [ID nnnnnnn]" stops being truncated without anyone touching a column divider. Narrow it and the numbers hold a floor width, staying visible instead of falling off the right edge. The dividers still work, and dragging one changes the proportions rather than replacing them with fixed widths: the ratio you set is kept, and the columns go on growing and shrinking with the panel as before. (Dragging a divider used to freeze the table's widths for the rest of the session — so the natural response to a column being too narrow to read was also what stopped it ever resizing again, with nothing on screen to say so.) The same holds for the Extracted Peaks and database-search tables above it: this tab's contents follow the divider continuously, as the other tabs do. (The panel used to stop widening at 560 px, so past that point dragging the divider only enlarged the plot and left these tables where they were.) Within the panel, Possible Matches and Confirmed Phases divide the row two to one, so the matches table is about two-thirds of the panel's width. The list has two parts: first the best-scoring entry of each distinct phase, ranked against one another, and below them the further database records of phases already listed (so the score restarts higher once at that boundary). COD holds most compounds several times over as independent redeterminations, and on a good match all of those score well together; without this split, a mixture's second and third phases are pushed far down the list behind a dozen near-identical records of the first. On a real 1:1:1 Al₂O₃/TiO₂/NaCl mixture the halite moved from 15th to 5th purely from this ordering. Established search-match packages group repeated entries for the same reason. Beyond that ordering: pattern-near-duplicates (isostructural solid solutions, or the same real compound deposited more than once in COD) all stay visible until you confirm one of them, at which point the others are removed automatically (see "Confirm Selected Phase" below) — so you always see the full picture before deciding, rather than a collapsed count. Candidates with a non-stoichiometric ("doped") formula (a fractional subscript, e.g. "Y30.4008Tm1.5992O48") are excluded from the list by default, since they otherwise tend to sit almost exactly on top of a plain, pure candidate and rarely reflect a real lab sample — unless nothing pure matched at all, in which case they're shown so you're never left with an empty list. Selecting a row overlays its reference pattern on the plot, in purple, and fetches its **structure preview**, shown just above the table: the chemical formula and space group parsed directly from the phase's CIF, its lattice parameters (a, b, c, α, β, γ), and its element list. If the database entry's stored formula doesn't match the actual atom list found in the CIF, a warning is shown — useful for catching database entries whose recorded formula doesn't correctly reflect their real composition. The preview is fetched automatically each time you select a candidate and cached for the session. Clearing the selection removes the purple overlay: it used to stay on the plot with no row highlighted to explain it, where it read as a confirmed phase rather than as a candidate you had been looking at.
- **Confirm Selected Phase** — moves the selected candidate into Confirmed Phases and removes redundant near-duplicates from the remaining results: entries sharing its exact formula or element set, and — independently of formula — any entry whose calculated pattern is nearly indistinguishable from the one just confirmed (catching isostructural analogs like Ho₂O₃ next to a confirmed Y₂O₃, which no formula-based check could recognize as related).
- **Skip/Ignore Selected Phase** — discards the selected candidate (and near-duplicates) without confirming it.
- **Confirmed Phases** list — your accepted phases for this dataset; double-click an entry to rename it. The name you give it is what appears on the plot legend, on the tick-mark labels and in the **Phase Name** column of the RIR table, including one already on screen — the row updates as you type. It is a label only: the database match behind it, the RIR arithmetic and the TOPAS export are all keyed on the phase itself and are unaffected, so shortening a long COD-derived name for a figure cannot change a result.
- **Clear Confirmed Phases** — clears just the selected entries, or everything if none are selected.
- **EXPORT TO TOPAS (.inp)** — builds a ready-to-run TOPAS-Academic refinement file (Fundamental Parameters approach) from every confirmed phase plus the current dataset. Prompts for an output folder. Every phase goes into the file — its `STR` block and the header comment alike — under the name the Confirmed Phases list shows: yours if you renamed it, otherwise the search-match name without its `[ID nnnnnnn]` tag, which identifies a database record rather than the phase. Earlier versions carried only a renamed phase's name through and gave every other one the formula the converter assembles from the CIF's atom sites, in Hill order, so a phase listed as "Y2O3" was refined as "O3Y2" in a file whose own header called it "Y2O3". Only the name is affected — the structure, cell and sites come from the CIF either way.

  **Site coordinates are written under the constraints the space group imposes.** The converter reads the CIF's own symmetry operations, finds those that map each site onto itself, and from them works out which of its coordinates are free. A coordinate symmetry pins is written as a constant; one it ties to another is written as an expression in that other; only a genuinely free one becomes a parameter, declared as `prm !name value` above the site lines. Rutile's oxygen at (x, x, 0) therefore reads `x =xO1_2; y =xO1_2; z =0;`, and refining that one parameter moves x and y together, as the P4₂/mnm symmetry requires. Written as three independent parameters, as this used to do, a refinement could walk the atom off its symmetry element. The `!` marks each parameter fixed: delete it to let that coordinate refine. Nothing is assumed from a table of Wyckoff positions, so this holds for any space group and any setting the CIF happens to use; a CIF that lists no symmetry operations falls back to treating every non-special coordinate as free.

  Each site also carries `num_posns 0`, which asks TOPAS to fill in its multiplicity and write it back into the file — what turns a refined occupancy into a stoichiometry you can read.

  **The cell is written with the freedoms its crystal system allows, and no others.** The system is taken from the symmetry the CIF states — its International Tables number first, then the crystal-system keyword, then the Hermann-Mauguin symbol — and only from the shape of the cell when the file states none of the three. This is not a distinction without a difference: the cell metric alone gets it right for about half of the COD-derived database. Measured over 75,000 entries, reading the system from the numbers rather than the symmetry released parameters the symmetry forbids in 47% of them (almost all of these monoclinic phases in the ordinary unique-b setting, written out as triclinic with all three angles free — Li₂CO₃ in *C* 1 2/*c* 1, β = 114.677°, is one), and in a further 0.3% it froze a parameter that has to refine, such as a monoclinic β deposited as exactly 90°, written out as orthorhombic. The cell decides only what the symmetry genuinely leaves open: which axis a monoclinic group is unique on, and whether a trigonal group is expressed in hexagonal or rhombohedral axes. Those two settings TOPAS's own macros do not cover — `Monoclinic()` is defined for unique *b* only — so they are written parameter by parameter instead; together they account for 0.2% of the database, everything else going through the standard macros.

  The instrument block the file carries (goniometer radius, monochromator angle, axial lengths, slit width) describes one specific diffractometer — a transmission Ge(111) instrument with a Mythen 1K detector — and the exported file now says so in a banner above it. Replace those values with your own before believing any width the refinement reports; a crystallite size refined against someone else's instrument function is not a measurement of your sample.

### 5. Semi-Quantitative Analysis (RIR)

![The RIR table filled from the phases' own crystal structures.][image-5]

*I/Ic computed from each structure — 0.994, 3.589 and 4.790 — paired with the integrated intensity of the line each value refers to. The recovered composition, 34.9 / 31.4 / 33.7 %, is within two points of the nominal 33.3 % with nothing entered by hand. Corundum reads 0.994 rather than exactly 1.000 because this COD entry reports no atomic displacement parameters; the scale itself is set by a corundum standard built into the program, so it is the same whatever database the phase was matched against, and it cancels out of the weights.*

- **Load Confirmed Phases for RIR Quant** — fills the table with one row per confirmed phase, auto-estimating each phase's experimental intensity from its strongest matching peak (default RIR = 1.00).
- **Compute RIR from Structures** — calculates each phase's I/Ic from its own deposited crystal structure and writes it into the table, together with the integrated intensity of the line the value refers to. Nothing has to be looked up, and phases with no tabulated RIR are covered like any other.

  For a Rietveld scale factor S = w/(ρV²) with ρ = m\_cell/(N\_A·V), the weight-normalised intensity of a reflection reduces to |F|²·m·LP/(V·m\_cell). The ratio of that quantity to corundum's — computed with the same wavelength, the same scattering factors and the same thermal treatment, from a corundum entry in your own database — is the RIR, with every constant cancelling. Corundum comes out at 1.000 by definition; when the confirmed corundum is a *different* COD entry from the internal reference it should still land within a few thousandths, which is a free check that the calculation is behaving.

  Two details are not optional. Thermal displacement parameters are read from each CIF (falling back to B = 0.5 Å² where the entry has none), because without any damping the calculated intensities of near-degenerate reflections can rank in the wrong order and the RIR is defined on whichever line is strongest — for corundum the two candidates differ by 1.4%, and undamped the calculation picks the 57.48° line while the measured pattern of a real corundum-bearing mixture puts 43.34° clearly strongest. And the intensity written beside each value is an **integrated** one, because that is what I/Ic is defined on: on the 1:1:1 Al₂O₃/TiO₂/NaCl mixture, pairing the computed ratios with peak *heights* puts the composition 6.2 points from the nominal 33.3%, while the integrated intensities of the very same lines land within 1.6. The gap is widest for a broadened phase — the halite there was ground by hand and carries microstrain, so the same area arrives as a lower peak.

  Measured end to end on that mixture, with nothing entered by hand: 30.9%, 35.4% and 33.8%, against 33.3% nominal. Hand-picked literature values for the same three phases gave 34.0%, 30.7% and 35.4%. Treat either as semi-quantitative — preferred orientation, microabsorption and a poor background estimate all act on the measured intensity and not on the ratio.
- **RIR table** — edit **Exp. Intensity** or **RIR Value** for any row; **Weight (Wt%)** recalculates automatically for every row so the set sums to 100%.
- **Export Microstructure Data (.csv)** — *(see Tab 5; the RIR table itself is exported as part of the full PDF report in Tab 4, not separately.)*

---

## Tab 4 — Export

Controls for how the plot looks when displayed and when exported, plus the two export actions.

**Plot Settings**
- **Y-Axis Transform** — Linear, Log10, or Square Root intensity scaling.
- **Vertical Offset** — stacks datasets vertically by this amount × their index (a waterfall look) — set to 0 to overlay them all at the same baseline.
- **Line Width / Axis Line Width** — plot line and axis border thickness.
- **X Range / Y Range** — type `min, max` and press Enter/click away to manually fix the plotted axis limits.

**Dimensions (mm)** — used only for the exported graphic, not the on-screen plot: **Width**, **Height**, **Axis Font** size, **Ticks Font** size, and **Enable Minor Ticks**.

**Legend Controls** — **Font Size**, **Font Style** (normal/bold/italic), **Legend Mode** (Auto / Inset Right / Inset Left / Top Outside / Hidden), **Anchor X/Y**, **Inset Width**, **Columns**, **Legend Frame**, and **Enable Draggable Legend** (lets you reposition the legend by dragging it on the plot).

**Phase Labels** — controls the names printed beside the confirmed-phase tick rows. Each name shares its row with that phase's own reflections, so wherever it sits some ticks may run underneath it; these settings let you decide the trade rather than living with one compromise.

- **Position X** — where the name sits horizontally, as a fraction of the plot width (0 = left edge, 1 = right edge, default 0.98). The text aligns itself away from whichever edge it is nearest, so it stays inside the plot at either extreme.
- **Opaque Background** — fills the area behind the name (default on), hiding the few ticks that fall under it. Those reflections are still reported by the hover tooltip and are unaffected in exported data. Turn it off to keep every tick visible at the cost of legibility.
- **Border** — draws a thin outline around the name in that phase's own tick colour (default off).
- **Background Color...** — the fill colour, defaulting to white to match the plot background. The button itself shows the current choice.

Note that the tick marks themselves are drawn only across the 2θ range your data actually cover. A calculated reference pattern extends to 150° 2θ, so a scan ending at, say, 131.6° would otherwise trail ticks across empty axis beyond its own data — implying reflections that were never scanned, and stretching the axis outward to make room for them.

Tick marks come from the confirmed phase's **complete** reflection list, the same one that decides which peaks count as explained, so they show every reflection the structure has rather than only the strong lines the reference database stores. This matters most with short-wavelength radiation. A stored pattern is compiled over a fixed 2θ range at a copper wavelength, which fixes its smallest d-spacing near 0.8 Å; that is about 155° for copper but only 39° for silver, so a silver measurement used to draw ticks across the first third of its range and nothing beyond. Measured on a Si NIST standard collected with silver and running to 111°: the stored entry carries 11 reflections reaching 39.4°, the structure itself gives 86 covering the whole scan, and the ticks now run to 110.4°.

The same limitation still affects the **match score**, and is not something the tick marks fix. Scoring compares against the stored pattern, so with silver radiation 18 of that standard's 29 measured peaks lay beyond any reference line, and the correct phase scored 77.9 where its complete reflection list would have given 84.2. Scoring is deliberately left on the stored pattern: the shortfall is not uniform across candidates (between +0.3 and +12.2 points on the same data), so moving scoring to the complete list changes the ranking rather than simply lifting it — on this standard it would put GaP ahead of Si by 0.04 points, the two being isostructural with cells 0.36% apart and therefore near-degenerate once cell scaling is allowed. Read a search run with short-wavelength radiation with that in mind: the identification is sound, the percentages are pessimistic.

**Export actions**
- **EXPORT GRAPHIC (600 DPI)** — saves the current main plot as PNG, PDF, or SVG at the dimensions set above.
- **GENERATE FULL PDF REPORT** — a multi-page PDF with every populated plot (Main pattern, W-H, In-Situ map, Kinetics), the RIR table, and the microstructure table, with a date/radiation header.

---

## Tab 5 — Microstructure

![Tab 5, warning that the instrumental resolution function cannot be used over most of the scan.][image-6]

*The status line reports that U tan²θ + V tanθ + W is negative between 36.0° and 125.2° 2θ for the values entered, so peaks in that range would receive no instrumental correction at all.*

Peak profile fitting and Williamson-Hall crystallite size/strain analysis.

### 1. Peak Profiling (Pseudo-Voigt)

- **Interactive Peak Fitting (OFF/ON)** — while ON, click a peak on the main plot to fit a local pseudo-Voigt profile (accounting for up to 3 nearby overlapping peaks) and add it to the fits table; right-click removes the nearest fit. Mutually exclusive with the BG/Peak edit modes from Tab 2.

  *On a pattern that still contains its Kα₂.* If the dataset's radiation is a Kα weighted average, the Kα₂/Kα₁ ratio is non-zero, and you have not run Kα₂ stripping in Tab 2, each reflection is fitted **together with its own Kα₂ companion** instead of the companion being a free peak of its own. The companion's position follows from the wavelength ratio, its intensity from the Kα₂/Kα₁ ratio, and its width and shape from its parent, so a reflection costs the same five parameters as before and the width that comes out is the reflection's own. The fitting window widens from ±1.0° to ±1.5° in this mode, because the doublet separates with angle (0.33° at 99°, 0.48° at 118°) and a narrower window clips reflections whose companion or parent falls just outside it.
  
  This matters most where it is least visible. Below about 40° the doublet is unresolved, so a single free profile is fitted across the pair and its width comes out inflated — measured on the CPD Y₂O₃ round-robin pattern, by 15% at 20.5°, 23% at 29.2° and 28% at 33.8°. Those are exactly the points with the smallest 4·sinθ, the ones that anchor the Williamson-Hall intercept and therefore the crystallite size. Above about 90° the two treatments agree to within 3%, since the pair is resolved there anyway. The clearest check is the shape of the width-versus-angle curve: fitted this way it falls smoothly to a minimum near 50° and rises again, the Caglioti form, where free profiles produce a spurious bump at low angle (0.152° at 33.8° against 0.118° at 48.6°) that no instrument function can reproduce.
- **Fits table** — one row per fitted peak (2θ, FWHM, Area, Lorentzian fraction η, Scherrer size, Phase, hkl direction, source file). **Phase** and **hkl Dir** are editable dropdowns right in the table — Phase auto-guesses from your confirmed phases, hkl Dir lets you group peaks as Isotropic, `[00l]` (c-axis), or `[hk0]` (ab-plane) for anisotropic analysis.
- **Recalculate Scherrer Size** — reapplies the current K/λ/instrumental-broadening settings to existing fits without re-fitting from scratch.
- **Clear Fits** — removes selected rows, or all of them if none are selected.

### 2. Multiphase W-H Analysis

- **Dataset** — which dataset's fitted peaks to analyze (fit peaks first, in section 1).
- **Shape Factor (K)** — the Scherrer shape constant, default 0.9.
- **Inst. IRF (U, V, W)** — Caglioti instrumental resolution parameters, used to subtract your instrument's own peak broadening before computing size/strain. The instrumental width at each angle is FWHM² = U·tan²θ + V·tanθ + W.

  The values shown by default — U = 0.003985, V = −0.002134, W = 0.002643 — were refined against a NIST Si standard measured in transmission geometry: nine reflections from 28.4° to 114.1°, observed widths 0.049° to 0.092°, reproduced with an rms of 0.0017° and positive at every angle. They are a sensible starting point, **not a property of your diffractometer**: refit them with the button below against a standard measured in your own geometry. How much that matters is easy to underestimate — four Si standards measured on the same instrument with different slit combinations give instrumental widths differing by 6–10% in the mid-angle range and by more than 25% above 120°.

  The coefficients are shown to six decimals rather than four. They are of order 10⁻³, so four decimals leave one or two significant figures; that changes the width by less than 1%, but it also means the number stored would not be the number the fit produced, which makes a refinement impossible to reproduce from what is on screen. Judge two sets of coefficients by the **curve** they produce and not by the numbers themselves: U, V and W are strongly correlated, and sets that look very different can describe nearly the same instrument.

  A status line below the boxes says whether that expression stays positive at every angle, because it is a parabola in tan θ and can dip below zero over a wide range. Where it does, the instrumental width cannot be evaluated: it is taken as zero, those peaks are not deconvoluted at all, and the crystallite size comes out too small — silently. This is not a hypothetical. A real set taken from a Rietveld refinement, U = 0.0059, V = −0.0133, W = 0.0037, is negative from 36.0° to 125.2° 2θ, which is most of a typical lab scan; on an Al₂O₃/TiO₂/NaCl pattern it left four of eight fitted peaks with no instrumental correction. The negative interval is where the failure is visible, not the whole of it: a parabola that dips below zero is too low at every angle, so the instrumental contribution is under-estimated throughout and the measured widths are left too broad. Checked against a synthetic sample of known size, the crystallite size came out 12–16% too small across very different peak distributions — including 12% too small with **no** fitted peak inside the negative interval, so restricting the fit to peaks outside it is not a way round the problem. The microstrain is affected far less in absolute terms, of order 0.005%, which matters only when the true strain is itself near zero — as it was on that mixture, where it made the reported value five times too large. The Calculate button now warns before proceeding if any fitted peak falls in such a range.
- **Fit U,V,W from a Standard...** — refines the three coefficients against a line-width standard (Si, LaB₆, CeO₂) that you have loaded as a dataset, rather than transcribing values from elsewhere. Its peaks are found and fitted automatically and the Caglioti equation is least-squared to their widths; you are shown the fitted values, the angular range and width range they came from, and the rms agreement, and nothing is applied until you accept. Use a standard measured in the **same geometry** as the sample: on the same diffractometer, a capillary-transmission Si standard and a flat-plate one gave instrumental widths of 0.067–0.163° and 0.049–0.083° respectively over comparable ranges, and choosing the wrong one biases every size and strain that follows.
- **Subtraction Model** — Lorentzian (`B_obs − B_inst`) or Gaussian (`√(B_obs² − B_inst²)`) broadening subtraction.
- **Calculate Size & Strain** — groups fitted peaks by phase and hkl direction, draws the Williamson–Hall plot with a regression line per group, and reports crystallite size (nm) and microstrain (%) per phase, **each with its uncertainty**.

  Every peak carries the standard error the profile fit produced for its width and position. Those are propagated through β = f(FWHM, instrumental) and β·cos θ, drawn as error bars, and used to weight the straight-line fit — so a badly determined peak influences the result in proportion to how well it is known, instead of equally. The horizontal bars come from the uncertainty in peak position and are normally invisible: that is the point, since a reflection's position is known far better than its width.

  Size and strain are then quoted as value ± σ, the value rounded to the error's decimal place, alongside the reduced χ² of the line. Read that χ²: a value near 1 means the points scatter as much as their error bars say they should; a large one means the Williamson–Hall straight line does not describe these data — most often because peaks from different phases have been grouped together, or because the broadening is anisotropic and needs the direction selector. Where it exceeds 1 the parameter errors are scaled by √χ²ᵣₑ𝒹, the same convention a Rietveld esd follows, so an ill-fitting line yields honestly large uncertainties rather than deceptively small ones. Below 1 they are left alone: a χ² under one says the points agree with their own error bars better than expected, which is not a licence to quote a tighter result. (Scaling in both directions reported a three-peak ZnO fit on CPD-1e as 61.99 ± 0.05 nm — a precision no powder pattern supports — because its residuals happened to fall well inside the error bars.) Hovering the results panel gives the same explanation in the program.

  **Three peaks per phase is the practical minimum.** Two reflections define a straight line exactly: there is no scatter left to estimate an uncertainty from, so size and strain come back with no ± at all, and the results say why. One reflection gives a Scherrer size and no strain.

  Peaks fitted before this existed carry no uncertainties; the fit then falls back to an unweighted one and says so in the results.

  Each fitted peak is assigned to a phase through the combo in its row of the fits table, and that assignment is what the results, the plot legend and the per-peak table are labelled by. Renaming a phase in the Confirmed Phases list (Tab 3) carries through to those combos, so the microstructure results follow the names you chose rather than the original search-match strings.
- **Export Microstructure Data (.csv)** — saves the underlying per-peak W-H table (Phase, 2θ, corrected FWHM, β·cos θ, 4·sin θ).

---

## Tab 6 — In-Situ

![Tab 6, a 16-pattern temperature series with the NaCl (200) reflection tracked across it.](img/fig09c_kinetics.png)

*An Al₂O₃/NaCl mixture measured from 200 to 500 °C. The temperature of each scan is read from its own file name, and the reflection's position (dashed) and integrated area (solid) are followed across the series — here the NaCl (200) moves from 31.431° to 30.988° 2θ, which is thermal expansion rather than any transformation.*

For series of scans collected over time or temperature (e.g. in-situ heating experiments).

**Map Controls**
- **Plot Type** — 2D Color Map, 3D Waterfall, or 3D Surface.
- **Color Map** — viridis, plasma, inferno, jet, or turbo.
- **Normalize Intensity** — scales each scan to its own maximum before mapping, so relative peak intensities are easier to compare across scans of very different absolute intensity.
- **Plot Map** — stacks every visible dataset into the chosen map type, ordered by the temperature or time read from each filename (`..._300K...`, `..._25C...`, `..._30min...`) and falling back to scan index when none is present. Scans are sorted along that axis before plotting, so a series loaded out of order still maps correctly.

**Kinetic / Thermal Extraction**
- **Target 1/2/3 (2θ)** — up to three peak positions to track across the whole series, each with its own checkbox and 2θ value. You can also just click directly on the In-Situ/3D Maps plot to fill in the next unset target.
- **Search Window (±2θ)** — how far around each target position to look when fitting/measuring per scan. This window is fixed and applied identically to every scan — it is *not* re-centered scan by scan.
- **Extract Peak Evolution** — fits (or measures) each enabled target across every visible scan and plots peak position + integrated area vs. temperature/scan index. With a single target enabled, the plot shows absolute peak position (2θ) and absolute integrated area. With two or three targets enabled at once, the plot instead shows *relative* change from the first scan — Δ2θ and % of initial area — for every target, so phases with very different 2θ positions or peak intensities remain directly comparable on the same pair of axes instead of visually colliding.
- **Analyse Transformation Kinetics** — turns the extracted areas into a quantified transformation. Run **Extract Peak Evolution** first.
- **Export Kinetics Data (.csv)** — saves the extracted position/area series (always in absolute values, regardless of how the plot displays them).

**How to follow a transformation, step by step**

1. **STOE non-ambient series load their temperatures automatically.** A STOE run writes its scans as sequentially numbered files (`name.001`, `name.002`, …) that carry no temperature of their own, with the programme stored beside them in `name.natc`. Select the numbered scan files and XRD Pro reads that programme, matches the *n*-th measured step to the *n*-th file, and appends the temperature to each label — so a repeat point (a return to the starting temperature to check reversibility, say) is placed correctly too. Nothing needs renaming. Otherwise:
1. Name each file so it carries its own temperature or time — `sample_400C.xy`, `iso_30min.xy`. That value becomes the x axis of every kinetics plot. A label with no recognisable value falls back to the scan index. Chemical formulas are safe: `K2CO3_600C` is read as 600 °C, not 2.
2. Load the whole series and click **Plot Map**. Look for a reflection whose intensity clearly grows or shrinks along the series — that is a phase appearing or disappearing, and it is what you can follow quantitatively.
3. Click that reflection on the map to copy its 2θ into the next free **Target** box, or type it in.
4. Set **Search Window** wide enough to hold the reflection at every point in the series, including wherever it shifts to, but narrow enough to exclude its neighbours.
5. **Extract Peak Evolution** fits the reflection in each scan and plots its integrated area and position.
6. **Analyse Transformation Kinetics** converts area into the transformed fraction α, normalised between the first and last scan, and reports the onset (α = 0.05), half-conversion (α = 0.50) and end (α = 0.95) points.

**When the sample has more than one transformation**

Give each transformation its own Target, and choose for each a reflection that belongs to only one phase — a reflection where two phases overlap mixes both signals and its area means nothing on its own. Each Target is then read separately: one Target follows one phase. Two phases transforming in the same temperature interval need two Targets, not one window covering both. If a phase has no unoverlapped reflection at all, follow it through search-match on the individual scans instead, which resolves phases by their whole pattern rather than by one line.

**The Avrami (JMAK) fit**

For an **isothermal** series — one labelled in time, held at constant temperature — the analysis also fits the Johnson–Mehl–Avrami–Kolmogorov model,

> α(t) = 1 − exp[−(k t)ⁿ]

which describes a transformation proceeding by nucleation and growth. Taking logarithms twice gives ln[−ln(1 − α)] = n ln t + n ln k, a straight line whose slope is **n** and whose intercept yields **k**; the fit uses only the 0.05 \< α \< 0.95 range, where the double logarithm is numerically stable and where the model is conventionally applied.

**n** carries the mechanism. It is the sum of a growth-dimensionality term (1, 2 or 3) and a nucleation term (0 when a fixed number of nuclei is present from the start, 1 when nuclei keep appearing at a constant rate). That is why n ≈ 3 and n ≈ 4 both mean three-dimensional growth and differ only in whether nucleation continues; n ≈ 2 indicates two-dimensional (plate or disc) growth, and n ≈ 1 one-dimensional growth on saturated sites. **k** is the overall rate constant, in reciprocal units of the series axis. A reported n between the integers usually means mixed geometry or nucleation that neither starts nor continues cleanly, and is reported as such rather than rounded to the nearest textbook case.

Check the R² before quoting either value. A visibly curved double-logarithmic plot means the mechanism changes partway through the transformation — the model assumes a single mechanism with randomly located nuclei — and should be reported as such rather than forced into one straight line.

For a **temperature ramp**, no Avrami fit is reported: JMAK describes isothermal transformation against time. Quote the characteristic temperatures instead. An activation energy requires the same transformation measured at several heating rates, analysed by a Kissinger or isoconversional method.

*References:* Kolmogorov (1937), *Izv. Akad. Nauk SSSR Ser. Mat.* **1**, 355; Johnson & Mehl (1939), *Trans. AIME* **135**, 416; Avrami (1939), *J. Chem. Phys.* **7**, 1103; (1940) **8**, 212; (1941) **9**, 177.

*Tip: when clicking on the In-Situ plot to set a target, click directly on the diffraction line itself (not blank space), and prefer a scan near the middle of the series rather than the first or last. Because the peak position shifts across the series (that's the whole point of tracking it) but the Search Window stays fixed, clicking mid-series minimizes how far the peak has to drift from your click point at either end — reducing the chance it drifts outside the window. Size the window to comfortably cover the total expected shift across the whole series (e.g. if you expect the peak to move \~0.3° from one end to the other, a ±0.4-0.5° window keeps it well inside at both extremes); after extracting, check that the position curve in the Kinetic Evolution plot moves smoothly with no abrupt jumps, which is the tell-tale sign the peak briefly left the window.*

---

## Tab 7 — Rigid Body Importer

![Tab 7, the TOPAS rigid body generated for acetylsalicylic acid.](img/fig10_tab7_rigid.png)

*Aspirin, C₉H₈O₄, taken from a deposited crystal structure. The Z-matrix references each atom to the one it is bonded to, so the internal coordinates are chemical: the acetyl methyl appears first with its three C–H at 0.980 Å and tetrahedral angles of 109.4–109.5°, followed by C–C at 1.485 Å and C=O at 1.199 Å.*

  A molecule drawn in a 2D sketcher is **not** usable here: every atom lies in one plane and the bond lengths are the drawing program's screen units, so the rigid body would have the wrong shape and the wrong distances. XRD Pro checks for both and says so before building anything. Export with 3D coordinates in ångströms, or take the molecule from a crystal structure.

Converts a 3D molecule file into TOPAS rigid-body syntax, for refining molecular/organic structures.

- **Load 3D Molecule (.xyz, .pdb)** — parses the file (also accepts `.mol`), builds a Z-matrix (bond distances, angles, dihedrals) plus a TOPAS `rigid`/`Translate`/`Rotate` block, and displays the generated syntax in the text box below. You can also just drag a molecule file onto the main window from anywhere.
- **Max Bond Distance Cutoff (Å)** — *currently has no effect; reserved for a future bond-detection refinement.*

---

## The Plot Panel (right side)

Four sub-tabs, each with its own standard matplotlib toolbar (pan, zoom, save, and a Home button reset to the full data range):

1. **Main XRD Pattern** — your primary diffraction plot. Mouse behavior depends on which edit mode (if any) is active:
   2. No edit mode: left-drag or middle-drag pans; scroll wheel zooms in/out around the cursor.
   3. Manual BG Edit ON (Tab 2): left-click adds/drags a background point, right-click removes one.
   4. Manual Peak Edit ON (Tab 2): left-click snaps a peak marker to the nearest point, right-click removes one.
   5. Interactive Peak Fitting ON (Tab 5): left-click fits a peak near the cursor, right-click removes the nearest fit.
2. **W-H Plot** — displays the Williamson-Hall analysis from Tab 5.
3. **In-Situ / 3D Maps** — displays the map from Tab 6; left-clicking it (outside pan/zoom mode) also feeds a 2θ value into Tab 6's next empty kinetics target.
4. **Kinetic Evolution** — displays the peak-position/area-vs-temperature plot from Tab 6.

---

## Tips

- **Database growth is incremental, not instant.** A brand-new database will start with nothing and grow as "Incremental Update from COD" runs — this is by design, so you can start using the app immediately with a small sample and let coverage grow in the background.
- **Element filters and 2θ tolerance matter a lot for search-match quality.** If you're getting too many or too few candidates, adjust the tolerance and include/exclude filters before assuming the database is missing your phase.
- **Reset Sync Checkpoint is rarely what you want.** If a sync seems stuck or incomplete, check "Check Sync Status" first — the app resumes automatically on its own.
- **A local count a few thousand below COD's published total is normal.** Those are entries COD stores without atomic coordinates, from which no diffraction pattern can be computed. The completion dialog and the database panel both report how many were set aside, so the numbers reconcile.

[image-1]:	img/fig01_overview.png
[image-2]:	img/fig02_tab2_analysis.png
[image-3]:	img/fig04_dblookup.png
[image-4]:	img/fig03_searchmatch.png
[image-5]:	img/fig05_rir.png
[image-6]:	img/fig08_tab5_micro.png