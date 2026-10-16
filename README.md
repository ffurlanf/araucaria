# XRD Pro

**Advanced Phase Identification & Microstructure Analysis for X-Ray Diffraction**

XRD Pro is a free, open-source desktop application for powder X-ray diffraction (XRPD) analysis: phase identification via search-match against the [Crystallography Open Database](https://www.crystallography.net/) (COD), semi-quantitative analysis (RIR), microstructure/kinetics tools, and direct export to [TOPAS-Academic](http://www.topas-academic.net/) `.inp` files for Rietveld refinement.

It was built as an open alternative for labs that rely on COD-backed phase search but do not have (or want to depend on) a commercial search-match package. Unlike closed tools whose COD mirror can go stale, XRD Pro syncs directly against COD's own servers, incrementally, and keeps the sync resumable and fault-tolerant so it can run unattended on a lab machine.

## Features

- **Phase ID & Search-Match** — peak extraction, background subtraction, and search-match against a local, COD-derived SQLite database, with element include/exclude filters and configurable 2θ tolerance.
- **Incremental COD sync** — downloads and compiles XRPD patterns for COD entries directly from [crystallography.net](https://www.crystallography.net/), with a resumable checkpoint (safe to stop and resume, even mid-download), automatic retry tracking for transient failures, and a mirror fallback.
- **Semi-quantitative analysis (RIR)** — reference intensity ratio quantification from confirmed phases.
- **TOPAS-Academic export** — generates a ready-to-run `.inp` file (Fundamental Parameters approach) from your confirmed phases, including axial divergence and slit-width setup.
- **Microstructure & kinetics tools**, **in-situ / 3D map view**, and **rigid-body importer** for molecular structures.
- Runs on **macOS**, **Windows**, and **Linux**; no license fees, no vendor lock-in.

See [docs/MANUAL.md](docs/MANUAL.md) for a complete description of every tab and control, and [docs/tutorials](docs/tutorials/README.md) for five worked examples that take a real measurement through to a result — phase identification, a mixture whose minor phase will not surface, crystallite size and microstrain, semi-quantitative analysis with a Rietveld handover, and an in-situ heating series. The measurements those tutorials use are included in [docs/tutorials/data](docs/tutorials/data/README.md), so every number in them can be reproduced.

## Why this exists

Several commercial search-match tools ship with a COD mirror that is only updated with new program releases. XRD Pro instead builds and maintains its own local copy of COD, synced on demand directly from the source, so phase coverage keeps growing as COD grows — you are not limited to whatever snapshot shipped with your software's release date.

## Installation

### macOS

1. Download the latest `XRD_Pro-macOS.zip` from [Releases](../../releases).
2. Unzip and drag `XRD_Pro.app` to `/Applications`.
3. On first launch, right-click the app and choose "Open" (it is not notarized by Apple, so Gatekeeper will otherwise block it).

### Windows

1. Download the latest `XRD_Pro-Windows-Setup.exe` from [Releases](../../releases) and run it (installs for the current user, no administrator rights needed), **or** download `XRD_Pro-Windows.zip`, unzip it anywhere and run `XRD_Pro.exe`. If you unzip, use a folder you can write to — the program keeps its log files next to the executable, so `C:\Program Files` is a poor choice.
2. The installer script is `installer/xrd_pro.iss` (Inno Setup); the release workflow builds it on tag pushes.
3. Windows SmartScreen may warn about an unrecognized publisher the first time — choose "More info" → "Run anyway".

> **Testing inside a Parallels Desktop VM:** a Qt window-geometry warning (`QWindowsWindow::setGeometry: Unable to set geometry ...`) and an unresponsive "Update Options" dialog have been observed specifically inside a Parallels Windows 11 VM, tied to how its virtualized display reports DPI scaling. The same build ran without issue on physical Windows hardware. If you only have a Parallels VM to test with and hit this, try it on a real machine before assuming it's a bug in the app.

### Linux

1. Download the latest `XRD_Pro-Linux.zip` from [Releases](../../releases).
2. Unzip anywhere and run `./XRD_Pro/XRD_Pro`.
3. Qt's `xcb` platform plugin needs a few X11 libraries that a minimal install may not have: `sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1` (Debian/Ubuntu; use your distro's equivalent packages otherwise).

All three builds are produced automatically by GitHub Actions (see `.github/workflows/build.yml`) from this repository's source, so you can always verify what went into them.

### Getting a database

XRD Pro needs a local, COD-derived SQLite database to search against. It is not bundled with the app itself (it is several gigabytes), so pick one of two ways to get one:

- **Start from scratch.** On first run, create an empty database from the **Phase ID & Quant** tab, then click **Incremental Update from COD**. It downloads and compiles XRPD patterns directly from COD, entry by entry. This can be left running unattended for hours; it is safe to stop and resume at any time (it checkpoints its progress), and it automatically retries entries that failed to download or compile.
- **Start from a pre-built database.** Download the current, ready-to-use database from Zenodo: **[XRD Pro — COD-derived XRPD Database (DOI: 10.5281/zenodo.22129096)](https://doi.org/10.5281/zenodo.22129096)**. That DOI always resolves to the most recent version, whose entry count, snapshot date and file name are stated on the record itself. The database is a single file; from version 2.1 it comes as one zip archive, `cod.sqlite.zip` (about 5 GB), which you unzip — a double click does it on macOS and Windows — to get `cod.sqlite` (about 18 GB, so leave that much free space). Point the app at the `.sqlite` file from the **Phase ID & Quant** tab, and optionally run **Incremental Update from COD** afterward to pick up anything deposited since the snapshot was taken.

## Building from source

Requires Python 3.11+ (developed and tested on 3.13).

```bash
git clone https://github.com/<your-username>/xrd-pro.git
cd xrd-pro
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python xrd_pro.py
```

### Building a standalone executable

```bash
python build.py
```

This produces `dist/XRD_Pro.app` (macOS), `dist/XRD_Pro/XRD_Pro.exe` (Windows), or `dist/XRD_Pro/XRD_Pro` (Linux) via PyInstaller. See the comments in `build.py` and `xrd_pro.spec` for details — in particular, build from a **clean virtual environment** matching `requirements.txt` exactly; unrelated packages installed alongside it (Jupyter, scikit-learn, etc.) get bundled into the executable and can bloat it dramatically.

None of the three platforms can be cross-compiled from another — build natively on each, or use the GitHub Actions workflow, which builds all three automatically.

## Authors and contact

XRD Pro was written by **Prof. Fabio Furlan Ferreira**, from an initial version and the original idea of **Dr. Fabiano Rafael Praxedes**.

Laboratory of Crystallography and Structural Characterization of Materials (LCCEM), Center for Natural and Human Sciences (CCNH), Federal University of ABC (UFABC), Santo André, SP, Brazil — [lccem.ufabc.edu.br](http://lccem.ufabc.edu.br/)

**Correspondence and bug reports:** Fabio Furlan Ferreira, <fabio.furlan@ufabc.edu.br>

For anything reproducible, an [issue](../../issues) is better than an e-mail: it is public, searchable, and keeps the answer where the next person with the same problem will find it. The **About XRD Pro** dialog in the program has a *Copy diagnostics* button that assembles the version, platform, Python and Qt builds and the databases loaded — paste that into the report along with what you did and what happened.

## Data sources & acknowledgments

- **[Crystallography Open Database (COD)](https://www.crystallography.net/)** — the primary structural data source, including entries mirrored from the **American Mineralogist Crystal Structure Database (AMCSD)**. COD is an open-access project; please cite it in publications that used data retrieved through this tool (see the [COD citation guidelines](https://wiki.crystallography.net/howtocite/)).
- **[pymatgen](https://pymatgen.org/)** — used to compute simulated XRPD patterns from CIF structures.
- **[gemmi](https://gemmi.readthedocs.io/)** (Marcin Wojdyr) — reads the CIFs pymatgen's own parser rejects, so those entries can be repaired instead of discarded (Wojdyr, *J. Open Source Softw.* **7**, 4200, 2022).
- **[TOPAS-Academic](http://www.topas-academic.net/)** (Alan Coelho) — the `.inp` export format targets TOPAS-Academic's Rietveld refinement engine; TOPAS itself is separate, independently licensed software and is not bundled with or required to build XRD Pro.

## License

Released under the [MIT License](LICENSE).

## Contributing

Issues and pull requests are welcome. This is a young project under active development — expect rough edges, and please include reproduction steps for any bug report.
