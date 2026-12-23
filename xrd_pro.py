"""
Araucaria X-ray Diffraction Analysis
Full version with compact BLOB storage, fast search-match, incremental COD update, and TOPAS .str support.
"""
import sys
import os
import platform
import traceback
import multiprocessing
import threading
import faulthandler


def _log_dir():
    """Directory that receives araucaria_output.log, araucaria_error.log and araucaria_crash.log.

    A frozen macOS build must never write inside its own Araucaria.app: any file
    added to the bundle after it was signed breaks the code-signature seal
    (codesign reports "a sealed resource is missing or invalid"), and a copy in
    /Applications may not even be writable for a standard user. It logs to
    ~/Library/Logs/Araucaria instead, where Console.app also lists the files.
    Windows/Linux builds keep logging next to the executable, and running from
    source keeps logging next to this script.
    """
    if not getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(__file__))
    if sys.platform != 'darwin':
        return os.path.dirname(sys.executable)
    path = os.path.join(os.path.expanduser('~'), 'Library', 'Logs', 'Araucaria')
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass  # The open() that follows fails and is handled by its caller.
    return path


# Add this at the very beginning to catch errors
def setup_error_logging():
    """Setup error logging to file.

    Skipped in multiprocessing worker processes (e.g. the Pool workers used for
    XRPD pattern compilation in DBPatternEnricherWorker and
    CODIncrementalUpdaterWorker): every spawned child re-imports this module, so
    without this guard each worker would reopen/truncate the same log files and
    steal sys.stdout/sys.stderr from the main process, racing with it and with
    every other worker.
    """
    if multiprocessing.current_process().name != 'MainProcess':
        return
    try:
        log_dir = _log_dir()
        log_file = os.path.join(log_dir, 'araucaria_error.log')

        # Redirect stderr to file
        sys.stderr = open(log_file, 'w')
        sys.stdout = open(os.path.join(log_dir, 'araucaria_output.log'), 'w')

        # A native crash (SIGSEGV/SIGABRT/SIGBUS/SIGILL/SIGFPE -- e.g. a bug
        # in a C extension like Qt/PyQt6) produces only a native macOS crash
        # report, with no Python-level line numbers in it. faulthandler
        # installs signal handlers that dump every thread's Python stack to
        # this same log file at the moment of the fault, so the next such
        # crash is actually diagnosable instead of showing only opaque
        # Qt/CoreGraphics frames.
        faulthandler.enable(file=sys.stderr, all_threads=True)

        print("Araucaria starting...")
        print(f"Python version: {sys.version}")
        print(f"Executable: {sys.executable}")
        print(f"Log directory: {log_dir}")

    except Exception as e:
        # If we can't create log files, at least try to write to a file in /tmp
        try:
            with open('/tmp/araucaria_error.log', 'w') as f:
                f.write(f"Error in setup_error_logging: {e}\n")
        except Exception:
            pass


# Call this at the very beginning
setup_error_logging()


def _keep_matplotlib_cache():
    """Give the packaged program a permanent matplotlib configuration folder.

    PyInstaller points matplotlib at a temporary one that is deleted on exit,
    so its list of system fonts -- tens of seconds to build on a machine with
    many fonts -- was rebuilt at every single launch. That precaution is meant
    for one-file builds, whose own fonts move each time; this is a one-folder
    build, and matplotlib rebuilds the list by itself if a font has gone.
    Returns True when the list still has to be built."""
    if not getattr(sys, 'frozen', False):
        return False
    if sys.platform == 'win32':
        root = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    elif sys.platform == 'darwin':
        root = os.path.join(os.path.expanduser('~'), 'Library', 'Caches')
    else:
        root = os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache')
    path = os.path.join(root, 'Araucaria', 'matplotlib')
    try:
        os.makedirs(path, exist_ok=True)
        os.environ['MPLCONFIGDIR'] = path
        return not any(n.startswith('fontlist') for n in os.listdir(path))
    except OSError:
        return True


def _show_splash(first_launch):
    """A small window while the scientific libraries load, or None.

    Without it nothing at all happens on screen for several seconds after the
    icon is clicked, and much longer the first time."""
    from PyQt6.QtCore import QRect, Qt as _Qt
    from PyQt6.QtGui import QColor as _QColor, QIcon as _QIcon, QPainter, QPixmap as _QPixmap
    from PyQt6.QtWidgets import QApplication as _QApplication, QSplashScreen
    app = _QApplication.instance() or _QApplication(sys.argv)
    width, height, icon_size, margin = 600, 190, 128, 30
    ratio = app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 1.0
    pix = _QPixmap(round(width * ratio), round(height * ratio))
    pix.setDevicePixelRatio(ratio)
    pix.fill(_QColor("#006430"))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    left = margin
    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("araucaria_icon.png", "xrd_icon.ico", "xrd_icon.icns"):
        path = os.path.join(getattr(sys, "_MEIPASS", here), name)
        icon = _QIcon(path) if os.path.exists(path) else _QIcon()
        if not icon.isNull():
            icon.paint(painter, margin, (height - icon_size) // 2, icon_size, icon_size)
            left = margin + icon_size + 26
            break
    # Sizes in pixels: a point is a third larger on Windows than on macOS, and
    # text sized in points filled the window there from edge to edge.
    painter.setPen(_QColor("white"))
    font = painter.font()
    room = width - left - margin
    flags = _Qt.AlignmentFlag.AlignLeft | _Qt.AlignmentFlag.AlignVCenter | _Qt.TextFlag.TextWordWrap
    for top, tall, size, bold, text in (
            (34, 44, 34, True, "Araucaria"),
            (76, 26, 17, False, "X-ray Diffraction Analysis"),
            (112, 46, 14, False, "Starting..." + (
                "\nThe first launch can take up to a minute."
                if first_launch else ""))):
        font.setPixelSize(size)
        font.setBold(bold)
        painter.setFont(font)
        painter.drawText(QRect(left, top, room, tall), flags, text)
    painter.end()
    splash = QSplashScreen(pix)
    splash.show()
    app.processEvents()
    # The application object must outlive this function.
    splash._app = app
    return splash


_splash = None
_first_launch = _keep_matplotlib_cache()
if (__name__ == '__main__' and multiprocessing.current_process().name == 'MainProcess'
        and not any(a.startswith('--multiprocessing') for a in sys.argv)):
    if sys.platform == 'win32':
        # Without an identity of its own Windows may file the window under the
        # host process and show that icon in the taskbar.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LCCEM.Araucaria")
        except Exception:
            pass
    try:
        _splash = _show_splash(_first_launch)
    except Exception:
        _splash = None

import heapq
import math
import re
import struct
import xml.etree.ElementTree as ET
import shutil
import subprocess
import time
import warnings
from datetime import datetime as dt
from fractions import Fraction
from collections import OrderedDict
from multiprocessing import Pool, cpu_count
from concurrent.futures import ThreadPoolExecutor, as_completed

import matplotlib.pyplot as plt
import matplotlib.transforms as transforms
from matplotlib.artist import Artist
import numpy as np
import requests
import sqlite3

import stadip_instrument
from PyQt6.QtCore import Qt, QSettings, QThread, QUrl, pyqtSignal, QTimer
from PyQt6.QtGui import QAction, QColor, QCursor, QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox,
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit,
    QProgressBar, QProgressDialog, QPushButton, QScrollArea, QSlider, QSpinBox, QSplitter,
    QStatusBar, QStyledItemDelegate, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QToolTip, QVBoxLayout, QWidget,
)

# PdfPages (matplotlib.backends.backend_pdf) is also deferred to its one call site
# (export_pdf_report): it pulls in fontTools.subset for PDF font embedding, only
# relevant when the user actually clicks "Generate Full PDF Report".
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.ticker import AutoMinorLocator

if sys.platform == "darwin":
    def _disable_matplotlib_wait_cursor():
        """Stop matplotlib setting a wait cursor while it draws, on macOS.

        Cocoa has no system cursor for Qt::WaitCursor, so Qt builds one from
        its own bitmap and hands it to AppKit, which registers it with the
        window server. On macOS 26/27 with Qt 6.11 that registration
        intermittently receives a null CGImage and the process dies inside
        CoreGraphics -- a segmentation fault, not a Python exception, so
        nothing above it can catch or report it. One such crash was captured
        in a session that had run for eight hours and was three minutes past
        a wake from sleep; the stack ran

            FigureCanvasAgg.draw
              -> NavigationToolbar2._wait_cursor_for_draw_cm
                -> canvas.set_cursor(Cursors.WAIT)
                  -> QWidget.setCursor -> -[NSCursor set] -> SIGSEGV.

        That context manager runs on every canvas draw more than a second
        after the previous one, which in normal use is most of them, so it
        is by far the most frequent way the program asks for a bitmap
        cursor. The cursor itself is decorative: it exists to hint that a
        slow draw is in progress, and the long operations that genuinely
        need a busy pointer set their own override cursor. Dropping it
        removes the exposure at no cost to the user.

        The same defence for the high-frequency mouse-move path lives in
        _set_canvas_cursor, which additionally only ever asks for shapes
        Cocoa provides itself (arrow, crosshair, closed hand).
        """
        from matplotlib.backend_tools import Cursors

        original_set_cursor = FigureCanvas.set_cursor

        def set_cursor(self, cursor):
            if cursor is Cursors.WAIT:
                return
            return original_set_cursor(self, cursor)

        FigureCanvas.set_cursor = set_cursor

    _disable_matplotlib_wait_cursor()


def set_busy_cursor():
    """Show a busy pointer for a long operation -- except on macOS.

    The same Qt 6.11 / macOS 26-27 fault that made the matplotlib wait
    cursor fatal applies to the application-wide override cursor: Qt builds
    Qt::WaitCursor from its own bitmap, and AppKit's registration of it
    intermittently receives a null CGImage and dies inside CoreGraphics. A
    session crashed exactly there on "Compute RIR from Structures", in
    QGuiApplication::setOverrideCursor, before any of the computation ran.
    Cocoa offers no system busy cursor to substitute, so on macOS nothing is
    set; the operations that call this also report progress in their own
    buttons and status line. Always pair with restore_busy_cursor(), which
    is a no-op in exactly the same cases, so the pairing stays balanced."""
    if sys.platform != "darwin":
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))


def restore_busy_cursor():
    """Undo set_busy_cursor(); does nothing where that did nothing."""
    if sys.platform != "darwin":
        QApplication.restoreOverrideCursor()
# pymatgen (XRDCalculator, Structure, Lattice) is deliberately NOT imported here.
# Its import chain alone (pulls in scipy.stats, monty, ruamel.yaml, ...) measured
# 600ms+ even with a warm disk cache, and several seconds cold -- over half of the
# app's total import time -- yet it is only actually needed by the handful of
# functions that parse a CIF into a Structure (pattern compilation, RIR, the
# complete reflection list). Those import it lazily on first use instead, so a
# normal session (open a file, view a pattern, search-match against the already
# -compiled database) never pays that cost at all.
from scipy.interpolate import CubicSpline, interp1d
from scipy.optimize import curve_fit
from scipy.signal import find_peaks, savgol_filter

__version__ = "1.0.3"

# Where the in-app update check looks for new releases. The build workflow
# attaches one zip per platform to every tagged release, named exactly as
# UPDATE_ASSET_BY_PLATFORM expects.
GITHUB_OWNER_REPO = "ffurlanf/araucaria"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_OWNER_REPO}/releases/latest"
GITHUB_RELEASES_PAGE = f"https://github.com/{GITHUB_OWNER_REPO}/releases/latest"
GITHUB_ISSUES_PAGE = f"https://github.com/{GITHUB_OWNER_REPO}/issues"
DATABASE_CONCEPT_DOI = "10.5281/zenodo.22129096"
UPDATE_ASSET_BY_PLATFORM = {
    "darwin": "Araucaria-macOS.zip",
    "win32": "Araucaria-Windows.zip",
    "linux": "Araucaria-Linux.zip",
}
WINDOWS_INSTALLER_ASSET = "Araucaria-Windows-Setup.exe"


def installed_by_setup():
    """Whether this copy was put in place by the Windows installer, which
    leaves its uninstaller beside the program."""
    return (sys.platform == "win32" and getattr(sys, "frozen", False)
            and os.path.exists(os.path.join(os.path.dirname(sys.executable), "unins000.exe")))


def update_asset_name():
    """The release file that updates this copy: the installer for a copy that
    came from it, the archive for the platform otherwise."""
    if installed_by_setup():
        return WINDOWS_INSTALLER_ASSET
    return UPDATE_ASSET_BY_PLATFORM.get(sys.platform, "")


def parse_version(text):
    """'v1.2.3' / '1.2.3-beta' -> (1, 2, 3) for ordering. Unparseable
    components sort as 0 rather than raising, so a malformed tag on the
    release feed can never break the update check."""
    core = re.split(r'[-+]', str(text).strip().lstrip('vV'), 1)[0]
    parts = []
    for chunk in core.split('.')[:3]:
        try:
            parts.append(int(chunk))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


CIF_ELEMENT_SYMBOLS = frozenset("""
    H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co
    Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb
    Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re
    Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es
    Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og D
""".split())


def implausible_atom_row(label, type_symbol, x, y, z, occ):
    """Why this CIF row cannot be an atomic site, or None if it can.

    An atom-site loop is read positionally, so anything that survives the
    loop's own delimiters arrives here looking like a site: a trailing
    comment, a stray keyword, a row with columns missing. One such row adds a
    phantom atom to the refinement, with an occupancy of one and a scattering
    power of whatever element its first letters resemble, and nothing in the
    exported file says it was ever there. Rows are therefore checked against
    what an atomic site must look like, and what fails is reported rather
    than either trusted or silently dropped.
    """
    text = f"{type_symbol}".strip() or f"{label}".strip()
    text = re.sub(r"\([^)]*\)", "", text).strip()
    symbol = re.match(r"^([A-Za-z]{1,2})", text)
    if not symbol:
        return "no element symbol"
    candidate = symbol.group(1)
    element = candidate.capitalize()
    if element not in CIF_ELEMENT_SYMBOLS:
        # A one-letter reading can still be valid: "Of" is not an element,
        # "O" is -- but only when nothing else contradicts it.
        element = candidate[0].upper()
        if element not in CIF_ELEMENT_SYMBOLS or len(candidate) > 1:
            return f"'{candidate}' is not an element"
    for name, value in (("x", x), ("y", y), ("z", z)):
        if not np.isfinite(value) or abs(value) > 2.0:
            return f"{name} = {value:g} is outside a unit cell"
    if not np.isfinite(occ) or occ <= 0.0 or occ > 1.0001:
        return f"occupancy {occ:g}"
    return None


# One CIF value. A quote opens a string only at the start of a value and
# closes it only where it is followed by whitespace, so the prime in an atom
# label such as O1' or C12'' belongs to the label. Splitting on every quote
# instead read "O1' O 0.43 0.11 0.22 1" as a single value, and the site went
# into a TOPAS export at (0, 0, 0).
_CIF_VALUE_RE = re.compile(r"""'(.*?)'(?=\s|$)|"(.*?)"(?=\s|$)|(\S+)""")


def cif_line_values(line):
    """The values on one line of a CIF, unquoted, with any comment dropped."""
    values = []
    for m in _CIF_VALUE_RE.finditer(line):
        bare = m.group(3)
        if bare is None:
            values.append(m.group(1) if m.group(1) is not None else m.group(2))
        elif bare.startswith('#'):
            break
        else:
            values.append(bare)
    return values


def _skip_text_field(lines, i):
    """Index of the line after the semicolon text field opening at line i."""
    i += 1
    while i < len(lines) and not lines[i].startswith(';'):
        i += 1
    return i + 1


def cif_loop_table(cif_txt, tag):
    """The loop of a CIF that holds `tag`, as {lower-case tag: [values]}.

    A row may wrap over several lines or share one with the next, and a
    semicolon text field is one value. A loop_ inside a text field -- COD
    entries embed whole refinement files in _shelx_res_file and
    _iucr_refine_fcf_details -- is not read as part of the CIF. Returns {}
    when no loop holds the tag.
    """
    tag = tag.lower()
    lines = cif_txt.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        if lines[i].startswith(';'):
            i = _skip_text_field(lines, i)
            continue
        if lines[i].strip().lower() != 'loop_':
            i += 1
            continue
        tags, j = [], i + 1
        while j < n:
            s = lines[j].strip()
            if s.startswith('_'):
                tags.append(s.split()[0].lower())
            elif s and not s.startswith('#'):
                break
            j += 1
        values = []
        while j < n:
            line = lines[j]
            if line.startswith(';'):
                end = _skip_text_field(lines, j)
                body = [line[1:]] + lines[j + 1:end - 1]
                values.append('\n'.join(body).strip())
                j = end
                continue
            s = line.strip()
            if s and not s.startswith('#'):
                if s.startswith('_') or s.lower().startswith(
                        ('loop_', 'data_', 'save_', 'global_', 'stop_')):
                    break
                values.extend(cif_line_values(s))
            j += 1
        if tag in tags:
            width = len(tags)
            rows = len(values) // width
            return {t: values[k:rows * width:width] for k, t in enumerate(tags)}
        i = j
    return {}


def cif_value(cif_txt, *tags):
    """The value of a CIF item outside any loop, or None.

    The value may sit on the tag's own line or on the next, quoted or as a
    text field. Given several tags, the first of them in the file that
    carries a value answers; unknown ('?') and inapplicable ('.') count as
    no value.
    """
    wanted = {t.lower() for t in tags}
    lines = cif_txt.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        if lines[i].startswith(';'):
            i = _skip_text_field(lines, i)
            continue
        parts = lines[i].strip().split(None, 1)
        if not parts or parts[0].lower() not in wanted:
            i += 1
            continue
        values = cif_line_values(parts[1]) if len(parts) > 1 else []
        if not values:
            j = i + 1
            while j < n and (not lines[j].strip() or lines[j].strip().startswith('#')):
                j += 1
            if j < n and lines[j].startswith(';'):
                end = _skip_text_field(lines, j)
                values = ['\n'.join([lines[j][1:]] + lines[j + 1:end - 1]).strip()]
            elif j < n and not lines[j].strip().startswith('_') \
                    and not lines[j].strip().lower().startswith(('loop_', 'data_')):
                values = cif_line_values(lines[j])
        # Only one value is legal here, so several mean an unquoted value
        # with spaces in it ("P 21/c"), which is read whole.
        value = ' '.join(values).strip()
        if value not in ('', '?', '.'):
            return value
        i += 1
    return None


def cif_topas_space_group(cif_txt):
    """The space group a CIF states, spelt for a TOPAS STR line, or None.

    Only what the file itself says: its Hermann-Mauguin symbol, failing that
    the group its listed operations generate, failing that the standard
    setting of its International Tables number. A symbol used to be guessed
    from the cell whenever none could be read -- Fm-3m for any cubic cell,
    P4_2/mnm for any tetragonal one, Pnma for any orthorhombic one -- and a
    symbol written on the line after its tag was not read at all, so a
    structure could reach the refinement under a symmetry it does not have.
    """
    value = cif_value(cif_txt, "_symmetry_space_group_name_H-M",
                      "_space_group_name_H-M_alt")
    if value:
        return re.sub(r"[\s_]", "", value)
    try:
        import gemmi
        xyz = []
        for tag in ("_space_group_symop_operation_xyz", "_symmetry_equiv_pos_as_xyz"):
            xyz = cif_loop_table(cif_txt, tag).get(tag, [])
            if xyz:
                break
        sg = None
        if xyz:
            try:
                sg = gemmi.find_spacegroup_by_ops(gemmi.GroupOps([gemmi.Op(s) for s in xyz]))
            except Exception:
                sg = None
        if sg is None:
            number = cif_value(cif_txt, "_space_group_IT_number", "_symmetry_Int_Tables_number")
            if number:
                sg = gemmi.find_spacegroup_by_number(int(number.split('(')[0]))
        if sg is not None:
            return re.sub(r"[\s_]", "", sg.xhm())
    except Exception:
        pass
    return None


# Blocks a CIF can carry that are measurements or refinement instructions,
# not the structure: embedded SHELX files, IUCr refinement text fields and
# looped reflection or powder-profile data. Nothing here reads them, and they
# can be 97% of a COD CIF -- the 79,138 CIFs missing from database 2.1
# averaged 1.2 MB with them and 39 KB without.
_CIF_BULK_TEXT_TAGS = ("_shelx_hkl_file", "_shelx_fab_file", "_shelx_res_file",
                       "_shelx_fcf_file", "_iucr_refine_instructions_details",
                       "_iucr_refine_fcf_details", "_iucr_refine_reflections_details")
_CIF_BULK_LOOP_PREFIXES = ("_refln_", "_refln.", "_pd_meas_", "_pd_proc_", "_pd_calc_",
                           "_diffrn_refln_")


def compact_cif(txt):
    """`txt` without the bulky blocks listed above, everything else verbatim.

    Cell, symmetry, atom sites, displacement parameters and the
    bibliographic and refinement summary items are untouched; the pattern
    compiled from a CIF, its cell summary and its structure-quality reading
    were checked identical before and after on 364 COD CIFs. Database 2.2 is
    stored this way, and entries added to it later are stored the same way.
    """
    lines = txt.splitlines(keepends=True)
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        low = line.strip().lower()
        if low.startswith(_CIF_BULK_TEXT_TAGS):
            tag_only = len(low.split(None, 1)) == 1
            i += 1
            if tag_only and i < n and lines[i].startswith(";"):
                i = _skip_text_field(lines, i)
            continue
        if low == "loop_" or low.startswith("loop_ "):
            j = i + 1
            header = []
            while j < n and lines[j].strip().startswith("_"):
                header.append(lines[j].strip().lower())
                j += 1
            if header and header[0].startswith(_CIF_BULK_LOOP_PREFIXES):
                while j < n:
                    rest = lines[j].lstrip().lower()
                    if rest.startswith(("_", "loop_", "data_", "global_")):
                        break
                    if lines[j].startswith(";"):
                        j = _skip_text_field(lines, j)
                    else:
                        j += 1
                i = j
                continue
        out.append(line)
        i += 1
    return "".join(out)


def cif_symmetry_operations(cif_txt):
    """The symmetry operations listed in a CIF, as (R, t) pairs.

    R is a 3x3 integer-valued rotation/reflection matrix and t the associated
    translation, both read from the usual "x,y,z" strings of the
    _symmetry_equiv_pos_as_xyz (or _space_group_symop_operation_xyz) loop.
    Returns an empty list when the CIF lists none, which is the caller's
    signal that nothing can be said about site symmetry.
    """
    ops = []
    in_loop = False
    for raw_line in cif_txt.splitlines():
        line = raw_line.strip()
        low = line.lower()
        if low.startswith('loop_'):
            in_loop = False
            continue
        if low.startswith('_symmetry_equiv_pos_as_xyz') or \
           low.startswith('_space_group_symop_operation_xyz'):
            in_loop = True
            continue
        if in_loop:
            if not line or line.startswith('_') or line.startswith('#'):
                in_loop = False
                continue
            # Rows may be quoted and may carry a leading sequence number.
            body = line.strip().strip("'\"")
            body = re.sub(r'^\d+\s+', '', body).strip().strip("'\"")
            parts = [p.strip() for p in body.split(',')]
            if len(parts) != 3:
                in_loop = False
                continue
            op = _parse_symop_triplet(parts)
            if op is not None:
                ops.append(op)
    return ops


def _parse_symop_triplet(parts):
    """One "x,-y,z+1/2" triplet as (R, t); None if it will not parse."""
    R = np.zeros((3, 3))
    t = np.zeros(3)
    axes = {'x': 0, 'y': 1, 'z': 2}
    for row, expr in enumerate(parts):
        s = expr.replace(' ', '').lower()
        if not s:
            return None
        # Split into signed terms without losing the sign of the first one.
        for term in re.findall(r'[+-]?[^+-]+', s):
            sign = -1.0 if term.startswith('-') else 1.0
            body = term.lstrip('+-')
            if not body:
                return None
            axis = next((a for a in axes if a in body), None)
            if axis is not None:
                coeff = body.replace(axis, '')
                if coeff in ('', '*'):
                    factor = 1.0
                elif coeff.startswith('*'):
                    factor = _symop_number(coeff[1:])
                else:
                    factor = _symop_number(coeff)
                if factor is None:
                    return None
                R[row, axes[axis]] += sign * factor
            else:
                value = _symop_number(body)
                if value is None:
                    return None
                t[row] += sign * value
    return R, t


def _symop_number(text):
    """A CIF symmetry-operation number: "1/2", "0.25", "3"."""
    text = text.strip()
    if not text:
        return None
    try:
        if '/' in text:
            num, den = text.split('/', 1)
            return float(num) / float(den)
        return float(text)
    except (ValueError, ZeroDivisionError):
        return None


def site_symmetry_constraints(ops, xyz, tol=2e-3):
    """How the space group constrains one atomic position.

    A site sitting on a symmetry element cannot move freely: in rutile the
    oxygen at (x, x, 0) has y tied to x and z pinned at zero, and refining x
    and y as two independent parameters would break the very symmetry the
    space group asserts. This works that out from the operations themselves
    rather than from a table of Wyckoff positions, so it holds for any group
    and any setting the CIF happens to use.

    The site's own symmetry group is the set of operations mapping it back
    onto itself (modulo a lattice translation). Averaging their rotation
    parts gives the projector onto the displacements that preserve the site;
    its image is the space of genuinely free directions. Reducing that basis
    picks one coordinate per free direction as the parameter, leaving every
    other coordinate either pinned to its present value or an exact affine
    function of the chosen ones.

    Returns a list of three entries, one per coordinate, each being either
        ('fixed', value)
        ('free',  value)                      -- this coordinate is a parameter
        ('tied',  offset, [(coeff, axis)...]) -- = offset + sum(coeff * axis)
    with axis indices referring to the coordinates marked 'free'.
    """
    xyz = np.asarray(xyz, dtype=float)
    if not ops:
        return [('free', float(v)) for v in xyz]

    stabiliser = []
    for R, t in ops:
        delta = (R @ xyz + t) - xyz
        if np.allclose(delta, np.round(delta), atol=tol):
            stabiliser.append(R)
    if not stabiliser:
        return [('free', float(v)) for v in xyz]

    P = np.mean(np.stack(stabiliser), axis=0)
    # Image of the projector: the directions the site may move along.
    u, s, _ = np.linalg.svd(P)
    rank = int(np.sum(s > 1e-6))
    if rank == 0:
        return [('fixed', float(v)) for v in xyz]
    B = u[:, :rank]

    # Choose, as the free parameters, actual coordinates rather than abstract
    # directions: pivot on the largest component so the choice is stable.
    pivots = []
    work = B.copy()
    for col in range(rank):
        # Largest component wins; ties go to the earliest axis, so a site at
        # (x, x, 0) comes out as x free and y tied to it, the way it is
        # always written, rather than the other way round.
        order = sorted(range(3),
                       key=lambda r: (-round(abs(work[r, col]), 6), r))
        pivot = next(r for r in order if r not in pivots)
        pivots.append(int(pivot))
        # eliminate this pivot row from the remaining columns
        for other in range(col + 1, rank):
            factor = work[pivot, other] / work[pivot, col]
            work[:, other] -= factor * work[:, col]
    Bp = B[pivots, :]
    if abs(np.linalg.det(Bp)) < 1e-9:
        return [('free', float(v)) for v in xyz]
    C = B @ np.linalg.inv(Bp)          # coordinate i = x0_i + C[i] . (p - x0_p)

    out = []
    for i in range(3):
        if i in pivots:
            out.append(('free', float(xyz[i])))
            continue
        coeffs = C[i]
        if np.allclose(coeffs, 0.0, atol=1e-6):
            out.append(('fixed', float(xyz[i])))
            continue
        terms = []
        offset = float(xyz[i])
        for k, pivot in enumerate(pivots):
            c = float(coeffs[k])
            if abs(c) < 1e-6:
                continue
            frac = Fraction(c).limit_denominator(12)
            if abs(float(frac) - c) > 1e-4:
                # Not a clean symmetry relation; leave the coordinate free
                # rather than writing an approximation into a refinement.
                return [('free', float(v)) for v in xyz]
            terms.append((frac, pivot))
            offset -= float(frac) * float(xyz[pivot])
        out.append(('tied', offset, terms))
    return out


# Space-group number ranges of the seven crystal systems (International
# Tables for Crystallography A).
_CRYSTAL_SYSTEM_RANGES = (
    (1, 2, "triclinic"),
    (3, 15, "monoclinic"),
    (16, 74, "orthorhombic"),
    (75, 142, "tetragonal"),
    (143, 167, "trigonal"),
    (168, 194, "hexagonal"),
    (195, 230, "cubic"),
)


def cif_crystal_system(cif_txt):
    """The crystal system a CIF states, or None if it states none.

    The system decides which cell parameters a refinement may vary, and it
    is a property of the space group, not of the numbers in the cell. It
    used to be inferred here from the cell metric alone, which is wrong in
    both directions: a monoclinic phase in the ordinary b-unique setting
    (alpha = gamma = 90, beta free) was read as triclinic and every angle
    released, while a monoclinic phase whose beta happens to be 90.0 in the
    deposited file would be read as orthorhombic and its beta frozen at 90
    where it must be allowed to refine. Li2CO3 in C 1 2/c 1 (space group
    15, beta = 114.677) came out as Triclinic(...) for exactly this reason.

    A CIF normally says the answer outright, so it is asked first and the
    metric is used only for what the symmetry genuinely leaves open (which
    axis is unique, which axes a trigonal group is expressed in). In order
    of authority: the International Tables number, the crystal-system
    keyword, then the Hermann-Mauguin symbol. Returns one of the seven
    system names in lower case, or None when the CIF carries none of them
    and the caller must fall back to the metric."""
    names = {n for _, _, n in _CRYSTAL_SYSTEM_RANGES}
    from_number = from_keyword = from_legacy = None
    for line in cif_txt.split('\n'):
        stripped = line.strip()
        low = stripped.lower()
        parts = stripped.split()
        if len(parts) < 2:
            continue
        if low.startswith("_space_group_it_number") or \
                low.startswith("_symmetry_int_tables_number"):
            if from_number is None:
                try:
                    n = int(parts[1].split('(')[0])
                except ValueError:
                    continue
                for lo, hi, name in _CRYSTAL_SYSTEM_RANGES:
                    if lo <= n <= hi:
                        from_number = name
                        break
            continue
        target = None
        if low.startswith("_space_group_crystal_system"):
            target = "keyword"
        elif low.startswith("_symmetry_cell_setting"):
            target = "legacy"
        if target is None:
            continue
        value = parts[1].strip("'\"").lower()
        value = "trigonal" if value == "rhombohedral" else value
        if value not in names:
            continue
        if target == "keyword" and from_keyword is None:
            from_keyword = value
        elif target == "legacy" and from_legacy is None:
            from_legacy = value
    # Strict priority, never file order: these three disagree in real
    # records. COD 1514601 is P -1, number 2, _space_group_crystal_system
    # triclinic -- and carries a stale _symmetry_cell_setting of monoclinic,
    # a tag deprecated precisely because it was so often left wrong.
    return (from_number or from_keyword or from_legacy or
            _crystal_system_from_hm_symbol(cif_txt))


def _hm_direction_blocks(symbol):
    """A Hermann-Mauguin symbol split into its symmetry-direction blocks.

    A symbol names the lattice type and then one block per symmetry
    direction: 'P m -3 m' is m, -3, m and 'C 1 2/c 1' is 1, 2/c, 1, the
    ones marking directions the group leaves empty. Where the CIF keeps the
    spaces they do the splitting; where a compact form has lost them
    ('P2_1/c', 'Pnma') the blocks are scanned out character by character,
    with one rule that matters: a digit other than 1 may take a following
    digit as its screw subscript, a 1 never does -- without that, 'C12/c1'
    reads as a fictitious 1_2 axis instead of the placeholder and the axis
    that follows it."""
    symbol = symbol.split('(')[0].split(':')[0].replace('_', '').strip()
    if not symbol:
        return []
    tokens = symbol.split()
    if len(tokens) >= 2:
        return tokens[1:]
    body, blocks, i = symbol[1:], [], 0
    while i < len(body):
        ch = body[i]
        if ch == '-' and i + 1 < len(body) and body[i + 1].isdigit():
            block, i = body[i:i + 2], i + 2
        elif ch.isdigit():
            block, i = ch, i + 1
            if block != '1' and i < len(body) and body[i].isdigit():
                block, i = block + body[i], i + 1
        elif ch.isalpha():
            block, i = ch, i + 1
        else:
            i += 1
            continue
        if i < len(body) and body[i] == '/':
            block, i = block + body[i:i + 2], i + 2
        blocks.append(block)
    return blocks


def _crystal_system_from_hm_symbol(cif_txt):
    """Last resort: read the system off the Hermann-Mauguin symbol.

    The rotation orders present, and the direction each sits in, fix the
    system. The one genuinely ambiguous order is 3: in a cubic symbol it
    occupies the second direction, the body diagonal (P m -3 m, F d -3 m,
    P 2_1 3, I a -3 d), and in a trigonal one the first (P 3_1 2 1, R -3 c).
    Where no threefold, fourfold or sixfold appears at all, the count of
    occupied directions separates orthorhombic (three) from monoclinic
    (one) from triclinic (none).

    Returns None when the CIF carries no symbol, so the caller can fall
    back to the cell metric rather than act on a guess."""
    symbol = None
    for line in cif_txt.split('\n'):
        low = line.strip().lower()
        if low.startswith("_symmetry_space_group_name_h-m") or \
                low.startswith("_space_group_name_h-m_alt"):
            parts = line.strip().split(None, 1)
            if len(parts) > 1:
                symbol = parts[1].strip().strip("'\"").strip()
                if symbol:
                    break
    if not symbol:
        return None
    blocks = _hm_direction_blocks(symbol)
    if not blocks:
        return None
    orders = []
    for block in blocks:
        match = re.match(r"-?(\d)", block)
        orders.append(int(match.group(1)) if match else None)
    if 6 in orders:
        return "hexagonal"
    if 3 in orders:
        return "trigonal" if orders[0] == 3 else "cubic"
    if 4 in orders:
        return "tetragonal"
    occupied = [b for b in blocks if b.lstrip('-') != '1']
    if len(occupied) >= 3:
        return "orthorhombic"
    return "monoclinic" if occupied else "triclinic"


def topas_cell_lines(system, phase_id, a, b, c, al, be, ga):
    """The TOPAS lines that declare the unit cell, with the freedoms the
    crystal system allows and no others.

    TOPAS's own macros cover the common settings, and each one both seeds
    the refinable parameters and pins the fixed ones -- Monoclinic(), for
    instance, writes al 90 and ga 90 itself. Two settings the macros do not
    cover are written out parameter by parameter instead: monoclinic on a
    unique a or c axis (Monoclinic() is defined for unique b only, so using
    it there would silently move the obtuse angle onto the wrong axis), and
    trigonal expressed in rhombohedral axes. Which of those applies is the
    one thing the cell metric, not the space group, decides.
    """
    def line(keyword, name, value):
        return f"    {keyword} {name}{phase_id} {value:.6f}"

    if system == "cubic":
        return [f"    Cubic(lpa{phase_id} {a:.6f})"]
    if system == "tetragonal":
        return [f"    Tetragonal(lpa{phase_id} {a:.6f}, lpc{phase_id} {c:.6f})"]
    if system in ("hexagonal", "trigonal"):
        if abs(ga - 120) > 1.0 and abs(al - 90) > 1.0 and abs(al - ga) < 1.0:
            # Rhombohedral axes: a = b = c, alpha = beta = gamma != 90.
            return [line("a", "lpa", a),
                    f"    b = lpa{phase_id};", f"    c = lpa{phase_id};",
                    line("al", "lpal", al),
                    f"    be = lpal{phase_id};", f"    ga = lpal{phase_id};"]
        return [f"    Hexagonal(lpa{phase_id} {a:.6f}, lpc{phase_id} {c:.6f})"]
    if system == "orthorhombic":
        return [f"    Orthorhombic(lpa{phase_id} {a:.6f}, lpb{phase_id} {b:.6f}, "
                f"lpc{phase_id} {c:.6f})"]
    if system == "monoclinic":
        if abs(al - 90) > abs(be - 90) and abs(al - 90) > abs(ga - 90):
            return [line("a", "lpa", a), line("b", "lpb", b), line("c", "lpc", c),
                    line("al", "lpal", al), "    be 90", "    ga 90"]
        if abs(ga - 90) > abs(be - 90) and abs(ga - 90) > abs(al - 90):
            return [line("a", "lpa", a), line("b", "lpb", b), line("c", "lpc", c),
                    "    al 90", "    be 90", line("ga", "lpga", ga)]
        # Unique b, including the case of a deposited beta of exactly 90:
        # the angle is still free to refine, which is the whole difference
        # between this and the orthorhombic branch above.
        return [f"    Monoclinic(lpa{phase_id} {a:.6f}, lpb{phase_id} {b:.6f}, "
                f"lpc{phase_id} {c:.6f}, lpbe{phase_id} {be:.6f})"]
    return [f"    Triclinic(lpa{phase_id} {a:.6f}, lpb{phase_id} {b:.6f}, "
            f"lpc{phase_id} {c:.6f}, lpal{phase_id} {al:.6f}, "
            f"lpbe{phase_id} {be:.6f}, lpga{phase_id} {ga:.6f})"]


def crystal_system_from_metric(a, b, c, al, be, ga):
    """The crystal system suggested by the cell alone.

    Used only when the CIF states no symmetry at all. It can never be more
    than a suggestion -- a cell is consistent with its own system and with
    every lower one -- so it errs towards the lower symmetry, which costs a
    refinement some redundant parameters but never imposes a constraint the
    structure does not have."""
    eq = lambda u, v: abs(u - v) < 0.001
    right = lambda x: abs(x - 90) < 0.001
    if right(al) and right(be) and right(ga):
        if eq(a, b) and eq(b, c):
            return "cubic"
        if eq(a, b):
            return "tetragonal"
        return "orthorhombic"
    if right(al) and right(be) and abs(ga - 120) < 0.001 and eq(a, b):
        return "hexagonal"
    if eq(a, b) and eq(b, c) and eq(al, be) and eq(be, ga):
        return "trigonal"
    if sum(1 for x in (al, be, ga) if right(x)) == 2:
        return "monoclinic"
    return "triclinic"


def parse_cif_for_topas(cif_txt, phase_id=1, phase_name=None):
    """
    Convert a CIF text block into a complete TOPAS STR phase definition.
    Parses CIF text directly to extract atoms, space group, and cell parameters.

    phase_name, when given, names the phase in the STR line instead of the
    formula read from the CIF -- this is how a phase the user renamed in
    the confirmed list reaches the refinement under the name they chose.
    """
    import re

    try:
        # Parse CIF text directly
        lines = cif_txt.split('\n')

        # The space group is what the file states and nothing else (see
        # cif_topas_space_group); P1 only when it states no symmetry.
        sg = cif_topas_space_group(cif_txt) or "P1"

        # Extract cell parameters
        cell_params = {'a': 10.0, 'b': 10.0, 'c': 10.0, 'alpha': 90.0, 'beta': 90.0, 'gamma': 90.0}
        for line in lines:
            line_lower = line.lower()
            if '_cell_length_a' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['a'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass
            elif '_cell_length_b' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['b'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass
            elif '_cell_length_c' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['c'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass
            elif '_cell_angle_alpha' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['alpha'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass
            elif '_cell_angle_beta' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['beta'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass
            elif '_cell_angle_gamma' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        cell_params['gamma'] = float(parts[1].split('(')[0])
                    except Exception:
                        pass

        # Extract chemical formula - get full formula
        formula = "Phase"
        for line in lines:
            line_lower = line.lower()
            if '_chemical_formula_sum' in line_lower:
                # Get the full value
                parts = line.split()
                if len(parts) > 1:
                    formula_raw = ' '.join(parts[1:]).strip()
                    formula_raw = formula_raw.replace("'", "").replace('"', "")
                    # Clean up formula - remove spaces and fix formatting
                    formula = re.sub(r'\s+', '', formula_raw)
                    # Fix common issues
                    formula = re.sub(r'([A-Za-z])\s+(\d)', r'\1\2', formula)
                    formula = re.sub(r'(\d)\s+([A-Z])', r'\1\2', formula)
                    # If formula is like "Al2O3" keep it
                    if formula and formula != "?":
                        break
            elif '_chemical_name_mineral' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    mineral_name = ' '.join(parts[1:]).strip().replace("'", "").replace('"', "")
                    if mineral_name and mineral_name != "?":
                        formula = mineral_name.replace(" ", "")
                        break
            elif '_chemical_name_common' in line_lower:
                parts = line.split()
                if len(parts) > 1:
                    common_name = ' '.join(parts[1:]).strip().replace("'", "").replace('"', "")
                    if common_name and common_name != "?":
                        formula = common_name.replace(" ", "")
                        break

        # Clean formula for TOPAS
        formula = re.sub(r'\s+', '', formula)
        # Remove special characters but keep numbers
        formula = re.sub(r'[^a-zA-Z0-9]', '', formula)
        if not formula or formula == "Phase" or formula == "?":
            formula = f"Phase_{phase_id}"

        # Extract atoms from the atom-site loop. Rows are read as the CIF
        # grammar defines them, so a row wrapped over two lines, a primed
        # label and a quoted value all come through intact; this used to
        # go line by line and toggle on every quote character.
        atoms = []
        rejected_rows = []
        site = cif_loop_table(cif_txt, '_atom_site_fract_x')
        labels = site.get('_atom_site_label', [])
        if labels and '_atom_site_fract_y' in site and '_atom_site_fract_z' in site:
            types = site.get('_atom_site_type_symbol', labels)
            occs = site.get('_atom_site_occupancy', ['1.0'] * len(labels))
            for label, type_symbol, x, y, z, occ in zip(
                    labels, types, site['_atom_site_fract_x'],
                    site['_atom_site_fract_y'], site['_atom_site_fract_z'], occs):
                try:
                    x_val = float(x.split('(')[0])
                    y_val = float(y.split('(')[0])
                    z_val = float(z.split('(')[0])
                    # An occupancy left unknown or inapplicable is a full
                    # site, not a reason to drop the atom.
                    occ = occ.split('(')[0]
                    occ_val = float(occ) if occ not in ('', '?', '.') else 1.0
                except ValueError:
                    continue
                reason = implausible_atom_row(
                    label, type_symbol, x_val, y_val, z_val, occ_val)
                if reason:
                    rejected_rows.append(
                        f"{str(label).strip()[:20]} ({reason})")
                else:
                    atoms.append({
                        'label': str(label).strip(),
                        'type': str(type_symbol).strip(),
                        'x': x_val,
                        'y': y_val,
                        'z': z_val,
                        'occ': occ_val
                    })

        # If no atoms found, try alternative parsing
        if not atoms:
            atom_pattern = r'([A-Z][a-z0-9]*)\s+([A-Z][a-z0-9]*[+-]*[0-9]*)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)'
            matches = re.findall(atom_pattern, cif_txt)
            for match in matches:
                if len(match) >= 6:
                    label, typ, x, y, z, occ = match[:6]
                    try:
                        atoms.append({
                            'label': label,
                            'type': typ,
                            'x': float(x.split('(')[0]),
                            'y': float(y.split('(')[0]),
                            'z': float(z.split('(')[0]),
                            'occ': float(occ.split('(')[0]) if occ else 1.0
                        })
                    except Exception:
                        pass

        # Helper functions
        def is_special_position(value):
            special_values = [0.0, 0.5, 1.0]
            for denom in [2, 3, 4, 6, 8, 12]:
                for num in range(1, denom):
                    special_values.append(num / denom)
            for sp_val in special_values:
                if abs(abs(value) - sp_val) < 0.001:
                    return True
            return False

        def format_special_coord(value):
            frac_map = {
                0.0: "0", 0.125: "1/8", 0.1666666667: "1/6", 0.25: "1/4",
                0.3333333333: "1/3", 0.375: "3/8", 0.5: "1/2", 0.625: "5/8",
                0.6666666667: "2/3", 0.75: "3/4", 0.8333333333: "5/6", 0.875: "7/8", 1.0: "1"
            }
            for frac_val, frac_str in frac_map.items():
                if abs(abs(value) - frac_val) < 0.0001:
                    if value < 0:
                        return f"=-{frac_str};" if frac_str != "0" else "=0;"
                    return f"={frac_str};"
            for denom in [2, 3, 4, 5, 6, 7, 8, 9, 10, 12]:
                for num in range(1, denom):
                    frac_val = num / denom
                    if abs(abs(value) - frac_val) < 0.0001:
                        if value < 0:
                            return f"=-{num}/{denom};"
                        return f"={num}/{denom};"
            if value < 0:
                return f"={value:.6f};"
            return f"={value:.6f};"

        TWO_LETTER_ELEMENTS = {
            'He', 'Li', 'Be', 'Ne', 'Na', 'Mg', 'Al', 'Si', 'Cl', 'Ar', 'Ca', 'Sc', 'Ti',
            'Cr', 'Mn', 'Fe', 'Co', 'Ni', 'Cu', 'Zn', 'Ga', 'Ge', 'As', 'Se', 'Br', 'Kr',
            'Rb', 'Sr', 'Zr', 'Nb', 'Mo', 'Tc', 'Ru', 'Rh', 'Pd', 'Ag', 'Cd', 'In', 'Sn',
            'Sb', 'Te', 'Xe', 'Cs', 'Ba', 'La', 'Ce', 'Pr', 'Nd', 'Pm', 'Sm', 'Eu', 'Gd',
            'Tb', 'Dy', 'Ho', 'Er', 'Tm', 'Yb', 'Lu', 'Hf', 'Ta', 'Re', 'Os', 'Ir', 'Pt',
            'Au', 'Hg', 'Tl', 'Pb', 'Bi', 'Po', 'At', 'Rn', 'Fr', 'Ra', 'Ac', 'Th', 'Pa',
            'Np', 'Pu', 'Am', 'Cm', 'Bk', 'Cf', 'Es', 'Fm', 'Md', 'No', 'Lr', 'Rf', 'Db',
            'Sg', 'Bh', 'Hs', 'Mt', 'Ds', 'Rg', 'Cn', 'Nh', 'Fl', 'Mc', 'Lv', 'Ts', 'Og',
        }

        def extract_element_charge(type_symbol):
            type_symbol = type_symbol.strip()
            type_symbol = re.sub(r'\([^)]*\)', '', type_symbol)

            # Some depositors (notably several AMCSD-mirrored CIF entries) write
            # atom-site labels/type symbols in ALL CAPS, e.g. "NA1", "CL2", instead
            # of the usual Titlecase convention ("Na1", "Cl2"). The regexes below all
            # assume Titlecase (one uppercase letter followed by zero+ lowercase
            # letters), so an all-caps two-letter symbol would otherwise be truncated
            # to just its first letter (e.g. "NA1" -> element "N" instead of "Na").
            # Normalize the leading all-caps alphabetic run to proper element casing
            # first, checking against real element symbols so this doesn't misfire on
            # ordinary single-letter elements (e.g. "N1", "O1") already in that form.
            alpha_match = re.match(r'^([A-Z]{2,})(.*)$', type_symbol)
            if alpha_match:
                alpha, rest = alpha_match.group(1), alpha_match.group(2)
                two_letter = alpha[:2].capitalize()
                if two_letter in TWO_LETTER_ELEMENTS:
                    type_symbol = two_letter + alpha[2:].lower() + rest

            match = re.match(r'^([A-Z][a-z]*)([0-9]*)([+-])([0-9]*)$', type_symbol)
            if match:
                element = match.group(1)
                if match.group(2):
                    charge = f"{match.group(3)}{match.group(2)}"
                elif match.group(4):
                    charge = f"{match.group(3)}{match.group(4)}"
                else:
                    charge = f"{match.group(3)}1"
                return element, charge

            match = re.match(r'^([A-Z][a-z]*)([+-])([0-9]+)$', type_symbol)
            if match:
                element = match.group(1)
                charge = f"{match.group(2)}{match.group(3)}"
                return element, charge

            match = re.match(r'^([A-Z][a-z]*)([0-9]+)([+-])$', type_symbol)
            if match:
                element = match.group(1)
                charge = f"{match.group(3)}{match.group(2)}"
                return element, charge

            match = re.match(r'^([A-Z][a-z]*)([+-])$', type_symbol)
            if match:
                element = match.group(1)
                charge = f"{match.group(2)}1"
                return element, charge

            match = re.match(r'^([A-Z][a-z]*)', type_symbol)
            if match:
                return match.group(1), ""

            return type_symbol, ""

        # Build TOPAS output
        a = cell_params['a']
        b = cell_params['b']
        c = cell_params['c']
        al = cell_params['alpha']
        be = cell_params['beta']
        ga = cell_params['gamma']

        # The crystal system comes from the symmetry the CIF states, and
        # only from the cell metric when it states none. The cell decides
        # the setting within that system (monoclinic unique axis,
        # hexagonal versus rhombohedral axes), which is all it can decide.
        system = cif_crystal_system(cif_txt) or \
            crystal_system_from_metric(a, b, c, al, be, ga)

        # Build output lines
        lines_out = []
        sg = sg.replace(':', '')  # TOPAS rejects the CIF ":H"/":R" setting-suffix notation (e.g. "R-3c:H" must be "R-3cH")
        lines_out.append(f"STR({sg}, \"{phase_name or formula}\")")
        lines_out.extend(topas_cell_lines(system, phase_id, a, b, c, al, be, ga))

        lines_out.append("    MVW(0, 0, 0)")
        lines_out.append("")
        # TOPAS needs the "!" glued to the parameter name -- "prm ! name"
        # does not declare anything, and a macro cannot supply the glue
        # because substitution happens on whole tokens (both were tried
        # against TOPAS 8 and both fail). So each free coordinate carries
        # its own "!" and is released on its own line.
        #
        # An empty "macro ref<n> { }" used to be written here, left over
        # from the earlier scheme where the coordinates were released
        # through it. Nothing has invoked it since, and an empty macro
        # that is never called only invites the reader to work out what it
        # is for, so it is no longer written.

        sym_ops = cif_symmetry_operations(cif_txt)
        prm_lines = []

        def coordinate_fields(atom, label):
            """The x/y/z fields for one site, honouring its site symmetry.

            A coordinate the space group pins stays pinned; one it ties to
            another is written as an expression in that other; only a
            genuinely free one becomes a parameter of its own. Writing
            three independent parameters for a site at (x, x, 0), as this
            did before, lets a refinement walk out of the symmetry the
            space group asserts.
            """
            axis_names = ("x", "y", "z")
            if not sym_ops:
                # No operations in the CIF, so nothing can be asserted
                # about site symmetry: every coordinate that does not sit
                # on an obviously special value becomes a parameter of its
                # own. Same parameter form as the constrained case, so the
                # macro means one thing throughout the file.
                safe = re.sub(r"[^A-Za-z0-9]", "", label) or "site"
                fields = []
                for i, axis in enumerate(axis_names):
                    value = atom[axis]
                    if is_special_position(value):
                        fields.append(format_special_coord(value))
                    else:
                        name = f"{axis}{safe}_{phase_id}"
                        prm_lines.append(
                            f"    prm !{name} {value:.6f}")
                        fields.append(f"={name};")
                return tuple(fields)

            constraints = site_symmetry_constraints(
                sym_ops, (atom["x"], atom["y"], atom["z"]))
            safe = re.sub(r"[^A-Za-z0-9]", "", label) or "site"
            names = {}
            for i, entry in enumerate(constraints):
                if entry[0] == "free":
                    names[i] = f"{axis_names[i]}{safe}_{phase_id}"

            fields = []
            for i, entry in enumerate(constraints):
                if entry[0] == "fixed":
                    fields.append(format_special_coord(entry[1])
                                  if is_special_position(entry[1])
                                  else f"={entry[1]:.6f};")
                elif entry[0] == "free":
                    prm_lines.append(
                        f"    prm !{names[i]} {entry[1]:.6f}")
                    fields.append(f"={names[i]};")
                else:
                    _, offset, terms = entry
                    expr = ""
                    if abs(offset) > 1e-6:
                        frac = Fraction(offset).limit_denominator(12)
                        expr += (str(frac) if abs(float(frac) - offset) < 1e-6
                                 else f"{offset:.6f}")
                    for coeff, pivot in terms:
                        name = names[pivot]
                        sign = "-" if coeff < 0 else ("+" if expr else "")
                        mag = abs(coeff)
                        expr += (f"{sign}{name}" if mag == 1
                                 else f"{sign}{mag}*{name}")
                    fields.append(f"={expr};")
            return tuple(fields)

        # Add atoms (only asymmetric unit)
        if atoms:
            element_counts = {}
            unique_atoms = []
            seen_positions = {}
            site_lines = []

            for atom in atoms:
                # The species is part of the key. Different elements at
                # one position are a shared (mixed-occupancy) site -- Mg
                # and Fe on the olivine M sites, say -- and each keeps its
                # own row; keeping only the first exported the site
                # under-occupied and the phase with the wrong composition.
                #
                # The same element twice at one position is one site.
                # Usually two disorder components share that atom, each
                # listing its part of the occupancy (P1 0.474 and P1'
                # 0.526 at the centre of a disordered PF6), so the parts
                # are added, capped at a full site, which also covers a
                # file that simply repeats a row. Keeping the first part
                # alone left the atom half missing.
                pos_key = (round(atom['x'], 4), round(atom['y'], 4), round(atom['z'], 4),
                           extract_element_charge(atom['type'])[0])
                if pos_key in seen_positions:
                    first = seen_positions[pos_key]
                    first['occ'] = min(1.0, first['occ'] + atom['occ'])
                    continue
                atom = dict(atom)
                seen_positions[pos_key] = atom
                unique_atoms.append(atom)

            shared_fields = {}
            for atom in unique_atoms:
                element, charge = extract_element_charge(atom['type'])
                if not element:
                    label_match = re.match(r'^([A-Z][a-z]*)', atom['label'])
                    if label_match:
                        element = label_match.group(1)
                    else:
                        element = 'X'

                if charge:
                    type_symbol = f"{element}{charge}"
                else:
                    type_symbol = element

                if element not in element_counts:
                    element_counts[element] = 0
                element_counts[element] += 1
                label = f"{element}{element_counts[element]}"

                # Name the parameters after the site as written below, not
                # after the CIF's own label: the two need not agree, and a
                # reader matching "xO1_1" to "site O1" should not have to
                # know that.
                #
                # Species sharing a site share its coordinates: the second
                # one reuses the first one's fields, so a refinement moves
                # them together instead of pulling them apart.
                site_key = (round(atom['x'], 4), round(atom['y'], 4), round(atom['z'], 4))
                if site_key in shared_fields:
                    x_str, y_str, z_str = shared_fields[site_key]
                else:
                    x_str, y_str, z_str = coordinate_fields(atom, label)
                    shared_fields[site_key] = (x_str, y_str, z_str)

                site_lines.append(
                    f"    site {label:<8} num_posns 0  x {x_str:<14} y {y_str:<14} z {z_str:<14} occ {type_symbol} {atom['occ']:.4f} beq 1"
                )

            # Parameters first: TOPAS resolves a name only once it has been
            # declared, and the site lines below refer to these.
            if rejected_rows:
                lines_out.append(
                    "    'Rows of this CIF's atom-site loop that were not read as atoms:")
                for row in rejected_rows:
                    lines_out.append(f"    '   {row}")
            if prm_lines:
                lines_out.append(
                    "    'Free positional parameters, one per degree of freedom the")
                lines_out.append(
                    "    'space group actually leaves. Coordinates it pins are written")
                lines_out.append(
                    "    'as constants and coordinates it ties are written as expressions,")
                lines_out.append(
                    "    'so refining these cannot break the site symmetry.")
                lines_out.append(
                    "    'Delete a \"!\" to let that coordinate refine.")
                lines_out.extend(prm_lines)
                lines_out.append("")
            lines_out.extend(site_lines)
        else:
            lines_out.append("    site Atom1  num_posns 0  x 0.000000 y 0.000000 z 0.000000 occ Atom 1.0000 beq 1")
            lines_out.append("    ' WARNING: No atoms could be extracted from CIF")

        return "\n".join(lines_out)

    except Exception as exc:
        return (
            f"STR(P1, \"Phase_{phase_id}\")\n"
            f"    Cubic(lpa{phase_id} 5.000000)\n"
            "    MVW(0, 0, 0)\n"
            "\n"
            "    site Atom1  x 0.000000 y 0.000000 z 0.000000 occ Atom 1.0000 beq 1\n"
            f"    ' CIF conversion failed: {str(exc)[:100]}\n"
        )


def _parse_peak_string(s, dtype=np.float64):
    """Parse a comma-separated string of peak values (d-spacings or intensities) into a numpy array."""
    if not s:
        return np.array([], dtype=dtype)
    try:
        return np.fromstring(s, sep=',', dtype=dtype)
    except Exception:
        return np.array([], dtype=dtype)


# pymatgen's XRDCalculator.get_pattern() defaults to two_theta_range=(0, 90),
# silently discarding every reflection above 90 degrees 2theta. Every pattern
# ever compiled into this app's databases (_compile_pattern_job and
# HklLookupWorker, below) used that default, meaning no experimental peak
# past 90 degrees could ever match anything, in any database entry,
# regardless of how correct the identification otherwise was -- confirmed
# directly on a real Y2O3 pattern where the stored reference for the correct,
# highest-scoring candidate stopped dead at 89.627 degrees while the
# experimental data (like most real lab scans -- both datasets used in this
# app's own manuscript go well past 90) had genuine peaks up to 99.6 degrees.
# 150 degrees comfortably covers real lab scan ranges (150 degrees and 131.5
# degrees for the two datasets used to diagnose this) at negligible extra
# compute cost over the old 90-degree default.
PATTERN_TWO_THETA_RANGE = (0, 150)

# How many times a COD entry may fail to download/compile before the
# incremental updater stops retrying it. Entries at or above this count are
# "quarantined": they are excluded from every future run's pending list, which
# is why the local entry count can legitimately sit several thousand below
# COD's own total forever. Most of them are not recoverable -- a large share of
# COD holds bibliographic or cell-only records whose _atom_site loop is
# literally "? ? ? ?" (no atomic coordinates at all, e.g. COD 1010768,
# ullmannite from 1940), and without coordinates there are no structure factors
# and so no diffraction pattern to compute. Defined here rather than only on
# the worker so the database panel can report the same quarantine count the
# updater acts on.
SYNC_MAX_RETRY_ATTEMPTS = 5

# Bumped whenever the program learns to read a CIF it could not read before.
# Entries already given up on are then offered one more attempt each (not a
# fresh budget of five: they are thousands, and one pass is enough to find out
# whether the new reading helps).
COMPILE_RULES_VERSION = 2


def _cod_hold_until(cif_txt):
    """Release date of a COD entry published on hold, or None.

    COD publishes prepublication deposits as placeholders: cell, space group
    and authors, but the coordinates withheld ("? ? ? ?") until the date in
    _cod_hold_until_date. Such an entry cannot compile into a pattern yet,
    and may once it is released, so while the date lies ahead it must not be
    counted as a failure: COD 3000652-3000654 (held until 2027-09-14) reached
    the five-failure limit and were skipped permanently, which would have kept
    them out of the database for good. A date already past is not the same:
    COD keeps the placeholder of a deposit whose paper never appeared (3000057,
    due 2017-05-30, is still "to be published"), so the caller treats that as
    an ordinary failure."""
    if not cif_txt:
        return None
    m = re.search(r"^\s*_cod_hold_until_date\s+'?(\d{4}-\d{2}-\d{2})", cif_txt, re.M)
    return m.group(1) if m else None


def _held_id_count(conn, today=None):
    """Number of COD IDs currently on hold (see _cod_hold_until)."""
    today = today or dt.now().strftime('%Y-%m-%d')
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sync_failed WHERE reason LIKE 'on_hold:%' "
                    "AND substr(reason, 9) > ?", (today,))
        return int(cur.fetchone()[0])
    except Exception:
        return 0


def _quarantined_id_count(conn, max_attempts=SYNC_MAX_RETRY_ATTEMPTS):
    """Number of COD IDs that have exhausted their retry budget in this
    database's sync_failed table, i.e. the ones the incremental updater will
    never offer to download again. Returns 0 for databases predating the
    sync_failed table."""
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sync_failed WHERE attempts >= ?", (max_attempts,))
        return int(cur.fetchone()[0])
    except Exception:
        return 0


def _peaks_to_blob(d_str, i_str, lam):
    d_vals = _parse_peak_string(d_str, dtype=np.float32)
    i_vals = _parse_peak_string(i_str, dtype=np.float32)
    if d_vals.size != i_vals.size or d_vals.size == 0:
        return None
    mask = np.isfinite(d_vals) & np.isfinite(i_vals) & (d_vals > 0) & (i_vals > 0)
    d_vals = d_vals[mask]
    i_vals = i_vals[mask]
    if d_vals.size == 0:
        return None
    with np.errstate(invalid='ignore', divide='ignore'):
        th2_vals = np.degrees(2.0 * np.arcsin(np.clip(float(lam) / (2.0 * d_vals), -1, 1))).astype(np.float32)
    interleaved = np.empty((d_vals.size, 3), dtype=np.float32)
    interleaved[:, 0] = d_vals
    interleaved[:, 1] = i_vals
    interleaved[:, 2] = th2_vals
    return interleaved.tobytes()


def _blob_to_peak_arrays(blob):
    if blob is None:
        return None
    try:
        arr = np.frombuffer(blob, dtype=np.float32).reshape(-1, 3)
    except Exception:
        return None
    if arr.size == 0 or arr.shape[1] != 3:
        return None
    return arr[:, 0], arr[:, 1], arr[:, 2]


_SUBSCRIPT_DIGITS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def formula_with_subscripts(text):
    """A formula written the way it is written on paper: Al2O3 -> Al₂O₃.

    For display only -- the plain text stays the phase's identity, which keys
    the search results, the duplicate removal and the TOPAS export, and which
    a refinement file must carry in ASCII.

    A digit is a subscript only where a formula puts one: directly after an
    element symbol or a closing bracket, and after the decimal point of a
    fractional one. Digits anywhere else keep their size, which leaves COD
    identifiers ("[ID 9008678]"), hydrate multipliers ("·2H2O" -> "·2H₂O")
    and names like CPD-1e alone.
    """
    if not text:
        return text
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch.isdigit() and out and (out[-1].isalpha() or out[-1] in ")]}" or out[-1] in "₀₁₂₃₄₅₆₇₈₉"
                                     or (out[-1] == "." and len(out) > 1 and out[-2] in "₀₁₂₃₄₅₆₇₈₉")):
            out.append(ch.translate(_SUBSCRIPT_DIGITS))
        elif ch == "." and out and out[-1] in "₀₁₂₃₄₅₆₇₈₉" and i + 1 < len(text) and text[i + 1].isdigit():
            out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class FormulaDelegate(QStyledItemDelegate):
    """Draws a cell's formula with subscripts, leaving its text as it is.

    Only the painted string changes: the item still holds the plain name, so
    everything that reads the cell -- confirming a phase, removing duplicates,
    renaming, exporting -- goes on seeing what it always saw."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.text = formula_with_subscripts(option.text)


def _cif_declared_composition(cif_txt):
    """The cell contents the CIF itself declares, _chemical_formula_sum times
    Z, or None. Used to check a structure recovered from a CIF that the
    ordinary reader rejects: a repair that changes what the entry contains is
    worse than no entry at all, since the pattern would be searched against."""
    from pymatgen.core import Composition
    z = re.search(r"_cell_formula_units_Z\s+(\d+)", cif_txt)
    fs = re.search(r"_chemical_formula_sum\s+'?([^'\n]+)", cif_txt)
    if not fs:
        return None
    try:
        return Composition(fs.group(1).strip()) * (int(z.group(1)) if z else 1)
    except Exception:
        return None


def _compositions_agree(structure, declared, rtol=0.03):
    """Whether a structure holds what the CIF says it holds, hydrogen aside.

    Hydrogen is left out of the comparison: it scatters X-rays negligibly and
    is the part of a deposition most often omitted, idealised or given a
    partial occupancy, so requiring it to match would reject sound structures
    without protecting the pattern."""
    from pymatgen.core import Composition
    if structure is None or declared is None:
        return False
    def heavy(comp):
        d = {el: n for el, n in comp.get_el_amt_dict().items() if el not in ("H", "D")}
        return Composition(d) if d else None
    a, b = heavy(structure.composition), heavy(declared)
    if a is None or b is None:
        return structure.composition.almost_equals(declared, rtol=rtol)
    return a.almost_equals(b, rtol=rtol)


def _structure_from_repaired_cif(cif_txt):
    """(Structure, how) for a CIF pymatgen's own reader cannot read, or
    (None, why).

    Two thirds of the COD records this program gives up on do carry atomic
    coordinates; they are lost to the reader, not to the deposition. gemmi
    reads the file -- it survives loops, quoting and text fields pymatgen's
    reader does not -- and the cell is then built in three ways, because a
    deposition may list the asymmetric unit or the whole cell and says which
    only by implication: symmetry applied by gemmi, symmetry applied by
    pymatgen (which merges the duplicates a special position produces), and
    the sites exactly as deposited. Each is checked against the formula the
    CIF declares, and the first that agrees is returned. Nothing that
    disagrees is accepted: the point of the repair is to recover entries, not
    to invent them."""
    from pymatgen.core import Lattice, Structure
    import gemmi

    declared = _cif_declared_composition(cif_txt)
    if declared is None:
        return None, "no declared formula to check a repair against"
    doc = gemmi.cif.read_string(cif_txt)
    block = doc.sole_block() if len(doc) == 1 else doc[0]
    small = gemmi.make_small_structure_from_block(block)
    cell = small.cell
    if not cell or cell.a <= 0 or cell.b <= 0 or cell.c <= 0:
        return None, "no unit cell"
    latt = Lattice.from_parameters(cell.a, cell.b, cell.c, cell.alpha, cell.beta, cell.gamma)

    def build(sites):
        species, coords = [], []
        for site in sites:
            el = site.element.name
            if el in ("X", "Xx"):
                continue
            species.append("H" if el == "D" else el)
            coords.append([site.fract.x, site.fract.y, site.fract.z])
        if not species:
            return None
        try:
            return Structure(latt, species, coords)
        except Exception:
            return None

    deposited = build(small.sites)
    if deposited is None:
        return None, "no atomic sites"
    small.setup_cell_images()
    by_gemmi = build(small.get_all_unit_cell_sites())
    by_pymatgen = None
    hm = (small.spacegroup_hm or "").strip()
    if hm:
        try:
            by_pymatgen = Structure.from_spacegroup(
                hm, latt, [str(site.specie) for site in deposited],
                [site.frac_coords for site in deposited])
        except Exception:
            by_pymatgen = None
    for how, candidate in (("symmetry applied", by_gemmi),
                           ("symmetry applied by pymatgen", by_pymatgen),
                           ("sites as deposited", deposited)):
        if not _compositions_agree(candidate, declared):
            continue
        # A last sanity check on the cell itself: a structure whose density is
        # outside anything a crystal can have means the cell and the contents
        # do not belong together, whatever the formula check said.
        try:
            density = float(candidate.density)
        except Exception:
            density = 0.0
        if not (0.3 <= density <= 25.0):
            continue
        return candidate, how
    return None, "no reading agrees with the declared formula"


_SYMOP_TAG = re.compile(r"_(?:symmetry_equiv_pos_as_xyz|space_group_symop(?:\.|_)operation_xyz)\b", re.I)


def _with_rhombohedral_operators(cif_txt):
    """The CIF with its symmetry operators written out, for a trigonal R group
    that names the group and lists no operators; None for any other CIF.

    An R group has two settings, hexagonal and rhombohedral axes, with
    different operators. pymatgen's reader misses the ":H" or ":R" that tells
    them apart, and assumes hexagonal axes for a bare symbol even when the
    cell plainly is not (alpha = beta = gamma, not 90), so MgCO3 was read as
    MgCO. The setting stated by the symbol is used, otherwise the one the
    cell angles imply."""
    if _SYMOP_TAG.search(cif_txt):
        return None
    m = re.search(r"^_(?:symmetry_space_group_name_H-M|space_group_name_H-M_alt)\s+"
                  r"(?:'([^'\n]+)'|\"([^\"\n]+)\"|(\S+))", cif_txt, re.M | re.I)
    if not m:
        return None
    symbol = (m.group(1) or m.group(2) or m.group(3)).strip()
    if not symbol.upper().startswith("R"):
        return None
    base, _, setting = symbol.partition(":")
    setting = setting.strip().upper()
    if setting not in ("H", "R"):
        g = re.search(r"^_cell_angle_gamma\s+([\d.]+)", cif_txt, re.M | re.I)
        if not g:
            return None
        setting = "H" if abs(float(g.group(1)) - 120.0) < 0.5 else "R"
    import gemmi
    group = gemmi.find_spacegroup_by_name(f"{base.strip()}:{setting}")
    if group is None:
        return None
    operators = "\n".join(f"'{op.triplet()}'" for op in group.operations())
    return f"{cif_txt.rstrip()}\nloop_\n_symmetry_equiv_pos_as_xyz\n{operators}\n"


def _formula_contradicts(structure, cif_txt):
    """Whether a structure built without listed operators has proportions the
    CIF's own formula denies (hydrogen aside). Then the symmetry, or an atom
    of the deposition, is wrong, and so is any pattern computed from it."""
    from pymatgen.core import Composition
    m = re.search(r"^_chemical_formula_sum\s+(?:'([^'\n]+)'|(\S+))", cif_txt, re.M)
    if not m:
        return False
    try:
        declared = Composition((m.group(1) or m.group(2)).strip()).get_el_amt_dict()
    except Exception:
        return False
    found = structure.composition.get_el_amt_dict()
    a = {el: n for el, n in declared.items() if el not in ("H", "D")}
    b = {el: n for el, n in found.items() if el not in ("H", "D")}
    if not a or not b:
        return False
    if set(a) != set(b):
        return True
    ta, tb = sum(a.values()), sum(b.values())
    return any(abs(a[el] / ta - b[el] / tb) > 0.03 for el in a)


def structure_from_cif(cif_txt, occupancy_tolerance=1.1):
    """(Structure, how) for a COD CIF: the ordinary reader first, the repair
    of _structure_from_repaired_cif after it. (None, why) if neither works."""
    from pymatgen.core import Structure
    how = "as read"
    try:
        explicit = _with_rhombohedral_operators(cif_txt)
    except Exception:
        explicit = None
    if explicit is not None:
        cif_txt, how = explicit, "rhombohedral setting applied"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            structure = Structure.from_str(cif_txt, fmt="cif",
                                           occupancy_tolerance=occupancy_tolerance)
        if ((explicit is not None or not _SYMOP_TAG.search(cif_txt))
                and _formula_contradicts(structure, cif_txt)):
            raise ValueError("the atoms do not add up to the declared formula")
        return structure, how
    except Exception as exc:
        first_error = str(exc)[:120]
    try:
        structure, how = _structure_from_repaired_cif(cif_txt)
    except Exception as exc:
        return None, f"{first_error}; repair failed: {str(exc)[:80]}"
    if structure is None:
        return None, f"{first_error}; {how}"
    return structure, how


def _compile_pattern_job(args):
    """Compile a CIF into normalized XRPD peak strings and metadata."""
    cif_txt, wavelength = args
    try:
        if wavelength is None or wavelength == "":
            wavelength = "CuKa"

        # Fast validation: the CIF must have enough content to parse.
        if not cif_txt or len(cif_txt) < 100:
            return False, None, None, 0, None

        # Imported lazily: see the note at the top of the file for why.
        from pymatgen.analysis.diffraction.xrd import XRDCalculator

        # Parse with pymatgen. occupancy_tolerance=1.1 (default is 1.0):
        # real refined site occupancies routinely come out marginally above
        # 1.0 (e.g. 1.01-1.04) from ordinary measurement/refinement
        # uncertainty -- common for neutron/deuterium structures in
        # particular -- and pymatgen's CifParser rejects the WHOLE structure
        # outright if any single site occupancy exceeds occupancy_tolerance,
        # regardless of how small the excess is. Confirmed directly against
        # real COD entries that were failing under the default tolerance
        # (e.g. COD 1566647, ice XIII, with D-site occupancies up to 1.037)
        # and compile successfully once accepted. 1.1 still rejects genuinely
        # wrong data (grossly over-full sites), it only forgives the small
        # overshoot expected from real experimental refinement.
        s, how = structure_from_cif(cif_txt)
        if s is None:
            print(f"CIF parse error: {how}")
            return False, None, None, 0, None
        if how != "as read":
            print(f"DEBUG: CIF read after repair ({how}).")

        # Calculate the diffraction pattern.
        calc = XRDCalculator(wavelength=wavelength)
        patt = calc.get_pattern(s, two_theta_range=PATTERN_TWO_THETA_RANGE)

        xs = np.asarray(patt.x, dtype=float)
        ys = np.asarray(patt.y, dtype=float)

        # Quality validation.
        if xs.size < 3 or ys.size < 3:
            return False, None, None, 0, None

        max_intensity = np.nanmax(ys)
        if max_intensity <= 0:
            return False, None, None, 0, None

        # Read the effective wavelength.
        lam = float(getattr(calc, "wavelength", 1.54056))

        # Calculate d-spacings.
        with np.errstate(divide='ignore', invalid='ignore'):
            sin_vals = np.sin(np.radians(xs / 2.0))
            sin_vals = np.clip(sin_vals, 1e-6, 1.0)
            ds = lam / (2.0 * sin_vals)

        # Keep valid positive peaks.
        mask = np.isfinite(ds) & np.isfinite(ys) & (ds > 0) & (ys > 0)
        ds = ds[mask]
        ys = ys[mask]

        if ds.size < 3 or ys.size < 3:
            return False, None, None, 0, None

        # Normalize intensities.
        ys = ys / np.nanmax(ys) * 1000.0

        # Keep significant peaks only.
        valid_mask = ys > 15.0
        ds = ds[valid_mask]
        ys = ys[valid_mask]

        if ds.size < 3:
            return False, None, None, 0, None

        # Keep the 200 strongest peaks at most.
        if ds.size > 200:
            top_indices = np.argsort(ys)[-200:]
            ds = ds[top_indices]
            ys = ys[top_indices]

        # Convert to compact strings for legacy compatibility.
        d_str = ",".join(f"{v:.5f}" for v in ds)
        i_str = ",".join(f"{v:.1f}" for v in ys)

        # Read the reduced formula.
        formula = getattr(s.composition, "reduced_formula", "Unknown")

        return True, d_str, i_str, len(ds), formula

    except Exception as e:
        print(f"Pattern compilation exception: {e}")
        return False, None, None, 0, None


class LRUDict(OrderedDict):
    def __init__(self, maxsize=500):
        super().__init__()
        self.maxsize = maxsize

    def __setitem__(self, key, value):
        if key in self:
            self.move_to_end(key)
        super().__setitem__(key, value)
        if len(self) > self.maxsize:
            self.popitem(last=False)

def pseudo_voigt(x, x0, I0, fwhm, eta, A=0.0):
    w_left = (fwhm / 2.0) * (1.0 - A)
    w_right = (fwhm / 2.0) * (1.0 + A)
    w = np.where(x < x0, w_left, w_right)
    w = np.maximum(w, 1e-6)
    g = np.exp(-np.log(2.0) * ((x - x0) / w) ** 2)
    l = 1.0 / (1.0 + ((x - x0) / w) ** 2)
    return I0 * (eta * l + (1.0 - eta) * g)


def symmetric_fwhm(fwhm, asym, sigma_fwhm=None, sigma_asym=None, cov_fwhm_asym=0.0):
    """The width of a fitted profile's symmetric core -- twice its narrower
    half-width, fwhm (1 - |A|) -- with its standard error (nan if unknown).

    pseudo_voigt splits the width at the maximum: fwhm/2 (1 - A) below it and
    fwhm/2 (1 + A) above it. The aberrations of a laboratory diffractometer
    that are not symmetric -- axial divergence above all, and specimen
    transparency -- all spread intensity to one side of the reflection,
    towards low angle below 90 degrees 2theta, and they depend on the slits
    and the specimen rather than on the sample's microstructure, whose size
    and strain broadening is symmetric. The narrower half is the one they
    leave (almost) alone, so twice it is the width of what the sample and the
    symmetric part of the instrument do together.

    Measured on four NIST Si patterns taken on one diffractometer with
    different slit combinations: between 47 and 95 degrees the full widths
    differ by 27-35% between settings at every reflection, the symmetric
    widths by 1.5-9% at five of the six (17% at the sixth). Analysed against
    the instrumental function of a narrow-slit setting, the two wide-slit
    patterns show 0.017-0.019 degrees of excess full width -- apparent
    crystallites of 450-520 nm, in a standard -- and no resolvable excess
    symmetric width (mean -0.0003 and +0.0010 degrees).
    """
    a = abs(asym)
    width = fwhm * (1.0 - a)
    if sigma_fwhm is None or not np.isfinite(sigma_fwhm):
        return width, float('nan')
    sa = sigma_asym if sigma_asym is not None and np.isfinite(sigma_asym) else 0.0
    cov = cov_fwhm_asym if cov_fwhm_asym is not None and np.isfinite(cov_fwhm_asym) else 0.0
    sign = 1.0 if asym >= 0 else -1.0
    # d(width)/d(fwhm) = 1 - |A|,  d(width)/dA = -fwhm sign(A)
    var = ((1.0 - a) * sigma_fwhm) ** 2 + (fwhm * sa) ** 2 - 2.0 * (1.0 - a) * fwhm * sign * cov
    return width, float(np.sqrt(max(var, 0.0)))


def multi_pseudo_voigt(x, *params):
    y = np.zeros_like(x)
    n_peaks = (len(params) - 2) // 5
    for i in range(n_peaks):
        p = params[i * 5: (i + 1) * 5]
        y += pseudo_voigt(x, *p)
    return y + params[-2] * (x - np.mean(x)) + params[-1]


def kalpha2_partner_two_theta(x0_deg, lam1, lam2):
    """Where the Kalpha2 companion of a reflection at x0_deg falls.

    Bragg's law at the two wavelengths of the same reflection:
    sin(theta2) = (lam2/lam1) sin(theta1). Returns None past back-reflection.
    """
    s = (lam2 / lam1) * math.sin(math.radians(x0_deg / 2.0))
    if not (0.0 < s <= 1.0):
        return None
    return math.degrees(2.0 * math.asin(s))


def make_kalpha_doublet_model(n_peaks, lam1, lam2, ratio):
    """A profile model in which each reflection carries its own Kalpha2
    companion, rather than the companion being a free peak of its own.

    On a pattern that was never Kalpha2-stripped, every reflection arrives as a
    doublet. Fitting that with independent profiles gets both answers wrong. At
    low angle the pair is unresolved, so a single profile is fitted across the
    whole doublet and its width comes out inflated -- straight into the
    Williamson-Hall analysis as broadening the sample does not have, and into
    Scherrer as a crystallite size that is too small. At high angle the pair
    separates, the companion is fitted as though it were an independent
    reflection, and it can then be carried into the size/strain analysis as a
    second, spurious data point at a 2theta where the phase has no reflection.

    Here the companion is not free: its position follows from the wavelength
    ratio, its integrated intensity is the fixed Kalpha2/Kalpha1 ratio of its
    parent, its shape is shared, and its width follows from the parent's because
    a constant relative width in d-spacing appears in 2theta as a width
    proportional to tan(theta). Each reflection therefore costs four parameters
    -- position, height, width, Gaussian/Lorentzian mixing -- exactly as a
    stripped pattern would, and the width that comes out is the reflection's
    own, with the doublet accounted for rather than absorbed.

    Asymmetry is shared by the pair rather than dropped: measured on the CPD
    Y2O3 pattern, carrying it lowers the fit residual at every angle tested
    (4.8 to 3.7 percent at 29 degrees, 4.1 to 2.9 at 49), because the instrument
    contributes the same lean to both components.

    Each reflection therefore takes the same five parameters an independent
    profile takes; what changes is that the companion is no longer one of them.
    """
    def model(x, *params):
        y = np.zeros_like(x, dtype=float)
        for i in range(n_peaks):
            x0, I0, fwhm, eta, asym = params[i * 5: (i + 1) * 5]
            y += pseudo_voigt(x, x0, I0, fwhm, eta, asym)
            x2 = kalpha2_partner_two_theta(x0, lam1, lam2)
            if x2 is None:
                continue
            t1 = math.tan(math.radians(x0 / 2.0))
            t2 = math.tan(math.radians(x2 / 2.0))
            fwhm2 = fwhm * (t2 / t1) if abs(t1) > 1e-9 else fwhm
            y += pseudo_voigt(x, x2, ratio * I0, max(fwhm2, 1e-6), eta, asym)
        return y + params[-2] * (x - np.mean(x)) + params[-1]

    return model

def _rachinger_vectorized(x_arr, y_arr, lam1, lam2, ratio):
    # Known limitation of the classical point-by-point Rachinger method
    # (not specific to this implementation): near a strong, narrow peak, a
    # small non-monotonic "shoulder" can appear on the high-angle side of
    # the stripped profile immediately after the main peak. Root cause,
    # confirmed empirically against real data (a Y2O3 pattern): the
    # subtracted Kalpha2 term is read back off the already-corrected profile
    # itself (y_pure[:j]) at a position that maps non-linearly to x_arr[j]
    # via Bragg's law -- across the peak's steepest flank, that non-linear
    # mapping makes the subtracted amount shrink faster than the raw signal
    # decays, producing a small rebound. Two standard mitigations were tried
    # and rejected: resampling onto a finer grid before stripping did not
    # reduce the artifact (ruling out interpolation coarseness as the
    # cause), and post-hoc smoothing only suppressed it at the cost of
    # eroding real peak height by up to ~13% in testing -- unacceptable
    # since peak height/width here feeds Scherrer and Williamson-Hall
    # analysis elsewhere in the app. A correct fix would mean replacing this
    # method with full Kalpha1/Kalpha2 doublet profile fitting, which is a
    # different algorithm, not a tweak to this one. Left as-is: this
    # function already implements the standard textbook method correctly,
    # and any XRD software using classical Rachinger stripping exhibits the
    # same characteristic near strong peaks.
    y_pure = np.copy(y_arr)
    sin_vals = (lam1 / lam2) * np.sin(np.radians(x_arr / 2.0))
    valid = sin_vals <= 1.0
    x_prev_vals = np.where(valid, np.degrees(2.0 * np.arcsin(np.clip(sin_vals, 0, 1))), 0.0)
    valid_indices = np.where(valid & (x_prev_vals >= x_arr[0]))[0]
    for j in valid_indices:
        y_interp = np.interp(x_prev_vals[j], x_arr[:j], y_pure[:j])
        y_pure[j] = max(0.0, y_arr[j] - ratio * y_interp)
    return y_pure

def downsample(x, y, max_points=4000):
    """Thin a curve for drawing, keeping the lowest and highest point of each
    interval. Taking every n-th point instead cut the tops off sharp
    reflections, so on a synchrotron pattern the line on screen passed below
    the crosses marking its own peaks."""
    n = len(x)
    if n <= max_points:
        return x, y
    y = np.asarray(y)
    starts = np.linspace(0, n, max_points // 2 + 1).astype(int)[:-1]
    size = np.diff(np.append(starts, n))
    width = int(size.max())
    pos = starts[:, None] + np.minimum(np.arange(width)[None, :], size[:, None] - 1)
    block = np.where(np.isfinite(y[pos]), y[pos], 0.0)
    rows = np.arange(len(starts))
    idx = np.unique(np.concatenate(
        ([0, n - 1], pos[rows, block.argmin(axis=1)], pos[rows, block.argmax(axis=1)])))
    return x[idx], y[idx]

class PeakLabels(Artist):
    """The 2theta values written above the peaks.

    Laying out rotated text costs far more than drawing the curves: 30
    synchrotron patterns with 40 peaks each spent 0.65 s of every 0.76 s
    redraw on labels lying on top of one another. Up to MAX_ALL labels in view
    are all written, as ever; past that, where labels would collide only the
    one of the highest peak is, and zooming in brings back the others."""

    MAX_ALL = 250
    CELL = (11.0, 34.0)      # points: room one rotated label needs

    def __init__(self, x, y):
        super().__init__()
        self._xy = np.column_stack((np.asarray(x, float), np.asarray(y, float)))
        self.set_zorder(3)

    def shown(self):
        """Indices of the labels that are written at the present zoom."""
        ax = self.axes
        pix = ax.transData.transform(self._xy)
        box = ax.bbox
        inside = ((pix[:, 0] >= box.x0 - 0.5) & (pix[:, 0] <= box.x1 + 0.5)
                  & (pix[:, 1] >= box.y0 - 0.5) & (pix[:, 1] <= box.y1 + 0.5))
        idx = np.flatnonzero(inside)
        if len(idx) <= self.MAX_ALL:
            return idx
        px = self.get_figure(root=True).dpi / 72.0
        w, h = self.CELL[0] * px, self.CELL[1] * px
        kept, cells = [], {}
        for k in idx[np.argsort(-self._xy[idx, 1], kind="stable")]:
            x, y = pix[k]
            cx, cy = int(x // w), int(y // h)
            if any(abs(x - qx) < w and abs(y - qy) < h
                   for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1)
                   for qx, qy in cells.get((i, j), ())):
                continue
            cells.setdefault((cx, cy), []).append((x, y))
            kept.append(k)
            if len(kept) >= self.MAX_ALL:
                break
        return np.array(kept, dtype=int)

    def _texts(self):
        from matplotlib.text import Annotation
        for k in self.shown():
            x, y = self._xy[k]
            t = Annotation(f"{x:.2f}", xy=(x, y), xytext=(0, 5), textcoords="offset points",
                           ha='center', va='bottom', fontsize=8, rotation=90)
            t.set_figure(self.get_figure(root=False))
            t.axes = self.axes
            t.set_transform(self.axes.transData)
            yield t

    def draw(self, renderer):
        if self.get_visible():
            for t in self._texts():
                t.draw(renderer)
        self.stale = False

    def get_tightbbox(self, renderer=None):
        boxes = [t.get_tightbbox(renderer) for t in self._texts()]
        boxes = [b for b in boxes if b is not None]
        return transforms.Bbox.union(boxes) if boxes else None


# Threshold and tolerance for candidate-vs-candidate pattern similarity,
# used by _remove_similar_phases_from_results to clean up pattern-near-
# duplicate rows (isostructural solid solutions, repeated COD depositions of
# the same real compound) once the user confirms one of them: validated
# against a real mixed-lanthanide-oxide search where isostructural solid-
# solution entries (e.g. Y2O3 vs a Tm-doped Y2O3 deposited as its own COD
# entry) scored 0.92-0.99 overlap, a structurally-similar-but-distinct
# sesquioxide (Ho2O3) scored 0.85-0.88, and a chemically unrelated sulfide
# scored 0.69-0.82 purely from coincidental low-index cubic-lattice overlap
# -- 0.85 cleanly separates "genuinely near-degenerate pattern" from
# "coincidentally similar cubic phase".
CLUSTER_TOL_DEG = 0.15
CLUSTER_SIMILARITY_THRESHOLD = 0.85


def _cluster_top_lines(db_d, db_i, lam, top_n=15):
    """Extract up to top_n reflections (2theta, intensity normalized to
    1000) from a candidate's full calculated pattern, for candidate-vs-
    candidate pattern comparison only -- independent of any experimental
    data or matching tolerance."""
    lam_half = lam / 2.0
    pairs = []
    for d, i in zip(db_d.tolist(), db_i.tolist()):
        if not (math.isfinite(d) and math.isfinite(i)) or d <= lam_half or i <= 0:
            continue
        ratio = lam / (2.0 * d)
        ratio = 1.0 if ratio > 1.0 else (-1.0 if ratio < -1.0 else ratio)
        th2 = math.degrees(2.0 * math.asin(ratio))
        if not math.isfinite(th2) or th2 <= 0 or th2 >= 180:
            continue
        pairs.append((th2, i))
    if not pairs:
        return None
    i_max = max(p[1] for p in pairs)
    if i_max <= 0:
        return None
    top = heapq.nlargest(min(top_n, len(pairs)), pairs, key=lambda t: t[1])
    scale = 1000.0 / i_max
    th2_arr = np.asarray([t[0] for t in top], dtype=float)
    i_arr = np.asarray([t[1] * scale for t in top], dtype=float)
    return th2_arr, i_arr


def _pattern_coverage(th2_x, i_x, th2_y, i_y):
    """Intensity-weighted fraction of pattern X's lines explained by the
    nearest line in pattern Y within CLUSTER_TOL_DEG."""
    order_y = np.argsort(th2_y)
    th2_y_sorted, i_y_sorted = th2_y[order_y], i_y[order_y]
    w = i_x / np.sum(i_x)
    pos = np.searchsorted(th2_y_sorted, th2_x)
    left = np.clip(pos - 1, 0, len(th2_y_sorted) - 1)
    right = np.clip(pos, 0, len(th2_y_sorted) - 1)
    dist_l = np.abs(th2_x - th2_y_sorted[left])
    dist_r = np.abs(th2_x - th2_y_sorted[right])
    use_r = dist_r < dist_l
    best_dist = np.where(use_r, dist_r, dist_l)
    best_idx = np.where(use_r, right, left)
    strength = np.zeros_like(th2_x)
    within = best_dist <= CLUSTER_TOL_DEG
    if np.any(within):
        matched_i_y = i_y_sorted[best_idx[within]]
        int_ratio = np.minimum(i_x[within], matched_i_y) / np.maximum(np.maximum(i_x[within], matched_i_y), 1e-9)
        dist_w = np.exp(-0.5 * (best_dist[within] / (CLUSTER_TOL_DEG / 2.0)) ** 2)
        strength[within] = int_ratio * dist_w
    return float(np.sum(w * strength))


def _pattern_similarity(lines_a, lines_b):
    """Symmetric (worst-of-both-directions) pattern similarity in [0,1].
    Taking the minimum of both directions keeps a complex/low-symmetry
    pattern that happens to contain a simpler one's lines (plus many extra
    ones of its own) from being flagged as a near-duplicate of it."""
    th2_a, i_a = lines_a
    th2_b, i_b = lines_b
    cov_ab = _pattern_coverage(th2_a, i_a, th2_b, i_b)
    cov_ba = _pattern_coverage(th2_b, i_b, th2_a, i_a)
    return min(cov_ab, cov_ba)


def _scaled_pattern_similarity(entry_a, entry_b, lam, max_scale, step=0.0005):
    """_pattern_similarity of two candidates' patterns, the best over uniform
    scalings of the second one's cell within +/- max_scale (fractional).

    Two records of one phase -- measured at different temperatures, say --
    differ by such a scaling and little else, while two polymorphs of one
    formula differ in the pattern itself, which no scaling repairs.
    """
    lines_a = _cluster_top_lines(entry_a[0], entry_a[1], lam)
    if lines_a is None:
        return 0.0
    d_b = np.asarray(entry_b[0], dtype=float)
    i_b = np.asarray(entry_b[1], dtype=float)
    best = 0.0
    for s in np.arange(1.0 - max_scale, 1.0 + max_scale + step / 2.0, step):
        lines_b = _cluster_top_lines(d_b * s, i_b, lam)
        if lines_b is not None:
            best = max(best, _pattern_similarity(lines_a, lines_b))
    return best


_SERIES_TOKEN_RE = re.compile(
    r'^(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>°?[CK]|K|MIN|MINS|MINUTES|H|HR|HRS|HOURS|S|SEC|SECS)$',
    re.IGNORECASE,
)
# A marker before the number -- "CS_t200", "CS_t200C", "run_T450" -- is a very
# common way to label a series, and the token above rejects it because it
# starts with a letter. Matched as a WHOLE token and anchored, so it cannot
# reach inside a chemical formula: "K2CO3" and "Al4C3" do not begin with a
# marker followed by digits, which is what made the naive digit search read
# stoichiometry as temperature in the first place.
_SERIES_MARKED_RE = re.compile(
    r'^(?:t|temp|temperature|time)'
    r'(?P<value>\d+(?:[.,]\d+)?)\s*'
    r'(?P<unit>°?[CK]|K|MIN|MINS|MINUTES|H|HR|HRS|HOURS|S|SEC|SECS)?$',
    re.IGNORECASE,
)
_TIME_UNITS = {"MIN", "MINS", "MINUTES", "H", "HR", "HRS", "HOURS", "S", "SEC", "SECS"}


def parse_series_variable(label, fallback=None):
    """Read the temperature or elapsed time a series member was measured at.

    Returns (value, unit) where unit is 'C', 'K', a time unit, or None when
    nothing could be read and the fallback is used.

    The label is split on separators first and each token matched whole,
    rather than scanning the raw string for a digit followed by C or K. That
    naive search reads the stoichiometry of the compound instead of the
    temperature whenever a formula happens to contain one -- K2CO3_600C
    returned 2, Al4C3_700C returned 4, Fe3C_450C returned 3 -- silently
    plotting the whole series against meaningless values.
    """
    # Drop a trailing file extension first. Labels are filenames, and '.' has
    # to stay a valid token character so a decimal value ("_10.5C") survives
    # the split -- which otherwise leaves the extension glued to the value
    # ("290K.xy") and matches nothing. Checked against a real 12-file
    # temperature series, where every filename failed before this. The
    # extension must contain a letter, so a label ending in a decimal
    # ("scan_10.5") is not mistaken for one.
    text = re.sub(r'\.[A-Za-z][A-Za-z0-9]{0,4}$', '', str(label).strip())
    tokens = re.split(r'[^0-9A-Za-z°.,]+', text)
    for i, tok in enumerate(tokens):
        if not tok:
            continue
        m = _SERIES_TOKEN_RE.match(tok)
        if m:
            value = float(m.group('value').replace(',', '.'))
            unit = m.group('unit').upper().lstrip('°')
            return value, unit
        m = _SERIES_MARKED_RE.match(tok)
        if m:
            value = float(m.group('value').replace(',', '.'))
            # "t200" alone is genuinely ambiguous -- it reads as 200 degrees
            # or 200 minutes with equal force -- so the value is used for the
            # axis and the unit left unknown. That is what stops an ambiguous
            # label from being taken for an isothermal run and fitted with
            # Avrami kinetics it cannot support.
            unit = m.group('unit')
            return value, (unit.upper().lstrip('°') if unit else None)
        # "600 C" and "600 min" arrive as two separate tokens
        if re.fullmatch(r'\d+(?:[.,]\d+)?', tok) and i + 1 < len(tokens):
            nxt = tokens[i + 1].upper().lstrip('°')
            if nxt in ({"C", "K"} | _TIME_UNITS):
                return float(tok.replace(',', '.')), nxt
    return (float(fallback) if fallback is not None else 0.0), None


def series_axis_label(units):
    """Axis title for the series variable of an in-situ plot, from the units
    read off the scans. A unit is named only when every scan agrees on it;
    with none, or a mixture, the axis is the plain scan order."""
    units = {u for u in units if u}
    if len(units) != 1:
        return "Scan index"
    unit = units.pop()
    if unit == "C":
        return "Temperature (°C)"
    if unit == "K":
        return "Temperature (K)"
    if unit in {"MIN", "MINS", "MINUTES"}:
        return "Time (min)"
    if unit in {"H", "HR", "HRS", "HOURS"}:
        return "Time (h)"
    return "Time (s)"


def _is_doped_formula(name):
    """A fractional (non-integer) subscript is the standard signature of a
    non-stoichiometric solid-solution/doped composition as refined and
    deposited in COD (e.g. "Y30.4008Tm1.5992O48", "Fe2.668Cu1.332S1") --
    validated against the real database, where ideally stoichiometric
    compounds (Al2O3, Y2O3, NaCl, TiO2, ...) are uniformly written with
    integer subscripts. No chemistry knowledge of the sample is needed for
    this check, only the candidate's own formula string."""
    formula = name.split(" - ")[-1] if " - " in name else name
    formula = re.sub(r'\s*\[ID\s+\d+[^\]]*\]', '', formula)
    return bool(re.search(r'\d*\.\d+', formula))


def _without_doped_variants(results, comparable=0.5):
    """The results without doped formulas, or all of them if no pure formula
    matches about as well.

    A pure entry and its doped variants normally score within a few points of
    each other, and the pure one speaks for all. When the best pure entry
    scores less than half of the best doped one it is a different structure,
    not the same phase, and dropping the doped entries would hide the only
    good matches: for cubic CsSnCl3 at 400 K only doped entries are within
    reach of the cell scaling (31%), and one poor match to a pure monoclinic
    entry (12%) would remove them all."""
    pure = [r for r in results if not _is_doped_formula(r[0])]
    if not pure:
        return results
    best = max(r[1] for r in results)
    return pure if max(r[1] for r in pure) >= comparable * best else results


# Column names accepted when reading a CIF (and its entry id) out of a
# reference database. Only names on these lists are ever interpolated into a
# query, so a database file from an untrusted source cannot inject SQL through
# a maliciously named column.
_CIF_COLUMN_CANDIDATES = ('cif', 'cif_text', 'cif_txt', 'cifdata', 'cif_content', 'contents')
_ID_COLUMN_CANDIDATES = ('id', 'codid', 'cod_id', 'entryid', 'entry_id', 'cod')

COD_CIF_MIRRORS = (
    "https://www.crystallography.net/cod/{cod_id}.cif",
    "https://qiserver.ugr.es/cod/{cod_id}.cif",
)

# --- Inverted line index -------------------------------------------------
# Search-match without it re-derives 2theta for every line of every entry on
# every search: ~10^8 Python-level iterations over a 500k-entry database,
# measured at 92 s per search. The index answers "which entries have a strong
# line near this d-spacing" instead, so only entries that actually share lines
# with the experimental pattern are ever loaded and scored -- the same search
# then takes 2.6 s, with identical results. This mirrors the classic
# Hanawalt/Fink search indexes of established search-match packages.
#
# d-spacing is the key rather than 2theta because it is wavelength-independent:
# one index serves searches run with any radiation.
LINE_INDEX_D_BUCKET = 0.002          # angstroms per bucket
LINE_INDEX_D_SCALE = 1.0 / LINE_INDEX_D_BUCKET
LINE_INDEX_LINES_PER_ENTRY = 12      # Hanawalt classically uses the 8 strongest


def ensure_line_index_schema(cur):
    cur.execute(
        "CREATE TABLE IF NOT EXISTS line_index ("
        " d_key INTEGER NOT NULL, entry_id INTEGER NOT NULL, rel_i INTEGER NOT NULL)"
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_line_index_dkey ON line_index(d_key)")


def index_entry_lines(cur, entry_id, d_vals, i_vals, replace=True):
    """Add (or refresh) one entry's strongest lines in the search index.

    replace=False skips removing the entry's previous lines, for callers that
    know it has none (a new entry, or one that had no pattern until now).
    line_index is indexed on d_key only, so that DELETE is a scan of the
    whole table -- over six million rows for COD -- paid once per entry."""
    try:
        d = np.asarray(d_vals, dtype=float)
        i = np.asarray(i_vals, dtype=float)
        good = np.isfinite(d) & np.isfinite(i) & (d > 0.3) & (d < 60.0) & (i > 0)
        d, i = d[good], i[good]
        if d.size == 0:
            return
        i_max = float(i.max())
        if i_max <= 0:
            return
        if d.size > LINE_INDEX_LINES_PER_ENTRY:
            keep = np.argpartition(i, -LINE_INDEX_LINES_PER_ENTRY)[-LINE_INDEX_LINES_PER_ENTRY:]
            d, i = d[keep], i[keep]
        keys = np.rint(d * LINE_INDEX_D_SCALE).astype(int).tolist()
        rel = np.rint(i / i_max * 1000.0).astype(int).tolist()
        if replace:
            cur.execute("DELETE FROM line_index WHERE entry_id = ?", (int(entry_id),))
        cur.executemany(
            "INSERT INTO line_index (d_key, entry_id, rel_i) VALUES (?, ?, ?)",
            [(k, int(entry_id), r) for k, r in zip(keys, rel)],
        )
    except Exception:
        # A missing index only costs speed, never correctness: search-match
        # falls back to the full scan when it finds no usable index.
        pass


def database_has_line_index(db_path):
    """True when this database carries a populated search index."""
    try:
        conn = sqlite3.connect(f"file:{os.path.abspath(db_path)}?mode=ro", uri=True, timeout=2.0)
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='line_index' LIMIT 1")
            if cur.fetchone() is None:
                return False
            cur.execute("SELECT 1 FROM line_index LIMIT 1")
            return cur.fetchone() is not None
        finally:
            conn.close()
    except Exception:
        return False


def fetch_cif_from_cod(cod_id, timeout=20):
    """Download one entry's CIF from COD, falling back to the Granada mirror.

    crystallography.net alone was observed to fail a large fraction of
    requests under sustained load, which is why CODIncrementalUpdaterWorker
    already carries the same qiserver.ugr.es fallback.
    """
    if not cod_id:
        return None
    for template in COD_CIF_MIRRORS:
        try:
            r = requests.get(template.format(cod_id=cod_id), timeout=timeout)
            if r.ok and 'data_' in r.text[:2000]:
                return r.text
        except Exception:
            continue
    return None


def load_cif_from_local_dbs(db_paths, cod_id):
    """Return the cached CIF text for an entry from the first reference
    database that has one, or None. Databases are opened read-only so a
    concurrent write (a running COD sync, say) can never be disturbed."""
    if not db_paths or not cod_id:
        return None

    for db_path in db_paths:
        if not db_path or not os.path.exists(db_path):
            continue
        conn = None
        try:
            uri = f"file:{os.path.abspath(db_path)}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            cur = conn.cursor()
            try:
                cur.execute("PRAGMA query_only = ON")
                cur.execute("PRAGMA busy_timeout = 1500")
            except Exception:
                pass

            cur.execute("PRAGMA table_info(id)")
            by_lower = {r[1].lower(): r[1] for r in cur.fetchall()}

            cif_col = next((by_lower[c] for c in _CIF_COLUMN_CANDIDATES if c in by_lower), None)
            if not cif_col:
                continue

            id_cols = [by_lower[c] for c in _ID_COLUMN_CANDIDATES if c in by_lower]
            if id_cols:
                where = ' OR '.join(f'{c} = ?' for c in id_cols)
                params = [str(cod_id)] * len(id_cols)
            else:
                where = 'rowid = ?'
                params = [str(cod_id)]

            cur.execute(f"SELECT {cif_col} FROM id WHERE {where} LIMIT 1", params)
            row = cur.fetchone()
            if row and row[0] and 'data_' in str(row[0])[:2000]:
                return row[0]
        except Exception:
            continue
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return None


class SearchMatchWorker(QThread):
    progress = pyqtSignal(str)
    finished_search = pyqtSignal(list, str)
    error = pyqtSignal(str)

    def __init__(self, exp_2th, exp_int, db_paths, tol_2th, lam, include_elements=None, exclude_elements=None,
                 shortlist_limit=200, results_limit=100, max_d_scale=0.0, only_elements=None):
        super().__init__()
        self.exp_2th = np.asarray(exp_2th, dtype=float)
        self.exp_int = np.asarray(exp_int, dtype=float)
        self.db_paths = db_paths if isinstance(db_paths, list) else [db_paths]
        self.tol_2th = max(float(tol_2th), 0.01)
        self.lam = float(lam)
        self.shortlist_limit = max(100, int(shortlist_limit))
        self.results_limit = max(10, int(results_limit))
        self._is_running = True
        self._serial = 0
        # Each entry is a group of alternatives: every group must be satisfied,
        # and within a group any one alternative will do. A plain list of
        # symbols therefore behaves exactly as it always did, one element per
        # group, while "Al|Zn|Ca" becomes a single group of three.
        #
        # Callers used to pass a flat list of symbols and the boolean syntax the
        # database-lookup box accepts was silently not understood here: the text
        # was split on commas alone, so "Al|Zn|Ca" arrived as one token, matched
        # nothing, and the search returned no candidates at all with no
        # indication why. Both forms are accepted so old callers keep working.
        self.include_groups = []
        for item in (include_elements or []):
            if isinstance(item, (list, tuple, set)):
                alts = [str(a).strip() for a in item if str(a).strip()]
            else:
                alts = [str(item).strip()] if str(item).strip() else []
            if alts:
                self.include_groups.append(alts)
        # When given, a phase may contain nothing outside this set.
        self.only_elements = {str(el).strip() for el in (only_elements or []) if str(el).strip()}
        # Kept for anything still reading it, and for the SQL clause below.
        self.include_elements = [a for grp in self.include_groups for a in grp]
        self.include_re = [
            [re.compile(rf"{re.escape(el)}(?![a-z])") for el in grp]
            for grp in self.include_groups
        ]
        self.exclude_re = [re.compile(rf"{re.escape(el)}(?![a-z])") for el in (exclude_elements or []) if str(el).strip()]
        if self.exp_2th.size != self.exp_int.size or self.exp_2th.size == 0:
            raise ValueError("Experimental peak arrays are empty or inconsistent.")
        order = np.argsort(self.exp_2th)
        self.exp_2th = self.exp_2th[order]
        self.exp_int = self.exp_int[order]
        exp_int_max = float(np.max(self.exp_int)) if self.exp_int.size else 0.0
        if exp_int_max <= 0:
            self.exp_int_norm = np.ones_like(self.exp_int) * 100.0
        else:
            self.exp_int_norm = (self.exp_int / exp_int_max) * 1000.0
        exp_int_sum = float(np.sum(self.exp_int_norm))
        self.exp_weights = (self.exp_int_norm / exp_int_sum) if exp_int_sum > 0 else np.full_like(self.exp_int_norm, 1.0 / len(self.exp_int_norm))
        self.exp_min = float(np.min(self.exp_2th))
        self.exp_max = float(np.max(self.exp_2th))
        self.d_min = self.lam / (2.0 * np.sin(np.radians((self.exp_max + 2.0) / 2.0))) if self.exp_max < 180 else 0.001
        # Guard is on (exp_min - 2.0), not exp_min itself: for a dataset whose
        # lowest peak falls below ~2 degrees 2-theta, exp_min - 2.0 goes
        # negative, and sin() of a negative angle silently makes d_max
        # negative too. Every downstream filter uses `d <= d_max`, so a
        # negative d_max would silently reject every single candidate --
        # search-match reporting "no matches" instead of erroring, for any
        # dataset with a peak in that narrow low-angle window.
        self.d_max = self.lam / (2.0 * np.sin(np.radians((self.exp_min - 2.0) / 2.0))) if self.exp_min - 2.0 > 0 else float('inf')
        # Largest fractional cell scaling _d_scale_candidates may propose, as a
        # fraction (0.015 = 1.5%). Zero disables the refinement entirely and
        # restores the previous fixed-cell behaviour exactly. Assigned here
        # rather than further down because the shortlisting tables below are
        # built from it.
        self.max_d_scale = max(0.0, min(float(max_d_scale), 0.10))
        self.d_scale_penalty_rate = self.D_SCALE_PENALTY_RATE
        self.resolution = 2000
        self.max_idx = int(180.0 * self.resolution) + 1
        self.dist_table = np.full(self.max_idx, 999.0, dtype=float)
        for p in self.exp_2th:
            left = max(0, int((p - self.tol_2th) * self.resolution))
            right = min(self.max_idx, int((p + self.tol_2th) * self.resolution) + 1)
            if left >= right:
                continue
            idx_arr = np.arange(left, right)
            dists = np.abs(idx_arr / float(self.resolution) - p)
            self.dist_table[left:right] = np.minimum(self.dist_table[left:right], dists)
        # Plain-Python mirror of dist_table for _coarse_score's per-row scalar
        # lookups (see that method for why: numpy's per-call dispatch overhead
        # dominates actual compute time on arrays this small, run millions of
        # times over a large database, so that hot loop uses native Python
        # floats/ints throughout instead of numpy scalars).
        self.dist_table_list = self.dist_table.tolist()
        self._build_scale_consistency_tables()
        self.strong_exp_threshold = max(180.0, float(np.max(self.exp_int_norm)) * 0.22)
        self.match_sigma = max(self.tol_2th / 2.0, 0.03)
        # sin(theta) of every experimental peak, ascending -- the scale
        # sweep works in this coordinate and would otherwise recompute it
        # for every one of the shortlisted candidates.
        self.exp_sin_theta = np.sin(np.radians(self.exp_2th / 2.0))
        # Probability that an arbitrary candidate line lands inside one of the
        # experimental match windows by chance: the windows (+/-tol around
        # every experimental peak, merged where they overlap) cover this
        # fraction of the scanned angular range. _final_score subtracts it so
        # a candidate is scored on its excess over coincidence.
        span = max(self.exp_max - self.exp_min, 1e-6)
        window_edges = np.stack([self.exp_2th - self.tol_2th, self.exp_2th + self.tol_2th], axis=1)
        covered = 0.0
        cur_lo, cur_hi = window_edges[0]
        for lo, hi in window_edges[1:]:
            if lo > cur_hi:
                covered += cur_hi - cur_lo
                cur_lo, cur_hi = lo, hi
            else:
                cur_hi = max(cur_hi, hi)
        covered += cur_hi - cur_lo
        self.p_chance = min(0.85, covered / span)
        self._schema_cache = {}

    def stop(self):
        self._is_running = False

    # Score cost of stretching a candidate's cell, per unit fractional scaling,
    # and the most it may ever remove (see _final_score).
    #
    # 8.0 would reproduce the previous behaviour at the default 1.5% allowance.
    # Raised to 16.0 because the old value was calibrated when a stretched
    # candidate could barely be retrieved in the first place, so the penalty
    # almost never decided anything; now that retrieval reaches them, it does.
    # Calibrated on the three-phase mixture, reading the displayed position of
    # corundum / halite / rutile at the default allowance:
    #
    #     rate   cells accurate      cells 1% off
    #      8     15 / 20 / 1         32 / 20 / 10
    #     16      9 / 12 / 2         44 / 15 / 11
    #     24      8 /  9 / 2         60 / 11 / 14
    #     (was)   5 /  8 / 1         lost / 11 / lost
    #
    # 16 keeps the list nearly as clean as before when the cells are accurate
    # while still finding every phase when they are not, which is the case the
    # refinement exists for. 24 cleans up marginally more but pushes a genuinely
    # stretched phase much further down.
    # Those figures predate the distinct-peak evidence and the attenuation
    # trials (see _score_core and _score_attenuated). With both in place, 25
    # patterns of known composition rank best from 24 upwards: at 16, ZnNi
    # stretched by 1% still came ahead of silicon, which needs no stretching.
    D_SCALE_PENALTY_RATE = 24.0
    D_SCALE_PENALTY_CAP = 0.35

    # Angular granularity of the scale-consistency tables below. Much coarser
    # than dist_table's 2000 steps per degree on purpose: these quantities vary
    # smoothly with angle and are compared against allowances of 0.1 degrees
    # and up, so 0.005 degrees is far finer than needed, and it keeps four
    # 36k-element lists instead of four 360k-element ones.
    SCALE_TABLE_RESOLUTION = 200

    def _build_scale_consistency_tables(self):
        """Precomputes what the shortlisting gate needs to judge a candidate
        under the cell scaling that will be refined later.

        The problem this solves. Candidate retrieval and _coarse_score both run
        BEFORE the scaling refinement and both judge an entry at its published
        cell, so a phase whose reference cell differs from the specimen's is
        thrown away before the refinement that exists to absorb that difference
        ever runs. Measured on the manuscript's three-phase mixture against the
        full COD database, with the refinement enabled at 2% and the measured
        positions rescaled to emulate a specimen-to-reference cell mismatch:

            mismatch   corundum        rutile
            0.0%       rank 11         rank 1
            0.5%       not found       rank 6
            1.0%       not found       not found
            1.5%       not found       not found

        That is the documented motivating case for the refinement -- a phase
        measured far from the temperature of the reference entry -- failing at
        the gate rather than in the scoring.

        Why the obvious fix does not work. Simply widening the gate's tolerance
        by the permitted scaling was measured to be clearly worse: on 529k COD
        entries rutile fell from rank 1 to absent, halite from 23 to absent,
        two spurious double perovskites took the top places and the search ran
        three times slower. Once the windows are wide, "how many of this
        entry's lines land in a window" stops discriminating, and many-line
        phases win on line count alone.

        What is done instead. A uniform cell scaling is a one-parameter
        transformation: every d-spacing moves by the same factor. So rather
        than asking whether each strong line lands near some observed peak, the
        gate asks each line which scaling would put it there -- s =
        d_observed / d_reference = sin(theta_line) / sin(theta_peak) -- and then
        whether those answers AGREE. A phase genuinely present at a different
        cell gives one consistent s across all its strong lines; an unrelated
        entry brushing wide windows gives scattered values. Consistency is the
        discriminating quantity that line count stops being.

        Three angle-indexed tables make that test a few list lookups with no
        trigonometry in the hot loop:
          admit  distance to the nearest observed peak minus the allowance at
                 that angle, so a line is admissible when this is <= 0;
          scale  the scaling that line implies, already divided out;
          eps    how precisely s is determined there. A fixed angular
                 tolerance pins down s far more tightly at high angle than at
                 low, because the displacement a given scaling produces grows
                 as tan(theta), so the agreement test has to be angle-aware
                 too.
        """
        if self.max_d_scale <= 0:
            # Refinement disabled: the gate stays exactly as it was.
            self._cs_admit = None
            self._cs_scale = None
            self._cs_eps = None
            return

        res = self.SCALE_TABLE_RESOLUTION
        n = int(180.0 * res) + 1
        th2 = np.arange(n, dtype=float) / res
        theta = np.radians(th2 / 2.0)
        sin_half = np.sin(theta)
        tan_t = np.abs(np.tan(theta))

        # Nearest observed peak for every angle bucket, and its distance.
        peaks = np.sort(np.asarray(self.exp_2th, dtype=float))
        pos = np.searchsorted(peaks, th2)
        lo = np.clip(pos - 1, 0, peaks.size - 1)
        hi = np.clip(pos, 0, peaks.size - 1)
        d_lo = np.abs(th2 - peaks[lo])
        d_hi = np.abs(peaks[hi] - th2)
        take_lo = d_lo <= d_hi
        nearest = np.where(take_lo, peaks[lo], peaks[hi])
        nearest_dist = np.where(take_lo, d_lo, d_hi)

        with np.errstate(invalid='ignore', divide='ignore'):
            allowance = 2.0 * self.max_d_scale * tan_t * (180.0 / np.pi)
        # tan diverges approaching 2theta = 180 degrees; a few degrees of
        # allowance already admits everything there, so capping keeps the table
        # finite without costing real selectivity.
        allowance = np.clip(np.nan_to_num(allowance, nan=5.0, posinf=5.0), 0.0, 5.0)
        self._cs_admit = (nearest_dist - (self.tol_2th + allowance)).tolist()

        nearest_sin = np.sin(np.radians(nearest / 2.0))
        with np.errstate(invalid='ignore', divide='ignore'):
            scale = sin_half / np.maximum(nearest_sin, 1e-12)
        self._cs_scale = np.nan_to_num(scale, nan=0.0, posinf=0.0).tolist()

        with np.errstate(invalid='ignore', divide='ignore'):
            eps = np.radians(self.tol_2th) / (2.0 * np.maximum(tan_t, 1e-9))
        # Capped at a third of the permitted range, because at low angle a
        # scaling barely moves a reflection and s is correspondingly
        # undetermined there: the uncapped value exceeds max_d_scale itself
        # below about 10 degrees, which would let two lines disagreeing by more
        # than the whole search range count as consistent and let almost any
        # entry claim a full set of agreeing lines. Demanding agreement to
        # within a fraction of the range is what keeps the test meaningful.
        eps_cap = max(self.max_d_scale / 3.0, 1e-4)
        self._cs_eps = np.clip(
            np.nan_to_num(eps, nan=eps_cap, posinf=eps_cap), 1e-5, eps_cap).tolist()

    def _resolve_schema(self, conn, db_path):
        if db_path in self._schema_cache:
            return self._schema_cache[db_path]
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(id)")
        db_cols = [r[1] for r in cur.fetchall()]
        low = {c.lower(): c for c in db_cols}
        def pick(cands, fallback=None):
            for c in cands:
                if c.lower() in low:
                    return low[c.lower()]
            return fallback
        id_col = pick(["id", "codid", "cod_id", "entryid", "entry_id", "cod"], None)
        schema = {
            "id": id_col or "rowid",
            "id_is_rowid": id_col is None,
            "formula": pick(["chemical_formula", "formula", "chem_formula", "sum_formula", "formula_sum"], None),
            "name": pick(["mineralname", "mineral_name", "name", "phase_name", "commonname", "common_name"], None),
            "dvalue": pick(["dvalue", "dvalues", "d_spacing", "dspacing", "d", "peak_d"], None),
            "intensity": pick(["intensita", "intensity", "intensities", "i", "peak_i"], None),
            "has_pattern": pick(["has_pattern"], None),
            "blob": pick(["peaks_blob"], None),
        }
        self._schema_cache[db_path] = schema
        return schema

    def _pattern_where_clause(self, schema, exclude_blob=False):
        dcol = schema["dvalue"]
        hcol = schema["has_pattern"]
        if dcol and hcol:
            clause = f"{hcol} = 1 AND {dcol} IS NOT NULL AND TRIM({dcol}) != ''"
        elif dcol:
            clause = f"{dcol} IS NOT NULL AND TRIM({dcol}) != ''"
        else:
            return "0"
        bcol = schema.get("blob")
        if exclude_blob and bcol:
            clause += f" AND {bcol} IS NULL"
        return clause

    def _formula_allowed(self, formula):
        formula = formula or ""
        if self.only_elements and not self.only_elements.issuperset(
                re.findall(r"[A-Z][a-z]?", formula)):
            return False
        if not (self.include_re or self.exclude_re):
            return True
        for group in self.include_re:
            # Any one alternative satisfies its group; every group must be met.
            if not any(regex.search(formula) for regex in group):
                return False
        for regex in self.exclude_re:
            if regex.search(formula):
                return False
        return True

    def _prepare_candidate(self, db_d, db_i):
        # Pure-Python per-point filtering + Bragg conversion instead of the
        # ~13 numpy calls the vectorized version needed (isfinite x2,
        # comparisons, boolean ANDs, count_nonzero, clip/arcsin/degrees,
        # isfinite again, more comparisons, nanmax, argpartition, fancy
        # indexing x2). Called once per legacy-format database row -- same
        # per-call-dispatch-dominates-at-this-size tradeoff as _coarse_score
        # and _fast_search_blob's row loop (see their comments).
        if db_d.size < 3 or db_d.size != db_i.size:
            return None
        lam = self.lam
        d_min, d_max = self.d_min, self.d_max
        lam_half = lam / 2.0
        th_lo, th_hi = self.exp_min - 0.75, self.exp_max + 0.75
        filtered = []
        for d, i in zip(db_d.tolist(), db_i.tolist()):
            if not (math.isfinite(d) and math.isfinite(i)):
                continue
            if d < d_min or d > d_max or d <= lam_half:
                continue
            ratio = lam / (2.0 * d)
            if ratio > 1.0:
                ratio = 1.0
            elif ratio < -1.0:
                ratio = -1.0
            th2 = math.degrees(2.0 * math.asin(ratio))
            if not math.isfinite(th2) or th2 < th_lo or th2 > th_hi:
                continue
            filtered.append((th2, i))
        if len(filtered) < 3:
            return None
        i_max = max(t[1] for t in filtered)
        if i_max <= 0:
            return None
        top_n = 24 if len(filtered) > 24 else len(filtered)
        top = heapq.nlargest(top_n, filtered, key=lambda t: t[1])
        scale = 1000.0 / i_max
        th2_top = np.asarray([t[0] for t in top], dtype=float)
        norm_i_top = np.asarray([t[1] * scale for t in top], dtype=float)
        return th2_top, norm_i_top

    def _full_lines(self, db_d, db_i):
        """Every stored line of a candidate that falls inside the scanned
        range, as (2theta, intensity normalised to 1000).

        The screening passes deliberately look at only the strongest ~24
        lines, which is what makes scanning a 500k-entry database tractable.
        Final scoring has no such constraint -- it runs on a few hundred
        shortlisted candidates -- and judging a 100-line low-symmetry phase
        on a quarter of its pattern systematically understates it against a
        high-symmetry phase whose whole pattern is only a few lines. Using
        the full line list here is what separates a real minor phase from a
        coincidental match.
        """
        d = np.asarray(db_d, dtype=float)
        i = np.asarray(db_i, dtype=float)
        if d.size == 0 or d.size != i.size:
            return None
        with np.errstate(divide='ignore', invalid='ignore'):
            ratio = np.clip(self.lam / (2.0 * d), -1.0, 1.0)
            th2 = np.degrees(2.0 * np.arcsin(ratio))
        ok = (np.isfinite(th2) & np.isfinite(i) & (i > 0)
              & (th2 >= self.exp_min - 0.75) & (th2 <= self.exp_max + 0.75))
        th2, i = th2[ok], i[ok]
        if th2.size < 2:
            return None
        i_max = float(i.max())
        if i_max <= 0:
            return None
        return th2, i / i_max * 1000.0

    def _new_shortlists(self):
        """Two shortlists, not one: see _shortlist_consider."""
        return ([], [])

    def _shortlist_push(self, heap, payload):
        if len(heap) < self.shortlist_limit:
            heapq.heappush(heap, payload)
        elif payload[0] > heap[0][0]:
            heapq.heapreplace(heap, payload)

    def _shortlist_consider(self, heaps, th2_list, norm_i_list, tail):
        """Offers one candidate to both shortlists, returning True if it entered
        either.

        Two separate shortlists with separate budgets, because the two questions
        they ask are in genuine tension and neither answer can be given up.

        The fixed-tolerance shortlist asks which entries match at their
        published cell. That is what makes a simple, few-line, high-symmetry
        phase identifiable at all: halite contributes 8 reflections, and with
        the cell parameter pinned by a 0.10 degree tolerance those 8 lines
        identify it, while hundreds of other rock-salt entries in COD can be
        scaled to fit them if the cell is allowed to float. Measured: replacing
        the fixed-tolerance shortlist with the scale-tolerant one lost halite
        from the three-phase mixture entirely and moved corundum from rank 11 to
        24.

        The scale-tolerant shortlist asks which entries would match under some
        single consistent cell scaling. That is what makes a phase measured far
        from its reference entry's conditions findable at all -- with only the
        fixed-tolerance route, a 1% cell mismatch loses both corundum and rutile
        from the same mixture even with the refinement enabled at 2%.

        Keeping both, each with its own budget, means nothing that was findable
        before can be displaced by the new route, and vice versa. The final
        scoring then judges all of them on equal terms.
        """
        tight_heap, scaled_heap = heaps
        entered = False
        score = self._coarse_score_tight(th2_list, norm_i_list)
        if score is not None:
            self._serial += 1
            self._shortlist_push(tight_heap, (score, self._serial) + tail)
            entered = True
        if self._cs_admit is not None:
            score = self._coarse_score_scaled(th2_list, norm_i_list)
            if score is not None:
                self._serial += 1
                self._shortlist_push(scaled_heap, (score, self._serial) + tail)
                entered = True
        return entered

    def _merged_shortlist(self, heaps):
        """Both shortlists best-first, with entries that qualified on both routes
        refined only once."""
        merged = []
        seen = set()
        for item in sorted(heaps[0] + heaps[1], key=lambda it: it[0], reverse=True):
            key = item[3]
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
        return merged

    def _coarse_score_scaled(self, th2, norm_i):
        """Shortlisting score under a freely-chosen uniform cell scaling: asks
        each of the candidate's strong lines which scaling would place it on an
        observed peak, and scores the largest set of lines that agree.

        See _build_scale_consistency_tables for why agreement, rather than how
        many lines fall inside a window, is the discriminating quantity once the
        cell is allowed to float.
        """
        admit = self._cs_admit
        if admit is None:
            return None
        th2_list = th2.tolist() if hasattr(th2, 'tolist') else list(th2)
        i_list = norm_i.tolist() if hasattr(norm_i, 'tolist') else list(norm_i)
        n = len(th2_list)
        top_n = 8 if n > 8 else n
        if top_n < n:
            order = sorted(range(n), key=lambda k: i_list[k])[n - top_n:]
        else:
            order = range(n)
        scale_tbl = self._cs_scale
        eps_tbl = self._cs_eps
        cs_res = self.SCALE_TABLE_RESOLUTION
        cs_max = len(admit) - 1
        svals = []
        ivals = []
        evals = []
        for k in order:
            idx = int(th2_list[k] * cs_res)
            if idx < 0:
                idx = 0
            elif idx > cs_max:
                idx = cs_max
            if admit[idx] > 0.0:
                continue
            s = scale_tbl[idx]
            if s <= 0.0:
                continue
            svals.append(s)
            ivals.append(i_list[k])
            evals.append(eps_tbl[idx])
        n_s = len(svals)
        if n_s < 2:
            return None
        # Largest mutually consistent group, taking each line's own precision
        # into account. At most 8 values, so the pairwise sweep is 64
        # comparisons -- cheaper than sorting plus a windowed pass, and it lets
        # the tolerance be per-pair rather than global.
        best_count = 0
        best_intensity = 0.0
        for a in range(n_s):
            s_a = svals[a]
            eps_a = evals[a]
            count = 0
            total = 0.0
            for b in range(n_s):
                # The looser of the two precisions, not their sum: summing lets
                # two poorly-constrained low-angle lines accept a disagreement
                # twice as large as either one justifies.
                limit_s = eps_a if eps_a > evals[b] else evals[b]
                gap = abs(svals[b] - s_a)
                if gap <= limit_s:
                    count += 1
                    # Graded by how closely this line agrees, mirroring the
                    # fixed-tolerance score's (1 - d/tol) weighting. Adding the
                    # raw intensity instead lets an entry with strong lines
                    # outrank a better-agreeing one, and measured on the
                    # three-phase mixture that alone pushed all three known
                    # phases below the shortlist cutoff.
                    total += ivals[b] * (1.0 - (gap / limit_s))
            if count > best_count or (count == best_count and total > best_intensity):
                best_count = count
                best_intensity = total
        if best_count < 2:
            return None
        return (best_count * 1000.0) + best_intensity

    def _coarse_score_tight(self, th2, norm_i):
        # Deliberately pure Python from here down (no numpy), operating on
        # at most ~24 elements: this runs once per candidate row that passes
        # the earlier vectorized filtering, i.e. potentially hundreds of
        # thousands of times per search over a large database. Profiling
        # showed numpy's per-call dispatch overhead (argpartition, clip,
        # rint, astype, boolean masking, fancy indexing) dominates actual
        # compute time at this array size -- a plain Python loop over lists
        # is faster here even though it looks like a step backwards.
        th2_list = th2.tolist() if hasattr(th2, 'tolist') else list(th2)
        i_list = norm_i.tolist() if hasattr(norm_i, 'tolist') else list(norm_i)
        n = len(th2_list)
        top_n = 8 if n > 8 else n
        if top_n < n:
            order = sorted(range(n), key=lambda k: i_list[k])[n - top_n:]
        else:
            order = range(n)
        dist_table = self.dist_table_list
        resolution = self.resolution
        max_idx_m1 = self.max_idx - 1
        tol = self.tol_2th
        matched_count = 0
        intensity_term = 0.0
        for k in order:
            idx = int(round(th2_list[k] * resolution))
            if idx < 0:
                idx = 0
            elif idx > max_idx_m1:
                idx = max_idx_m1
            d = dist_table[idx]
            if d <= tol:
                matched_count += 1
                intensity_term += i_list[k] * (1.0 - (d / tol))
        if matched_count < 2:
            return None
        return (matched_count * 1000.0) + intensity_term

    def _d_scale_candidates(self, th2, norm_i, max_out=4):
        """Plausible uniform cell scalings s (d_sample = s * d_reference)
        for this candidate, best first.

        A reference entry is a structure determined at one particular
        temperature and composition. The same phase measured warmer, colder,
        or with a little substitution has a cell scaled by a few tenths of a
        percent to a couple of percent, which shifts EVERY line by an amount
        growing as tan(theta) -- so a fixed 2theta window cannot absorb it.
        Measured on a real case: the cubic CsSnCl3 perovskite formed above
        350 K refines to a = 5.594 A while the closest COD entry sits at
        5.5592 A; every line is off by 0.10-0.22 degrees, the phase scores
        below the acceptance threshold, and the correct answer is simply
        absent from the result list. Refining one scale against many lines
        is what established search-match packages do, and cannot manufacture
        a match out of nothing.

        Sample displacement and zero error are deliberately NOT modelled:
        they shift lines as cos(theta) rather than tan(theta), belong to the
        instrument rather than to the phase, and would be identical for every
        candidate -- fitting them per candidate would let a wrong entry buy
        agreement it has not earned.

        Each (candidate line, experimental peak) pairing is consistent with a
        whole INTERVAL of scale factors: the ones that land that line inside
        that peak's tolerance window. Scales worth trying are those lying
        inside many such intervals at once, so this is a maximum-overlap
        sweep -- exact, and cheap at this size. Several are returned rather
        than one because maximum overlap is only a proxy; _final_score picks
        between them on the actual score.
        """
        smax = self.max_d_scale
        if smax <= 0.0 or th2.size < 3:
            return []
        # Work in sin(theta): d = lam / (2 sin(theta)) makes a scale on d
        # exactly a reciprocal scale on sin(theta), with no small-angle
        # approximation anywhere.
        sin_c = np.sin(np.radians(th2 / 2.0))
        sin_e = self.exp_sin_theta
        # Only the strong lines vote. A weak reference line near a weak
        # experimental peak is the least reliable evidence of the cell
        # metric, and there are many of them, so letting every line vote
        # lets noise outvote signal.
        order = np.argsort(norm_i)[::-1][:16]
        half_tol = np.radians(self.tol_2th / 2.0)
        pairs = []
        for k in order:
            sc = float(sin_c[k])
            if sc <= 1e-9:
                continue
            w = float(norm_i[k])
            lo_all = sc / (1.0 + smax)
            hi_all = sc / (1.0 - smax) if smax < 1.0 else float('inf')
            j0 = int(np.searchsorted(sin_e, lo_all, side='left'))
            j1 = int(np.searchsorted(sin_e, hi_all, side='right'))
            for j in range(j0, j1):
                se = float(sin_e[j])
                if se <= 1e-9:
                    continue
                th_e = math.asin(min(1.0, se))
                s_hi = sc / max(math.sin(max(th_e - half_tol, 1e-9)), 1e-9)
                s_lo = sc / max(math.sin(min(th_e + half_tol, math.pi / 2)), 1e-9)
                s_lo = max(s_lo, 1.0 - smax)
                s_hi = min(s_hi, 1.0 + smax)
                if s_lo < s_hi:
                    pairs.append((s_lo, s_hi, w, sc / se))
        if not pairs:
            return []
        events = []
        for lo, hi, wt, _ in pairs:
            events.append((lo, wt))
            events.append((hi, -wt))
        events.sort()
        segments = []
        run = 0.0
        for idx in range(len(events) - 1):
            run += events[idx][1]
            a, b = events[idx][0], events[idx + 1][0]
            if b > a and run > 0.0:
                segments.append((run, a, b))
        if not segments:
            return []
        segments.sort(key=lambda t: -t[0])
        out = []
        for _, a, b in segments:
            mid = 0.5 * (a + b)
            # Within the winning region, the pairs that actually cover it
            # give a better value than the region's midpoint: their median
            # ratio, robust to the one or two overlapped lines any real
            # mixture contributes.
            covering = [c for lo, hi, _, c in pairs if lo <= mid <= hi]
            s_val = float(np.median(covering)) if covering else mid
            s_val = min(max(s_val, 1.0 - smax), 1.0 + smax)
            if abs(s_val - 1.0) <= 1e-9:
                continue
            if all(abs(s_val - prev) > 2.0e-4 for prev in out):
                out.append(s_val)
            if len(out) >= max_out:
                break
        return out

    def _final_score(self, th2, norm_i, return_scale=False):
        """Best score over the candidate cell scalings, including no scaling.

        The scale that maximises how many tolerance windows a candidate's
        lines fall into is not the same as the scale that maximises the
        score -- coverage, missing strong lines and unexplained experimental
        peaks all pull differently. So the sweep only PROPOSES a handful of
        scales and the real scoring function decides between them. Scoring
        the unscaled pattern is always among them, which is what makes this
        safe: a candidate can only score higher than it did before the
        refinement existed, never lower.
        """
        if th2.size < 2 or norm_i.size < 2:
            return (None, 1.0) if return_scale else None
        best_val, best_scale = self._score_attenuated(th2, norm_i), 1.0
        if self.max_d_scale > 0.0:
            for s in self._d_scale_candidates(th2, norm_i):
                # sin(theta) scales as 1/s, and arcsin is applied to the
                # scaled value rather than the angle, so the shift stays
                # correct right up to back-reflection.
                sin_s = np.clip(np.sin(np.radians(th2 / 2.0)) / s, -1.0, 1.0)
                t2s = np.degrees(2.0 * np.arcsin(sin_s))
                order = np.argsort(t2s)
                val = self._score_attenuated(t2s[order], norm_i[order])
                if val is None:
                    continue
                # A candidate that fits at its own published cell is better
                # evidence than one needing the cell stretched, so stretching
                # costs a little. It breaks ties toward the unstretched entry
                # without letting a near-miss outrank a phase that genuinely
                # fits after an ordinary expansion.
                #
                # Charged per unit of actual stretching rather than as a
                # fraction of the permitted range, which is what it used to be.
                # The old form made the penalty depend on a user setting in the
                # wrong direction: raising the allowance from 1.5% to 3% halved
                # the cost charged to every candidate, so widening the search
                # quietly weakened the very term that keeps a stretched
                # near-miss below an entry that fits as published. The rate is
                # set so that, at the default 1.5% allowance, a candidate
                # stretched to the limit is charged exactly what it was before.
                val *= 1.0 - min(self.d_scale_penalty_rate * abs(s - 1.0),
                                 self.D_SCALE_PENALTY_CAP)
                if best_val is None or val > best_val:
                    best_val, best_scale = val, s
        return (best_val, best_scale) if return_scale else best_val

    # Fall-off of the measured intensities with angle, exp(-b sin^2(theta)),
    # tried for every candidate, and the share of the score each unit of b
    # costs. Chosen on 25 patterns of known composition; anything between 3
    # and 10% ranks their phases almost identically.
    ATTENUATION_TRIALS = (1.0, 2.0, 3.0)
    ATTENUATION_PENALTY = 0.06

    def _score_attenuated(self, th2, norm_i):
        """Best score over a few fall-offs of intensity with angle, none
        included.

        Calculated intensities assume an ideal specimen. Absorption in a flat
        sample and its holder measured in transmission, and thermal motion the
        entry does not record, weaken the high-angle lines further, and the common
        intensity scale then settles between the strong low-angle lines and
        the weak high-angle ones, matching neither. Measured on SRM 640d
        silicon in transmission, whose lines above 90 degrees are three to
        twenty-five times weaker than calculated: silicon came 21st, behind
        Cu2SnS3. As with the cell scaling, the score chooses, so no candidate
        scores lower for it, and a larger correction costs more."""
        best = self._score_core(th2, norm_i)
        if best is None:
            return None
        s2 = np.sin(np.radians(th2 / 2.0)) ** 2
        for b in self.ATTENUATION_TRIALS:
            weakened = norm_i * np.exp(-b * s2)
            val = self._score_core(th2, weakened / weakened.max() * 1000.0)
            if val is not None:
                best = max(best, val * (1.0 - self.ATTENUATION_PENALTY * b))
        return best

    def _score_core(self, th2, norm_i):
        """Score this candidate against the experimental peaks as given,
        with no cell scaling. Kept separate so _final_score can call it once
        per trial scale."""
        if th2.size < 2 or norm_i.size < 2:
            return None
        pos = np.searchsorted(self.exp_2th, th2)
        left_idx = np.clip(pos - 1, 0, self.exp_2th.size - 1)
        right_idx = np.clip(pos, 0, self.exp_2th.size - 1)
        left_dist = np.abs(th2 - self.exp_2th[left_idx])
        right_dist = np.abs(th2 - self.exp_2th[right_idx])
        use_right = right_dist < left_dist
        best_idx = np.where(use_right, right_idx, left_idx)
        best_dist = np.where(use_right, right_dist, left_dist)
        matched = best_dist <= self.tol_2th
        matched_count = int(np.count_nonzero(matched))
        if matched_count < 2:
            return None
        cand_sum = float(np.sum(norm_i))
        if cand_sum <= 0:
            return None
        cand_weights = norm_i / cand_sum
        cand_match_strength = np.zeros_like(norm_i, dtype=float)
        exp_hit_strength = np.zeros_like(self.exp_int_norm, dtype=float)
        matched_idx = np.where(matched)[0]

        # Put the two patterns on a common intensity scale before comparing
        # them. Each is normalised to its own maximum, which is only
        # equivalent for a pure single-phase sample: in a mixture a minor
        # phase contributes a small share of the total scattering, so its
        # lines -- scaled to ITS strongest -- sit on experimental peaks that
        # are a fraction of the pattern's strongest, and every match is
        # scored as an intensity disagreement no matter how well the phase
        # actually fits. Measured on a real three-phase mixture: corundum
        # matched 18 of its 29 lines and still scored a candidate coverage
        # of 0.155, against 0.605 for a spurious phase matching 8 of 10,
        # which pushed the true phase to 45th place. Established
        # search-match packages optimise this scale factor for the same
        # reason. The median of the matched ratios is used rather than a
        # least-squares scale so that a line overlapped by another phase --
        # ordinary in a mixture -- cannot drag the scale with it.
        scale = 1.0
        if matched_idx.size:
            ratios = [self.exp_int_norm[int(best_idx[i])] / norm_i[i]
                      for i in matched_idx if norm_i[i] > 1e-9]
            if ratios:
                scale = float(np.median(ratios))
                if not np.isfinite(scale) or scale <= 0:
                    scale = 1.0

        for idx in matched_idx:
            exp_idx = int(best_idx[idx])
            dist_weight = np.exp(-0.5 * (best_dist[idx] / self.match_sigma) ** 2)
            scaled_cand = norm_i[idx] * scale
            int_ratio = min(scaled_cand, self.exp_int_norm[exp_idx]) / max(scaled_cand, self.exp_int_norm[exp_idx], 1e-9)
            strength = float(dist_weight * int_ratio)
            cand_match_strength[idx] = strength
            if strength > exp_hit_strength[exp_idx]:
                exp_hit_strength[exp_idx] = strength
        candidate_coverage = float(np.sum(cand_weights * cand_match_strength))
        # Corrected for chance: with N experimental peaks each opening a
        # +/-tol window, a fraction self.p_chance of ANY candidate's lines
        # falls inside some window purely at random (0.28 for a 145-peak
        # pattern at 0.1 degrees over a 100-degree range -- not a small
        # effect). Uncorrected, a high-symmetry phase with a handful of
        # lines scores near 1.0 on coincidence alone, which is exactly how
        # spurious cubic phases outranked a real minor phase in a
        # three-phase mixture benchmark. Rescaling to the excess over chance
        # leaves a genuine match essentially untouched while collapsing a
        # coincidental one.
        candidate_coverage = max(0.0, (candidate_coverage - self.p_chance) / (1.0 - self.p_chance))
        exp_coverage = float(np.sum(self.exp_weights * exp_hit_strength))
        strong_missing = float(np.sum(cand_weights[(~matched) & (norm_i >= 150.0)]))
        strong_exp_mask = self.exp_int_norm >= self.strong_exp_threshold
        unexplained_exp = float(np.sum(self.exp_weights[strong_exp_mask] * (1.0 - exp_hit_strength[strong_exp_mask])))
        # How much independent evidence supports this candidate, counted as
        # matches IN EXCESS of what chance alone predicts for a candidate
        # with this many lines. Rewarding the raw matched count instead
        # systematically favours structurally complex phases: a double
        # perovskite carrying 200 calculated lines matches many experimental
        # peaks by coincidence, and its ~150 weak unmatched lines cost it
        # almost nothing, since only lines above 15% relative intensity are
        # penalised. Measured on a real three-phase mixture, the raw count
        # put Sr2MnSbO6, SrLaTa2(NO)3, CaZrO3 and several double perovskites
        # above all three phases actually present, with corundum pushed to
        # 45th. Subtracting the chance expectation removes that advantage:
        # a line-rich candidate must beat a correspondingly higher bar.
        #
        # Observed peaks are counted, not candidate lines: the split lines of a
        # superstructure fall several to one peak, and counting each of them
        # credited Cu2SnS3 with some fifty matches on the nine peaks of silicon.
        peaks_matched = np.unique(best_idx[matched_idx]).size
        expected_by_chance = min(th2.size, self.exp_2th.size) * self.p_chance
        excess_matched = max(0.0, peaks_matched - expected_by_chance)
        evidence = 1.0 - math.exp(-excess_matched / 8.0)
        top_cand_idx = int(np.argmax(norm_i))
        top_exp_idx = int(np.argmax(self.exp_int_norm))
        top_bonus = 0.0
        top_dist = abs(th2[top_cand_idx] - self.exp_2th[top_exp_idx])
        if top_dist <= self.tol_2th:
            top_int_ratio = min(norm_i[top_cand_idx], self.exp_int_norm[top_exp_idx]) / max(norm_i[top_cand_idx], self.exp_int_norm[top_exp_idx], 1e-9)
            top_bonus = 0.06 * top_int_ratio
        score = (0.50 * candidate_coverage + 0.24 * exp_coverage + 0.20 * evidence
                 - 0.30 * strong_missing - 0.18 * unexplained_exp + top_bonus)
        # A candidate that fits at its own published cell is better evidence
        # than one that needs the cell stretched, so stretching costs a
        # little. Kept small on purpose: it breaks ties toward the
        # unstretched entry without letting a near-miss outrank a phase that
        # genuinely fits after a physically ordinary thermal expansion.
        return max(0.0, min(score, 1.0)) * 100.0


    def _include_sql_clause(self, formula_expr):
        """SQL fragment restricting the line index to the included elements.

        Deliberately coarse: LIKE is case-insensitive for ASCII, so '%Cs%'
        also matches the "CS" in a formula like HgCSNCl. That is the safe
        direction -- the clause must never drop an entry the exact filter
        would have kept, and _formula_allowed still applies the precise
        regex to whatever survives.

        Excluded elements are NOT expressed here for the mirror-image
        reason: a coarse NOT LIKE would drop entries the exact filter would
        have accepted, so exclusion stays in _formula_allowed alone.
        """
        if not self.include_groups or not formula_expr or formula_expr == "''":
            return "", []
        parts, params = [], []
        for group in self.include_groups:
            # Alternatives are OR'd inside their group, groups AND'd together,
            # matching what _formula_allowed then checks exactly.
            parts.append("(" + " OR ".join(f"{formula_expr} LIKE ?" for _ in group) + ")")
            params.extend(f"%{el}%" for el in group)
        # "Nothing else" is worth stating here too: otherwise the entries that
        # are thrown out later have already taken the places in the shortlist.
        # An upper-case letter that starts none of the allowed symbols can only
        # belong to another element, so this drops nothing it should keep.
        if self.only_elements:
            starts = {el[0] for el in self.only_elements}
            others = "".join(c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in starts)
            if others:
                parts.append(f"{formula_expr} NOT GLOB ?")
                params.append(f"*[{others}]*")
        return " AND ".join(parts), params

    def _indexed_candidate_ids(self, conn, limit=6000, formula_expr=None):
        """Entry ids worth scoring, from the inverted line index.

        Without the index every search re-derives 2theta for every line of
        every entry -- ~10^8 Python-level iterations over a 500k-entry
        database. The index (see build_line_index.py) instead answers "which
        entries have a strong line near this d-spacing", so only entries that
        share lines with the experimental pattern are ever loaded. Returns
        None when the database has no index, in which case the caller falls
        back to the full scan.

        Candidates are ranked by the summed product of the experimental
        peak's intensity and the matching reference line's, so an entry that
        matches several strong peaks outranks one brushing a single weak one.
        """
        cur = conn.cursor()
        try:
            cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='line_index' LIMIT 1")
            if cur.fetchone() is None:
                return None
        except Exception:
            return None

        d_scale = 500.0  # 0.002 A buckets, matching build_line_index.py
        half_tol_rad = math.radians(self.tol_2th / 2.0)

        # Trial cell scalings to retrieve at. Retrieval runs before the scaling
        # refinement, so an entry whose published cell differs from the
        # specimen's by more than the angular tolerance cannot be reached by
        # windows centred on the observed d-spacings alone -- corundum's 2.55 A
        # line needs a 0.0255 A window at a 1% mismatch and gets 0.0070 A.
        #
        # Widening each window by max_d_scale * d was measured to be the wrong
        # answer: it reaches the entry but dilutes the ranking so badly that the
        # 6000 slots fill with line-rich entries, and on the three-phase mixture
        # both rutile entries stopped being retrieved at all even with no
        # mismatch at any scaling. Every window covering seven times more of the
        # index means every entry accumulates more, so the sum stops separating
        # them.
        #
        # Instead the same tight windows are offered at several discrete trial
        # scalings, and each entry is ranked by its best single scaling rather
        # than by everything it touches across all of them. Each trial stays as
        # selective as the original query, and an entry matching scattered lines
        # at inconsistent scalings can no longer accumulate across them.
        if self.max_d_scale > 0:
            # Spaced closely enough that consecutive trials' windows overlap for
            # the low-to-middle angle lines that anchor retrieval, and capped at
            # nine trials so the cost stays bounded.
            step = max(0.005, self.max_d_scale / 4.0)
            n_side = int(round(self.max_d_scale / step))
            trial_scales = [1.0 + step * k for k in range(-n_side, n_side + 1)]
        else:
            trial_scales = [1.0]

        windows = []
        for th2, inten in zip(self.exp_2th.tolist(), self.exp_int_norm.tolist()):
            theta = math.radians(th2 / 2.0)
            sin_t = math.sin(theta)
            if sin_t <= 1e-6:
                continue
            d = self.lam / (2.0 * sin_t)
            if not (self.d_min <= d <= self.d_max):
                continue
            # d = lam / (2 sin(theta))  =>  |dd| = d * cot(theta) * |dtheta|
            tan_t = math.tan(theta)
            delta_d = abs(d / tan_t) * half_tol_rad if tan_t > 1e-9 else d
            delta_d = min(delta_d, 0.5)
            for si, s in enumerate(trial_scales):
                # d_observed = s * d_reference, so the reference line this peak
                # would come from under trial scaling s sits at d / s.
                d_ref = d / s
                windows.append((
                    int(math.floor((d_ref - delta_d) * d_scale)),
                    int(math.ceil((d_ref + delta_d) * d_scale)),
                    si,
                ))
        if not windows:
            return set()

        # Ranked by how much of the CANDIDATE's own strong-line set is present
        # in the data, deliberately not weighted by how tall the matching
        # experimental peaks are. A minor phase matches only weak peaks by
        # definition, so weighting by experimental intensity discriminates
        # against exactly the phases that are hardest to find -- measured
        # directly: a 15%-weight TiO2 in a three-phase mixture fell outside
        # the 6000-candidate shortlist entirely under intensity weighting,
        # and is recovered without it.
        #
        # One aggregate query rather than a lookup per experimental peak:
        # matching a 145-peak pattern touches millions of index rows, and
        # summing them per entry inside SQLite avoids materialising every one
        # of them as a Python tuple (measured ~4x faster than accumulating
        # into a dict here).
        # An element filter restricts the index query itself rather than the
        # shortlist it produces. Post-filtering was measurably wrong: the
        # ranking that fills the 6000 slots knows nothing about the
        # requested elements, so naming them could only ever shrink the
        # result list -- a CsSnCl3 pattern searched with "Cs, Sn, Cl" came
        # back with no hits at all, because the two genuine CsSnCl3 entries
        # never reached the shortlist and the filter then discarded
        # everything that had. Applying the restriction here spends all 6000
        # slots on entries that can actually be accepted.
        inc_sql, inc_params = self._include_sql_clause(formula_expr)
        join_sql = ("JOIN id ON id.id = li.entry_id " if inc_sql else "")
        where_sql = (f"WHERE {inc_sql} " if inc_sql else "")
        try:
            if len(trial_scales) == 1:
                # Exactly the original query, so a search with the refinement
                # disabled retrieves precisely what it always did.
                values_sql = ",".join(["(?,?)"] * len(windows))
                params = [v for w in windows for v in (w[0], w[1])]
                params.extend(inc_params)
                params.append(int(limit))
                cur.execute(
                    f"WITH ew(lo, hi) AS (VALUES {values_sql}) "
                    "SELECT li.entry_id, SUM(li.rel_i) AS s "
                    "FROM ew JOIN line_index li ON li.d_key BETWEEN ew.lo AND ew.hi "
                    f"{join_sql}{where_sql}"
                    "GROUP BY li.entry_id ORDER BY s DESC LIMIT ?",
                    params,
                )
            else:
                # Summed per (entry, trial scaling) and then reduced by MAX, so
                # each entry is ranked by the single scaling that suits it best.
                # Summing across scalings instead would let an entry whose lines
                # match different scalings accumulate a high total without any
                # one scaling explaining the pattern -- which is exactly the
                # dilution that made a single widened window fail.
                values_sql = ",".join(["(?,?,?)"] * len(windows))
                params = [v for w in windows for v in w]
                params.extend(inc_params)
                params.append(int(limit))
                cur.execute(
                    f"WITH ew(lo, hi, sidx) AS (VALUES {values_sql}) "
                    "SELECT entry_id, MAX(s) AS best FROM ("
                    " SELECT li.entry_id AS entry_id, ew.sidx AS sidx, SUM(li.rel_i) AS s"
                    " FROM ew JOIN line_index li ON li.d_key BETWEEN ew.lo AND ew.hi "
                    f"{join_sql}{where_sql}"
                    " GROUP BY li.entry_id, ew.sidx"
                    ") GROUP BY entry_id ORDER BY best DESC LIMIT ?",
                    params,
                )
            return {row[0] for row in cur.fetchall()}
        except Exception as exc:
            print(f"DEBUG: indexed retrieval failed ({exc!r}), falling back to a full scan.")
            return None

    def _fast_search_blob(self, conn, db_pfx, exp_peaks):
        shortlist = self._new_shortlists()
        cur = conn.cursor()
        schema = self._resolve_schema(conn, db_pfx)
        id_expr = schema['id']
        formula_expr = schema['formula'] or "''"
        name_expr = schema['name'] or "''"

        candidate_ids = self._indexed_candidate_ids(conn, formula_expr=formula_expr)
        if candidate_ids is not None:
            if not candidate_ids:
                return []
            self.progress.emit(
                f"Indexed search on {db_pfx}: {len(candidate_ids)} candidates to score"
            )
            id_list = ",".join(str(int(i)) for i in candidate_ids)
            cur.execute(
                f"SELECT {id_expr}, {formula_expr}, {name_expr}, peaks_blob "
                f"FROM id WHERE {id_expr} IN ({id_list}) AND peaks_blob IS NOT NULL"
            )
        else:
            cur.execute(
                f"SELECT {id_expr}, {formula_expr}, {name_expr}, peaks_blob "
                "FROM id WHERE peaks_blob IS NOT NULL"
            )
        d_min, d_max = self.d_min, self.d_max
        th_lo, th_hi = self.exp_min - 0.75, self.exp_max + 0.75
        for step, row in enumerate(cur, start=1):
            if not self._is_running:
                break
            if step % 25000 == 0:
                self.progress.emit(f"Fast scan {db_pfx}: {step} rows processed, {len(shortlist)} shortlisted")
            cod_id = row[0]
            formula = row[1] if row[1] else "Unknown"
            if not self._formula_allowed(formula):
                continue
            mineral = row[2] if row[2] else ""
            blob = row[3]
            if blob is None:
                continue
            try:
                arr = np.frombuffer(blob, dtype=np.float32).reshape(-1, 3)
            except Exception:
                continue
            if arr.size == 0 or arr.shape[1] != 3:
                continue
            d_vals = arr[:, 0]
            i_vals = arr[:, 1]
            # Filtering + top-24-by-intensity selection done in pure Python
            # (one .tolist() call) instead of the ~15 numpy calls the
            # vectorized version needed per row (isfinite x3, comparisons,
            # boolean ANDs, count_nonzero, fancy indexing, nanmax,
            # argpartition). This loop runs once per database row -- hundreds
            # of thousands of times per search over a large database -- where
            # numpy's per-call dispatch overhead dominates actual compute
            # time on arrays this small (same tradeoff as _coarse_score,
            # see its comment).
            #
            # The blob's 3rd column is a 2theta value frozen in at compile
            # time using whatever wavelength the database was built with
            # (always Cu Kalpha1, 1.54056 A, for anything produced by this
            # app's own COD sync). It is intentionally ignored here and
            # recomputed fresh from the wavelength-independent d-spacing
            # (column 1) using self.lam -- the wavelength actually selected
            # for THIS search. Using the stale stored value instead silently
            # broke every search run with any radiation other than Cu Kalpha1
            # (Mo/Co/Ag, or any of the Kalpha weighted-average options): the
            # mismatch between compile-time and search-time wavelength grows
            # with angle and pushes genuine matches outside tolerance --
            # confirmed on a real Y2O3 pattern where several strong lines'
            # stored-vs-correct 2theta differed by up to 0.095 degrees, more
            # than the default 0.10-degree matching tolerance itself.
            lam = self.lam
            lam_half = lam / 2.0
            filtered = []
            for d, i in zip(d_vals.tolist(), i_vals.tolist()):
                if not (math.isfinite(d) and math.isfinite(i)):
                    continue
                if d < d_min or d > d_max or d <= lam_half:
                    continue
                ratio = lam / (2.0 * d)
                ratio = 1.0 if ratio > 1.0 else (-1.0 if ratio < -1.0 else ratio)
                th2 = math.degrees(2.0 * math.asin(ratio))
                if not math.isfinite(th2) or th2 < th_lo or th2 > th_hi:
                    continue
                filtered.append((d, i, th2))
            if len(filtered) < 3:
                continue
            i_max = max(t[1] for t in filtered)
            if i_max <= 0:
                continue
            top_n = 24 if len(filtered) > 24 else len(filtered)
            top = heapq.nlargest(top_n, filtered, key=lambda t: t[1])
            scale = 1000.0 / i_max
            th2_top_list = [t[2] for t in top]
            norm_i_top_list = [t[1] * scale for t in top]
            th2_top = np.asarray(th2_top_list, dtype=float)
            norm_i_top = np.asarray(norm_i_top_list, dtype=float)
            # No longer prefixed with the source database's abbreviated
            # filename (e.g. "[STA]") -- that prefix leaked all the way into
            # confirmed-phase names, the Williamson-Hall phase groupings, and
            # any exported figures, with no benefit for the common case of a
            # single loaded database. The `unique_name`/`[ID ...]` fallback
            # below already disambiguates genuine name collisions across
            # multiple loaded databases without needing this on every result.
            display_name = f"{mineral} - {formula}" if mineral else formula
            self._shortlist_consider(
                shortlist, th2_top_list, norm_i_top_list,
                (display_name, cod_id, d_vals.copy(), i_vals.copy(), th2_top, norm_i_top))
        results = []
        for _, _, display_name, cod_id, db_d, db_i, th2_eval, i_eval in self._merged_shortlist(shortlist):
            full = self._full_lines(db_d, db_i)
            if full is not None:
                th2_eval, i_eval = full
            final_score, d_scale = self._final_score(th2_eval, i_eval, return_scale=True)
            if final_score is None or final_score < 12.0:
                continue
            unique_name = self._unique_result_name(display_name, cod_id, db_pfx)
            results.append((unique_name, final_score, cod_id, db_d, db_i, d_scale))
        return results

    def _legacy_search(self, conn, db_pfx, exclude_blob=False):
        shortlist = self._new_shortlists()
        schema = self._resolve_schema(conn, db_pfx)
        if not schema['dvalue'] or not schema['intensity']:
            return []
        id_expr = schema['id']
        formula_expr = schema['formula'] or "''"
        name_expr = schema['name'] or "''"
        where_pat = self._pattern_where_clause(schema, exclude_blob=exclude_blob)
        cur = conn.cursor()
        cur.execute(
            f"SELECT {id_expr}, {formula_expr}, {name_expr}, {schema['dvalue']}, {schema['intensity']} "
            f"FROM id WHERE {where_pat}"
        )
        for step, row in enumerate(cur, start=1):
            if not self._is_running:
                break
            if step % 10000 == 0:
                self.progress.emit(f"Legacy scan {db_pfx}: {step} rows processed, {len(shortlist)} shortlisted")
            cod_id = row[0]
            formula = row[1] if row[1] else "Unknown"
            if not self._formula_allowed(formula):
                continue
            mineral = row[2] or ""
            db_d = np.fromstring(row[3], sep=',')
            db_i = np.fromstring(row[4], sep=',')
            if db_d.size == 0:
                continue
            if not np.any((db_d >= self.d_min) & (db_d <= self.d_max)):
                continue
            prepared = self._prepare_candidate(db_d, db_i)
            if prepared is None:
                continue
            th2_eval, i_eval = prepared
            display_name = f"{mineral} - {formula}" if mineral else formula
            self._shortlist_consider(
                shortlist, th2_eval, i_eval,
                (display_name, cod_id, db_d, db_i, th2_eval, i_eval))
        shortlisted = self._merged_shortlist(shortlist)
        if not shortlisted:
            return []
        total_shortlisted = len(shortlisted)
        results = []
        for idx, (_, _, display_name, cod_id, db_d, db_i, th2_eval, i_eval) in enumerate(shortlisted, start=1):
            if idx % 50 == 0:
                self.progress.emit(f"Legacy refine {db_pfx}: {idx}/{total_shortlisted}")
            full = self._full_lines(db_d, db_i)
            if full is not None:
                th2_eval, i_eval = full
            final_score, d_scale = self._final_score(th2_eval, i_eval, return_scale=True)
            if final_score is None or final_score < 12.0:
                continue
            unique_name = self._unique_result_name(display_name, cod_id, db_pfx)
            results.append((unique_name, final_score, cod_id, db_d, db_i, d_scale))
        return results

    def _unique_result_name(self, display_name, cod_id, db_pfx):
        """A result name no other result of this search already carries.

        The name is the key the results table, the preview and confirmation
        use to find an entry's pattern and ID, so two results sharing one
        silently resolve to whichever was stored last. The set is kept for
        the whole search, not per database: two loaded databases (COD and a
        locally built one, say) routinely hold entries with the same formula,
        and a per-database set let them through under one name -- the table
        then showed two rows while both led to the same entry."""
        name = display_name
        if name in self._used_names:
            name = f"{display_name} [ID {cod_id}]"
        if name in self._used_names:
            # Same entry ID in two databases, e.g. two copies of COD loaded.
            name = f"{display_name} [ID {cod_id}, {db_pfx}]"
        self._used_names.add(name)
        return name

    @staticmethod
    def _phase_key(display_name):
        """Group key for entries that are the same phase, so that repeated
        depositions of one compound collapse onto a single key."""
        name = re.sub(r'\s*\[ID\s+\d+[^\]]*\]', '', str(display_name))
        formula = name.split(" - ")[-1].strip()
        return formula.lower()

    def _interleave_by_phase(self, results):
        """Order the list so the best entry of each distinct phase comes
        first, then each phase's second-best, and so on.

        COD holds a compound many times over -- independent redeterminations
        of the same structure -- and on a good match all of them score well
        together, so a mixture's second and third phases are pushed far down
        the list behind ten near-identical records of the first. Measured on a
        real 1:1:1 Al2O3/TiO2/NaCl mixture: halite sat at 15th with every
        place above it but four taken by further corundum and rutile entries.
        Established search-match packages collapse those repeats for the same
        reason, to keep minor phases visible.

        Nothing is hidden or merged: every entry stays in the list with its
        own score, the duplicates simply move below the first appearance of
        each other phase.
        """
        if not results:
            return results
        seen = set()
        best_of_each, remainder = [], []
        for item in results:            # already sorted best-first
            key = self._phase_key(item[0])
            if key in seen:
                remainder.append(item)
            else:
                seen.add(key)
                best_of_each.append(item)
        # Two sections, each in descending score: the distinct phases ranked
        # against one another, then the further records of phases already
        # listed. Emitting strictly round-robin instead would interleave a
        # strong phase's second record among much weaker first records, so the
        # score column would rise and fall down the list and read as an error.
        return best_of_each + remainder

    def _limit_results(self, results, top_phases=10, extra=100):
        """The first results_limit of the interleaved list, plus the further
        records of its leading phases that the limit would cut off.

        Those records are what "Confirm the best-determined entry of that
        phase" chooses from, and it can only see what is listed. When many
        distinct phases qualify, their first records alone fill the limit: on
        the Al2O3/TiO2/NaCl mixture the only halite left was one without
        displacement parameters."""
        kept, rest = results[:self.results_limit], results[self.results_limit:]
        leading = {self._phase_key(r[0]) for r in kept[:top_phases]}
        return kept + [r for r in rest if self._phase_key(r[0]) in leading][:extra]

    def run(self):
        try:
            exp_peaks = list(zip(self.exp_2th, self.exp_int))
            self._used_names = set()
            all_results = []
            db_count = 0
            for db_path in self.db_paths:
                if not self._is_running:
                    break
                if not db_path or not os.path.exists(db_path):
                    continue
                db_count += 1
                db_pfx = os.path.basename(db_path).split('.')[0][:3].upper()
                self.progress.emit(f"Checking {db_pfx}...")
                conn = sqlite3.connect(f"file:{os.path.abspath(db_path)}?mode=ro", uri=True, timeout=2.0)
                try:
                    cur = conn.cursor()
                    try:
                        cur.execute("PRAGMA query_only = ON")
                        cur.execute("PRAGMA temp_store = MEMORY")
                        cur.execute("PRAGMA cache_size = -200000")
                        cur.execute("PRAGMA mmap_size = 268435456")
                        cur.execute("PRAGMA busy_timeout = 1500")
                    except Exception:
                        pass
                    cur.execute("PRAGMA table_info(id)")
                    cols = [row[1] for row in cur.fetchall()]
                    has_blob = 'peaks_blob' in cols
                    has_blob_data = False
                    if has_blob:
                        cur.execute("SELECT COUNT(*) FROM id WHERE peaks_blob IS NOT NULL")
                        blob_count = cur.fetchone()[0]
                        has_blob_data = blob_count > 0
                    # NOTE: a database can contain a mix of rows that already have a
                    # peaks_blob and rows that only have legacy dvalue/intensita strings
                    # (e.g. partially migrated or not yet enriched). Run both paths and
                    # exclude blob rows from the legacy pass so nothing is scored twice
                    # and nothing is silently dropped from the search.
                    if has_blob_data:
                        self.progress.emit(f"Using fast search (BLOB) on {db_pfx}")
                        results = self._fast_search_blob(conn, db_pfx, exp_peaks)
                        all_results.extend(results)
                        # Only worth scanning at all if such rows exist. On a
                        # fully-migrated database none do, and the scan then
                        # walked the whole table to return nothing: measured at
                        # 7.5 to 11.5 s of every single search over the 529k-entry
                        # COD database, several times the cost of the search
                        # itself. This EXISTS test is answered from the partial
                        # index on peaks_blob IS NULL, so it costs nothing when
                        # the answer is no.
                        has_unmigrated = True
                        try:
                            cur.execute(
                                "SELECT 1 FROM id WHERE peaks_blob IS NULL LIMIT 1")
                            has_unmigrated = cur.fetchone() is not None
                        except Exception:
                            pass
                        if has_unmigrated:
                            legacy_results = self._legacy_search(conn, db_pfx, exclude_blob=True)
                            if legacy_results:
                                self.progress.emit(f"Also scanning {db_pfx} entries without a BLOB pattern")
                                all_results.extend(legacy_results)
                    else:
                        self.progress.emit(f"Falling back to legacy method on {db_pfx}")
                        results = self._legacy_search(conn, db_pfx)
                        all_results.extend(results)
                finally:
                    conn.close()
            # Doped/non-stoichiometric entries (fractional formula subscript,
            # e.g. "Y30.4008Tm1.5992O48") are dropped outright rather than
            # merged into a "+N similar patterns" grouping: every candidate
            # stays individually visible and ranked purely by score, so the
            # list is never surprising, but a pure composition is never
            # crowded out of view by an isostructural doped variant that
            # happens to score fractionally higher on peak position alone.
            all_results = _without_doped_variants(all_results)
            all_results.sort(key=lambda x: x[1], reverse=True)
            all_results = self._interleave_by_phase(all_results)
            final_results = self._limit_results(all_results)
            summary = f"Scanned {db_count} DB(s). Found {len(final_results)} matching phases."
            self.finished_search.emit(final_results, summary)
        except Exception as e:
            self.error.emit(str(e))


class UpdateCheckWorker(QThread):
    """Asks GitHub whether a newer release than this build exists.

    Deliberately read-only: it reports what is available and hands the user a
    download, and never replaces the running application itself. Swapping a
    live app bundle out from under itself is the kind of operation that leaves
    a scientific instrument PC with no working install when it goes wrong, and
    on macOS it would also invalidate the bundle's signature.
    """
    result = pyqtSignal(bool, str, str, str)   # update_available, version, notes, asset_url
    failed = pyqtSignal(str)

    def __init__(self, current_version, timeout=10):
        super().__init__()
        self.current_version = current_version
        self.timeout = timeout
        self._is_running = True

    def stop(self):
        self._is_running = False

    def _from_release_page(self):
        """What run() needs, from the public release page instead of the API.

        The page has no such hourly limit: its address redirects to the latest
        tag, and the files of a release have predictable addresses. Only the
        release notes are missing."""
        r = requests.head(GITHUB_RELEASES_PAGE, timeout=self.timeout, allow_redirects=False)
        m = re.search(r"/releases/tag/([^/?#]+)", r.headers.get("location", ""))
        if not m:
            raise IOError("the release page did not name a version. Please try again later.")
        tag = m.group(1)
        name = update_asset_name()
        url = f"https://github.com/{GITHUB_OWNER_REPO}/releases/download/{tag}/{name}"
        found = name and requests.head(url, timeout=self.timeout, allow_redirects=True).ok
        return {"tag_name": tag, "body": "See the release page for what changed.",
                "assets": [{"name": name, "browser_download_url": url}] if found else []}

    def run(self):
        try:
            r = requests.get(
                GITHUB_LATEST_RELEASE_API,
                timeout=self.timeout,
                headers={"Accept": "application/vnd.github+json"},
            )
            if r.status_code == 404:
                # GitHub answers 404 -- not 403 -- for a repository the caller
                # cannot see, so a private repository and one with no release
                # yet are indistinguishable from here. Say both rather than
                # asserting the wrong one.
                self.failed.emit(
                    "No public release is available for Araucaria yet.\n\n"
                    "This check reads the project's public GitHub releases; it will "
                    "start working once a release is published there."
                )
                return
            if r.status_code in (403, 429):
                # GitHub answers 60 such questions an hour for each internet
                # address, which everyone behind one router shares.
                data = self._from_release_page()
            elif not r.ok:
                self.failed.emit(f"GitHub returned HTTP {r.status_code}.")
                return
            else:
                data = r.json()
        except Exception as e:
            self.failed.emit(f"Could not reach GitHub: {e}")
            return

        if not self._is_running:
            return

        latest_tag = str(data.get("tag_name") or "").strip()
        if not latest_tag:
            self.failed.emit("The latest release has no version tag.")
            return

        notes = str(data.get("body") or "").strip()
        wanted = update_asset_name()
        asset_url = ""
        for asset in data.get("assets") or []:
            if str(asset.get("name", "")) == wanted:
                asset_url = str(asset.get("browser_download_url") or "")
                break

        newer = parse_version(latest_tag) > parse_version(self.current_version)
        self.result.emit(newer, latest_tag, notes, asset_url)


class LineIndexBuilderWorker(QThread):
    """Builds the inverted line index for a database that has none.

    Roughly a minute for a 500k-entry database, after which every search on it
    runs about 35x faster (see the LINE_INDEX_* constants for why).
    """
    progress = pyqtSignal(int, int, str)
    finished_build = pyqtSignal(int, str)
    error = pyqtSignal(str)

    def __init__(self, db_path):
        super().__init__()
        self.db_path = db_path
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        conn = None
        read_conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=120)
            cur = conn.cursor()
            ensure_line_index_schema(cur)
            cur.execute("DELETE FROM line_index")
            conn.commit()

            read_conn = sqlite3.connect(self.db_path, timeout=120)
            count_cur = read_conn.cursor()
            count_cur.execute("SELECT COUNT(*) FROM id WHERE peaks_blob IS NOT NULL")
            total = count_cur.fetchone()[0] or 1

            read_cur = read_conn.cursor()
            read_cur.execute("SELECT id, peaks_blob FROM id WHERE peaks_blob IS NOT NULL")

            batch = []
            done = 0
            written = 0
            for entry_id, blob in read_cur:
                if not self._is_running:
                    break
                done += 1
                if blob:
                    try:
                        arr = np.frombuffer(blob, dtype=np.float32).reshape(-1, 3)
                        d = arr[:, 0].astype(float)
                        i = arr[:, 1].astype(float)
                        good = np.isfinite(d) & np.isfinite(i) & (d > 0.3) & (d < 60.0) & (i > 0)
                        d, i = d[good], i[good]
                        if d.size:
                            i_max = float(i.max())
                            if i_max > 0:
                                if d.size > LINE_INDEX_LINES_PER_ENTRY:
                                    keep = np.argpartition(i, -LINE_INDEX_LINES_PER_ENTRY)[-LINE_INDEX_LINES_PER_ENTRY:]
                                    d, i = d[keep], i[keep]
                                keys = np.rint(d * LINE_INDEX_D_SCALE).astype(int).tolist()
                                rel = np.rint(i / i_max * 1000.0).astype(int).tolist()
                                batch.extend((k, int(entry_id), r) for k, r in zip(keys, rel))
                    except Exception:
                        pass
                if len(batch) >= 200_000:
                    cur.executemany("INSERT INTO line_index (d_key, entry_id, rel_i) VALUES (?, ?, ?)", batch)
                    conn.commit()
                    written += len(batch)
                    batch.clear()
                    self.progress.emit(done, total, f"Indexing patterns: {done:,}/{total:,}")
            if batch:
                cur.executemany("INSERT INTO line_index (d_key, entry_id, rel_i) VALUES (?, ?, ?)", batch)
                conn.commit()
                written += len(batch)

            if not self._is_running:
                self.finished_build.emit(0, "Index build cancelled.")
                return

            self.progress.emit(total, total, "Finalising index...")
            cur.execute("ANALYZE line_index")
            conn.commit()
            self.finished_build.emit(written, f"Search index built: {written:,} lines from {done:,} patterns.")
        except Exception as e:
            self.error.emit(str(e))
        finally:
            for c in (read_conn, conn):
                if c is not None:
                    try:
                        c.close()
                    except Exception:
                        pass


class TopasExportWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_export = pyqtSignal(dict, dict, str)  # 3 arguments: cif_data, ds, fdir
    error = pyqtSignal(str)

    def __init__(self, phases, ds, fdir, db_paths=None):
        super().__init__()
        self.phases = phases
        self.ds = ds
        self.fdir = fdir
        self.db_paths = list(db_paths or [])
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        try:
            cif_data = {}
            total = max(1, len(self.phases))
            found_any = False

            for i, ph in enumerate(self.phases, start=1):
                if not self._is_running:
                    break

                phase = ph if isinstance(ph, dict) else {}
                codid = phase.get('cod_id', phase.get('codid', phase.get('id', '')))
                name = phase.get('name', f'Phase {i}')

                self.progress.emit(i, total, f'DOWNLOADING CIFs... {i}/{total} {name[:24]}')

                txt = None

                # Try local DB
                if codid:
                    txt = load_cif_from_local_dbs(self.db_paths, codid)

                # Try COD web
                if not txt and codid:
                    txt = fetch_cif_from_cod(codid)

                if txt and 'data_' in txt[:2000]:
                    cif_data[str(codid)] = txt
                    found_any = True

            if not found_any:
                self.error.emit('No CIF found for the confirmed phases.')
                return

            # Emit with 3 arguments: cif_data, ds, fdir
            self.finished_export.emit(cif_data, self.ds, self.fdir)

        except Exception as e:
            self.error.emit(str(e))


class HklLookupWorker(QThread):
    """Computes hkl-labeled reflections for a single confirmed phase.

    Search-match already computes hkl indices for every simulated peak via
    pymatgen's XRDCalculator (see _compile_pattern_job), but that computation
    discards hkl before the pattern is stored in the reference database (only
    d-spacing/intensity are persisted, to keep the ~520k-entry sync fast).
    Recomputing the pattern here -- once per phase the user actually confirms,
    not for every database entry -- is what makes a per-reflection hkl lookup
    (e.g. on hover) possible without a database schema change.
    """
    finished_hkl = pyqtSignal(str, list)  # cod_id, [(d_spacing, two_theta, hkl_str), ...]
    error = pyqtSignal(str, str)  # cod_id, message

    def __init__(self, cod_id, db_paths=None, wavelength=None):
        super().__init__()
        # Always a str: cod_id may arrive as an int from the database, and the
        # finished/error signals below are declared str -- emitting a mismatched
        # type from a background thread raises, and that second exception (not
        # the original one) is what a caller's except-block around emit() won't
        # catch, since it happens inside the emit call itself.
        self.cod_id = str(cod_id) if cod_id is not None else ""
        self.db_paths = list(db_paths or [])
        self.wavelength = wavelength or "CuKa"

    def stop(self):
        # Short, one-shot, no natural interruption point (like
        # StartupStatsWorker.stop()) -- exists only so closeEvent's uniform
        # "worker.stop(); worker.wait(2000)" cleanup doesn't need a special
        # case for it.
        pass


    def run(self):
        try:
            cif_txt = load_cif_from_local_dbs(self.db_paths, self.cod_id) or fetch_cif_from_cod(self.cod_id)
            if not cif_txt or 'data_' not in cif_txt[:2000]:
                self._safe_emit(self.error, self.cod_id, "CIF not found for hkl lookup.")
                return

            from pymatgen.analysis.diffraction.xrd import XRDCalculator

            # Same reading as the database compilation, so an entry stored
            # after a repair can also have its complete reflection list,
            # preview, RIR and export computed instead of failing here.
            s, _how = structure_from_cif(cif_txt)
            if s is None:
                self._safe_emit(self.error, self.cod_id, f"CIF could not be read: {_how}")
                return

            calc = XRDCalculator(wavelength=self.wavelength)
            patt = calc.get_pattern(s, two_theta_range=PATTERN_TWO_THETA_RANGE)

            results = []
            for two_theta, d, hkl_group in zip(patt.x, patt.d_hkls, patt.hkls):
                indices = set()
                for h in hkl_group:
                    idx = tuple(int(round(v)) for v in h['hkl'])
                    if len(idx) == 4:
                        # Trigonal/hexagonal settings give Miller-Bravais (h k i l),
                        # with i = -(h+k) fully redundant. Drop it so the label
                        # matches the conventional 3-index hkl used on ICDD/PDF
                        # cards and other XRD software (HighScore, Jade, TOPAS),
                        # which is what users compare against.
                        idx = (idx[0], idx[1], idx[3])
                    indices.add(idx)
                # Joining digits with no separator (e.g. "3-1-21") is ambiguous
                # for negative or multi-digit indices -- a space keeps each
                # index legible regardless of sign or magnitude.
                hkl_strs = sorted(" ".join(str(v) for v in idx) for idx in indices)
                results.append((float(d), float(two_theta), ", ".join(hkl_strs[:3])))

            self._safe_emit(self.finished_hkl, self.cod_id, results)
        except Exception as e:
            self._safe_emit(self.error, self.cod_id, str(e))

    def _safe_emit(self, signal, *args):
        # emit() itself can raise (e.g. an argument that doesn't match the
        # signal's declared C++ types). Letting THAT escape run() -- especially
        # from inside an `except` handler, where there is no outer try/except
        # left to catch it -- reaches PyQt6's default unhandled-exception path
        # from a background thread, which is unsafe (see _qt_exception_hook's
        # own comment on this). Swallow it and log instead of crashing.
        try:
            signal.emit(*args)
        except Exception as e:
            print(f"HklLookupWorker: failed to emit result for {self.cod_id}: {e}")


class PhasePreviewWorker(QThread):
    """Loads a search-match candidate's CIF and reports its actual atom
    inventory (elements, site count, space group) alongside the formula
    already shown in the results table, flagging when they disagree.
    Motivated directly by a real, observed problem: some COD entries'
    stored chemical_formula field does not always match the atom_site list
    the deposited structure actually contains, which is otherwise
    invisible until the phase is confirmed and exported. Shares the exact
    CIF-loading approach (local DB first, then network) as HklLookupWorker,
    duplicated here rather than factored out for the same reason that
    class duplicates it from TopasExportWorker: each is a small, self-
    contained worker with no shared base class to hang a common
    implementation off without a larger refactor."""
    finished_preview = pyqtSignal(str, dict)  # cod_id, info
    error = pyqtSignal(str, str)  # cod_id, message

    def __init__(self, cod_id, db_formula, db_paths=None):
        super().__init__()
        self.cod_id = str(cod_id) if cod_id is not None else ""
        self.db_formula = db_formula or ""
        self.db_paths = list(db_paths or [])

    def stop(self):
        pass


    def run(self):
        try:
            cif_txt = load_cif_from_local_dbs(self.db_paths, self.cod_id) or fetch_cif_from_cod(self.cod_id)
            if not cif_txt or 'data_' not in cif_txt[:2000]:
                self._safe_emit(self.error, self.cod_id, "CIF not found for structure preview.")
                return


            s, _how = structure_from_cif(cif_txt)
            if s is None:
                self._safe_emit(self.error, self.cod_id, f"CIF could not be read: {_how}")
                return

            comp = s.composition
            # .symbol (not str(el)) strips any oxidation state pymatgen
            # attached from the CIF's _atom_site_type_symbol values (e.g.
            # "Y3+", "O2-"): comp.elements holds Species objects whenever the
            # CIF specifies charges, and str(Species) includes that charge
            # ("Y3+"), which would never equal the plain "Y" parsed from the
            # database formula below -- a false mismatch on every
            # oxidation-state-annotated CIF regardless of whether the two
            # actually agree.
            cif_elements = sorted(el.symbol for el in comp.elements)

            # Both spellings: the modern _space_group_name_H-M_alt as well as
            # the older _symmetry_space_group_name_H-M, which was all this
            # matched, leaving "?" for every CIF written in the current form.
            sg_match = re.search(r"_(?:symmetry_space_group_name_H-M|space_group_name_H-M_alt)\s+['\"]?([^\n\r'\"]+)", cif_txt)
            space_group = sg_match.group(1).strip() if sg_match else "?"

            # Same element-extraction pattern _remove_similar_phases_from_results
            # already uses on formula strings, for consistency.
            db_elements = set(re.findall(r'[A-Z][a-z]*', self.db_formula))
            lat = s.lattice
            info = {
                'cif_formula': comp.reduced_formula,
                'elements': cif_elements,
                'lattice': (lat.a, lat.b, lat.c, lat.alpha, lat.beta, lat.gamma),
                'space_group': space_group,
                'mismatch': bool(db_elements) and db_elements != set(cif_elements),
            }
            self._safe_emit(self.finished_preview, self.cod_id, info)
        except Exception as e:
            self._safe_emit(self.error, self.cod_id, str(e))

    def _safe_emit(self, signal, *args):
        try:
            signal.emit(*args)
        except Exception as e:
            print(f"PhasePreviewWorker: failed to emit result for {self.cod_id}: {e}")


class LocalCIFBuilderWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_build = pyqtSignal(int, str)
    error = pyqtSignal(str)

    def __init__(self, cif_folder, db_path):
        super().__init__()
        self.cif_folder = cif_folder
        self.db_path = db_path
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        try:
            if not self.cif_folder or not os.path.isdir(self.cif_folder):
                self.error.emit("Invalid CIF folder.")
                return
            if not self.db_path:
                self.error.emit("No database path provided.")
                return
            conn = sqlite3.connect(self.db_path)
            try:
                c = conn.cursor()
                c.execute("""
                    CREATE TABLE IF NOT EXISTS id (
                        id INTEGER PRIMARY KEY,
                        chemical_formula TEXT,
                        mineralname TEXT,
                        dvalue TEXT,
                        intensita TEXT,
                        n INTEGER,
                        cif TEXT,
                        has_pattern INTEGER DEFAULT 0,
                        peaks_blob BLOB
                    )
                """)
                c.execute("CREATE INDEX IF NOT EXISTS idx_has_pattern ON id(has_pattern)")
                c.execute("CREATE INDEX IF NOT EXISTS idx_dvalue_notnull ON id(dvalue) WHERE dvalue IS NOT NULL AND TRIM(dvalue) != ''")
                c.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_notnull ON id(id) WHERE peaks_blob IS NOT NULL")
                c.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_isnull ON id(id) WHERE peaks_blob IS NULL")
                conn.commit()
                cifs = [f for f in os.listdir(self.cif_folder) if f.lower().endswith('.cif')]
                total = len(cifs)
                if total == 0:
                    self.error.emit("No .cif files found in folder.")
                    return
                added = 0
                for i, cif_file in enumerate(cifs, start=1):
                    if not self._is_running:
                        break
                    self.progress.emit(i, total, f"Processing {cif_file[:30]}")
                    full_path = os.path.join(self.cif_folder, cif_file)
                    with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                        cif_txt = f.read()
                    formula = "Unknown"
                    mineral = cif_file.replace('.cif', '')
                    mf = re.search(r'_chemical_formula_sum\s+[\'\"]?([^\n\r]+)', cif_txt)
                    mm = re.search(r'_chemical_name_mineral\s+[\'\"]?([^\n\r]+)', cif_txt)
                    if mf:
                        formula = mf.group(1).strip().strip("'\"")[:120]
                    if mm:
                        mineral = mm.group(1).strip().strip("'\"")[:120]
                    c.execute("INSERT INTO id (chemical_formula, mineralname, cif) VALUES (?, ?, ?)",
                              (formula, mineral, compact_cif(cif_txt)))
                    added += 1
                conn.commit()
            finally:
                conn.close()
            self.finished_build.emit(added, f"Database built with {added} entries from CIFs.")
        except Exception as e:
            self.error.emit(str(e))

class DBPatternEnricherWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_enrich = pyqtSignal(int, int, str)
    error = pyqtSignal(str)

    def __init__(self, db_path, wavelength="CuKa", overwrite=False, maxrows=500, remote_timeout=8):
        super().__init__()
        self.db_path = db_path
        self.wavelength = wavelength
        self.lam = 1.54056
        self.overwrite = overwrite
        self.maxrows = int(maxrows) if str(maxrows).strip() else 500
        self.remotetimeout = max(3, int(remote_timeout))
        self.compile_timeout = 120
        self._is_running = True
        self.download_cache = {}

    def stop(self):
        self._is_running = False

    def resolve_id_col(self, cur):
        cur.execute("PRAGMA table_info(id)")
        cols = [r[1] for r in cur.fetchall()]
        for c in ("codid", "cod_id", "id", "entryid", "entry_id"):
            if c in cols:
                return c, cols
        return "rowid", cols

    def pick_codid(self, row, cols):
        lookup = {c.lower(): i for i, c in enumerate(cols)}
        for key in ("codid", "cod_id", "entryid", "entry_id", "id"):
            if key in lookup:
                v = row[lookup[key]]
                if v is not None and str(v).strip() != "":
                    return str(v).strip()
        return str(row[0]).strip() if row else None

    def has_col(self, cols, names):
        lower = {c.lower(): c for c in cols}
        for name in names:
            if name.lower() in lower:
                return lower[name.lower()]
        return None

    def needs_pattern(self, row, cols):
        # overwrite means exactly what the "Reprocess entries even if they
        # already have XRPD patterns" prompt promises: recompute every row,
        # full stop. The previous version of this check still tried to skip
        # rows that already had non-empty dvalue/intensita text -- which, on
        # any database that has gone through the normal compile pipeline, is
        # every single row, since that pipeline always fills both alongside
        # peaks_blob. That made "overwrite" silently do nothing on a fully
        # populated database (confirmed directly: 525,329 of 525,329 rows in
        # the real database have non-empty dvalue/intensita), which is
        # exactly the case that matters most -- e.g. recompiling the whole
        # database after widening PATTERN_TWO_THETA_RANGE.
        if self.overwrite:
            return True

        lookup = {c.lower(): i for i, c in enumerate(cols)}
        h_idx = lookup.get("has_pattern")
        flag = 0
        if h_idx is not None:
            raw = row[h_idx]
            try:
                flag = int(raw)
            except Exception:
                flag = 0

        # A row already has a usable pattern if it carries real peak data on disk,
        # even if has_pattern itself drifted out of sync with reality (e.g. rows
        # written by an external import script that filled dvalue/peaks_blob but
        # left the flag at 0). Without this check, such rows would be treated as
        # never-processed and re-downloaded/recompiled for no reason.
        d_idx = lookup.get("dvalue")
        b_idx = lookup.get("peaks_blob")
        d_ok = bool(d_idx is not None and str(row[d_idx] or "").strip() != "")
        b_ok = bool(b_idx is not None and row[b_idx])
        already_has_pattern = d_ok or b_ok
        return flag == 0 and not already_has_pattern

    def has_local_cif_in_row(self, row, cols):
        lookup = {c.lower(): i for i, c in enumerate(cols)}
        for key in ("cif", "cif_txt", "cif_text", "cifdata", "cif_content", "contents"):
            idx = lookup.get(key)
            if idx is not None:
                txt = str(row[idx] or "")
                if txt and "data_" in txt[:2000]:
                    return txt
        return None

    def load_cif_for_entry(self, cur, codid, row, cols):
        local_txt = self.has_local_cif_in_row(row, cols)
        if local_txt:
            return local_txt, "local"
        if codid in self.download_cache:
            return self.download_cache[codid], "cache"
        txt = self.download_cif_from_cod(codid)
        txt = txt if (txt and "data_" in txt[:2000]) else None
        self.download_cache[codid] = txt
        return txt, ("remote" if txt else None)

    def id_where(self, cols):
        for c in ("codid", "cod_id", "id", "entryid", "entry_id"):
            if c in cols:
                return f"{c} = ?"
        return "rowid = ?"

    def download_cif_from_cod(self, codid):
        for url in (
                f"https://www.crystallography.net/cod/{codid}.cif",
                f"https://www.crystallography.net/cod/{str(codid).strip()}.cif",
        ):
            try:
                r = requests.get(url, timeout=self.remotetimeout)
                if r.ok and "data_" in r.text[:2000]:
                    return r.text
            except Exception:
                continue
        return None

    def ensure_columns(self, cur, cols):
        wanted = {
            "cif": "TEXT",
            "dvalue": "TEXT",
            "intensita": "TEXT",
            "n": "INTEGER DEFAULT 0",
            "has_pattern": "INTEGER DEFAULT 0",
            "peaks_blob": "BLOB",
        }
        lower = {c.lower() for c in cols}
        for name, ctype in wanted.items():
            if name.lower() not in lower:
                try:
                    cur.execute(f"ALTER TABLE id ADD COLUMN {name} {ctype}")
                    cols.append(name)
                    lower.add(name.lower())
                except Exception:
                    pass
        cur.execute("CREATE INDEX IF NOT EXISTS idx_has_pattern ON id(has_pattern)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_dvalue_notnull ON id(dvalue) WHERE dvalue IS NOT NULL AND TRIM(dvalue) != ''")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_notnull ON id(id) WHERE peaks_blob IS NOT NULL")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_isnull ON id(id) WHERE peaks_blob IS NULL")

    def store_peaks_as_blob(self, cur, phase_id, d_str, i_str, lam):
        blob = _peaks_to_blob(d_str, i_str, lam)
        if blob is not None:
            cur.execute("UPDATE id SET peaks_blob = ? WHERE rowid = ?", (blob, phase_id))
            # Indexed as it is stored. Once a database has a line index,
            # search-match scores only the entries the index returns, so a
            # pattern added here without its lines was invisible to every
            # later search -- the usual case for a database enriched in
            # batches, where the index gets built after the first one. A
            # reprocessed entry (overwrite) replaces its old lines.
            arrays = _blob_to_peak_arrays(blob)
            if arrays is not None:
                index_entry_lines(cur, phase_id, arrays[0], arrays[1], replace=self.overwrite)

    def run(self):
        try:
            conn = sqlite3.connect(self.db_path)
            try:
                cur = conn.cursor()
                id_col, cols = self.resolve_id_col(cur)
                self.ensure_columns(cur, cols)
                if self.overwrite:
                    # Reprocessing replaces each entry's index lines, and
                    # without an index on entry_id every one of those
                    # replacements scans the whole line_index table.
                    try:
                        cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='line_index'")
                        if cur.fetchone():
                            cur.execute("CREATE INDEX IF NOT EXISTS idx_line_index_entry ON line_index(entry_id)")
                            conn.commit()
                    except sqlite3.Error:
                        pass
                cur.execute("SELECT COUNT(*) FROM id")
                total_rows = int(cur.fetchone()[0])
                cur.execute("SELECT * FROM id")
                all_rows = cur.fetchall()
                if not all_rows:
                    conn.close()
                    self.error.emit("The selected SQLite has no rows in table id.")
                    return
                self.progress.emit(0, 1, f"Scanning {total_rows:,} rows for eligible entries...")
                candidates = []
                for idx, row in enumerate(all_rows, start=1):
                    if not self._is_running:
                        break
                    if idx == 1 or idx % 10000 == 0 or idx == total_rows:
                        self.progress.emit(idx, total_rows, f"Scanning rows {idx:,}/{total_rows:,} for CIF-bearing entries...")
                    codid = self.pick_codid(row, cols)
                    if not codid:
                        continue
                    if self.needs_pattern(row, cols):
                        candidates.append((codid, row))
                if not candidates:
                    conn.close()
                    self.finished_enrich.emit(0, 0, "Pattern enrichment finished.\n\nNothing to do.")
                    return
                total_candidates = len(candidates)
                maxrows = total_candidates if self.maxrows <= 0 else min(self.maxrows, total_candidates)
                selected = candidates[:maxrows]
                done = 0
                failed = 0
                skipped_nocif = 0
                skipped_compile = 0
                from_cache = 0
                from_local = 0
                from_remote = 0
                where = self.id_where(cols)
                jobs = []
                index_map = []
                total_selected = len(selected)
                for idx, (codid, row) in enumerate(selected, start=1):
                    if not self._is_running:
                        break
                    self.progress.emit(idx, total_selected, f"Preparing CIFs {idx:,}/{total_selected:,}")
                    try:
                        cif_txt, origin = self.load_cif_for_entry(cur, codid, row, cols)
                        if origin == "cache":
                            from_cache += 1
                        elif origin == "local":
                            from_local += 1
                        elif origin == "remote" and cif_txt:
                            from_remote += 1
                        if not cif_txt:
                            skipped_nocif += 1
                            failed += 1
                            cur.execute(f"UPDATE id SET has_pattern = 2 WHERE {where}", (codid,))
                            continue
                        jobs.append((cif_txt, self.wavelength))
                        index_map.append(codid)
                    except Exception:
                        skipped_nocif += 1
                        failed += 1
                        cur.execute(f"UPDATE id SET has_pattern = 2 WHERE {where}", (codid,))
                        continue
                conn.commit()
                n_workers = max(1, min(cpu_count(), 16))
                results = []
                if jobs and self._is_running:
                    total_jobs = len(jobs)
                    self.progress.emit(0, total_jobs, f"Compiling XRPD patterns 0/{total_jobs} (using {n_workers} workers)...")
                    # Submitted and consumed in bounded batches, with a per-CIF timeout,
                    # instead of one big pool.imap_unordered() over all jobs. Two
                    # independent problems with the original approach:
                    # 1. imap_unordered() yields results in COMPLETION order, but the
                    #    code paired the j-th yielded result with jobs[j-1]/index_map[j-1]
                    #    (submission order) -- whenever jobs finished out of order (the
                    #    normal case), a compiled pattern could get written to the WRONG
                    #    COD entry's row.
                    # 2. No timeout: pymatgen's symmetry analysis (spglib) can hang or
                    #    run for a very long time on a pathological structure, and
                    #    pool.imap_unordered()'s iterator blocks forever waiting for
                    #    that one result, stalling the whole enrichment run with zero
                    #    progress and no error.
                    # Batching bounds how many in-flight results get discarded when a
                    # stuck job forces the pool to be recreated (Pool has no way to
                    # cancel a single in-flight task).
                    batch_size = max(n_workers * 4, 20)
                    pool = Pool(processes=n_workers)
                    done = 0
                    try:
                        for batch_start in range(0, total_jobs, batch_size):
                            if not self._is_running:
                                break
                            batch_indices = list(range(batch_start, min(batch_start + batch_size, total_jobs)))
                            async_results = {idx: pool.apply_async(_compile_pattern_job, (jobs[idx],)) for idx in batch_indices}
                            stuck = False
                            for idx in batch_indices:
                                if not self._is_running or stuck:
                                    break
                                tag = str(index_map[idx])[:24]
                                try:
                                    res = async_results[idx].get(timeout=self.compile_timeout)
                                    results.append((idx, res))
                                except multiprocessing.TimeoutError:
                                    print(f"DEBUG: Pattern compilation for {tag} exceeded {self.compile_timeout}s, discarding this batch's worker pool.")
                                    stuck = True
                                except Exception as exc:
                                    print(f"DEBUG: Pattern compilation for {tag} raised {exc!r}.")
                                done += 1
                                self.progress.emit(done, total_jobs, f"Compiling {done}/{total_jobs}: {tag}")
                            if stuck:
                                pool.terminate()
                                pool.join()
                                pool = Pool(processes=n_workers)
                    finally:
                        pool.terminate()
                        pool.join()
                for idx, res in results:
                    codid = index_map[idx]
                    ok, d_str, i_str, npts, formula = res
                    if not ok or not d_str or not i_str or npts == 0:
                        skipped_compile += 1
                        failed += 1
                        cur.execute(f"UPDATE id SET has_pattern = 2 WHERE {where}", (codid,))
                        continue
                    cur.execute(f"UPDATE id SET dvalue = ?, intensita = ?, n = ?, has_pattern = 1 WHERE {where}", (d_str, i_str, npts, codid))
                    cur.execute(f"SELECT rowid FROM id WHERE {where}", (codid,))
                    rowid_row = cur.fetchone()
                    if rowid_row:
                        phase_rowid = rowid_row[0]
                        self.store_peaks_as_blob(cur, phase_rowid, d_str, i_str, self.lam)
                    chem_col = self.has_col(cols, ("chemical_formula", "formula", "chem_formula", "sum_formula", "formula_sum"))
                    if formula and chem_col:
                        try:
                            cur.execute(f"UPDATE id SET {chem_col} = COALESCE(NULLIF(TRIM({chem_col}), ''), ?) WHERE {where}", (formula, codid))
                        except Exception:
                            pass
                    done += 1
                conn.commit()
                remaining = 0
                try:
                    cur = conn.cursor()
                    cur.execute("SELECT * FROM id")
                    for row in cur:
                        if self.needs_pattern(row, cols):
                            remaining += 1
                except Exception:
                    remaining = max(total_candidates - maxrows, 0)
            finally:
                conn.close()
            processed = len(selected)
            message = (f"Pattern enrichment finished.\n\nProcessed this run: {processed} of {total_candidates} eligible entries.\n"
                       f"Updated with XRPD patterns: {done}.\nSkipped / failed: {failed}.\n- Without available CIF: {skipped_nocif}.\n"
                       f"- CIF found but pattern compilation failed: {skipped_compile}.\n\nCIF source summary: local={from_local}, remote={from_remote}, cache hits={from_cache}.\n"
                       f"Remaining eligible entries for future runs: {remaining}.\nBatch limit used in this run: {maxrows}.")
            self.finished_enrich.emit(done, failed, message)
        except Exception as e:
            self.error.emit(str(e))

class AboutDialog(QDialog):
    """Authorship, licence, how to cite, and where to report a bug.

    A program without any of this leaves a user who hits a bug with nowhere
    to go, and a user who publishes with it unsure what to cite. The
    diagnostic block at the bottom is the part that makes a bug report
    actionable -- version, platform, interpreter and Qt build, copied in one
    click so nobody has to be walked through finding them.
    """

    @staticmethod
    def _logo_path():
        """The laboratory's logo, from a source tree or a packaged build.

        PyInstaller does not put bundled data beside the executable on macOS:
        in a .app it lands in Contents/Resources and Contents/Frameworks,
        while sys.executable is in Contents/MacOS. Searching only beside the
        executable found the file when run from source and never in the
        packaged build, which is the one users get."""
        here = os.path.dirname(os.path.abspath(__file__))
        roots = [getattr(sys, "_MEIPASS", None), here]
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(sys.executable)
            roots += [exe_dir,
                      os.path.join(exe_dir, os.pardir, "Resources"),
                      os.path.join(exe_dir, os.pardir, "Frameworks")]
        for root in roots:
            if not root:
                continue
            candidate = os.path.join(root, "lccem_logo.png")
            if os.path.exists(candidate):
                return candidate
        return None

    def __init__(self, parent=None, db_summary=""):
        super().__init__(parent)
        self.setWindowTitle("About Araucaria")
        self.setMinimumSize(560, 560)
        self._details = self._diagnostics(db_summary)

        layout = QVBoxLayout(self)

        logo = self._logo_path()
        if logo:
            pix = QPixmap(logo)
            if not pix.isNull():
                # Stored at twice the displayed size so it stays sharp on a
                # Retina screen; the device pixel ratio does the rest.
                pix.setDevicePixelRatio(2.0)
                holder = QLabel()
                holder.setPixmap(pix)
                holder.setAlignment(Qt.AlignmentFlag.AlignCenter)
                layout.addWidget(holder)
                caption = QLabel(
                    '<div style="text-align:center">Laboratory of Crystallography and '
                    'Structural Characterization of Materials (LCCEM)<br>'
                    '<a href="http://lccem.ufabc.edu.br/">lccem.ufabc.edu.br</a></div>')
                caption.setOpenExternalLinks(True)
                caption.setWordWrap(True)
                layout.addWidget(caption)
        body = QTextBrowser()
        body.setOpenExternalLinks(True)
        body.setHtml(self._html())
        layout.addWidget(body)

        row = QHBoxLayout()
        btn_copy = QPushButton("Copy diagnostics")
        btn_copy.setToolTip("Copy version, platform and database details, to "
                            "paste into a bug report.")
        btn_copy.clicked.connect(self._copy_details)
        self.lbl_copied = QLabel("")
        btn_issue = QPushButton("Report a bug")
        btn_issue.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(GITHUB_ISSUES_PAGE)))
        row.addWidget(btn_copy)
        row.addWidget(self.lbl_copied)
        row.addStretch(1)
        row.addWidget(btn_issue)
        layout.addLayout(row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    @staticmethod
    def _diagnostics(db_summary):
        qt = ""
        try:
            from PyQt6.QtCore import QT_VERSION_STR, PYQT_VERSION_STR
            qt = f"Qt {QT_VERSION_STR}, PyQt {PYQT_VERSION_STR}"
        except Exception:
            qt = "Qt version unavailable"
        frozen = " (packaged build)" if getattr(sys, "frozen", False) else " (from source)"
        lines = [
            f"Araucaria {__version__}{frozen}",
            f"{platform.platform()}  |  {platform.machine()}",
            f"Python {platform.python_version()}  |  {qt}",
        ]
        if db_summary:
            lines.append(db_summary)
        return "\n".join(lines)

    def _copy_details(self):
        QApplication.clipboard().setText(self._details)
        self.lbl_copied.setText("copied")

    def _html(self):
        return f"""
        <h2 style="margin-bottom:2px">Araucaria X-ray Diffraction Analysis <span style="font-weight:normal">
        {__version__}</span></h2>
        <p style="margin-top:0;color:#555">Phase identification and
        microstructure analysis for X-ray powder diffraction, with a reference
        database synchronised directly from the Crystallography Open
        Database.</p>

        <h4>Authors</h4>
        <p>Written by <b>Fabio Furlan Ferreira</b>, from an initial version and
        the original idea of <b>Fabiano Rafael Praxedes</b>.<br>
        Center for Natural and Human Sciences (CCNH), Federal University of ABC
        (UFABC), Brazil.</p>

        <h4>Licence</h4>
        <p>MIT License &mdash; Copyright &copy; 2026 LCCEM. The source is at
        <a href="https://github.com/{GITHUB_OWNER_REPO}">github.com/{GITHUB_OWNER_REPO}</a>,
        and the licence text ships with it.</p>

        <h4>If you publish work that used this program</h4>
        <p>Cite the reference database you searched against:
        <a href="https://doi.org/{DATABASE_CONCEPT_DOI}">{DATABASE_CONCEPT_DOI}</a>
        (this DOI resolves to its current version; the record states which).
        Cite the Crystallography Open Database itself as its
        <a href="https://wiki.crystallography.net/howtocite/">citation
        guidelines</a> ask, since every reference pattern derives from it.</p>

        <h4>Built on</h4>
        <p>The <a href="https://www.crystallography.net/">Crystallography Open
        Database</a>, including entries mirrored from the American Mineralogist
        Crystal Structure Database; <a href="https://pymatgen.org/">pymatgen</a>
        for computing patterns from structures; PyQt6, NumPy, SciPy and
        Matplotlib. Refinement input is written for
        <a href="http://www.topas-academic.net/">TOPAS-Academic</a>, which is
        separate, independently licensed software.</p>

        <h4>Found a bug?</h4>
        <p>Open an issue at
        <a href="{GITHUB_ISSUES_PAGE}">github.com/{GITHUB_OWNER_REPO}/issues</a>.
        Press <b>Copy diagnostics</b> below and paste the result into the
        report, together with what you did and what happened. If a file is
        involved, say which format it came from.</p>

        <pre style="background:#f4f4f4;padding:6px">{self._details}</pre>
        """


class RadiationDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Confirm Radiation")
        self.setModal(True)
        self.setMinimumWidth(300)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Confirm the radiation source:"))
        form = QFormLayout()
        self.combo_rad = QComboBox()
        self.combo_rad.addItems([
            "Cu Kα1 (1.54056 Å)", "Cu Kα (1.54184 Å, weighted avg)",
            "Mo Kα1 (0.70930 Å)", "Mo Kα (0.71073 Å, weighted avg)",
            "Co Kα1 (1.78896 Å)", "Co Kα (1.79026 Å, weighted avg)",
            "Ag Kα1 (0.55941 Å)", "Ag Kα (0.56088 Å, weighted avg)",
            "User Defined",
        ])
        self.spin_lambda = QDoubleSpinBox()
        self.spin_lambda.setDecimals(5)
        self.spin_lambda.setRange(0.01, 10.0)
        self.spin_lambda.setValue(1.54056)
        self.spin_lambda.setEnabled(False)
        self.combo_rad.currentIndexChanged.connect(self.on_rad_changed)
        form.addRow("Radiation:", self.combo_rad)
        form.addRow("λ (Å):", self.spin_lambda)
        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def on_rad_changed(self):
        txt = self.combo_rad.currentText()
        self.spin_lambda.setEnabled("User Defined" in txt)
        if "User Defined" not in txt:
            self.spin_lambda.setValue(float(txt.split("(")[1].split(" ")[0]))

    def get_values(self):
        return self.combo_rad.currentIndex(), self.spin_lambda.value()


class CODIncrementalUpdaterWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_update = pyqtSignal(int, int, str)
    error = pyqtSignal(str)
    reload_request = pyqtSignal()  # New signal to update UI

    def __init__(self, db_path, since_date=None, limit=0, wavelength="CuKa", batch_size=1000, workers=8):
        super().__init__()
        self.db_path = db_path
        self.since_date = since_date
        self.limit = limit
        self.wavelength = wavelength if wavelength else "CuKa"
        self.batch_size = batch_size
        self.workers = workers
        self.lam = 1.54056
        self.download_timeout = 15
        self.compile_timeout = 120
        self.max_retry_attempts = SYNC_MAX_RETRY_ATTEMPTS
        self._is_running = True
        # Filled in by run() so the completion message can state the full
        # balance (local / quarantined / live) instead of only what was added.
        self._live_total = 0

    def stop(self):
        self._is_running = False

    def _fetch_one_url(self, url, headers, result):
        """Downloads and parses the COD master ID list from a single mirror.
        Meant to run in its own daemon thread (see _fetch_all_cod_ids): writes
        into `result` instead of returning, since the caller may give up
        waiting on this thread before it finishes -- in which case whatever
        this eventually writes is simply never read."""
        ids = []
        lines_read = 0
        last_emit_t = time.monotonic()
        try:
            # timeout=(connect, read): a short, explicit connect timeout
            # bounds DNS resolution + TCP/TLS handshake separately from the
            # per-chunk read timeout, so a mirror that's unreachable (not
            # just slow to stream) fails in ~10s rather than sitting on
            # whatever the platform's DNS/connect stack does with a single
            # combined timeout value.
            r = requests.get(url, timeout=(10, 45), headers=headers, stream=True)
            print(f"DEBUG: {url} responded with status {r.status_code}, content-length={r.headers.get('Content-Length')}")
            if r.status_code == 200:
                for line in r.iter_lines(decode_unicode=True):
                    if not self._is_running:
                        r.close()
                        return
                    if line:
                        line_str = line.strip()
                        if line_str.isdigit():
                            cid = int(line_str)
                            lines_read += 1
                            # NOT filtered by since_id: COD does not assign IDs
                            # in strictly increasing order over time (new
                            # entries can land in numerically "old" blocks,
                            # e.g. an AMCSD-sourced block gets entries added
                            # later that are still numerically below IDs from
                            # other blocks already downloaded). Filtering here
                            # by "greater than the last processed ID" silently
                            # and permanently hid any such entry from every
                            # future incremental update. The caller already
                            # does a proper set-difference against every
                            # locally-existing ID (run()'s `new_ids` list), so
                            # there is no need -- or way to do it correctly --
                            # to pre-filter by ID value here; the full list is
                            # downloaded either way, so this costs no extra
                            # bandwidth.
                            if cid > 0:
                                ids.append(cid)
                    now_t = time.monotonic()
                    if now_t - last_emit_t > 2:
                        self.progress.emit(0, 1, f"Fetching COD master ID list... ({lines_read:,} scanned, {len(ids):,} valid so far)")
                        last_emit_t = now_t
                r.close()
                result['ids'] = ids
        except Exception as e:
            result['error'] = str(e)

    def _fetch_all_cod_ids(self):
        """
        Fetches the full current live COD master ID list, preferring the
        authoritative rsync file-tree listing (see
        _fetch_all_cod_ids_rsync's docstring) and falling back to the HTTP
        search endpoint only if rsync is unavailable or fails. The caller
        (run()) diffs this against every locally-existing ID to find what's
        actually new -- see _fetch_one_url's comment on why this can't be
        narrowed by a "last processed ID" checkpoint: COD doesn't assign IDs
        in strictly increasing order over time.
        """
        if shutil.which('rsync'):
            ids = self._fetch_all_cod_ids_rsync()
            if ids:
                return ids
            print("DEBUG: rsync-based COD listing unavailable or failed, falling back to HTTP search.")
        return self._fetch_all_cod_ids_http()

    def _fetch_all_cod_ids_rsync(self):
        """
        Enumerates every COD ID from a full recursive rsync listing of the
        live cif/ tree (rsync://www.crystallography.net/cif/) rather than
        the HTTP search endpoint's `result.php?text=%25` wildcard query.
        Confirmed directly: the HTTP search endpoint silently omits a real,
        several-thousand-entry subset of the database -- e.g. COD 1000000,
        a real, currently-downloadable, IUCr-sourced entry, never appears in
        its results -- found by cross-checking against COD's own
        self-reported total and a third-party tool's (QUALX) independently
        obtained ID list. This rsync listing matched COD's self-reported
        total to within 0.03% in that same comparison, and is the method
        COD's own documentation recommends for mirroring the database.
        `--list-only` is a metadata listing, not a download: confirmed
        directly to complete in well under a minute even for the full,
        current ~535k-entry tree.
        """
        self.progress.emit(0, 1, "Listing full COD file tree via rsync (complete, authoritative ID list)...")
        print("DEBUG: Fetching COD ID list via rsync (rsync://www.crystallography.net/cif/)")
        # The listing is tens of MB of text for the full tree -- run it via
        # subprocess.run (which drains stdout/stderr on its own threads,
        # avoiding the classic PIPE deadlock where the child blocks writing
        # to a full pipe nobody is reading) inside a daemon thread, and poll
        # that thread's liveness here so an abort request is still noticed
        # within ~1s instead of only after the process exits or the 180s
        # timeout fires. Same structure as _fetch_all_cod_ids_http's own
        # per-mirror thread-polling, for the same reason.
        result = {'proc': None, 'error': None}

        def _run_rsync():
            try:
                result['proc'] = subprocess.run(
                    ['rsync', '-a', '-r', '--list-only', 'rsync://www.crystallography.net/cif/'],
                    capture_output=True, text=True, timeout=180
                )
            except Exception as e:
                result['error'] = str(e)

        th = threading.Thread(target=_run_rsync, daemon=True)
        th.start()
        while th.is_alive() and self._is_running:
            th.join(timeout=1)
        if not self._is_running:
            # The rsync child is left to finish and exit on its own (harmless,
            # matches _fetch_all_cod_ids_http's own "abandoned thread" note);
            # we just stop waiting on it.
            return []
        if result['error']:
            print(f"DEBUG: rsync listing failed: {result['error']}")
            return []
        proc = result['proc']
        if proc is None or proc.returncode != 0:
            stderr = proc.stderr[:300] if proc is not None else ''
            print(f"DEBUG: rsync listing failed: {stderr}")
            return []
        ids = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line.endswith('.cif'):
                continue
            path = line.rsplit(' ', 1)[-1]
            stem = path.rsplit('/', 1)[-1][:-4]
            if stem.isdigit():
                ids.append(int(stem))
        # A near-empty result almost certainly means the listing was cut off
        # or malformed rather than COD genuinely having under 1000 entries --
        # treat it as a failure so the caller falls back to the HTTP method
        # instead of reporting "database empty" or wiping out a real sync.
        if len(ids) < 1000:
            print(f"DEBUG: rsync listing returned suspiciously few IDs ({len(ids)}), treating as failure.")
            return []
        ids.sort()
        local_file = os.path.join(os.path.dirname(self.db_path), "cod_ids.txt")
        try:
            with open(local_file, 'w') as f:
                for cid in ids:
                    f.write(f"{cid}\n")
        except Exception:
            pass
        return ids

    def _fetch_all_cod_ids_http(self):
        """
        Fallback for when rsync is unavailable (e.g. not installed) or the
        rsync listing fails for some other reason: the original HTTP
        search-endpoint method. Known to miss a real subset of entries (see
        _fetch_all_cod_ids_rsync's docstring) but still far better than
        nothing on a system without rsync.
        """
        # The COD search endpoint now requires an explicit `text` search term
        # (an empty/absent one returns HTTP 200 with a zero-byte body instead
        # of "everything", unlike when this was first written) -- `text=%25`
        # is a URL-encoded SQL LIKE wildcard ("%") that matches every entry.
        # Confirmed directly against both mirrors: this returns the full
        # ~500k-line ID list (~4.2 MB), while the old bare `result?format=lst`
        # URL now comes back empty and `COD-ids.lst` 404s -- silently starving
        # every incremental update of new IDs (it would just report "100%
        # synchronized" with nothing actually fetched).
        urls = [
            "https://www.crystallography.net/cod/result.php?text=%25&format=lst",
            "https://qiserver.ugr.es/cod/result.php?text=%25&format=lst",
        ]
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        # The master ID list has grown to several hundred thousand lines; on a
        # slow connection or an overloaded mirror, downloading it can genuinely
        # take minutes. requests' `timeout` only bounds each individual socket
        # read, not the whole transfer, so a server trickling data just fast
        # enough to keep resetting that timer could otherwise stall here for a
        # long time with zero feedback. Confirmed by direct testing that
        # forcing response.close() from another thread does NOT reliably
        # unblock an in-progress blocking socket read on this stack -- the
        # read only actually returns once its own timeout fires naturally.
        # So instead of trying to interrupt it, each mirror attempt runs in
        # its own daemon thread and the caller just stops WAITING on it once
        # per_url_deadline_s elapses, moving on to the next mirror. An
        # abandoned thread is harmless: it keeps running in the background
        # and eventually exits on its own (its socket timeout or the request
        # finishing), and its result is simply never looked at.
        per_url_deadline_s = 180

        for i, url in enumerate(urls, start=1):
            if not self._is_running:
                return []

            host = url.split('/')[2] if '//' in url else url
            self.progress.emit(0, 1, f"Fetching COD master ID list... (connecting to mirror {i}/{len(urls)}: {host})")
            print(f"DEBUG: Fetching live COD master list from: {url}")

            result = {'ids': None, 'error': None}
            th = threading.Thread(target=self._fetch_one_url, args=(url, headers, result), daemon=True)
            th.start()

            deadline = time.monotonic() + per_url_deadline_s
            while th.is_alive() and time.monotonic() < deadline and self._is_running:
                th.join(timeout=1)

            if not self._is_running:
                return []

            if th.is_alive():
                print(f"DEBUG: {url} produced no result within {per_url_deadline_s}s, abandoning it and trying the next mirror.")
                continue

            if result['error']:
                print(f"Error fetching IDs from {url}: {result['error']}")
                continue

            ids = result['ids']
            if ids is not None and len(ids) > 1000:
                # Sort IDs ascending for proper incremental processing
                ids.sort()
                # Save to local file for caching
                local_file = os.path.join(os.path.dirname(self.db_path), "cod_ids.txt")
                try:
                    with open(local_file, 'w') as f:
                        for cid in ids:
                            f.write(f"{cid}\n")
                except Exception:
                    pass
                return ids

        # Fallback: try to load from local cache (same "no since_id filter"
        # reasoning as _fetch_one_url -- this cached copy of a past full
        # fetch should be diffed against existing_ids by the caller, not
        # pre-filtered by ID value here).
        local_file = os.path.join(os.path.dirname(self.db_path), "cod_ids.txt")
        if os.path.exists(local_file):
            try:
                with open(local_file, 'r') as f:
                    ids = [int(line.strip()) for line in f if line.strip().isdigit()]
                if ids:
                    ids.sort()
                    return ids
            except Exception:
                pass
        return []

    def _download_cif(self, cod_id):
        """Downloads a single CIF file's raw text. Pure network I/O, safe to run in a
        thread pool. Tries both known COD mirrors, retrying once per mirror (with a
        short backoff) on a transient network error -- but not on a definitive HTTP
        response, where retrying the same mirror is pointless. crystallography.net
        has been observed to actively refuse connections and drop TLS mid-handshake
        under sustained request volume (confirmed directly: a 43% failure rate on
        a batch of retries even with fully sequential, zero-concurrency requests),
        so a second mirror gives a real chance of success instead of just hammering
        the same overloaded server harder."""
        urls = [
            f"https://www.crystallography.net/cod/{cod_id}.cif",
            f"https://qiserver.ugr.es/cod/{cod_id}.cif",
        ]
        for url in urls:
            for attempt in range(2):
                try:
                    r = requests.get(url, timeout=self.download_timeout)
                    if r.status_code == 200 and "data_" in r.text[:2000]:
                        return cod_id, r.text
                    break
                except Exception:
                    if attempt == 0:
                        time.sleep(0.5)
                        continue
                    break
        return cod_id, None

    def _extract_mineral_name(self, cif_txt):
        mm = re.search(r'_chemical_name_mineral\s+[\'\"]?([^\n\r]+)', cif_txt)
        if mm:
            return mm.group(1).strip().strip("'\"")[:120]
        return ""

    def _store_new_entry(self, conn, cod_id, d_str, i_str, formula, mineral, cif_txt=None):
        """Stores peak data, binary BLOB and the CIF itself with has_pattern=1.

        The CIF is kept, not just the pattern compiled from it: RIR, the
        complete reflection list with hkl, the structure preview and the
        TOPAS export all read the structure from the local database first.
        Discarding it after download -- as this did -- left every entry an
        incremental update added usable only while online (79,138 of 531,286
        entries in the 2.1 database had no CIF for exactly this reason)."""
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM id WHERE id = ?", (cod_id,))
        if cur.fetchone():
            return False
        if cif_txt:
            cif_txt = compact_cif(cif_txt)

        # Insert with has_pattern = 1 (this entry has XRPD pattern)
        cur.execute("""
                    INSERT INTO id (id, chemical_formula, mineralname, dvalue, intensita, n, cif, has_pattern)
                    VALUES (?, ?, ?, ?, ?, 0, ?, 1)
                    """, (cod_id, formula, mineral, d_str, i_str, cif_txt))

        new_rowid = cur.lastrowid
        d_vals = np.fromstring(d_str, sep=',', dtype=np.float32)
        i_vals = np.fromstring(i_str, sep=',', dtype=np.float32)

        if len(d_vals) > 0:
            mask = i_vals > 0
            d_vals = d_vals[mask]
            i_vals = i_vals[mask]
            if len(d_vals) > 0:
                with np.errstate(invalid='ignore', divide='ignore'):
                    th2_vals = np.degrees(2.0 * np.arcsin(np.clip(self.lam / (2.0 * d_vals), -1, 1))).astype(np.float32)
                interleaved = np.empty((len(d_vals), 3), dtype=np.float32)
                interleaved[:, 0] = d_vals
                interleaved[:, 1] = i_vals
                interleaved[:, 2] = th2_vals
                blob = interleaved.tobytes()
                cur.execute("UPDATE id SET peaks_blob = ? WHERE rowid = ?", (blob, new_rowid))
                # A new entry has no lines in the index yet, so there is
                # nothing to remove first.
                index_entry_lines(cur, cod_id, d_vals, i_vals, replace=False)
        return True

    def _record_failed(self, conn, cod_id, reason="unknown"):
        """Tracks a failed download/compile attempt in sync_failed so it can be
        retried in a future run instead of being lost once the checkpoint moves
        past it (retrying always beats a full reset_checkpoint on a 500k-entry DB)."""
        try:
            now = dt.now().strftime('%Y-%m-%d %H:%M:%S')
            conn.cursor().execute(
                "INSERT INTO sync_failed (id, attempts, last_attempt, reason) VALUES (?, 1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET attempts = attempts + 1, last_attempt = excluded.last_attempt, reason = excluded.reason",
                (cod_id, now, reason)
            )
        except Exception:
            pass

    def _record_held(self, conn, cod_id, until):
        """A placeholder published on hold: not a failure. Its attempt count
        is reset, so an entry that had been counting towards the retry limit
        before holds were recognised is no longer on its way to being skipped
        for good, and the release date is kept so it is fetched again then."""
        try:
            now = dt.now().strftime('%Y-%m-%d %H:%M:%S')
            conn.cursor().execute(
                "INSERT INTO sync_failed (id, attempts, last_attempt, reason) VALUES (?, 0, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET attempts = 0, last_attempt = excluded.last_attempt, "
                "reason = excluded.reason",
                (cod_id, now, f"on_hold:{until}"))
        except Exception:
            pass

    def _clear_failed(self, conn, cod_id):
        try:
            conn.cursor().execute("DELETE FROM sync_failed WHERE id = ?", (cod_id,))
        except Exception:
            pass

    def _requeue_after_reader_change(self, conn):
        """Give entries skipped for good one more attempt when the CIF reader
        has changed since they were skipped.

        Without this, a record set aside because its CIF could not be read is
        never offered again, however much better the reader becomes -- which
        is how three entries merely held by COD, and some two thirds of the
        skipped set that do carry coordinates, would have stayed out of the
        database permanently."""
        self.requeued = 0
        try:
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS sync_state (key TEXT PRIMARY KEY, value TEXT)")
            cur.execute("SELECT value FROM sync_state WHERE key = 'compile_rules_version'")
            row = cur.fetchone()
            stored = int(row[0]) if row and str(row[0]).isdigit() else 1
            if stored >= COMPILE_RULES_VERSION:
                return
            cur.execute(
                "UPDATE sync_failed SET attempts = ? WHERE attempts >= ? AND reason != 'download_failed'",
                (max(0, self.max_retry_attempts - 1), self.max_retry_attempts))
            self.requeued = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
            cur.execute("INSERT OR REPLACE INTO sync_state (key, value) VALUES ('compile_rules_version', ?)",
                        (str(COMPILE_RULES_VERSION),))
            conn.commit()
            if self.requeued:
                print(f"DEBUG: {self.requeued:,} previously skipped entries re-queued: the CIF reader changed.")
        except Exception as exc:
            print(f"DEBUG: could not re-queue skipped entries ({exc}).")

    def _load_retryable_failed_ids(self, conn, max_attempts=SYNC_MAX_RETRY_ATTEMPTS):
        try:
            cur = conn.cursor()
            cur.execute("SELECT id FROM sync_failed WHERE attempts < ?", (max_attempts,))
            return [row[0] for row in cur.fetchall()]
        except Exception:
            return []

    def _sync_balance_text(self, conn):
        """Builds the accounting that reconciles the local entry count with
        COD's own total, for the completion message.

        Without this the updater was actively misleading: it reported a pending
        count from which quarantined IDs had already been subtracted, then
        declared the database "100% synchronized with COD" while thousands of
        COD IDs were absent from it. Observed directly on a real database --
        529,265 local entries against COD's 535,064, reported as "6 entries to
        process" and then as fully synchronized, with the entire 5,799-entry
        difference being the silent quarantine (see SYNC_MAX_RETRY_ATTEMPTS).
        Stating all three numbers makes the arithmetic close, so a gap against
        COD's published total is explained rather than looking like a bug."""
        lines = []
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM id WHERE id IS NOT NULL")
            local_total = int(cur.fetchone()[0])
        except Exception:
            local_total = 0
        quarantined = _quarantined_id_count(conn, self.max_retry_attempts)
        held = _held_id_count(conn)
        lines.append(f"Entries in the local database: {local_total:,}")
        if quarantined:
            lines.append(
                f"COD IDs skipped permanently: {quarantined:,} "
                f"(failed {self.max_retry_attempts} times: no pattern could be computed "
                f"from the CIF COD serves)")
        if held:
            lines.append(f"COD IDs on hold until publication: {held:,} "
                         f"(coordinates withheld by COD; fetched again once released)")
        if self._live_total:
            lines.append(f"IDs currently published by COD: {self._live_total:,}")
            unaccounted = self._live_total - local_total - quarantined - held
            if unaccounted > 0:
                lines.append(f"Still pending: {unaccounted:,}")
        return "\n".join(lines)

    def _repair_missing_blobs(self, conn):
        """Fixes entries that have peak values but missing binary BLOBs from aborted updates.

        Dropped the `OR length(peaks_blob) = 0` branch that used to be here:
        it made the whole condition impossible to satisfy with a single
        index, forcing a full table scan (confirmed by measurement: ~11s on
        an ~880k-row database, on every single run, most of it spent finding
        zero rows) that was the dominant cause of the app looking frozen for
        several seconds right after starting an Incremental Update. A
        zero-length (as opposed to NULL) peaks_blob would require an aborted
        write to have stored an empty bytes literal instead of leaving the
        column NULL, which no write path in this codebase does -- empirically
        confirmed to be 0 rows on the production database.
        """
        cur = conn.cursor()
        cur.execute(
            "SELECT rowid, dvalue, intensita FROM id WHERE peaks_blob IS NULL AND dvalue IS NOT NULL AND length(dvalue) > 0")
        rows = cur.fetchall()
        if not rows:
            return 0

        repaired_count = 0
        print(f"DEBUG: Repairing {len(rows)} incomplete entries without diffraction blob...")
        for rowid, d_str, i_str in rows:
            try:
                d_vals = np.fromstring(d_str, sep=',', dtype=np.float32)
                i_vals = np.fromstring(i_str, sep=',', dtype=np.float32)
                if len(d_vals) > 0:
                    mask = i_vals > 0
                    d_vals = d_vals[mask]
                    i_vals = i_vals[mask]
                    if len(d_vals) > 0:
                        with np.errstate(invalid='ignore', divide='ignore'):
                            th2_vals = np.degrees(2.0 * np.arcsin(np.clip(self.lam / (2.0 * d_vals), -1, 1))).astype(
                                np.float32)
                        interleaved = np.empty((len(d_vals), 3), dtype=np.float32)
                        interleaved[:, 0] = d_vals
                        interleaved[:, 1] = i_vals
                        interleaved[:, 2] = th2_vals
                        blob = interleaved.tobytes()
                        cur.execute("UPDATE id SET peaks_blob = ? WHERE rowid = ?", (blob, rowid))
                        index_entry_lines(cur, rowid, d_vals, i_vals, replace=False)
                        repaired_count += 1
            except Exception as e:
                print(f"Error repairing row {rowid}: {e}")
        conn.commit()
        return repaired_count

    def run(self):
        try:
            conn = sqlite3.connect(self.db_path, timeout=15.0)
            try:
                cur = conn.cursor()

                try:
                    cur.execute("PRAGMA journal_mode = WAL")
                    cur.execute("PRAGMA busy_timeout = 5000")
                except Exception:
                    pass

                # Ensure has_pattern column exists
                cur.execute("PRAGMA table_info(id)")
                columns = [row[1] for row in cur.fetchall()]
                if 'has_pattern' not in columns:
                    try:
                        cur.execute("ALTER TABLE id ADD COLUMN has_pattern INTEGER DEFAULT 0")
                        conn.commit()
                        print("DEBUG: Added has_pattern column to id table")
                    except Exception as e:
                        print(f"DEBUG: Could not add has_pattern column: {e}")

                # Create table if not exists (with has_pattern)
                cur.execute("""
                            CREATE TABLE IF NOT EXISTS id
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY,
                                chemical_formula
                                TEXT,
                                mineralname
                                TEXT,
                                dvalue
                                TEXT,
                                intensita
                                TEXT,
                                n
                                INTEGER,
                                cif
                                TEXT,
                                peaks_blob
                                BLOB,
                                has_pattern
                                INTEGER
                                DEFAULT
                                0
                            )
                            """)
                conn.commit()
                # A database created before new entries kept their CIF has no
                # column for it (see _store_new_entry).
                cur.execute("PRAGMA table_info(id)")
                if 'cif' not in [row[1] for row in cur.fetchall()]:
                    cur.execute("ALTER TABLE id ADD COLUMN cif TEXT")
                    conn.commit()

                # ============================================================
                # CHECKPOINT SYSTEM - tracks last processed ID for incremental updates
                # ============================================================
                # Create checkpoint table if it doesn't exist
                cur.execute("""
                            CREATE TABLE IF NOT EXISTS sync_checkpoint
                            (
                                key
                                TEXT
                                PRIMARY
                                KEY,
                                value
                                TEXT
                            )
                            """)
                conn.commit()

                # Entries that failed to download or compile are tracked here so they can
                # be retried in a later run instead of being silently lost once the
                # checkpoint advances past them.
                cur.execute("""
                            CREATE TABLE IF NOT EXISTS sync_failed
                            (
                                id INTEGER PRIMARY KEY,
                                attempts INTEGER DEFAULT 1,
                                last_attempt TEXT,
                                reason TEXT
                            )
                            """)
                # Both directions of the peaks_blob null-check are indexed:
                # IS NOT NULL is used by the (rare, one-time-per-run) accurate
                # stats query, and IS NULL is used by _repair_missing_blobs
                # below. Without these, each of those was a full scan over the
                # whole `id` table (confirmed by direct measurement: ~10s on an
                # ~880k-row database) on every single run, which was the actual
                # cause of the multi-second freeze right after starting an
                # Incremental Update -- long before any network activity even
                # begins. A fresh database (no prior Build/Enrich run) never had
                # either index created anywhere, so they're ensured here too.
                cur.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_notnull ON id(id) WHERE peaks_blob IS NOT NULL")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_isnull ON id(id) WHERE peaks_blob IS NULL")
                conn.commit()

                # Retrieve last processed ID from checkpoint
                cur.execute("SELECT value FROM sync_checkpoint WHERE key = 'last_processed_id'")
                row = cur.fetchone()
                last_processed_id = int(row[0]) if row else 0

                # Retrieve last sync date from checkpoint
                cur.execute("SELECT value FROM sync_checkpoint WHERE key = 'last_sync_date'")
                row = cur.fetchone()
                last_sync_date = row[0] if row else None

                print(f"DEBUG: Last processed ID: {last_processed_id}")
                print(f"DEBUG: Last sync date: {last_sync_date}")

                # 1. Repair incomplete entries from previous aborts
                self.progress.emit(0, 1, "Repairing diffraction vectors for incomplete entries...")
                repaired = self._repair_missing_blobs(conn)
                if repaired > 0:
                    print(f"DEBUG: Successfully repaired {repaired} incomplete entries.")
                    self.reload_request.emit()

                # 2. Load all local IDs. `id` is declared INTEGER PRIMARY KEY, so
                # sqlite3 already hands back native Python ints here -- the
                # previous str(row[0]).isdigit() + int(i) round-trip re-converted
                # every one of up to ~900k rows through string parsing twice for
                # no reason, holding the GIL continuously for a few seconds (long
                # enough to starve the GUI thread's event loop and trigger
                # macOS's "not responding" spinner right at the start of a run,
                # before any network activity even begins). isinstance() is a
                # cheap defensive check against the rare legacy/malformed row
                # without paying that conversion cost on the common case.
                cur.execute("SELECT id FROM id WHERE id IS NOT NULL")
                existing_ids = {row[0] for row in cur.fetchall() if isinstance(row[0], int) and row[0] > 0}

                print(f"DEBUG: Local database contains {len(existing_ids):,} registered entries.")

                # 2b. Load previously failed entries that are still eligible for a retry,
                # and separately the ones that have exhausted their retry budget. The full
                # live-list fetch below (all_cloud_ids) has no notion of sync_failed at
                # all, so without excluding exhausted_ids from new_ids too, an ID whose
                # CIF permanently 404s or never compiles would come right back as
                # "new" -- since it is never added to existing_ids either -- and get
                # retried forever, its attempts counter climbing past max_retry_attempts
                # on every single future run instead of stopping there.
                self._requeue_after_reader_change(conn)
                retryable_failed_ids = self._load_retryable_failed_ids(conn, self.max_retry_attempts)
                if retryable_failed_ids:
                    print(f"DEBUG: {len(retryable_failed_ids):,} previously failed entries are eligible for retry.")
                cur.execute("SELECT id FROM sync_failed WHERE attempts >= ?", (self.max_retry_attempts,))
                exhausted_ids = {row[0] for row in cur.fetchall()}
                if exhausted_ids:
                    print(f"DEBUG: {len(exhausted_ids):,} entries have exhausted their retry budget and will be skipped.")

                # 3. Fetch the full live master list and diff it against every locally-
                # existing ID -- see _fetch_one_url's comment on why this can't be
                # narrowed to "IDs greater than the last processed ID": COD does not
                # assign IDs in strictly increasing order over time, so that filter
                # used to permanently hide any new entry landing in a numerically
                # "old" ID block.
                self.progress.emit(0, 1, "Fetching COD master ID list...")
                all_cloud_ids = self._fetch_all_cod_ids()
                self._live_total = len(all_cloud_ids)

                # 4. Filter out IDs that already exist locally, and merge in the retry
                # candidates.
                # IMPORTANT: sort ASCENDING. The checkpoint stores the highest ID that has
                # been *attempted*, purely for informational/reset purposes now (it no
                # longer filters what gets fetched -- see above). Sorting descending (as
                # this used to do) combined with a per-run `limit` made the checkpoint jump
                # straight to the newest COD id after the very first limited run, causing
                # every later run to report "100% synchronized" while the entire older
                # backlog was never downloaded.
                # Entries on hold are left alone until their release date,
                # then offered again like any other.
                cur.execute("SELECT id FROM sync_failed WHERE reason LIKE 'on_hold:%' "
                            "AND substr(reason, 9) > ?", (dt.now().strftime('%Y-%m-%d'),))
                held_ids = {row[0] for row in cur.fetchall()}
                new_ids = [cid for cid in all_cloud_ids
                           if cid not in existing_ids and cid not in exhausted_ids and cid not in held_ids]
                retry_ids = [cid for cid in retryable_failed_ids
                             if cid not in existing_ids and cid not in held_ids]
                new_ids = sorted(set(new_ids) | set(retry_ids))

                total_pending = len(new_ids)
                print(f"DEBUG: Total new/retry entries pending for download: {total_pending:,}")

                # Surfaced, not just logged: the pending count alone reads as
                # "COD has only this many entries you lack", which is wrong
                # whenever anything sits in quarantine. Kept short because
                # on_incremental_progress truncates to 40 characters for the
                # button label.
                if exhausted_ids:
                    self.progress.emit(
                        0, max(1, total_pending),
                        f"{total_pending:,} pending, {len(exhausted_ids):,} skipped")

                if not new_ids:
                    balance = self._sync_balance_text(conn)
                    conn.close()
                    self.reload_request.emit()
                    self.finished_update.emit(
                        0, 0,
                        "Nothing left to download from COD.\n\n" + balance)
                    return

                if self.limit > 0:
                    new_ids = new_ids[:self.limit]

                total = len(new_ids)
                added = 0
                failed = 0
                held = 0
                run_started = dt.now().strftime('%Y-%m-%d %H:%M:%S')
                processed_count = 0
                max_id_processed = last_processed_id

                # 5. Two-stage pipeline per batch: download CIFs concurrently over threads
                # (I/O-bound), then compile XRPD patterns concurrently over a process pool
                # (CPU-bound: pymatgen/XRDCalculator work holds the GIL, so running it
                # inside a ThreadPoolExecutor does not actually parallelize it across
                # cores).
                #
                # Download concurrency is deliberately capped separately from
                # compile concurrency: `self.workers` (now allowed up to
                # cpu_count(), e.g. 14 on a modern machine) is the right scale for
                # the CPU-bound compile pool, but crystallography.net is a modest
                # academic server, not something that scales with the local
                # machine's core count. Confirmed directly: a retry run that fired
                # ~7,000 downloads with max_workers=self.workers (14) failed
                # almost all of them as "download_failed", yet manually curling
                # the exact same URLs one at a time immediately afterward
                # succeeded every time -- the burst of concurrent requests was
                # overwhelming/throttling the server, not a problem with the
                # entries or the server being down.
                download_workers = min(self.workers, 6)
                # self.batch_size comes from the "Batch size (10-100)" dialog
                # field; clamp defensively in case a caller ever constructs
                # this worker directly with an out-of-range or missing value.
                batch_chunk_size = max(10, min(100, int(self.batch_size or 20)))
                pool_size = max(1, min(cpu_count(), self.workers))
                pattern_pool = Pool(processes=pool_size)
                try:
                    for chunk_start in range(0, total, batch_chunk_size):
                        if not self._is_running:
                            conn.commit()
                            conn.close()
                            self.reload_request.emit()
                            self.error.emit("Update paused by user.")
                            return

                        chunk = new_ids[chunk_start:chunk_start + batch_chunk_size]

                        # Stage 1: download raw CIF text concurrently (I/O-bound).
                        cif_by_id = {}
                        downloaded_in_chunk = 0
                        with ThreadPoolExecutor(max_workers=download_workers) as executor:
                            future_to_id = {executor.submit(self._download_cif, cid): cid for cid in chunk}
                            for future in as_completed(future_to_id):
                                cod_id, cif_txt = future.result()
                                cif_by_id[cod_id] = cif_txt
                                downloaded_in_chunk += 1
                                # Emitted per CIF (not just once per 20-item chunk)
                                # so the UI visibly keeps moving even when a batch
                                # takes a while overall -- previously the status
                                # text and progress bar were frozen for the whole
                                # download+compile duration of each chunk, which
                                # was indistinguishable from an actual hang when a
                                # chunk happened to take several minutes.
                                self.progress.emit(
                                    processed_count + downloaded_in_chunk, total,
                                    f"Downloading — {processed_count + downloaded_in_chunk}/{total} processed | +{added} added"
                                )
                                if not self._is_running:
                                    # Cancel whatever hasn't started yet so the `with`
                                    # block's implicit shutdown(wait=True) doesn't sit
                                    # through every remaining per-request timeout.
                                    # Already-in-flight requests still finish on their
                                    # own (bounded by their own request timeout).
                                    for f in future_to_id:
                                        f.cancel()
                                    break

                        if not self._is_running:
                            conn.commit()
                            conn.close()
                            self.reload_request.emit()
                            self.error.emit("Update paused by user.")
                            return

                        # Stage 2: compile XRPD patterns concurrently across processes,
                        # with a per-CIF timeout. pymatgen's symmetry analysis (spglib)
                        # can occasionally hang or run for a very long time on a
                        # pathological structure; pool.map() has no timeout, so a single
                        # bad CIF used to stall the entire sync indefinitely (observed:
                        # 12+ hours with zero progress, stable internet connection). A
                        # timed-out entry is simply left out of compiled_by_id, which the
                        # loop below already treats as a compile failure -> queued for
                        # retry in sync_failed. Since multiprocessing.Pool cannot cancel
                        # a single in-flight task, the whole pool is discarded and
                        # recreated whenever a timeout happens, so the worker stuck on
                        # the bad CIF doesn't sit unusable for the rest of the run.
                        ids_to_compile = [cid for cid in chunk if cif_by_id.get(cid)]
                        compiled_by_id = {}
                        if ids_to_compile:
                            async_results = {
                                cid: pattern_pool.apply_async(_compile_pattern_job, ((cif_by_id[cid], self.wavelength),))
                                for cid in ids_to_compile
                            }
                            stuck = False
                            interrupted = False
                            compiled_in_chunk = 0

                            # Poll every still-pending result round-robin instead of
                            # blocking on them in submission order. Blocking
                            # sequentially meant that if the FIRST CIF in a chunk
                            # happened to be a slow/pathological structure, the UI
                            # sat showing "1/20" for up to compile_timeout seconds
                            # even though CIFs #2-20 (running concurrently in the
                            # other pool workers) had often already finished --
                            # observed directly: progress frozen at "1/20 ... | COD
                            # 4119196" for minutes while other workers were clearly
                            # still busy. Each CID gets its own compile_timeout
                            # measured from when it was submitted, so a single bad
                            # structure is dropped on its own schedule without
                            # holding up ones that already completed.
                            pending = dict(async_results)
                            cid_deadline = {cid: time.monotonic() + self.compile_timeout for cid in pending}
                            while pending:
                                if not self._is_running:
                                    interrupted = True
                                    break
                                now = time.monotonic()
                                made_progress = False
                                for cid in list(pending.keys()):
                                    ares = pending[cid]
                                    if ares.ready():
                                        try:
                                            compiled_by_id[cid] = ares.get(timeout=0)
                                        except Exception as exc:
                                            print(f"DEBUG: Pattern compilation for COD {cid} raised {exc!r}.")
                                        del pending[cid]
                                    elif now > cid_deadline[cid]:
                                        stuck = True
                                        print(f"DEBUG: Pattern compilation for COD {cid} exceeded {self.compile_timeout}s, dropping it and recreating the worker pool.")
                                        del pending[cid]
                                    else:
                                        continue
                                    made_progress = True
                                    compiled_in_chunk += 1
                                    # Same reasoning as the per-CIF download progress
                                    # above: without this, a chunk with a couple of
                                    # slow structures (pymatgen symmetry analysis can
                                    # legitimately take tens of seconds on a complex
                                    # cell) left the UI showing no movement at all for
                                    # the entire chunk, indistinguishable from a hang.
                                    self.progress.emit(
                                        processed_count + compiled_in_chunk, total,
                                        f"Compiling — {processed_count + compiled_in_chunk}/{total} processed | +{added} added | COD {cid}"
                                    )
                                if pending and not made_progress:
                                    time.sleep(0.5)
                            if stuck:
                                pattern_pool.terminate()
                                pattern_pool.join()
                                pattern_pool = Pool(processes=pool_size)
                            if interrupted:
                                # pattern_pool cleanup is handled by the enclosing
                                # try/finally below.
                                conn.commit()
                                conn.close()
                                self.reload_request.emit()
                                self.error.emit("Update paused by user.")
                                return

                        for cod_id in chunk:
                            cif_txt = cif_by_id.get(cod_id)
                            result = compiled_by_id.get(cod_id)

                            if not cif_txt:
                                failed += 1
                                self._record_failed(conn, cod_id, "download_failed")
                            elif not result or not result[0] or not result[1] or not result[2] or result[3] < 3:
                                held_until = _cod_hold_until(cif_txt)
                                if held_until and held_until > dt.now().strftime('%Y-%m-%d'):
                                    held += 1
                                    self._record_held(conn, cod_id, held_until)
                                else:
                                    # A hold date already past with the
                                    # coordinates still withheld is not a
                                    # release to wait for: 3000057 was due in
                                    # 2017 and is still "to be published".
                                    failed += 1
                                    self._record_failed(conn, cod_id, "coordinates_withheld"
                                                        if held_until else "pattern_compile_failed")
                            else:
                                _, d_str, i_str, npts, formula = result
                                mineral = self._extract_mineral_name(cif_txt)
                                if not formula or formula == "Unknown":
                                    mf = re.search(r'_chemical_formula_sum\s+[\'\"]?([^\n\r]+)', cif_txt)
                                    formula = mf.group(1).strip().strip("'\"")[:120] if mf else "Unknown"
                                if self._store_new_entry(conn, cod_id, d_str, i_str, formula, mineral, cif_txt):
                                    added += 1
                                self._clear_failed(conn, cod_id)

                            # Advance the checkpoint on every attempted ID, success or
                            # failure, so a single unreachable/broken entry can never
                            # permanently stall the sync. Retry candidates are always
                            # <= last_processed_id, so this never rewinds the checkpoint.
                            if cod_id > max_id_processed:
                                max_id_processed = cod_id

                            processed_count += 1
                            # processed_count already counts 1, 2, 3, ... total across
                            # the whole run (it is never reset per chunk) -- adding
                            # chunk_start here double-counted the offset, making the
                            # displayed progress inflate to roughly 2x the real count
                            # as the run went on (observed: "6540/5000" while only
                            # 3073 entries had actually been added).
                            current_idx = processed_count
                            self.progress.emit(current_idx, total,
                                               f"Storing — {current_idx}/{total} processed | +{added} added | COD {cod_id}")

                        conn.commit()
                        # update_db_labels (behind reload_request) runs a COUNT(*)
                        # over the whole `id` table (even after indexing, several
                        # seconds on an 800k+ row database because of the legacy
                        # dvalue/TRIM() fallback check). Emitting this once per
                        # 20-item chunk meant up to 5,000 multi-second GUI-thread
                        # stalls over a single 100k-entry run -- almost certainly
                        # the dominant cause of both "takes days" and "unresponsive
                        # for a while", far more than the actual download/compile
                        # work. The progress bar and status text (updated per item,
                        # not per chunk) already give live feedback during the run,
                        # so this "Loaded DBs" label simply isn't refreshed live
                        # anymore -- it still updates normally when the run finishes,
                        # errors, or is aborted (see on_incremental_finished /
                        # on_incremental_error).

                        # ============================================================
                        # UPDATE CHECKPOINT after each batch
                        # ============================================================
                        if max_id_processed > last_processed_id:
                            cur.execute(
                                "INSERT OR REPLACE INTO sync_checkpoint (key, value) VALUES (?, ?)",
                                ('last_processed_id', str(max_id_processed))
                            )
                            cur.execute(
                                "INSERT OR REPLACE INTO sync_checkpoint (key, value) VALUES (?, ?)",
                                ('last_sync_date', dt.now().strftime('%Y-%m-%d %H:%M:%S'))
                            )
                            conn.commit()
                            print(f"DEBUG: Checkpoint updated to ID {max_id_processed}")
                finally:
                    pattern_pool.terminate()
                    pattern_pool.join()

                # ============================================================
                # FINAL CHECKPOINT UPDATE
                # ============================================================
                cur = conn.cursor()
                cur.execute(
                    "INSERT OR REPLACE INTO sync_checkpoint (key, value) VALUES (?, ?)",
                    ('last_processed_id', str(max_id_processed))
                )
                cur.execute(
                    "INSERT OR REPLACE INTO sync_checkpoint (key, value) VALUES (?, ?)",
                    ('last_sync_date', dt.now().strftime('%Y-%m-%d %H:%M:%S'))
                )
                conn.commit()

                # Recomputed here, not reused from the start of the run: this
                # run has just added entries and may have pushed more IDs over
                # the retry limit, so the pre-run numbers would no longer add up.
                balance = self._sync_balance_text(conn)
                try:
                    exhausted_now = int(conn.execute(
                        "SELECT COUNT(*) FROM sync_failed WHERE attempts >= ? AND last_attempt >= ?",
                        (self.max_retry_attempts, run_started)).fetchone()[0])
                except Exception:
                    exhausted_now = 0
            finally:
                conn.close()

            self.reload_request.emit()

            msg = f"Synchronization Completed!\n\nSuccessfully added {added:,} new structures."
            if failed:
                # Split by what happens next. All failures used to be reported
                # as "will be retried", including those that had just failed
                # for the last time: three entries were announced as retried
                # in the same message that counted them among the permanently
                # skipped.
                exhausted_now = min(exhausted_now, failed)
                retried = failed - exhausted_now
                if retried:
                    msg += f"\n{retried:,} entries failed this run and will be retried."
                if exhausted_now:
                    msg += (f"\n{exhausted_now:,} entries failed for the "
                            f"{self.max_retry_attempts}th time and are now skipped permanently.")
            if held:
                msg += (f"\n{held:,} entries are on hold at COD (coordinates withheld until "
                        f"publication) and will be fetched again once released.")
            if getattr(self, "requeued", 0):
                msg += (f"\n{self.requeued:,} entries skipped by earlier runs were tried again "
                        f"because the CIF reader has changed since.")
            if balance:
                msg += "\n\n" + balance
            self.finished_update.emit(added, failed, msg)

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error.emit(f"Execution Error / Database Locked: {str(e)}")


# macOS marks a file that exists only in the cloud with this stat flag
# (SF_DATALESS). Both iCloud Drive and the modern Dropbox file provider use it,
# confirmed on this machine: 3004 such files in one iCloud folder and 961 in a
# Dropbox one. Reading a byte of such a file blocks until the operating system
# has fetched the whole thing, which is why opening one froze the window until
# the download finished. st_flags exists only on BSD-derived systems, so the
# check degrades to "nothing is dataless" on Windows and Linux.
CLOUD_DATALESS_FLAG = 0x40000000


def dataless_cloud_files(paths):
    """Which of these paths are cloud placeholders that would block on read."""
    pending = []
    for p in paths:
        try:
            if os.lstat(p).st_flags & CLOUD_DATALESS_FLAG:
                pending.append(p)
        except (OSError, AttributeError, ValueError):
            continue
    return pending


class CloudFileMaterialiser(QThread):
    """Forces cloud-only files to be downloaded, off the GUI thread.

    There is no supported way to ask for a download and poll it, so this simply
    reads each file through: the read is what triggers the fetch, and it returns
    once the file is local. Doing that here rather than on the GUI thread is the
    entire point -- the work takes exactly as long either way, but the window
    keeps repainting and the user gets a progress dialog and a Cancel instead of
    a beachball and a "not responding" title bar.
    """
    progress = pyqtSignal(int, int, str)
    finished_all = pyqtSignal(list)

    def __init__(self, paths):
        super().__init__()
        self.paths = list(paths)
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        failed = []
        total = len(self.paths)
        for i, p in enumerate(self.paths, start=1):
            if not self._is_running:
                break
            self.progress.emit(i, total, os.path.basename(p))
            try:
                with open(p, 'rb') as fh:
                    # Chunked so a cancel is noticed part-way through a large
                    # file instead of only between files.
                    while self._is_running and fh.read(1 << 20):
                        pass
            except Exception as e:
                print(f"DEBUG: could not materialise {p}: {e}")
                failed.append(p)
        self.finished_all.emit(failed)


class StartupStatsWorker(QThread):
    """Runs the one-time startup database migration-check and stats gathering off
    the main thread, so the main window can appear immediately instead of being
    blocked on COUNT(*) queries over a multi-hundred-thousand-row database before
    the very first paint. migrate_database_to_compact and _compute_db_label_stats
    are pure sqlite3 I/O with no Qt widget access, so calling them here from a
    background thread is safe; only the results travel back to the main thread
    (via finished_stats) to actually update the UI.
    """
    finished_stats = pyqtSignal(int, int, list, list)

    def __init__(self, main_window, db_paths):
        super().__init__()
        self.main_window = main_window
        self.db_paths = db_paths

    def stop(self):
        # This is a short, one-shot, read-only task (typically finishes within a
        # few seconds) with no natural interruption point, unlike the long-running
        # workers. This method exists only so closeEvent's uniform
        # "worker.stop(); worker.wait(2000)" cleanup doesn't need a special case
        # for it if the window closes while it's still running.
        pass

    def run(self):
        # The whole body is wrapped so an exception here (e.g. a corrupt/
        # unreadable path in a saved db_paths list) can never escape run()
        # unhandled -- that reaches the global excepthook from this background
        # thread, which is unsafe (see _qt_exception_hook's own comment; a
        # different worker crashed the app this way before this was added).
        try:
            for db_path in self.db_paths:
                conn = None
                try:
                    conn = sqlite3.connect(db_path)
                    cur = conn.cursor()
                    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='id'")
                    if cur.fetchone():
                        self.main_window.migrate_database_to_compact(db_path)
                except Exception as e:
                    print(f"StartupStatsWorker: skipping {db_path}: {e}")
                finally:
                    if conn is not None:
                        conn.close()

            total_rows, total_patterns, valid_dbs, existing_db_paths = self.main_window._compute_db_label_stats(self.db_paths)
            self.finished_stats.emit(total_rows, total_patterns, valid_dbs, existing_db_paths)
        except Exception as e:
            print(f"StartupStatsWorker failed: {e}")


class CheckpointFetchWorker(QThread):
    """One-shot background read of the sync_checkpoint table for a single
    database path. Used so opening the "Update Options" / "Reset Checkpoint"
    dialogs never touches disk on the GUI thread: even with a short SQLite
    busy-timeout, the plain file open()/read() syscalls underneath can still
    stall for a noticeable moment if StartupStatsWorker (or an active sync)
    is simultaneously hammering the same multi-GB file with sequential I/O --
    that stall is what macOS's "Application Not Responding" heuristic reacts
    to, regardless of how low the SQLite-level timeout is set.
    """
    result_ready = pyqtSignal(object, object)

    def __init__(self, db_path):
        super().__init__()
        self.db_path = db_path

    def stop(self):
        pass

    def run(self):
        checkpoint_id, checkpoint_date = None, None
        try:
            conn = sqlite3.connect(self.db_path, timeout=0.5)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sync_checkpoint'")
            if cur.fetchone():
                cur.execute("SELECT key, value FROM sync_checkpoint")
                rows = dict(cur.fetchall())
                checkpoint_id = rows.get('last_processed_id')
                checkpoint_date = rows.get('last_sync_date')
            conn.close()
        except Exception:
            pass
        self.result_ready.emit(checkpoint_id, checkpoint_date)


class QuickSearchWorker(QThread):
    """Reads the entries matching a database lookup.

    A lookup is a scan of the whole table: up to a minute on the full COD
    database from a slow disk. On the window's own thread that was a frozen
    program with no way out."""

    def __init__(self, db_paths, query, parsed, n_els_wanted):
        super().__init__()
        self.db_paths, self.query, self.parsed = list(db_paths), query, parsed
        self.n_els_wanted = n_els_wanted
        self.rows, self.scanned = [], 0
        self._is_running, self._conn = True, None

    def stop(self):
        self._is_running = False
        conn = self._conn
        if conn is not None:
            try:
                conn.interrupt()
            except sqlite3.Error:
                pass

    def _open(self, db):
        self._conn = sqlite3.connect(db, check_same_thread=False)
        return self._conn

    def run(self):
        query, parsed, n_els_wanted = self.query, self.parsed, self.n_els_wanted
        required = parsed[0] if parsed else None
        excluded = parsed[1] if parsed else []
        added_count = 0
        scanned = 0
        for db in self.db_paths:
            if added_count >= 100 or not self._is_running:
                break
            db_prefix = os.path.basename(db).split('.')[0][:3].upper()
            conn = self._open(db)
            try:
                try:
                    conn.execute("PRAGMA query_only = ON")
                    conn.execute("PRAGMA temp_store = MEMORY")
                    conn.execute("PRAGMA busy_timeout = 1500")
                except Exception:
                    pass
                c = conn.cursor()
                formula_col = None
                name_col = None
                has_blob = False
                c.execute("PRAGMA table_info(id)")
                for col in c.fetchall():
                    col_name = col[1]
                    col_lower = col_name.lower()
                    if col_lower in ('chemical_formula', 'formula', 'chem_formula', 'sum_formula', 'formula_sum'):
                        formula_col = col_name
                    if col_lower in ('mineralname', 'mineral_name', 'name', 'phase_name', 'commonname', 'common_name'):
                        name_col = col_name
                    if col_lower == 'peaks_blob':
                        has_blob = True
                search_terms = []
                sql_parts = []
                if parsed:
                    if not formula_col:
                        continue
                    # Coarse, deliberately over-inclusive prefilter: LIKE is
                    # case-insensitive, so '%Cs%' also matches the "CS" in
                    # HgCSNCl. That is the safe direction -- it must never
                    # drop an entry the exact test would keep -- and
                    # formula_elements() applies the exact test below.
                    # Each required group becomes an OR of LIKEs, and the
                    # groups are ANDed together. Exclusions are deliberately
                    # NOT expressed here: the coarse LIKE over-matches, so a
                    # NOT LIKE would drop entries the exact test would keep.
                    clauses = []
                    for alts in required:
                        clauses.append("(" + " OR ".join(f"{formula_col} LIKE ?" for _ in alts) + ")")
                        search_terms.extend(f"%{el}%" for el in alts)
                    sql_parts.append(" AND ".join(clauses))
                else:
                    if formula_col:
                        sql_parts.append(f"{formula_col} LIKE ? COLLATE NOCASE")
                        search_terms.append(f"%{query}%")
                    if name_col:
                        sql_parts.append(f"{name_col} LIKE ? COLLATE NOCASE")
                        search_terms.append(f"%{query}%")
                if not sql_parts:
                    continue
                # A compositional search rejects most of what the coarse
                # prefilter returns, so it has to read more rows than it
                # keeps; the literal search keeps almost everything it reads.
                remaining = (100 - added_count) * (40 if parsed else 1)
                blob_expr = "peaks_blob" if has_blob else "NULL"
                has_cif = False
                c.execute("PRAGMA table_info(id)")
                has_cif = any(col[1].lower() == "cif" for col in c.fetchall())
                cif_expr = "cif" if has_cif else "NULL"
                pattern_clause = "((dvalue IS NOT NULL AND TRIM(dvalue) != '') OR peaks_blob IS NOT NULL)" if has_blob else "(dvalue IS NOT NULL AND TRIM(dvalue) != '')"
                c.execute(
                    f"SELECT rowid, {formula_col or 'NULL'}, {name_col or 'NULL'}, dvalue, intensita, {blob_expr}, {cif_expr} "
                    f"FROM id WHERE ({' OR '.join(sql_parts)}) "
                    f"AND {pattern_clause} "
                    "LIMIT ?",
                    tuple(search_terms + [remaining])
                )
                for row in c:
                    cod_id = row[0]
                    formula = row[1] if row[1] else "Unknown"
                    mineral = row[2] if row[2] else ""
                    scanned += 1
                    els = None
                    if parsed or n_els_wanted:
                        els = XRDOriginPro.formula_elements(formula)
                    # Exact composition test, on real element symbols.
                    if required and not all(any(a in els for a in alts) for alts in required):
                        continue
                    if excluded and any(el in els for el in excluded):
                        continue
                    # "# Elements" restricts to entries with exactly that many
                    # distinct elements -- the difference between "contains Cs,
                    # Sn and Cl" and "is a caesium tin chloride and nothing
                    # else". The spinner has existed since the search was
                    # written but was never connected to it.
                    if n_els_wanted and len(els) != n_els_wanted:
                        continue
                    # The row travels as read; the window builds the table.
                    self.rows.append((cod_id, formula, mineral, db_prefix, row[3], row[4], row[5],
                                      XRDOriginPro.cif_summary(row[6]) if len(row) > 6 else None))
                    added_count += 1
                    if added_count >= 100:
                        break
            except Exception as e:
                # Per-database, not around the whole loop: one malformed/
                # unexpected-schema database used to abort the search across
                # every OTHER loaded database too, not just the failing one.
                if self._is_running:
                    print(f"quick_search_db: skipping {db}: {e}")
                continue
            finally:
                self._conn = None
                conn.close()
        self.scanned = scanned


class XRDOriginPro(QMainWindow):
    """
    Main application window for Araucaria X-ray Diffraction Analysis.
    Handles data loading, processing, search-match, and TOPAS export.
    """

    def __init__(self):
        """Initialize the main window and all components."""
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Araucaria X-ray Diffraction Analysis {__version__}")
        # macOS puts About under the application menu, and that is where a Mac
        # user looks for it; the menu bar there is the global one, so this adds
        # nothing to the window itself. Elsewhere the program deliberately has
        # no menu bar -- every action lives in a tab -- so the button in Tab 3
        # is the only route.
        if sys.platform == "darwin":
            about_action = QAction("About Araucaria", self)
            about_action.setMenuRole(QAction.MenuRole.AboutRole)
            about_action.triggered.connect(self.show_about)
            self.menuBar().addMenu("&Help").addAction(about_action)
        self.setGeometry(50, 50, 1600, 950)
        self.setAcceptDrops(True)

        # Data storage
        self.datasets = []
        self.confirmed_phases = []
        # Cell scaling refined by the last search, per candidate name.
        self._phase_cell_scale = {}
        self.search_results_memory = LRUDict(maxsize=500)

        # Plot and interaction state
        self._keep_zoom = False
        self._drag_bg_pt = None
        self.overlay_lines = None
        self._preview_phase_name = None
        self._last_kinetics_data = None
        self._peak_crosshair_v = None
        self._peak_crosshair_h = None
        self._plot_background = None
        self._insitu_stale = False
        self._phase_preview_cache = {}
        self._phase_preview_workers = []
        self._current_preview_cod_id = None

        # Settings
        self.settings = QSettings("LCCEM", "XRDOriginPro")

        # Database paths
        self.db_paths = self.settings.value("db_paths", [])
        if isinstance(self.db_paths, str):
            self.db_paths = [self.db_paths]
        self.db_paths = [p for p in self.db_paths if os.path.exists(p)]

        # Initialize worker references
        self.cif_worker = None
        self._incremental_worker = None
        self._enrich_worker = None
        self._checkpoint_fetch_worker = None
        self.search_match_worker = None
        self._topas_worker = None
        self._quick_worker = None
        self._search_stopped = False
        self._closing = False
        self._zoom_before_edit = False

        # Load default database if available. When frozen (PyInstaller),
        # starter_db.sqlite is expected next to the app as seen in Finder/Explorer,
        # not buried inside the bundle:
        # - Windows/Linux --onedir: sys.executable's own directory IS that folder.
        # - macOS .app bundle: sys.executable lives inside Contents/MacOS/, three
        #   levels below the folder that actually contains Araucaria.app (e.g.
        #   /Applications) -- walk up to it, otherwise a file placed next to the
        #   app icon in Finder would never be found.
        if not self.db_paths:
            if getattr(sys, 'frozen', False):
                exe_dir = os.path.dirname(sys.executable)
                if sys.platform == 'darwin' and exe_dir.endswith(os.path.join('Contents', 'MacOS')):
                    app_dir = os.path.abspath(os.path.join(exe_dir, '..', '..', '..'))
                else:
                    app_dir = exe_dir
            else:
                app_dir = os.path.dirname(os.path.abspath(__file__))
            starter_path = os.path.join(app_dir, "starter_db.sqlite")
            if os.path.exists(starter_path):
                self.db_paths.append(starter_path)
                self.settings.setValue("db_paths", self.db_paths)

        # Keyboard state for shift key
        self._shift_pressed = False

        # Initialize UI
        self.init_ui()

        # Status bar
        self.app_status = QStatusBar(self)
        self.app_status.setSizeGripEnabled(False)
        self.setStatusBar(self.app_status)
        self.app_status.showMessage("Ready")

        # Database migration-check and stats (row counts, XRPD coverage) run in the
        # background: on a large database (hundreds of thousands of rows) the
        # COUNT(*) queries alone can take several seconds, which used to block the
        # window from appearing at all. The window now shows immediately with a
        # placeholder, and the real "Loaded DBs: ..." label fills in a moment
        # later via StartupStatsWorker's finished_stats signal.
        self._startup_stats_worker = None
        if self.db_paths:
            self.lbl_dbs.setText("Loading database info...")
            self.lbl_dbs.setStyleSheet("color: #555; font-style: italic; font-weight: bold;")
            self._startup_stats_worker = StartupStatsWorker(self, self.db_paths)
            self._startup_stats_worker.finished_stats.connect(self._on_startup_stats_ready)
            self._startup_stats_worker.start()
        self.update_peak_confirmation_banner()

        # Deferred so the window is up and interactive first: the check runs
        # in its own thread and stays quiet unless a newer release exists.
        self.update_worker = None
        QTimer.singleShot(3000, self._maybe_check_updates_on_startup)

    # ============================================================
    # UI Helper Methods
    # ============================================================

    def is_visible(self, idx):
        """Check if a dataset is visible based on checkbox state."""
        item = self.table.item(idx, 0)
        return item is None or item.checkState() == Qt.CheckState.Checked

    def _show_status(self, message, timeout=0):
        """Display a message in the status bar."""
        bar = self.statusBar()
        if bar is not None:
            bar.showMessage(message, timeout)

    def _get_db_entry_count(self):
        """Get the total number of entries in the first database."""
        if not self.db_paths:
            return 0
        try:
            conn = sqlite3.connect(self.db_paths[0])
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM id")
            count = cur.fetchone()[0]
            conn.close()
            return count
        except Exception:
            return 0

    def _get_checkpoint_summary(self, db_path):
        """Reads the sync checkpoint for a specific database path (not just
        self.db_paths[0]). Returns (last_processed_id, last_sync_date), both
        None if there is no checkpoint yet."""
        try:
            # A plain read-write connection, not a read-only URI: mode=ro can fail
            # to open while another connection (e.g. an active sync) holds the
            # database in WAL mode, even though this call only ever reads.
            #
            # This is called synchronously from the GUI thread while building the
            # "Update Options" dialog, and can contend with StartupStatsWorker
            # still reading the same multi-GB file in the background right after
            # launch. A short busy-timeout makes it fail fast (falling back to
            # "no checkpoint info" below) instead of freezing the UI for up to 5s.
            conn = sqlite3.connect(db_path, timeout=0.5)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sync_checkpoint'")
            if not cur.fetchone():
                conn.close()
                return None, None
            cur.execute("SELECT key, value FROM sync_checkpoint")
            rows = dict(cur.fetchall())
            conn.close()
            return rows.get('last_processed_id'), rows.get('last_sync_date')
        except Exception:
            return None, None

    def check_sync_status(self):
        """Check the current sync status from the checkpoint table."""
        if not self.db_paths:
            return "No database loaded."

        db_path = self.db_paths[0]
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()

            # Check if checkpoint table exists
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sync_checkpoint'")
            if not cur.fetchone():
                conn.close()
                return "No checkpoint found. This database has never been synced."

            # Get checkpoint data
            cur.execute("SELECT key, value FROM sync_checkpoint")
            rows = cur.fetchall()
            conn.close()

            if not rows:
                return "Checkpoint exists but is empty."

            result = {}
            for key, value in rows:
                result[key] = value

            # Get total entries
            total_entries = self._get_db_entry_count()

            status = f"""
            Sync Status:
            ------------
            Total entries in database: {total_entries:,}
            Last processed COD ID: {result.get('last_processed_id', 'N/A')}
            Last sync date: {result.get('last_sync_date', 'N/A')}
            """
            return status

        except Exception as e:
            return f"Error checking sync status: {e}"

    # ============================================================
    # Database Migration
    # ============================================================

    def migrate_database_to_compact(self, db_path):
        """Migrate database to compact BLOB format for faster searches."""
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='id'")
            if not cur.fetchone():
                conn.close()
                return

            cur.execute("PRAGMA table_info(id)")
            cols = [row[1] for row in cur.fetchall()]

            # Add missing columns
            if 'peaks_blob' not in cols:
                cur.execute("ALTER TABLE id ADD COLUMN peaks_blob BLOB")
                conn.commit()
            if 'has_pattern' not in cols:
                cur.execute("ALTER TABLE id ADD COLUMN has_pattern INTEGER DEFAULT 0")
                conn.commit()

            # Ensured here (not just in the sync workers) since this method can
            # run against any loaded database, including one that predates
            # these indexes.
            cur.execute("CREATE INDEX IF NOT EXISTS idx_peaks_blob_isnull ON id(id) WHERE peaks_blob IS NULL")
            conn.commit()

            # Convert existing entries that already have dvalue/intensita strings but no
            # compact BLOB yet. This must actually run: SearchMatchWorker switches an entire
            # database to the fast BLOB-only path as soon as ANY row has peaks_blob set, so
            # un-migrated rows would otherwise be silently excluded from every future search.
            #
            # INDEXED BY is required, not optional: without it, SQLite's planner
            # picked idx_dvalue_notnull instead (a covering index for the
            # dvalue-not-empty condition, which matches almost the entire
            # table) over the far more selective idx_peaks_blob_isnull,
            # because the dvalue condition happens to be an exact textual
            # match for that index's own partial-index expression. Confirmed
            # by direct measurement: the un-forced query took 60s to find 0
            # rows on an ~880k-row database (scanning ~519k dvalue-index
            # entries and rejecting nearly all of them), called synchronously
            # on the GUI thread right after every Incremental Update's "OK"
            # dialog -- forcing the correct index drops this to under 1ms.
            select_cur = conn.cursor()
            select_cur.execute(
                "SELECT rowid, dvalue, intensita FROM id INDEXED BY idx_peaks_blob_isnull "
                "WHERE peaks_blob IS NULL AND dvalue IS NOT NULL AND TRIM(dvalue) != ''")
            write_cur = conn.cursor()
            lam = 1.54056
            converted = 0
            for rowid, dvalue, intensita in select_cur:
                blob = _peaks_to_blob(dvalue, intensita, lam)
                if blob is None:
                    continue
                write_cur.execute("UPDATE id SET peaks_blob = ?, has_pattern = 1 WHERE rowid = ?", (blob, rowid))
                # Indexed too, or an indexed database would never return it
                # (see DBPatternEnricherWorker.store_peaks_as_blob). It had no
                # blob until now, so it has no index lines to replace.
                arrays = _blob_to_peak_arrays(blob)
                if arrays is not None:
                    index_entry_lines(write_cur, rowid, arrays[0], arrays[1], replace=False)
                converted += 1
                if converted % 5000 == 0:
                    conn.commit()
            conn.commit()
            if converted:
                print(f"Migrated {converted} entries to compact BLOB format in {os.path.basename(db_path)}.")
            conn.close()
        except Exception as e:
            print(f"Migration error for {db_path}: {e}")

    # ============================================================
    # User Interface Initialization
    # ============================================================

    def init_ui(self):
        """Initialize the complete user interface."""
        mw = QWidget()
        self.setCentralWidget(mw)
        ml = QHBoxLayout(mw)
        ml.setContentsMargins(5, 5, 5, 5)

        # Main splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        ml.addWidget(self.splitter)

        # Left panel
        lw = QWidget()
        side = QVBoxLayout(lw)
        side.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()

        # ============================================================
        # Tab 1: Data & Physics
        # ============================================================
        self._init_tab_data()

        # ============================================================
        # Tab 2: Analysis Tools
        # ============================================================
        self._init_tab_analysis()

        # ============================================================
        # Tab 3: Phase ID & Quant
        # ============================================================
        self._init_tab_phase_id()

        # ============================================================
        # Tab 4: Export
        # ============================================================
        self._init_tab_export()

        # ============================================================
        # Tab 5: Microstructure
        # ============================================================
        self._init_tab_microstructure()

        # ============================================================
        # Tab 6: In-Situ
        # ============================================================
        self._init_tab_insitu()

        # ============================================================
        # Tab 7: Rigid Body Importer
        # ============================================================
        self._init_tab_rigid_body()

        side.addWidget(self.tabs)
        self.splitter.addWidget(lw)

        # ============================================================
        # Plot Tabs
        # ============================================================
        self._init_plot_tabs()

        self.splitter.addWidget(self.plot_tabs)
        lw.setMinimumWidth(300)
        self.splitter.setOrientation(Qt.Orientation.Horizontal)
        self.plot_tabs.setMinimumWidth(400)
        self.splitter.setSizes([450, 1150])
        self.splitter.setHandleWidth(10)

        self.splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #DEE2E6;
                border-left: 1px solid #CED4DA;
                border-right: 1px solid #CED4DA;
            }
            QSplitter::handle:hover {
                background-color: #0D6EFD;
            }
        """)

    def _init_tab_data(self):
        """Initialize the Data & Physics tab."""
        t1 = QWidget()
        l1 = QVBoxLayout(t1)

        # Files, Legends, and Colors group
        g1 = QGroupBox("Files, Legends, and Colors")
        v1 = QVBoxLayout()

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Vis", "File", "Legend", "Color"])
        self.table.setColumnWidth(0, 40)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().sectionClicked.connect(self.on_header_clicked)
        self.table.itemSelectionChanged.connect(self._on_file_table_selection_changed)

        self.btn_load = QPushButton("Add Files (or Drag && Drop)")
        self.btn_load.clicked.connect(self.load_data)
        self.btn_remove = QPushButton("Remove Selected")
        self.btn_remove.setToolTip("Remove every row selected in the list (Shift or Ctrl/Cmd click selects several).")
        self.btn_remove.clicked.connect(self.remove_data)
        self.btn_remove_all = QPushButton("Remove All")
        self.btn_remove_all.setToolTip("Empty the workspace: every dataset, its peaks, fits and confirmed phases.")
        self.btn_remove_all.clicked.connect(self.remove_all_data)

        v1.addWidget(self.btn_load)
        v1.addWidget(self.table)
        hl_remove = QHBoxLayout()
        hl_remove.addWidget(self.btn_remove)
        hl_remove.addWidget(self.btn_remove_all)
        v1.addLayout(hl_remove)
        g1.setLayout(v1)

        # Physical Parameters group
        g2 = QGroupBox("Physical Parameters")
        f1 = QFormLayout()

        self.combo_rad = QComboBox()
        self.combo_rad.addItems([
            "Cu Kα1 (1.54056 Å)", "Cu Kα (1.54184 Å, weighted avg)",
            "Mo Kα1 (0.70930 Å)", "Mo Kα (0.71073 Å, weighted avg)",
            "Co Kα1 (1.78896 Å)", "Co Kα (1.79026 Å, weighted avg)",
            "Ag Kα1 (0.55941 Å)", "Ag Kα (0.56088 Å, weighted avg)",
            "User Defined",
        ])

        self.spin_lambda = QDoubleSpinBox()
        self.spin_lambda.setDecimals(5)
        self.spin_lambda.setRange(0.01, 10.0)
        self.spin_lambda.setValue(1.54056)
        self.spin_lambda.setEnabled(False)
        self.combo_rad.currentIndexChanged.connect(self.on_rad_changed)

        self.combo_xaxis = QComboBox()
        self.combo_xaxis.addItems(["2θ", "d (Interplanar Spacing)", "1/Q"])
        self.combo_xaxis.currentIndexChanged.connect(self.update_plot)
        self.spin_lambda.valueChanged.connect(self.update_plot)
        self.spin_lambda.valueChanged.connect(self._apply_radiation_to_selected_ds)

        f1.addRow("Radiation:", self.combo_rad)
        f1.addRow("λ (Å):", self.spin_lambda)
        f1.addRow("X-Axis Mode:", self.combo_xaxis)
        g2.setLayout(f1)

        sa1 = QScrollArea()
        sa1.setWidgetResizable(True)
        sc1 = QWidget()
        sl1 = QVBoxLayout(sc1)
        sl1.addWidget(g1)
        sl1.addWidget(g2)
        sa1.setWidget(sc1)
        l1.addWidget(sa1)
        self.tabs.addTab(t1, "1. Data && Physics")

    def _init_tab_analysis(self):
        """Initialize the Analysis Tools tab."""
        t2 = QWidget()
        l2 = QVBoxLayout(t2)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sc = QWidget()
        sl = QVBoxLayout(sc)

        # Signal Treatment Group
        sg = QGroupBox("1. Signal Treatment")
        sf = QFormLayout()

        self.spin_sg_w = QSpinBox()
        self.spin_sg_w.setRange(3, 999)
        self.spin_sg_w.setSingleStep(2)
        self.spin_sg_w.setValue(11)

        self.spin_sg_p = QSpinBox()
        self.spin_sg_p.setRange(1, 5)
        self.spin_sg_p.setValue(2)

        self.btn_sm = QPushButton("Apply Savitzky-Golay Smoothing")
        self.btn_sm.clicked.connect(self.apply_smoothing)

        self.spin_ka2_ratio = QDoubleSpinBox()
        self.spin_ka2_ratio.setRange(0.00, 1.0)
        self.spin_ka2_ratio.setSingleStep(0.05)
        self.spin_ka2_ratio.setValue(0.50)

        self.btn_strip = QPushButton("Strip Kα2 (Rachinger Method)")
        self.btn_strip.clicked.connect(self.apply_ka2_stripping)

        self.spin_zero_shift = QDoubleSpinBox()
        self.spin_zero_shift.setDecimals(4)
        self.spin_zero_shift.setRange(-5.0, 5.0)
        self.spin_zero_shift.setSingleStep(0.001)
        self.spin_zero_shift.setValue(0.0)

        self.btn_zero_shift = QPushButton("Apply Zero-Shift Correction")
        self.btn_zero_shift.clicked.connect(self.apply_zero_shift)

        self.spin_crop_min = QDoubleSpinBox()
        self.spin_crop_min.setRange(0.0, 180.0)
        self.spin_crop_min.setValue(0.0)

        self.spin_crop_max = QDoubleSpinBox()
        self.spin_crop_max.setRange(0.0, 180.0)
        self.spin_crop_max.setValue(100.0)

        self.btn_crop = QPushButton("Crop Data Range")
        self.btn_crop.setStyleSheet("background-color: #FF5722; color: white; font-weight: bold;")
        self.btn_crop.clicked.connect(self.apply_crop)

        self.btn_restore = QPushButton("Restore Original Raw Data")
        self.btn_restore.setStyleSheet("background-color: #607D8B; color: white;")
        self.btn_restore.clicked.connect(self.restore_original_data)

        hl1 = QHBoxLayout()
        hl1.addWidget(QLabel("Window:"))
        hl1.addWidget(self.spin_sg_w)
        hl1.addWidget(QLabel("Poly:"))
        hl1.addWidget(self.spin_sg_p)

        hl_crop = QHBoxLayout()
        hl_crop.addWidget(QLabel("Min:"))
        hl_crop.addWidget(self.spin_crop_min)
        hl_crop.addWidget(QLabel("Max:"))
        hl_crop.addWidget(self.spin_crop_max)

        sf.addRow("Smoothing:", hl1)
        sf.addRow("", self.btn_sm)
        sf.addRow("Kα2/Kα1 Ratio:", self.spin_ka2_ratio)
        sf.addRow("", self.btn_strip)
        sf.addRow("Zero-Shift (2θ, °):", self.spin_zero_shift)
        sf.addRow("", self.btn_zero_shift)
        sf.addRow("Crop Data (2θ):", hl_crop)
        sf.addRow("", self.btn_crop)
        sf.addRow("", self.btn_restore)
        sg.setLayout(sf)

        # Background Subtraction Group
        bg = QGroupBox("2. Background Subtraction")
        bf = QFormLayout()

        self.spin_snip_iter = QSpinBox()
        self.spin_snip_iter.setRange(5, 500)
        self.spin_snip_iter.setValue(40)

        self.btn_snip_bg = QPushButton("Apply SNIP Background")
        self.btn_snip_bg.setStyleSheet("background-color: #7B1FA2; color: white; font-weight: bold;")
        self.btn_snip_bg.clicked.connect(self.apply_snip_bg)

        hl_snip = QHBoxLayout()
        hl_snip.addWidget(QLabel("SNIP Window:"))
        hl_snip.addWidget(self.spin_snip_iter)

        self.check_snip_peaks = QCheckBox("Also find peaks (replaces the list)")
        self.check_snip_peaks.setChecked(True)
        self.check_snip_peaks.setToolTip(
            "Run Auto Find Peaks as soon as the background is subtracted, replacing\n"
            "the current peak list. Untick to change the background alone and keep\n"
            "the peaks as they are.")
        bf.addRow("Auto SNIP:", hl_snip)
        bf.addRow("", self.check_snip_peaks)
        bf.addRow("", self.btn_snip_bg)

        self.combo_bg_method = QComboBox()
        self.combo_bg_method.addItems(["Cubic Spline", "Polynomial", "Linear Spline"])
        self.combo_bg_method.currentIndexChanged.connect(self.update_plot_keep_zoom)

        self.spin_bg_deg = QSpinBox()
        self.spin_bg_deg.setRange(1, 15)
        self.spin_bg_deg.setValue(4)
        self.spin_bg_deg.setEnabled(False)
        self.spin_bg_deg.valueChanged.connect(self.update_plot_keep_zoom)
        self.combo_bg_method.currentTextChanged.connect(lambda t: self.spin_bg_deg.setEnabled("Poly" in t))

        self.btn_auto_bg = QPushButton("Auto BG Anchors")
        self.btn_auto_bg.clicked.connect(self.auto_find_bg)

        self.btn_clear_bg = QPushButton("Clear All BG Anchors")
        self.btn_clear_bg.clicked.connect(self.clear_all_bg)

        self.btn_edit_bg = QPushButton("Manual BG Edit: OFF")
        self.btn_edit_bg.setCheckable(True)
        self.btn_edit_bg.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
        self.btn_edit_bg.clicked.connect(self.toggle_bg_edit)

        self.check_apply_bg = QCheckBox("Apply Subtraction to Plot")
        self.check_apply_bg.setStyleSheet("font-weight: bold; color: #d32f2f;")
        self.check_apply_bg.clicked.connect(self.toggle_bg_view)

        self.btn_calc_cryst = QPushButton("Calculate Crystallinity (%)")
        self.btn_calc_cryst.setStyleSheet("background-color: #009688; color: white; font-weight: bold;")
        self.btn_calc_cryst.clicked.connect(self.calculate_crystallinity)

        bf.addRow("Fit Method:", self.combo_bg_method)
        bf.addRow("Poly Degree:", self.spin_bg_deg)
        bf.addRow(self.btn_auto_bg)
        bf.addRow(self.btn_clear_bg)
        bf.addRow(self.btn_edit_bg)
        bf.addRow(self.check_apply_bg)
        bf.addRow("", self.btn_calc_cryst)
        bg.setLayout(bf)

        # Peak Detection Group
        pk = QGroupBox("3. Peak Detection")
        pf = QFormLayout()

        self.spin_peak_prom = QDoubleSpinBox()
        self.spin_peak_prom.setRange(0.1, 10000.0)
        self.spin_peak_prom.setValue(100.0)
        self.spin_peak_prom.setSingleStep(10.0)
        self.spin_peak_prom.valueChanged.connect(self.auto_find_peaks)
        self.spin_peak_prom.valueChanged.connect(self._sync_prom_slider_from_spin)

        # Log-scale slider covering the same 0.1-10000 range as the spinbox
        # above: sensitivity is typically tuned by eye against the plot, and
        # a slider makes that a fast drag instead of repeated typing, but a
        # LINEAR slider would waste most of its travel on values nobody uses
        # (the useful range for real patterns is usually 10s-1000s) while
        # cramming the sensitive low end into a few pixels.
        self.slider_peak_prom = QSlider(Qt.Orientation.Horizontal)
        self.slider_peak_prom.setRange(0, 1000)
        self.slider_peak_prom.setValue(self._prom_to_slider(100.0))
        self.slider_peak_prom.setToolTip("Drag to scan sensitivity live (log scale).\n"
                                         "Used when the noise-based threshold is off.")
        # The Fusion style draws a disabled slider almost exactly like an
        # enabled one.
        self.slider_peak_prom.setStyleSheet(
            "QSlider::groove:horizontal:disabled { height: 4px; background: #e4e4e4; }"
            "QSlider::sub-page:horizontal:disabled { background: #e4e4e4; }"
            "QSlider::handle:horizontal:disabled { width: 10px; margin: -5px 0; background: #cfcfcf;"
            " border: 1px solid #c4c4c4; border-radius: 3px; }")
        self.slider_peak_prom.valueChanged.connect(self._sync_prom_spin_from_slider)

        hl_prom = QHBoxLayout()
        hl_prom.addWidget(self.spin_peak_prom)
        hl_prom.addWidget(self.slider_peak_prom, 1)

        # A fixed prominence in counts cannot suit every pattern: 100 counts
        # is eleven standard deviations of counting noise over a background
        # of 80, and under two over a background of 2900. So the threshold is
        # stated in units of the noise itself by default, which is what makes
        # one setting work across instruments and exposures.
        self.check_noise_threshold = QCheckBox("Noise-based threshold")
        self.check_noise_threshold.setChecked(True)
        self.check_noise_threshold.setToolTip(
            "A peak is kept only if it rises above the base it stands on by the\n"
            "given number of standard deviations of counting noise, computed\n"
            "point by point from the counts themselves. The same setting then\n"
            "works on a weak pattern and a strong one, on a low background and\n"
            "a high one. Very weak reflections can fall below it; add those by\n"
            "hand with Manual Peak Edit.\n\n"
            "Untick to use a fixed prominence in counts instead.")
        self.check_noise_threshold.stateChanged.connect(self._sync_threshold_mode)
        self.check_noise_threshold.stateChanged.connect(self.auto_find_peaks)
        self.spin_peak_sigma = QDoubleSpinBox()
        self.spin_peak_sigma.setRange(1.0, 50.0)
        self.spin_peak_sigma.setDecimals(1)
        self.spin_peak_sigma.setSingleStep(0.5)
        self.spin_peak_sigma.setValue(self.DEFAULT_PEAK_SIGMA)
        self.spin_peak_sigma.setSuffix(" σ")
        self.spin_peak_sigma.setToolTip(self.check_noise_threshold.toolTip())
        self.spin_peak_sigma.valueChanged.connect(self.auto_find_peaks)
        hl_sigma = QHBoxLayout()
        hl_sigma.addWidget(self.check_noise_threshold)
        hl_sigma.addWidget(self.spin_peak_sigma)
        hl_sigma.addStretch(1)

        self.spin_peak_min = QDoubleSpinBox()
        self.spin_peak_min.setRange(0.0, 180.0)
        self.spin_peak_min.setValue(0.0)

        self.spin_peak_max = QDoubleSpinBox()
        self.spin_peak_max.setRange(0.0, 180.0)
        # The whole range, not the 100 degrees this used to default to. Real
        # scans routinely go further -- the dataset used throughout this
        # program's own manual reaches 131.5 degrees -- and every reflection
        # past the bound was silently excluded from peak detection, and with it
        # from search-match, the Williamson-Hall fit and the RIR intensities,
        # with nothing on screen to say so. Loading files narrows this to the
        # measured span (see _fit_peak_range_to_data), so the displayed bounds
        # describe the data rather than an arbitrary ceiling.
        self.spin_peak_max.setValue(180.0)

        self.btn_auto_peaks = QPushButton("Find Peaks Automatically")
        self.btn_auto_peaks.clicked.connect(self.auto_find_peaks)

        self.btn_clear_peaks = QPushButton("Clear All Peaks")
        self.btn_clear_peaks.clicked.connect(self.clear_all_peaks)

        self.btn_edit_peaks = QPushButton("Manual Peak Edit: OFF")
        self.btn_edit_peaks.setCheckable(True)
        self.btn_edit_peaks.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
        self.btn_edit_peaks.clicked.connect(self.toggle_peak_edit)

        hl2 = QHBoxLayout()
        hl2.addWidget(QLabel("Min:"))
        hl2.addWidget(self.spin_peak_min)
        hl2.addWidget(QLabel("Max:"))
        hl2.addWidget(self.spin_peak_max)

        hl_toggles = QHBoxLayout()
        self.check_show_peak_marks = QCheckBox("Crosses (x)")
        self.check_show_peak_marks.setChecked(True)
        self.check_show_peak_marks.stateChanged.connect(self.update_plot_keep_zoom)

        self.check_show_peak_labels = QCheckBox("Values (2θ)")
        self.check_show_peak_labels.setChecked(True)
        self.check_show_peak_labels.stateChanged.connect(self.update_plot_keep_zoom)

        hl_toggles.addWidget(self.check_show_peak_marks)
        hl_toggles.addWidget(self.check_show_peak_labels)

        self.check_filter_kbeta = QCheckBox("Skip Kβ satellites")
        self.check_filter_kbeta.setChecked(True)
        self.check_filter_kbeta.setToolTip(
            "A Kβ filter or monochromator suppresses the Kβ line rather than\n"
            "removing it, so a residue diffracts and puts a satellite of every\n"
            "strong reflection at lower angle. Those satellites belong to no\n"
            "phase, so they are reported as unexplained and can never be\n"
            "identified. Only peaks close to a predicted Kβ position AND no\n"
            "stronger, relative to their parent, than the Kβ residue measured\n"
            "under this pattern's strongest reflections are skipped; you can\n"
            "still add one by hand."
        )
        self.check_filter_kbeta.stateChanged.connect(self.auto_find_peaks)

        pf.addRow("Threshold:", hl_sigma)
        pf.addRow("Sensitivity:", hl_prom)
        self._sync_threshold_mode()
        pf.addRow("Range (2θ):", hl2)
        pf.addRow("Show on Plot:", hl_toggles)
        pf.addRow("", self.check_filter_kbeta)
        pf.addRow(self.btn_auto_peaks)
        pf.addRow(self.btn_clear_peaks)
        pf.addRow(self.btn_edit_peaks)
        pk.setLayout(pf)

        self.lbl_instr = QLabel("<i>Left Click: Action | Right Click: Remove</i>")
        self.lbl_instr.setVisible(False)
        self.lbl_instr.setAlignment(Qt.AlignmentFlag.AlignCenter)

        sl.addWidget(sg)
        sl.addWidget(bg)
        sl.addWidget(pk)
        sl.addWidget(self.lbl_instr)
        sl.addStretch()

        sa.setWidget(sc)
        l2.addWidget(sa)
        self.tabs.addTab(t2, "2. Analysis Tools")

    def _init_tab_phase_id(self):
        """Initialize the Phase ID & Quant tab."""
        t3 = QWidget()
        l3 = QVBoxLayout(t3)
        sa3 = QScrollArea()
        sa3.setWidgetResizable(True)
        sc3 = QWidget()
        # A minimum, but deliberately no maximum: this panel used to be capped
        # at 560 px, so dragging the splitter past that point widened the plot
        # and left this tab alone, unlike every other one. The tables inside it
        # were the visible symptom -- Candidate Phases, Match Score and Cell
        # stayed truncated no matter how much room the window had, and only a
        # drag on a column divider would widen them.
        sc3.setMinimumWidth(420)
        sl3 = QVBoxLayout(sc3)

        # Extract Peaks
        self.btn_extract_peaks = QPushButton("Extract Peaks")
        self.btn_extract_peaks.clicked.connect(self.populate_peak_table)
        self.btn_extract_peaks.setStyleSheet(
            "background-color: #607D8B; color: white; font-weight: bold; height: 36px;")

        self.table_extracted_peaks = QTableWidget(0, 4)
        self.table_extracted_peaks.setHorizontalHeaderLabels(["2θ (°)", "d-spacing", "Int", "Rel. I (%)"])
        self.table_extracted_peaks.setAutoScroll(False)
        self.follow_current_row(self.table_extracted_peaks)
        # Four numeric columns of comparable length, so they share the width
        # evenly. Stretching only the last one, as this did, grew "Rel. I (%)"
        # and left the other three at their starting width.
        self.install_proportional_columns(
            self.table_extracted_peaks,
            shares=[0.25, 0.25, 0.25, None],
            floors=[68, 75, 60, 70],
            elastic=3)

        self.lbl_peak_confirmation = QLabel("Peak extraction: no peaks confirmed yet.")
        self.lbl_peak_confirmation.setStyleSheet(
            "background-color: #fff3cd; color: #7a4f01; border: 1px solid #ffe69c; padding: 6px; font-weight: bold;")

        self.btn_confirm_extracted_peaks = QPushButton("Confirm extracted peaks for Search-Match")
        self.btn_confirm_extracted_peaks.setStyleSheet(
            "background-color: #2E7D32; color: white; font-weight: bold; height: 34px;")
        self.btn_confirm_extracted_peaks.clicked.connect(self.confirm_extracted_peaks)

        # Quick DB Viewer
        qg = QGroupBox("2. Database Lookup — by formula, mineral name or composition")
        qf = QFormLayout()

        self.input_quick_search = QLineEdit()
        self.input_quick_search.setPlaceholderText("TiO2, Rutile, or a composition: Cs, Sn, Cl|Br, -O")
        self.input_quick_search.setToolTip(
            "Type a formula or mineral name to match it literally, or write a\n"
            "composition from element symbols:\n"
            "    Cs, Sn, Cl      all three present\n"
            "    Cs, Cl|Br       caesium, with chlorine or bromine\n"
            "    Cs, Sn, -O      caesium and tin, no oxygen\n"
            "    Cs and Sn not O   the same, spelled out\n"
            "Combine with \"# Elements\" to require that many distinct elements in total.")
        self.input_quick_search.returnPressed.connect(self.quick_search_db)

        self.spin_quick_n_els = QSpinBox()
        self.spin_quick_n_els.setRange(0, 10)
        self.spin_quick_n_els.setValue(0)
        self.spin_quick_n_els.setSpecialValueText("Any")
        self.spin_quick_n_els.setToolTip(
            "Require exactly this many distinct elements in the formula.\n"
            "\"Cs, Sn, Cl\" with 3 finds CsSnCl3 but not Cs2CuSbCl6; \"Any\" "
            "places no restriction.")

        hl_quick_search = QHBoxLayout()
        hl_quick_search.addWidget(self.input_quick_search)
        hl_quick_search.addWidget(QLabel("# Elements:"))
        hl_quick_search.addWidget(self.spin_quick_n_els)

        # Shown rather than only offered on hover: a user who does not know the
        # operators exist has no reason to hover over the box to discover them.
        self.lbl_quick_search_hint = QLabel(
            "<span style='color:#666;'>A formula or mineral name matches literally. "
            "For a composition: <b>comma</b> = and, <b>|</b> = or, <b>minus</b> = not — "
            "e.g. <i>Cs, Cl|Br, -O</i></span>")
        self.lbl_quick_search_hint.setWordWrap(True)
        self.lbl_quick_search_hint.setToolTip(self.input_quick_search.toolTip())

        self.btn_quick_search = QPushButton("Search Database")
        self.btn_quick_search.clicked.connect(self.quick_search_db)
        self.btn_quick_search.setStyleSheet("background-color: #00BCD4; color: white; font-weight: bold;")

        self.table_quick_results = QTableWidget(0, 5)
        self.table_quick_results.setHorizontalHeaderLabels(
            ["Formula", "Name", "Space group", "Cell a, b, c (Å)", "COD ID"])
        for _col in (0, 1):
            self.table_quick_results.setItemDelegateForColumn(_col, FormulaDelegate(self.table_quick_results))
        # The cell column carries three numbers and is the one that gains most
        # from extra room, so it takes the remainder; the COD ID is a
        # fixed-length integer and is capped. The fixed widths these replace
        # added up to 550 px, more than the panel itself used to be allowed.
        self.install_proportional_columns(
            self.table_quick_results,
            shares=[0.20, 0.18, 0.15, None, 0.14],
            floors=[90, 80, 80, 140, 75],
            ceilings=[220, 220, 160, None, 110],
            elastic=3)
        self.table_quick_results.setAutoScroll(False)
        self.follow_current_row(self.table_quick_results)
        self.table_quick_results.itemSelectionChanged.connect(self.plot_quick_phase)

        self.btn_add_quick_phase = QPushButton("Add Selected to Confirmed")
        self.btn_add_quick_phase.clicked.connect(self.add_quick_phase)
        self.btn_add_quick_phase.setStyleSheet("background-color: #9C27B0; color: white; font-weight: bold;")

        self.lbl_quick_detail = QLabel("Select an entry to see its full crystallographic details.")
        self.lbl_quick_detail.setWordWrap(True)
        self.lbl_quick_detail.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_quick_detail.setStyleSheet(
            "background-color: #f5f7f8; border: 1px solid #ccd2d6; padding: 6px; font-size: 12px;")

        qf.addRow("Search Phase:", hl_quick_search)
        qf.addRow("", self.lbl_quick_search_hint)
        self.btn_quick_search.setToolTip(
            "Reads the whole database: a few seconds to a minute with the full COD,\n"
            "depending on the disk.")
        self.btn_quick_stop = QPushButton("Stop")
        self.btn_quick_stop.setToolTip("Stop the lookup and keep what it has found.")
        self.btn_quick_stop.setEnabled(False)
        self.btn_quick_stop.clicked.connect(self.stop_quick_search)
        hl_quick_run = QHBoxLayout()
        hl_quick_run.addWidget(self.btn_quick_search, 1)
        hl_quick_run.addWidget(self.btn_quick_stop)
        qf.addRow("", hl_quick_run)
        qf.addRow(self.table_quick_results)
        qf.addRow(self.lbl_quick_detail)
        qf.addRow("", self.btn_add_quick_phase)
        qg.setLayout(qf)

        # Search-Match Controls
        smg = QGroupBox("3. Search-Match Controls")
        smf = QFormLayout()

        self.btn_run_search = QPushButton("Run Search (All Peaks)")
        self.btn_run_search.clicked.connect(self.run_search_match)
        self.btn_run_search.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; height: 40px;")
        self.btn_stop_search = QPushButton("Stop")
        self.btn_stop_search.setToolTip("Stop the search that is running.")
        self.btn_stop_search.setEnabled(False)
        self.btn_stop_search.clicked.connect(self.stop_search_match)
        hl_run = QHBoxLayout()
        hl_run.addWidget(self.btn_run_search, 1)
        hl_run.addWidget(self.btn_stop_search)
        smf.addRow(hl_run)

        self.combo_search_ds = QComboBox()
        self.combo_search_ds.currentIndexChanged.connect(
            lambda *_: self.populate_peak_table(quiet=True))

        self.spin_2th_tol = QDoubleSpinBox()
        self.spin_2th_tol.setRange(0.01, 1.0)
        self.spin_2th_tol.setValue(0.10)

        # A reference entry is a structure solved at one temperature and
        # composition; the same phase measured warmer, colder or slightly
        # substituted has a cell scaled by a fraction of a percent, shifting
        # every line by an amount that grows as tan(theta). Allowing the
        # search to refine that one scale per candidate is what recovers such
        # a phase. The 1.5% default is the smallest value measured to fully
        # recover a real case -- cubic CsSnCl3 at 400 K against a reference
        # 1.07% smaller, which returns NO hits at all with the refinement
        # off and is truncated by a 1.0% cap -- while leaving a three-phase
        # Al2O3/TiO2/NaCl mixture ranked exactly as a 1.0% cap does, since
        # its phases need only +0.04 to +0.07%. 0 restores strict
        # fixed-cell matching.
        self.spin_cell_scale = QDoubleSpinBox()
        self.spin_cell_scale.setRange(0.0, 3.0)
        self.spin_cell_scale.setSingleStep(0.1)
        self.spin_cell_scale.setDecimals(1)
        self.spin_cell_scale.setValue(1.5)
        self.spin_cell_scale.setSuffix(" %")
        self.spin_cell_scale.setToolTip(
            "Largest uniform cell scaling the search may apply to a reference "
            "pattern before comparing it (d_sample = s x d_reference).\n"
            "Compensates for a reference entry measured at a different "
            "temperature or composition, whose lines are all shifted by an "
            "amount growing with angle.\n"
            "Set to 0 to match strictly at each entry's published cell.")

        # The boolean syntax is worth nothing if it is not discoverable, so the
        # placeholder shows an alternation rather than a plain list, and the
        # tooltip spells the operators out. Written for someone who has not read
        # the manual: the comma is the only operator most users will ever need,
        # and the rest are there when a mixture calls for them.
        _element_syntax_hint = (
            "Comma means AND: <b>Ti, O</b> keeps only phases containing both.<br>"
            "Vertical bar means OR: <b>Al|Zn|Ca</b> keeps a phase containing any of them —<br>"
            "use it for a mixture whose phases share no element.<br>"
            "Minus means NOT: <b>Ti, O, -Fe</b> requires Ti and O and forbids Fe.<br>"
            "The words <b>and</b>, <b>or</b> and <b>not</b> work too: <i>Ti and O not Fe</i>.<br><br>"
            "Naming the elements you expect also makes a minor phase easier to find, "
            "because the filter steers which entries are shortlisted rather than "
            "only trimming the result list afterwards."
        )
        self.input_include_els = QLineEdit()
        self.input_include_els.setPlaceholderText("Ti, O   ·   Al|Zn|Ca   ·   Ti, O, -Fe")
        self.input_include_els.setToolTip("<b>Elements that must be present</b><br><br>" + _element_syntax_hint)

        self.input_exclude_els = QLineEdit()
        self.input_exclude_els.setPlaceholderText("e.g., C, H, N")
        self.input_exclude_els.setToolTip(
            "<b>Elements that must be absent</b><br><br>"
            "A comma-separated list: <b>C, H, N</b> drops any phase containing "
            "carbon, hydrogen or nitrogen.")

        lbl_element_hint = QLabel(
            "<span style='color:#666;'>Comma = and · | = or · minus = not "
            "(hover for examples)</span>")
        lbl_element_hint.setToolTip("<b>Composition filters</b><br><br>" + _element_syntax_hint)
        lbl_element_hint.setWordWrap(True)

        smf.addRow("Target Dataset:", self.combo_search_ds)
        smf.addRow("2θ Tolerance (°):", self.spin_2th_tol)
        smf.addRow("Max cell scaling:", self.spin_cell_scale)
        smf.addRow("Include Elements:", self.input_include_els)
        self.check_only_els = QCheckBox("No other elements than those included")
        self.check_only_els.setToolTip(
            "Keep only phases made up entirely of the elements named in Include\n"
            "Elements. This is the filter for a mixture of known chemistry:\n"
            "Ca|F|Al|O|Zn on its own means \"contains at least one of these\", which\n"
            "UO2 and AlP also do; ticked, it leaves CaF2, ZnO, Al2O3, CaO, ZnAl2O4...")
        smf.addRow("", self.check_only_els)
        smf.addRow("Exclude Elements:", self.input_exclude_els)
        smf.addRow("", lbl_element_hint)

        # Database controls
        self.btn_load_db = QPushButton("Add Database (.sqlite, .db, .sq)")
        self.btn_load_db.clicked.connect(self.load_sqlite_database)

        self.btn_clear_dbs = QPushButton("Clear DBs")
        self.btn_clear_dbs.clicked.connect(self.clear_databases)

        self.btn_enrich_current_db = QPushButton("Enrich Current DB with XRPD Patterns")
        self.btn_enrich_current_db.setStyleSheet("background-color: #6A1B9A; color: white; font-weight: bold;")
        self.btn_enrich_current_db.clicked.connect(self.enrich_current_database_patterns)

        self.btn_build_local_cifs = QPushButton("Build DB from Local CIF Folder (CSD/ICSD)")
        self.btn_build_local_cifs.setStyleSheet("background-color: #3F51B5; color: white; font-weight: bold;")
        self.btn_build_local_cifs.clicked.connect(self.build_db_from_cifs)

        self.btn_abort_sync = QPushButton("Abort")
        self.btn_abort_sync.setStyleSheet("background-color: #F44336; color: white; font-weight: bold;")
        self.btn_abort_sync.setEnabled(False)
        self.btn_abort_sync.clicked.connect(self.abort_sync)

        self.btn_incremental_update = QPushButton("Incremental Update from COD")
        self.btn_incremental_update.setStyleSheet("background-color: #009688; color: white; font-weight: bold;")
        self.btn_incremental_update.clicked.connect(self.start_incremental_update)

        self.btn_sync_status = QPushButton("Check Sync Status")
        self.btn_sync_status.setStyleSheet("background-color: #607D8B; color: white; font-weight: bold;")
        self.btn_sync_status.clicked.connect(self.show_sync_status)

        self.btn_reset_sync = QPushButton("Reset Sync Checkpoint")
        self.btn_reset_sync.setStyleSheet("background-color: #F44336; color: white; font-weight: bold;")
        self.btn_reset_sync.clicked.connect(self.reset_sync_checkpoint)

        self.btn_check_updates = QPushButton(f"Check for Araucaria Updates (v{__version__})")
        self.btn_check_updates.setStyleSheet("background-color: #455A64; color: white; font-weight: bold;")
        self.btn_check_updates.setToolTip(
            "Check GitHub for a newer release of the application itself.\n"
            "This is separate from updating the reference database."
        )
        self.btn_check_updates.clicked.connect(lambda: self.check_for_updates(silent=False))

        self.btn_about = QPushButton("About Araucaria")
        self.btn_about.setStyleSheet("background-color: #607D8B; color: white; font-weight: bold;")
        self.btn_about.setToolTip(
            "Authors, licence, how to cite, and where to report a bug."
        )
        self.btn_about.clicked.connect(self.show_about)

        hl_db = QVBoxLayout()
        hl_db.setSpacing(6)
        # Incremental Update from COD is the most-used action here by far, so
        # it leads the list instead of being buried after the setup/maintenance
        # buttons.
        hl_db.addWidget(self.btn_incremental_update)
        hl_db.addWidget(self.btn_load_db)
        hl_db.addWidget(self.btn_clear_dbs)
        hl_db.addWidget(self.btn_enrich_current_db)
        hl_db.addWidget(self.btn_build_local_cifs)
        hl_db.addWidget(self.btn_sync_status)
        hl_db.addWidget(self.btn_reset_sync)
        hl_db.addWidget(self.btn_abort_sync)
        hl_db.addWidget(self.btn_check_updates)
        hl_db.addWidget(self.btn_about)

        self.lbl_dbs = QLabel("No DBs loaded")
        self.lbl_dbs.setStyleSheet("color: #555; font-style: italic; font-weight: bold;")
        self.lbl_dbs.setWordWrap(True)
        self.lbl_dbs.setToolTip("Loaded databases and their XRPD-ready phases")

        self.db_progress = QProgressBar()
        self.db_progress.setValue(0)

        lbl_dbinfo = QLabel(
            "<b>Note:</b> This module uses <i>pymatgen</i> to simulate XRD profiles from COD atom positions. It is highly CPU intensive.")
        lbl_dbinfo.setWordWrap(True)

        smf.addRow(hl_db)
        smf.addRow("", self.lbl_dbs)
        smf.addRow("", self.db_progress)
        smf.addRow("", lbl_dbinfo)

        self.btn_clear_overlay = QPushButton("Clear Overlays")
        self.btn_clear_overlay.clicked.connect(self.clear_peak_overlay)
        smf.addRow(self.btn_clear_overlay)

        smg.setLayout(smf)

        # Add widgets to layout
        sl3.addWidget(self.btn_extract_peaks)
        sl3.addWidget(QLabel("1. Extracted Peaks"))
        sl3.addWidget(self.table_extracted_peaks)
        sl3.addWidget(self.lbl_peak_confirmation)
        sl3.addWidget(self.btn_confirm_extracted_peaks)
        sl3.addWidget(qg)
        sl3.addWidget(smg)

        # Search Results and Confirmed Phases
        h3 = QHBoxLayout()
        v3 = QVBoxLayout()

        self.table_matches = QTableWidget(0, 3)
        self.table_matches.setHorizontalHeaderLabels(["Candidate Phases", "Match Score", "Cell"])
        # The two numeric columns are the whole point of the table, and a
        # fixed 300 px name column pushed them off the right edge of the
        # panel at ordinary window widths -- reachable only by scrolling
        # sideways, so in practice invisible. Let the name column absorb
        # whatever width is left (Qt elides a long name with an ellipsis)
        # and pin the numbers to their own modest widths, so Match Score and
        # Cell are always on screen however narrow the panel gets.
        # Every section stays Interactive so the dividers can still be
        # dragged -- a long "Mineral - Formula [ID nnnnnnn]" often needs more
        # room than the default. The widths are merely chosen for you: the
        # numbers keep theirs and the name column takes the rest, recomputed
        # whenever the panel changes size, until you drag a divider yourself,
        # after which your widths stand.
        self.install_proportional_columns(
            self.table_matches,
            shares=[None, 0.18, 0.14],
            floors=[120, 95, 70],
            ceilings=[None, 170, 140],
            elastic=0)
        # Neither number explains itself, so the header says what it is.
        self.table_matches.horizontalHeaderItem(1).setToolTip(
            "How well the candidate fits: agreement in position and in intensity "
            "of the matched lines, how much of the candidate's own intensity and "
            "of your pattern each accounts for, less penalties for strong lines "
            "predicted but absent and for strong peaks left unexplained, and "
            "corrected for the matches expected by chance.\n\n"
            "A ranking device, not a probability. Compare candidates within one "
            "search; scores from searches with different peak sets are not "
            "comparable.")
        self.table_matches.horizontalHeaderItem(2).setToolTip(
            "Uniform cell scaling refined for this candidate: "
            "d(sample) = s × d(reference), shown as (s − 1) in per cent.\n\n"
            "Small values sharing one sign across several phases usually mean a "
            "common instrumental offset. A large value means the entry only fits "
            "after a substantial adjustment, which is weaker evidence than the "
            "score alone suggests.")
        # Formulas are drawn as they are written, Al2O3 as Al₂O₃; the item
        # text stays plain, since it identifies the phase everywhere else.
        self.table_matches.setItemDelegateForColumn(0, FormulaDelegate(self.table_matches))
        self.table_matches.setAutoScroll(False)
        self.follow_current_row(self.table_matches)
        self.table_matches.itemSelectionChanged.connect(self.plot_selected_phase)
        self.table_matches.itemSelectionChanged.connect(self._update_phase_preview)

        self.lbl_phase_preview = QLabel("Select a candidate above to see its actual atom inventory from the CIF.")
        self.lbl_phase_preview.setWordWrap(True)
        self.lbl_phase_preview.setMinimumHeight(72)
        self.lbl_phase_preview.setStyleSheet(
            "background-color: #f5f5f5; border: 1px solid #ddd; padding: 6px; color: #333;")

        # Button layout for actions. Stacked vertically (not side-by-side)
        # so each button gets the panel's full width -- side-by-side left
        # "Skip/Ignore Selected Phase" too narrow for its bold text at
        # typical side-panel widths, clipping it.
        btn_layout = QVBoxLayout()

        self.btn_confirm_phase = QPushButton("Confirm Selected Phase")
        self.btn_confirm_phase.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_confirm_phase.setMinimumHeight(32)
        self.btn_confirm_phase.clicked.connect(self.confirm_phase)
        btn_layout.addWidget(self.btn_confirm_phase)

        self.btn_skip_phase = QPushButton("Skip/Ignore Selected Phase")
        self.btn_skip_phase.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold;")
        self.btn_skip_phase.setMinimumHeight(32)
        self.btn_skip_phase.clicked.connect(self.skip_phase)
        btn_layout.addWidget(self.btn_skip_phase)

        self.check_prefer_best_entry = QCheckBox("Confirm the best-determined entry of that phase")
        self.check_prefer_best_entry.setChecked(True)
        self.check_prefer_best_entry.setToolTip(
            "COD holds most phases many times over, and the search ranks those\n"
            "entries on peak positions, where they are all alike. Anything computed\n"
            "from the structure is not: RIR, the weak reflections, the TOPAS export.\n"
            "When ticked, confirming a candidate takes the entry of the same phase\n"
            "(same elements and space group) from this result list whose\n"
            "structure is best determined -- displacement parameters first, then\n"
            "the lowest reported R, then the most recent -- among those measured at\n"
            "ambient conditions and needing no larger cell adjustment. An entry\n"
            "whose structure is not in the local database gives way to one whose\n"
            "is, since RIR needs it. The swap is\n"
            "reported on the status bar and on the confirmed phase's tooltip.\n"
            "Untick to confirm exactly the row you selected.")
        btn_layout.addWidget(self.check_prefer_best_entry)

        v3.addWidget(QLabel("<b>Possible Matches:</b>"))
        v3.addWidget(self.table_matches)
        v3.addWidget(self.lbl_phase_preview)
        v3.addLayout(btn_layout)

        cv = QVBoxLayout()
        self.list_confirmed = QListWidget()
        self.list_confirmed.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.list_confirmed.setToolTip("Double-click a phase to edit the label shown on the plot.")
        self.list_confirmed.setItemDelegate(FormulaDelegate(self.list_confirmed))
        self.list_confirmed.itemChanged.connect(self.rename_confirmed_phase_label)

        self.btn_clear_confirmed = QPushButton("Clear Confirmed Phases")
        self.btn_clear_confirmed.clicked.connect(self.clear_confirmed)

        self.btn_export_topas = QPushButton("EXPORT TO TOPAS (.inp)")
        self.btn_export_topas.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold; height: 40px;")
        self.btn_export_topas.clicked.connect(self.export_to_topas)

        cv.addWidget(QLabel("<b>Confirmed Phases:</b>"))
        hint_label = QLabel("<i>Double-click a phase to rename its label on the plot.</i>")
        hint_label.setStyleSheet("color: #666666; font-size: 10px;")
        cv.addWidget(hint_label)
        cv.addWidget(self.list_confirmed)
        cv.addWidget(self.btn_clear_confirmed)

        # The laboratory's instrument blocks call four macros it keeps in
        # lccem_stadip.inc. Where that include is installed the file is cleaner
        # without their definitions, so writing them is a choice, off by default.
        self.combo_instrument = QComboBox()
        self.combo_instrument.addItem("Instrument: automatic", "auto")
        self.combo_instrument.addItem("Instrument: LCCEM STADI-P", "stadip")
        self.combo_instrument.addItem("Instrument: my own (template)", "blank")
        self.combo_instrument.setToolTip(
            "Which instrument the exported .inp describes.\n"
            "Automatic: the calibrated Stoe STADI-P block of the LCCEM when the data file name follows\n"
            "the laboratory's convention (holder_detector masks fe/fl, capillXXmm), otherwise a template.\n"
            "LCCEM STADI-P: always that block (the nearest one when the name has no masks).\n"
            "My own: a template with every instrument line commented and explained, to complete with\n"
            "the radius, monochromator angle, axial lengths and slit of your diffractometer.")
        self.combo_instrument.setCurrentIndex(max(0, self.combo_instrument.findData(
            self.settings.value("instrument_block_mode", "auto"))))
        self.combo_instrument.currentIndexChanged.connect(
            lambda _i: self.settings.setValue("instrument_block_mode", self.combo_instrument.currentData()))
        cv.addWidget(self.combo_instrument)
        self.check_embed_stadip = QCheckBox("Write the STADI-P macros into the .inp")
        self.check_embed_stadip.setChecked(self.settings.value("embed_stadip_macros", False, type=bool))
        self.check_embed_stadip.setToolTip(
            "The calibrated Stoe STADI-P blocks (chosen from the data file name) use the macros SS,\n"
            "SS_Capillary, Film_Thickness and Film_Absorption of lccem_stadip.inc.\n"
            "Leave this off where that file is included from TOPAS's local.inc: the .inp then\n"
            "carries only the block. Tick it to write the definitions into the .inp, under an\n"
            "LCCEM_ prefix, so it also runs where the include is not installed.")
        self.check_embed_stadip.toggled.connect(
            lambda on: self.settings.setValue("embed_stadip_macros", on))
        cv.addWidget(self.check_embed_stadip)
        cv.addWidget(self.btn_export_topas)

        h3.addLayout(v3, 2)
        h3.addLayout(cv, 1)

        sl3.addWidget(QLabel("4. Search-Match Results and Confirmed Phases"))
        sl3.addLayout(h3)

        # RIR Analysis
        rir_g = QGroupBox("5. Semi-Quantitative Analysis (RIR)")
        rir_v = QVBoxLayout()

        self.table_rir = QTableWidget(0, 4)
        self.table_rir.setHorizontalHeaderLabels(["Phase Name", "Exp. Intensity (I)", "RIR Value", "Weight (Wt%)"])
        self.table_rir.setItemDelegateForColumn(0, FormulaDelegate(self.table_rir))
        self.table_rir.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_rir.cellChanged.connect(self.calculate_rir)

        self.btn_compute_rir = QPushButton("Compute RIR from Structures")
        self.btn_compute_rir.setStyleSheet(
            "background-color: #00796B; color: white; font-weight: bold; height: 35px;")
        self.btn_compute_rir.setToolTip(
            "Calculate each phase's I/Ic from its own deposited crystal structure,\n"
            "and read the matching integrated intensity from the pattern.\n"
            "Removes the need to look the values up, and covers phases for which\n"
            "no tabulated RIR exists.")
        self.btn_compute_rir.clicked.connect(self.compute_rir_from_structures)

        self.btn_load_rir = QPushButton("Load Confirmed Phases for RIR Quant")
        self.btn_load_rir.setStyleSheet("background-color: #3F51B5; color: white; font-weight: bold; height: 35px;")
        self.btn_load_rir.clicked.connect(self.load_rir_phases)

        rir_v.addWidget(self.btn_load_rir)
        rir_v.addWidget(self.btn_compute_rir)
        rir_v.addWidget(self.table_rir)

        lbl_rir = QLabel(
            "<i>Enter an experimental intensity and a tabulated RIR, or press "
            "<b>Compute RIR from Structures</b> to have both taken from the "
            "phases' own crystal structures. Wt% updates as you type.</i>")
        lbl_rir.setStyleSheet("padding: 5px; background-color: #E8EAF6; border: 1px solid #C5CAE9;")
        rir_v.addWidget(lbl_rir)
        rir_g.setLayout(rir_v)
        sl3.addWidget(rir_g)

        sl3.addStretch()
        sa3.setWidget(sc3)
        l3.addWidget(sa3)
        self.tabs.addTab(t3, "3. Phase ID && Quant")

    def _init_tab_export(self):
        """Initialize the Export tab."""
        t4 = QWidget()
        l4 = QVBoxLayout(t4)

        # Plot Settings
        eg = QGroupBox("Plot Settings")
        ef = QFormLayout()

        self.combo_ys = QComboBox()
        self.combo_ys.addItems(["Linear", "Log10", "Square Root (sqrt)"])
        self.combo_ys.currentIndexChanged.connect(self.update_plot)

        # Normalization puts patterns measured with different counting times,
        # sample amounts or sources on one intensity scale for comparative
        # figures. It changes only what is drawn: peak detection, fitting,
        # search-match, RIR and microstructure all keep the measured counts,
        # whose Poisson noise the peak detector's threshold is stated in.
        self.combo_norm = QComboBox()
        self.combo_norm.addItems(["None", "Maximum = 1", "Integrated area (mean = 1)", "Reference peak = 1"])
        self.combo_norm.setToolTip(
            "Scales each pattern for display only, so patterns can be compared in one figure.\n"
            "Maximum: the strongest point becomes 1.\n"
            "Integrated area: the mean intensity over the whole pattern becomes 1.\n"
            "Reference peak: the highest point within the window around the chosen 2θ becomes 1,\n"
            "e.g. a reflection of an internal standard.\n"
            "Uses the background-subtracted intensity when 'Apply Background' is on.")
        self.spin_norm_ref = QDoubleSpinBox()
        self.spin_norm_ref.setRange(0.0, 180.0)
        self.spin_norm_ref.setDecimals(3)
        self.spin_norm_ref.setSuffix(" °")
        self.spin_norm_ref.setValue(31.7)
        self.spin_norm_win = QDoubleSpinBox()
        self.spin_norm_win.setRange(0.01, 5.0)
        self.spin_norm_win.setDecimals(2)
        self.spin_norm_win.setSingleStep(0.05)
        self.spin_norm_win.setPrefix("± ")
        self.spin_norm_win.setSuffix(" °")
        self.spin_norm_win.setValue(0.30)
        norm_ref_row = QHBoxLayout()
        norm_ref_row.addWidget(self.spin_norm_ref)
        norm_ref_row.addWidget(self.spin_norm_win)
        self.combo_norm.currentIndexChanged.connect(self._on_normalization_changed)
        self.spin_norm_ref.valueChanged.connect(self.update_plot_keep_zoom)
        self.spin_norm_win.valueChanged.connect(self.update_plot_keep_zoom)
        self.spin_norm_ref.setEnabled(False)
        self.spin_norm_win.setEnabled(False)
        self._norm_mode_shown = "None"

        self.spin_offset = QDoubleSpinBox()
        self.spin_offset.setRange(0, 1e9)
        self.spin_offset.setSingleStep(500)
        self.spin_offset.valueChanged.connect(self.update_plot)

        self.spin_line_w = QDoubleSpinBox()
        self.spin_line_w.setValue(1.5)
        self.spin_line_w.valueChanged.connect(self.update_plot_keep_zoom)

        self.spin_axis_w = QDoubleSpinBox()
        self.spin_axis_w.setValue(1.5)
        self.spin_axis_w.valueChanged.connect(self.update_plot_keep_zoom)

        self.x_range = QLineEdit()
        self.x_range.setPlaceholderText("min, max")
        self.x_range.editingFinished.connect(self.update_plot)

        self.y_range = QLineEdit()
        self.y_range.setPlaceholderText("min, max")
        self.y_range.editingFinished.connect(self.update_plot)

        ef.addRow("Y-Axis Transform:", self.combo_ys)
        ef.addRow("Normalization:", self.combo_norm)
        ef.addRow("Reference 2θ:", norm_ref_row)
        ef.addRow("Vertical Offset:", self.spin_offset)
        ef.addRow("Line Width:", self.spin_line_w)
        ef.addRow("Axis Line Width:", self.spin_axis_w)
        ef.addRow("X Range:", self.x_range)
        ef.addRow("Y Range:", self.y_range)
        eg.setLayout(ef)

        # Dimensions
        dg = QGroupBox("Dimensions (mm)")
        df = QFormLayout()

        self.spin_fig_w = QDoubleSpinBox()
        self.spin_fig_w.setRange(50, 1000)
        self.spin_fig_w.setValue(200)

        self.spin_fig_h = QDoubleSpinBox()
        self.spin_fig_h.setRange(50, 1000)
        self.spin_fig_h.setValue(150)

        self.spin_f_label = QSpinBox()
        self.spin_f_label.setValue(14)
        self.spin_f_label.valueChanged.connect(self.update_plot_keep_zoom)

        self.spin_f_ticks = QSpinBox()
        self.spin_f_ticks.setValue(12)
        self.spin_f_ticks.valueChanged.connect(self.update_plot_keep_zoom)

        self.check_minor = QCheckBox("Enable Minor Ticks")
        self.check_minor.setChecked(True)
        self.check_minor.stateChanged.connect(self.update_plot_keep_zoom)

        df.addRow("Width:", self.spin_fig_w)
        df.addRow("Height:", self.spin_fig_h)
        df.addRow("Axis Font:", self.spin_f_label)
        df.addRow("Ticks Font:", self.spin_f_ticks)
        df.addRow(self.check_minor)
        dg.setLayout(df)

        # Legend Controls
        leg_g = QGroupBox("Legend Controls")
        leg_f = QFormLayout()

        self.spin_leg_font = QSpinBox()
        self.spin_leg_font.setRange(6, 36)
        self.spin_leg_font.setValue(10)
        self.spin_leg_font.valueChanged.connect(self.update_plot_keep_zoom)

        self.combo_leg_style = QComboBox()
        self.combo_leg_style.addItems(["normal", "bold", "italic"])
        self.combo_leg_style.currentIndexChanged.connect(self.update_plot_keep_zoom)

        self.combo_leg_mode = QComboBox()
        self.combo_leg_mode.addItems(["Auto", "Inset Right", "Inset Left", "Top Outside", "Hidden"])
        self.combo_leg_mode.currentIndexChanged.connect(self.update_plot_keep_zoom)

        self.spin_leg_x = QDoubleSpinBox()
        self.spin_leg_x.setRange(0.0, 1.5)
        self.spin_leg_x.setSingleStep(0.02)
        self.spin_leg_x.setValue(0.98)
        self.spin_leg_x.valueChanged.connect(self.update_plot_keep_zoom)

        self.spin_leg_y = QDoubleSpinBox()
        self.spin_leg_y.setRange(0.0, 1.5)
        self.spin_leg_y.setSingleStep(0.02)
        self.spin_leg_y.setValue(0.98)
        self.spin_leg_y.valueChanged.connect(self.update_plot_keep_zoom)

        self.spin_leg_ncol = QSpinBox()
        self.spin_leg_ncol.setRange(1, 8)
        self.spin_leg_ncol.setValue(1)
        self.spin_leg_ncol.valueChanged.connect(self.update_plot_keep_zoom)

        self.check_leg_frame = QCheckBox("Legend Frame")
        self.check_leg_frame.setChecked(False)
        self.check_leg_frame.stateChanged.connect(self.update_plot_keep_zoom)

        self.check_drag_leg = QCheckBox("Enable Draggable Legend")
        self.check_drag_leg.setChecked(True)
        self.check_drag_leg.stateChanged.connect(self.update_plot_keep_zoom)

        leg_f.addRow("Font Size:", self.spin_leg_font)
        leg_f.addRow("Font Style:", self.combo_leg_style)
        leg_f.addRow("Legend Mode:", self.combo_leg_mode)
        leg_f.addRow("Anchor X:", self.spin_leg_x)
        leg_f.addRow("Anchor Y:", self.spin_leg_y)
        leg_f.addRow("Columns:", self.spin_leg_ncol)
        leg_f.addRow("", self.check_leg_frame)
        leg_f.addRow("", self.check_drag_leg)
        leg_g.setLayout(leg_f)

        # Confirmed-phase tick labels. These sit inside the plot area, on the
        # same row as their own tick marks, so wherever they are placed some
        # phase's reflections may run underneath them -- hence a movable
        # position and an optional opaque backing rather than one fixed
        # compromise.
        pl_g = QGroupBox("Phase Labels")
        pl_f = QFormLayout()

        self.spin_phase_label_x = QDoubleSpinBox()
        self.spin_phase_label_x.setRange(0.0, 1.0)
        self.spin_phase_label_x.setSingleStep(0.02)
        self.spin_phase_label_x.setDecimals(2)
        self.spin_phase_label_x.setValue(0.98)
        self.spin_phase_label_x.setToolTip(
            "Horizontal position of the phase names, as a fraction of the plot "
            "width (0 = left edge, 1 = right edge).\n"
            "At either extreme (0.97 and above, 0.03 and below) the names are "
            "placed in the margin, outside the plot, where they cannot cover a "
            "reflection; that is where they start. Anywhere in between they sit "
            "over the data, aligned away from the nearer edge.")
        self.spin_phase_label_x.valueChanged.connect(self.update_plot_keep_zoom)

        self.check_phase_label_bg = QCheckBox("Opaque Background")
        self.check_phase_label_bg.setChecked(True)
        self.check_phase_label_bg.setToolTip(
            "Fill the area behind each phase name, hiding any tick marks that "
            "fall under it. Turn off to keep every tick visible at the cost of "
            "legibility.")
        self.check_phase_label_bg.stateChanged.connect(self.update_plot_keep_zoom)

        self.check_phase_label_border = QCheckBox("Border")
        self.check_phase_label_border.setChecked(False)
        self.check_phase_label_border.setToolTip(
            "Draw a thin outline around each phase name, in that phase's own "
            "tick colour.")
        self.check_phase_label_border.stateChanged.connect(self.update_plot_keep_zoom)

        self.phase_label_bg_color = "#FFFFFF"
        self.btn_phase_label_color = QPushButton("Background Color...")
        self.btn_phase_label_color.setToolTip(
            "Fill colour used behind the phase names. Defaults to white, "
            "matching the plot background.")
        self.btn_phase_label_color.clicked.connect(self.pick_phase_label_color)
        self._refresh_phase_label_color_button()

        pl_f.addRow("Position X:", self.spin_phase_label_x)
        pl_f.addRow("", self.check_phase_label_bg)
        pl_f.addRow("", self.check_phase_label_border)
        pl_f.addRow("", self.btn_phase_label_color)
        pl_g.setLayout(pl_f)

        # Export buttons
        self.btn_export = QPushButton("EXPORT GRAPHIC (600 DPI)")
        self.btn_export.setStyleSheet("background-color: #607D8B; color: white; font-weight: bold; height: 45px;")
        self.btn_export.clicked.connect(self.export_plot)

        self.btn_export_pdf = QPushButton("GENERATE FULL PDF REPORT")
        self.btn_export_pdf.setStyleSheet("background-color: #D32F2F; color: white; font-weight: bold; height: 45px;")
        self.btn_export_pdf.clicked.connect(self.export_pdf_report)

        # Scrollable, like tabs 2, 3 and 5. On a 14-inch laptop the control
        # panel is barely 600 px tall, and this tab's four groups plus two
        # large buttons do not fit: without a scroll area the widgets are
        # squeezed until rows become unreadable, with no way to reach them.
        sa4 = QScrollArea()
        sa4.setWidgetResizable(True)
        sc4 = QWidget()
        sl4 = QVBoxLayout(sc4)
        sl4.addWidget(eg)
        sl4.addWidget(dg)
        sl4.addWidget(leg_g)
        sl4.addWidget(pl_g)
        sl4.addWidget(self.btn_export)
        sl4.addWidget(self.btn_export_pdf)
        sl4.addStretch()
        sa4.setWidget(sc4)
        l4.addWidget(sa4)
        self.tabs.addTab(t4, "4. Export")

    def _init_tab_microstructure(self):
        """Initialize the Microstructure tab."""
        t5 = QWidget()
        l5 = QVBoxLayout(t5)
        sa_m = QScrollArea()
        sa_m.setWidgetResizable(True)
        sc_m = QWidget()
        sl_m = QVBoxLayout(sc_m)

        # Peak Profiling
        fit_g = QGroupBox("1. Peak Profiling (Pseudo-Voigt)")
        fit_v = QVBoxLayout()

        self.btn_fit_mode = QPushButton("Interactive Peak Fitting: OFF")
        self.btn_fit_mode.setCheckable(True)
        self.btn_fit_mode.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
        self.btn_fit_mode.clicked.connect(self.toggle_fit_mode)

        self.btn_clear_fits = QPushButton("Clear Fits")
        self.btn_clear_fits.clicked.connect(self.clear_fits)

        self.btn_recalc_scherrer = QPushButton("Recalculate Scherrer Size")
        self.btn_recalc_scherrer.setStyleSheet("background-color: #00BCD4; color: white; font-weight: bold;")
        self.btn_recalc_scherrer.clicked.connect(self.recalc_scherrer)

        self.table_fits = QTableWidget(0, 8)
        self.table_fits.setHorizontalHeaderLabels(
            ["2θ", "FWHM", "Area", "η (Lor)", "Size (nm)", "Phase", "hkl Dir", "File"])
        self.table_fits.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        hl_fits_btns = QHBoxLayout()
        hl_fits_btns.addWidget(self.btn_recalc_scherrer)
        hl_fits_btns.addWidget(self.btn_clear_fits)

        fit_v.addWidget(self.btn_fit_mode)
        fit_v.addWidget(self.table_fits)
        fit_v.addLayout(hl_fits_btns)
        fit_g.setLayout(fit_v)

        # Williamson-Hall Analysis
        mic_g = QGroupBox("2. Multiphase W-H Analysis")
        mic_f = QFormLayout()

        self.combo_micro_ds = QComboBox()

        self.spin_k_factor = QDoubleSpinBox()
        self.spin_k_factor.setRange(0.5, 1.5)
        self.spin_k_factor.setValue(0.9)
        self.spin_k_factor.setSingleStep(0.05)

        # Default instrumental resolution function, refined here against a
        # NIST Si standard measured in the laboratory's usual transmission
        # geometry (Si_trans_FE_FL): nine reflections from 28.4 to 114.1
        # degrees, observed widths 0.049 to 0.092 degrees, reproduced with an
        # rms of 0.0017 degrees, and positive at every angle.
        #
        # The previous defaults (0.0059, -0.0133, 0.0037) came from elsewhere
        # and did not describe this or any other instrument: the expression
        # went negative from 36.0 to 125.2 degrees, so eight of the nine
        # reflections of the standard itself would have received no
        # instrumental correction at all, and the ninth only half of one.
        #
        # Six decimals, not four. The coefficients are of order 1e-3, so four
        # decimals leave one or two significant figures -- enough to shift the
        # width by 0.8%, but more importantly enough that the value stored
        # would not be the value "Fit U,V,W from a Standard..." computed,
        # making a refinement impossible to reproduce from the display.
        self.spin_u = QDoubleSpinBox()
        self.spin_u.setRange(-10.0, 10.0)
        self.spin_u.setDecimals(6)
        self.spin_u.setValue(self.UVW_DEFAULT_SYMMETRIC[0])
        self.spin_u.setSingleStep(0.0001)

        self.spin_v = QDoubleSpinBox()
        self.spin_v.setRange(-10.0, 10.0)
        self.spin_v.setDecimals(6)
        self.spin_v.setValue(self.UVW_DEFAULT_SYMMETRIC[1])
        self.spin_v.setSingleStep(0.0001)

        self.spin_w = QDoubleSpinBox()
        self.spin_w.setRange(-10.0, 10.0)
        self.spin_w.setDecimals(6)
        self.spin_w.setValue(self.UVW_DEFAULT_SYMMETRIC[2])
        self.spin_w.setSingleStep(0.0001)

        hl_uvw = QHBoxLayout()
        hl_uvw.addWidget(QLabel("U:"))
        hl_uvw.addWidget(self.spin_u)
        hl_uvw.addWidget(QLabel("V:"))
        hl_uvw.addWidget(self.spin_v)
        hl_uvw.addWidget(QLabel("W:"))
        hl_uvw.addWidget(self.spin_w)

        # Caglioti coefficients are easy to get wrong and their failure is
        # silent: FWHM^2 = U tan^2(th) + V tan(th) + W is a parabola in
        # tan(th) that can dip below zero over a wide angular range, where
        # the instrumental width is then clamped to zero and every peak is
        # treated as if the diffractometer contributed no broadening at all.
        # Fitting them against a standard measured on the same instrument
        # removes the guesswork entirely.
        self.btn_fit_uvw = QPushButton("Fit U,V,W from a Standard...")
        self.btn_fit_uvw.setToolTip(
            "Refine the instrumental U, V, W against a standard (Si, LaB6, CeO2) "
            "measured in the same geometry.\n"
            "The values shown by default were refined against a NIST Si standard in "
            "transmission geometry; they are a reasonable starting point, not a "
            "property of YOUR diffractometer, and should be re-fitted for it.\n"
            "Load the standard as a dataset first; its peaks are fitted "
            "automatically and the Caglioti equation is least-squared to their "
            "widths.")
        self.btn_fit_uvw.clicked.connect(self.fit_uvw_from_standard)

        self.lbl_uvw_status = QLabel("")
        self.lbl_uvw_status.setWordWrap(True)
        self.lbl_uvw_status.setStyleSheet("font-size: 11px;")
        for _sp in (self.spin_u, self.spin_v, self.spin_w):
            _sp.valueChanged.connect(self.refresh_uvw_status)

        self.combo_profile_shape = QComboBox()
        self.combo_profile_shape.addItems(["Lorentzian (B_obs - B_inst)", "Gaussian (sqrt(B_obs^2 - B_inst^2))"])

        self.btn_calc_micro = QPushButton("Calculate Size && Strain")
        self.btn_calc_micro.setStyleSheet("background-color: #E91E63; color: white; font-weight: bold;")
        self.btn_calc_micro.clicked.connect(self.calculate_microstructure)

        for widget, tip in (
            (self.btn_fit_mode,
             "Turn on, then left-click a peak on the main plot to fit it with a\n"
             "pseudo-Voigt profile. Overlapping neighbours are fitted together.\n"
             "Right-click a fitted peak to discard its fit."),
            (self.btn_recalc_scherrer,
             "Work out the Size column again with the present K, U, V, W and\n"
             "subtraction model. Use it after changing any of them."),
            (self.btn_clear_fits, "Discard every fitted peak."),
            (self.table_fits,
             "One row per fitted peak: position and full width at half maximum (degrees),\n"
             "integrated area, Lorentzian fraction (0 = Gaussian, 1 = Lorentzian) and the\n"
             "Scherrer size of that peak alone. Choose the phase each peak belongs to, and\n"
             "the direction if the crystallites are not isotropic, before the W-H analysis."),
            (self.combo_micro_ds, "The dataset whose fitted peaks are analysed."),
            (self.spin_k_factor,
             "Scherrer constant K in size = K \u03bb / (\u03b2 cos \u03b8). It depends on the crystallite\n"
             "shape and on how the width is defined; 0.9 is the usual value for widths\n"
             "at half maximum."),
            (self.spin_u,
             "Instrumental width: FWHM\u00b2 = U tan\u00b2\u03b8 + V tan\u03b8 + W, in degrees squared.\n"
             "U governs how fast it grows at high angle."),
            (self.spin_v,
             "Instrumental width: FWHM\u00b2 = U tan\u00b2\u03b8 + V tan\u03b8 + W, in degrees squared.\n"
             "V is usually negative and places the minimum of the curve."),
            (self.spin_w,
             "Instrumental width: FWHM\u00b2 = U tan\u00b2\u03b8 + V tan\u03b8 + W, in degrees squared.\n"
             "W is the squared width extrapolated to zero angle."),
            (self.combo_profile_shape,
             "How the instrumental width is taken off the observed one. Widths subtract\n"
             "directly for Lorentzian profiles and in squares for Gaussian ones; real\n"
             "profiles lie in between, so the two results bracket the size."),
            (self.btn_calc_micro,
             "Williamson-Hall analysis: \u03b2 cos \u03b8 against 4 sin \u03b8 for each phase. The\n"
             "intercept gives the size and the slope the microstrain. Needs peaks fitted\n"
             "over a wide range of angle and assigned to a phase."),
        ):
            widget.setToolTip(tip)
        mic_f.addRow("Dataset (Fit peaks first):", self.combo_micro_ds)
        mic_f.addRow("Shape Factor (K):", self.spin_k_factor)
        mic_f.addRow("Inst. IRF (U,V,W):", hl_uvw)
        mic_f.addRow("", self.btn_fit_uvw)
        mic_f.addRow("", self.lbl_uvw_status)
        self.refresh_uvw_status()
        mic_f.addRow("Subtraction Model:", self.combo_profile_shape)
        self.check_sym_width = QCheckBox("Symmetric widths (remove axial-divergence asymmetry)")
        self.check_sym_width.setChecked(True)
        self.check_sym_width.setToolTip(
            "Measure each peak by its symmetric core, twice its narrower half-width, "
            "rather than by its full width.\n"
            "Axial divergence and specimen transparency spread every reflection to one "
            "side, by amounts that depend on the slits and the specimen and not on the "
            "sample's size or strain. On the narrower side they leave the profile almost "
            "untouched, so the symmetric width carries the sample broadening without "
            "them, and an instrumental function fitted from a standard applies even when "
            "the sample was measured with different axial conditions.\n"
            "The standard is fitted with the same definition; U, V, W from one "
            "definition do not describe the other.")
        self.check_sym_width.toggled.connect(self._on_width_mode_changed)
        mic_f.addRow("", self.check_sym_width)
        mic_f.addRow(self.btn_calc_micro)
        mic_g.setLayout(mic_f)

        self.lbl_micro_res = QLabel("<b>Results W-H:</b><br>Assign phases to calculate.")
        self.lbl_micro_res.setWordWrap(True)
        self.lbl_micro_res.setToolTip(
            "Size comes from the intercept of the Williamson-Hall line and strain from its "
            "slope; the ± values are the standard errors of that straight-line fit, "
            "propagated from the standard errors of the individual peak fits.\n\n"
            "χ²red is the reduced chi-squared of the same line: the mean squared distance "
            "of the points from it, each measured in units of that point's own error bar. "
            "Near 1 the line describes the points as well as their uncertainties allow. "
            "Well above 1 the points scatter more than their error bars explain — a phase "
            "whose broadening is anisotropic, a misassigned peak, or an instrumental "
            "function that does not fit the data — and the quoted errors are widened "
            "accordingly. Well below 1 the peak uncertainties are larger than the scatter, "
            "which is not a reason to quote a tighter result, so the errors are left alone.\n\n"
            "Two reflections define a line exactly and yield no uncertainty at all; three "
            "or more are needed for size and strain to carry error bars.")
        self.lbl_micro_res.setStyleSheet(
            "font-size: 14px; background-color: #f9f9f9; padding: 10px; border: 1px solid #ccc;")

        # The numbers above say what the line is; this says what it means, in
        # the terms the fit itself supports -- whether the slope is resolved at
        # all, whether the intercept is, how the broadening divides between
        # the two over the measured range, and whether the reflections span
        # enough angle to tell them apart. Every sentence is conditional on
        # the fit's own numbers, so a result that cannot carry an
        # interpretation is not given one.
        self.lbl_micro_reading = QLabel("")
        self.lbl_micro_reading.setWordWrap(True)
        self.lbl_micro_reading.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_micro_reading.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_micro_reading.setStyleSheet(
            "font-size: 12px; background-color: #fcfcf7; padding: 10px; border: 1px solid #ddd;")
        self.lbl_micro_reading.hide()

        self.table_micro = QTableWidget(0, 5)
        self.table_micro.setHorizontalHeaderLabels(["Phase", "2θ", "FWHM (Corr)", "β*cos(θ)", "4*sin(θ)"])
        self.table_micro.setItemDelegateForColumn(0, FormulaDelegate(self.table_micro))
        self.table_micro.horizontalHeader().setStretchLastSection(True)

        self.table_micro.setToolTip("The peaks used in the Williamson-Hall analysis, one row each.")
        self.btn_export_wh = QPushButton("Export Microstructure Data (.csv)")
        self.btn_export_wh.setToolTip("Save the fitted peaks and the Williamson-Hall results as a table.")
        self.btn_export_wh.setStyleSheet("background-color: #607D8B; color: white; font-weight: bold;")
        self.btn_export_wh.clicked.connect(self.export_wh_csv)

        sl_m.addWidget(fit_g)
        sl_m.addWidget(mic_g)
        sl_m.addWidget(self.lbl_micro_res)
        sl_m.addWidget(self.lbl_micro_reading)
        sl_m.addWidget(QLabel("<b>Individual Peak Data:</b>"))
        sl_m.addWidget(self.table_micro)
        sl_m.addWidget(self.btn_export_wh)
        sl_m.addStretch()

        sa_m.setWidget(sc_m)
        l5.addWidget(sa_m)
        self.tabs.addTab(t5, "5. Microstructure")

    def _init_tab_insitu(self):
        """Initialize the In-Situ tab."""
        t6 = QWidget()
        l6 = QVBoxLayout(t6)

        # Map Controls
        ig = QGroupBox("Map Controls")
        fi = QFormLayout()

        self.combo_insitu_type = QComboBox()
        self.combo_insitu_type.addItems(["2D Color Map", "3D Waterfall", "3D Surface"])

        self.combo_insitu_cmap = QComboBox()
        self.combo_insitu_cmap.addItems(["viridis", "plasma", "inferno", "jet", "turbo"])

        self.check_insitu_norm = QCheckBox("Normalize Intensity")
        self.check_insitu_norm.setChecked(True)

        self.btn_plot_insitu = QPushButton("Plot Map")
        self.btn_plot_insitu.setStyleSheet("background-color: #9C27B0; color: white; font-weight: bold;")
        self.btn_plot_insitu.clicked.connect(self.update_insitu_plot)

        fi.addRow("Plot Type:", self.combo_insitu_type)
        fi.addRow("Color Map:", self.combo_insitu_cmap)
        fi.addRow("", self.check_insitu_norm)
        fi.addRow("", self.btn_plot_insitu)
        ig.setLayout(fi)


        # Kinetic Extraction
        kg = QGroupBox("Kinetic / Thermal Extraction (Phase Transitions)")
        fk = QFormLayout()

        self.chk_kin1 = QCheckBox("Target 1 (2θ):")
        self.chk_kin1.setChecked(True)
        self.spin_kin_t1 = QDoubleSpinBox()
        self.spin_kin_t1.setRange(0, 180)
        self.spin_kin_t1.setValue(28.0)
        hl_k1 = QHBoxLayout()
        hl_k1.addWidget(self.chk_kin1)
        hl_k1.addWidget(self.spin_kin_t1)

        self.chk_kin2 = QCheckBox("Target 2 (2θ):")
        self.spin_kin_t2 = QDoubleSpinBox()
        self.spin_kin_t2.setRange(0, 180)
        self.spin_kin_t2.setValue(32.0)
        hl_k2 = QHBoxLayout()
        hl_k2.addWidget(self.chk_kin2)
        hl_k2.addWidget(self.spin_kin_t2)

        self.chk_kin3 = QCheckBox("Target 3 (2θ):")
        self.spin_kin_t3 = QDoubleSpinBox()
        self.spin_kin_t3.setRange(0, 180)
        self.spin_kin_t3.setValue(45.0)
        hl_k3 = QHBoxLayout()
        hl_k3.addWidget(self.chk_kin3)
        hl_k3.addWidget(self.spin_kin_t3)

        self.spin_kin_window = QDoubleSpinBox()
        self.spin_kin_window.setRange(0.1, 5.0)
        self.spin_kin_window.setValue(0.5)
        self.spin_kin_window.setSingleStep(0.1)

        self.btn_kin_extract = QPushButton("Extract Peak Evolution")
        self.btn_kin_extract.setStyleSheet("background-color: #E91E63; color: white; font-weight: bold;")
        self.btn_kin_extract.setToolTip(
            "How to use this:\n"
            "1. Plot Map above, and look for a reflection that grows, shrinks or shifts\n"
            "   across the series — that is the transformation you can follow.\n"
            "2. Click that reflection directly on the map: its 2theta is copied into the\n"
            "   next free Target box. You can also type the angle in by hand.\n"
            "3. Set the window wide enough to contain the whole reflection at every\n"
            "   temperature, including where it shifts to, but narrow enough to exclude\n"
            "   its neighbours.\n"
            "4. Extract Peak Evolution fits the reflection in each scan and plots its\n"
            "   integrated area and position against temperature (or time).\n\n"
            "Two or more transformations: give each one its own Target. Pick a reflection\n"
            "unique to the phase involved (not one overlapped by another phase), and read\n"
            "each Target separately — one Target follows one phase, so a sample with two\n"
            "transformations needs two Targets, not one covering both.\n\n"
            "Name the files so each carries its temperature or time (e.g. sample_400C.xy,\n"
            "iso_30min.xy); that value becomes the x axis."
        )
        self.btn_kin_extract.clicked.connect(self.extract_kinetics)

        self.btn_kin_analyse = QPushButton("Analyse Transformation Kinetics")
        self.btn_kin_analyse.setStyleSheet("background-color: #8E24AA; color: white; font-weight: bold;")
        self.btn_kin_analyse.setToolTip(
            "Convert the extracted peak areas into a transformed fraction and quantify it:\n"
            "characteristic temperatures for a temperature series, or an Avrami (JMAK)\n"
            "fit for an isothermal time series.\n\n"
            "Run 'Extract Peak Evolution' first."
        )
        self.btn_kin_analyse.clicked.connect(self.analyse_kinetics)

        self.btn_export_kin = QPushButton("Export Kinetics Data (.csv)")
        self.btn_export_kin.setStyleSheet("background-color: #607D8B; color: white; font-weight: bold;")
        self.btn_export_kin.clicked.connect(self.export_kinetics_csv)

        fk.addRow(hl_k1)
        fk.addRow(hl_k2)
        fk.addRow(hl_k3)
        fk.addRow("Search Window (±2θ):", self.spin_kin_window)
        fk.addRow(self.btn_kin_extract)
        fk.addRow(self.btn_kin_analyse)
        fk.addRow(self.btn_export_kin)
        kg.setLayout(fk)
        sa6 = QScrollArea()
        sa6.setWidgetResizable(True)
        sc6 = QWidget()
        sl6 = QVBoxLayout(sc6)
        sl6.addWidget(ig)
        sl6.addWidget(kg)
        sl6.addStretch()
        sa6.setWidget(sc6)
        l6.addWidget(sa6)
        self.tabs.addTab(t6, "6. In-Situ")

    def _init_tab_rigid_body(self):
        """Initialize the Rigid Body Importer tab."""
        t7 = QWidget()
        l7 = QVBoxLayout(t7)

        rb_g = QGroupBox("3D Molecule Importer (MarvinSketch / XYZ)")
        rb_f = QFormLayout()

        self.btn_load_mol = QPushButton("Load 3D Molecule (.xyz, .pdb, .mol)")
        self.btn_load_mol.setStyleSheet("background-color: #3F51B5; color: white; font-weight: bold; height: 35px;")
        self.btn_load_mol.clicked.connect(self.load_molecule_rb)

        self.text_rb_out = QPlainTextEdit()
        self.text_rb_out.setReadOnly(True)
        self.text_rb_out.setStyleSheet(
            "font-family: Monaco, Menlo, Consolas, 'Courier New', monospace; background-color: #2b2b2b; color: #a9b7c6; font-size: 12px;")

        rb_f.addRow(self.btn_load_mol)

        lbl_rb_tip = QLabel(
            "<i>Tip: Export your 3D models from MarvinSketch as .xyz. The generated script strictly applies 'restraint' penalties for TOPAS v7.</i>")
        lbl_rb_tip.setStyleSheet("color: #666666;")

        l7.addWidget(rb_g)
        rb_g.setLayout(rb_f)
        l7.addWidget(lbl_rb_tip)
        l7.addWidget(QLabel("<b>Generated TOPAS Syntax (.inp):</b>"))
        l7.addWidget(self.text_rb_out)
        self.tabs.addTab(t7, "7. Rigid Body Importer")

    def _init_plot_tabs(self):
        """Initialize the plot tabs."""
        self.plot_tabs = QTabWidget()

        # Main XRD Pattern
        tp1 = QWidget()
        lp1 = QVBoxLayout(tp1)
        self.figure = plt.figure(layout="constrained")
        self.figure.patch.set_facecolor('white')
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.canvas.setFocus()
        self.canvas.installEventFilter(self)
        self.ax = self.figure.add_subplot(111)
        self.toolbar = NavigationToolbar(self.canvas, self)
        self.toolbar.home = self.home
        home_action = getattr(self.toolbar, '_actions', {}).get('home')
        if home_action is not None:
            # NavigationToolbar2's Home button is wired at construction time directly to
            # the original NavigationToolbar2.home bound method, so the attribute override
            # above never actually runs when the button is clicked. Rewire the QAction's
            # signal itself so it calls our full-replot home() instead.
            home_action.triggered.disconnect()
            home_action.triggered.connect(self.home)
        self.canvas.mpl_connect('draw_event', self._on_canvas_drawn)
        self.canvas.mpl_connect('button_press_event', self.on_click)
        self.canvas.mpl_connect('button_release_event', self.on_release)
        self.canvas.mpl_connect('scroll_event', self.on_scroll)
        self.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)
        self.canvas.mpl_connect('figure_enter_event', lambda event: self.canvas.setFocus())
        lp1.addWidget(self.toolbar)
        # Zooming is what a pattern on screen is there for, so the tool starts
        # active; the middle button pans at any time.
        self.toolbar.zoom()
        lp1.addWidget(self.canvas)
        self.plot_tabs.addTab(tp1, "Main XRD Pattern")

        # W-H Plot
        tp2 = QWidget()
        lp2 = QVBoxLayout(tp2)
        self.fig_wh = plt.figure(layout="constrained")
        self.fig_wh.patch.set_facecolor('white')
        self.canvas_wh = FigureCanvas(self.fig_wh)
        self.ax_wh = self.fig_wh.add_subplot(111)
        self.toolbar_wh = NavigationToolbar(self.canvas_wh, self)
        lp2.addWidget(self.toolbar_wh)
        lp2.addWidget(self.canvas_wh)
        self.plot_tabs.addTab(tp2, "W-H Plot")

        # In-Situ Map
        tp3 = QWidget()
        lp3 = QVBoxLayout(tp3)
        self.figure_insitu = plt.figure(layout="constrained")
        self.figure_insitu.patch.set_facecolor('white')
        self.canvas_insitu = FigureCanvas(self.figure_insitu)
        self.toolbar_insitu = NavigationToolbar(self.canvas_insitu, self)
        self.canvas_insitu.mpl_connect('button_press_event', self.on_insitu_click)
        lp3.addWidget(self.toolbar_insitu)
        lp3.addWidget(self.canvas_insitu)
        self.plot_tabs.addTab(tp3, "In-Situ / 3D Maps")

        # Kinetic Evolution
        tp4 = QWidget()
        lp4 = QVBoxLayout(tp4)
        self.fig_kin = plt.figure(layout="constrained")
        self.fig_kin.patch.set_facecolor('white')
        self.canvas_kin = FigureCanvas(self.fig_kin)
        self.fig_kin.add_subplot(111)
        self.toolbar_kin = NavigationToolbar(self.canvas_kin, self)
        lp4.addWidget(self.toolbar_kin)
        lp4.addWidget(self.canvas_kin)
        self.plot_tabs.addTab(tp4, "Kinetic Evolution")
        self.plot_tabs.currentChanged.connect(self._on_plot_tab_changed)

    # ============================================================
    # Database Update Methods
    # ============================================================

    def _compute_db_label_stats(self, db_paths):
        """Pure I/O, no Qt widget access -- safe to call from a background thread
        (used by StartupStatsWorker so the main window can show up immediately
        instead of blocking on COUNT(*) over a multi-hundred-thousand-row database
        before the first paint). Returns (total_rows, total_patterns, valid_dbs,
        existing_db_paths)."""
        total_rows = 0
        total_patterns = 0
        valid_dbs = []

        for db in db_paths:
            try:
                conn = sqlite3.connect(db)
                c = conn.cursor()
                c.execute("PRAGMA table_info(id)")
                cols = [r[1] for r in c.fetchall()]

                has_blob_col = 'peaks_blob' in cols
                has_dvalue_col = 'dvalue' in cols

                c.execute("SELECT COUNT(*) FROM id")
                rows = int(c.fetchone()[0])

                # Count by whatever SearchMatchWorker actually uses to consider a row
                # searchable (peaks_blob first, dvalue as the legacy fallback), not by
                # the has_pattern bookkeeping flag. The flag can drift out of sync with
                # the real data (e.g. rows written by an external import script), which
                # previously made this label under-report how much of the database is
                # actually usable in Search-Match.
                pats = 0
                if has_blob_col and has_dvalue_col:
                    c.execute(
                        "SELECT COUNT(*) FROM id WHERE peaks_blob IS NOT NULL "
                        "OR (dvalue IS NOT NULL AND TRIM(dvalue) != '')")
                    pats = int(c.fetchone()[0])
                elif has_blob_col:
                    c.execute("SELECT COUNT(*) FROM id WHERE peaks_blob IS NOT NULL")
                    pats = int(c.fetchone()[0])
                elif has_dvalue_col:
                    c.execute("SELECT COUNT(*) FROM id WHERE dvalue IS NOT NULL AND TRIM(dvalue) != ''")
                    pats = int(c.fetchone()[0])

                # Reported alongside the row count because otherwise a database
                # that is as complete as it can get looks permanently short of
                # COD's published total, with nothing on screen to explain the
                # difference -- see SYNC_MAX_RETRY_ATTEMPTS.
                skipped = _quarantined_id_count(conn)

                conn.close()
                total_rows += rows
                total_patterns += pats
                label = f"{os.path.basename(db)}: {pats}/{rows} phases with XRPD"
                if skipped:
                    label += f" (+{skipped} COD IDs skipped, no computable pattern)"
                valid_dbs.append(label)
            except Exception as e:
                print(f"Error updating DB labels for {db}: {e}")
                continue

        existing_db_paths = [p for p in db_paths if os.path.exists(p)]
        return total_rows, total_patterns, valid_dbs, existing_db_paths

    def _apply_db_label_stats(self, total_rows, total_patterns, valid_dbs, silent=True):
        """The Qt-widget-touching half of what update_db_labels used to do in one
        piece -- must run on the main thread."""
        db_text = ""
        if valid_dbs:
            db_text = f"Loaded DBs ({len(valid_dbs)}): " + " | ".join(valid_dbs)

        if db_text:
            self.lbl_dbs.setText(db_text)
            self.lbl_dbs.setStyleSheet(
                "color: #1b5e20; font-style: italic; font-weight: bold;" if total_patterns > 0 else "color: #8d6e63; font-style: italic; font-weight: bold;")
        else:
            self.lbl_dbs.setText("No DBs loaded")
            self.lbl_dbs.setStyleSheet("color: #555; font-style: italic; font-weight: bold;")

        if hasattr(self, 'btn_run_search'):
            self.btn_run_search.setEnabled(total_patterns > 0)

        if not silent:
            QMessageBox.information(self, "Databases",
                                    f"Databases ready. Total rows: {total_rows}. XRPD-functional phases: {total_patterns}.")

    def update_db_labels(self, silent=True):
        """Update the database labels in the UI. Synchronous -- fine for the
        existing call sites (all triggered by an explicit user action like loading
        a database or finishing a sync), unlike the very first call at startup,
        which now goes through StartupStatsWorker instead so the window isn't
        blocked on it. See _compute_db_label_stats/_apply_db_label_stats."""
        total_rows, total_patterns, valid_dbs, existing_db_paths = self._compute_db_label_stats(self.db_paths)
        self.db_paths = existing_db_paths
        self.settings.setValue("db_paths", self.db_paths)
        self._apply_db_label_stats(total_rows, total_patterns, valid_dbs, silent=silent)

    def _on_startup_stats_ready(self, total_rows, total_patterns, valid_dbs, existing_db_paths):
        """Slot for StartupStatsWorker.finished_stats -- applies the results the
        background thread computed, on the main thread where touching self.lbl_dbs
        and friends is actually safe."""
        self.db_paths = existing_db_paths
        self.settings.setValue("db_paths", self.db_paths)
        self._apply_db_label_stats(total_rows, total_patterns, valid_dbs, silent=True)
        if self._startup_stats_worker is not None:
            self._startup_stats_worker.wait()
            self._startup_stats_worker.deleteLater()
            self._startup_stats_worker = None

    def start_incremental_update(self):
        """Start incremental update with optimized parameters."""
        if not self.db_paths:
            reply = QMessageBox.question(
                self,
                "No Database Loaded",
                "No database is currently loaded.\n\n"
                "Do you want to create a new, empty database and start the incremental update?\n"
                "This will download all COD structures (may take days).",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

            new_db_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save New Database As",
                "new_cod_database.sqlite",
                "SQLite Database (*.sqlite *.db *.sq)"
            )
            if not new_db_path:
                return

            try:
                conn = sqlite3.connect(new_db_path)
                cur = conn.cursor()
                cur.execute("""
                            CREATE TABLE id
                            (
                                id               INTEGER PRIMARY KEY,
                                chemical_formula TEXT,
                                mineralname      TEXT,
                                dvalue           TEXT,
                                intensita        TEXT,
                                n                INTEGER,
                                cif              TEXT,
                                peaks_blob       BLOB,
                                has_pattern      INTEGER DEFAULT 0
                            )
                            """)
                conn.commit()
                conn.close()

                self.db_paths.append(new_db_path)
                self.settings.setValue("db_paths", self.db_paths)
                self.update_db_labels(silent=False)

            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to create database:\n{e}")
                return

        # Select database to update
        if len(self.db_paths) == 1:
            db_path = self.db_paths[0]
        else:
            items = [os.path.basename(p) for p in self.db_paths]
            item, ok = QInputDialog.getItem(
                self,
                "Select Database",
                "Choose the database to update:",
                items, 0, False
            )
            if not ok:
                return
            idx = items.index(item)
            db_path = self.db_paths[idx]

        # Update options dialog
        dialog = QDialog(self)
        dialog.setWindowTitle("Update Options")
        layout = QVBoxLayout(dialog)

        # Show the current checkpoint so it's obvious this run RESUMES rather
        # than starts over -- this was previously invisible, which is why
        # users could not tell whether progress was actually being kept.
        #
        # Fetched in a background thread rather than with a synchronous
        # sqlite3.connect() here: even with a short busy-timeout, the plain
        # disk read on a multi-GB file can itself stall for a moment while
        # StartupStatsWorker is still busy with the same file right after
        # launch, and that stall alone was enough to trigger macOS's
        # "Application Not Responding" banner. The dialog shows a placeholder
        # and updates itself once the background read completes.
        checkpoint_state = {'id': None, 'date': None}
        checkpoint_lbl = QLabel("Checking current sync checkpoint...")
        checkpoint_lbl.setStyleSheet("color: #666; padding: 4px;")
        checkpoint_lbl.setWordWrap(True)
        layout.addWidget(checkpoint_lbl)

        def _on_checkpoint_ready(cp_id, cp_date):
            checkpoint_state['id'] = cp_id
            checkpoint_state['date'] = cp_date
            if cp_id:
                checkpoint_lbl.setText(
                    f"<b>Resuming from checkpoint:</b> COD ID {int(cp_id):,} "
                    f"(last synced {cp_date or 'unknown date'}).<br>"
                    "Only entries newer than this will be considered."
                )
                checkpoint_lbl.setStyleSheet("color: #1b5e20; padding: 4px;")
            else:
                checkpoint_lbl.setText(
                    "<b>No checkpoint yet</b> -- this run will scan the COD database from the beginning."
                )
                checkpoint_lbl.setStyleSheet("color: #8d6e63; padding: 4px;")

        self._checkpoint_fetch_worker = CheckpointFetchWorker(db_path)
        self._checkpoint_fetch_worker.result_ready.connect(_on_checkpoint_ready)
        self._checkpoint_fetch_worker.start()

        # Entry limit
        limit_layout = QHBoxLayout()
        limit_label = QLabel("Entry limit (0 = all new COD entries, can take many hours):")
        limit_spin = QSpinBox()
        limit_spin.setRange(0, 1000000)
        limit_spin.setValue(5000)
        limit_layout.addWidget(limit_label)
        limit_layout.addWidget(limit_spin)
        layout.addLayout(limit_layout)

        # Batch size
        batch_layout = QHBoxLayout()
        batch_label = QLabel("Batch size (10-100):")
        batch_spin = QSpinBox()
        batch_spin.setRange(10, 100)
        batch_spin.setValue(50)
        batch_layout.addWidget(batch_label)
        batch_layout.addWidget(batch_spin)
        layout.addLayout(batch_layout)

        # Number of workers. Capped at 8 previously regardless of the actual
        # machine, which left multi-core machines (e.g. 14 cores) unable to
        # use more than 8 -- now scales with cpu_count() instead.
        max_workers_allowed = max(8, cpu_count())
        workers_layout = QHBoxLayout()
        workers_label = QLabel(f"Parallel workers (1-{max_workers_allowed}):")
        workers_spin = QSpinBox()
        workers_spin.setRange(1, max_workers_allowed)
        workers_spin.setValue(min(8, cpu_count()))
        workers_layout.addWidget(workers_label)
        workers_layout.addWidget(workers_spin)
        layout.addLayout(workers_layout)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            # Same safety net as the Accepted path below: dropping the last
            # Python reference to a QThread while its thread may still be
            # running is unsafe ("QThread: Destroyed while thread is still
            # running") and can abort the process, particularly on Cocoa.
            if self._checkpoint_fetch_worker is not None and self._checkpoint_fetch_worker.isRunning():
                self._checkpoint_fetch_worker.wait(800)
            self._checkpoint_fetch_worker = None
            return

        # By the time the user has read the dialog and clicked OK, the
        # background checkpoint read (bounded internally to ~0.5s of actual
        # DB contention) has almost always already finished. This wait is
        # just a safety net for the rare case it hasn't, capped short enough
        # to never itself cause a "not responding" stall.
        if self._checkpoint_fetch_worker is not None and self._checkpoint_fetch_worker.isRunning():
            self._checkpoint_fetch_worker.wait(800)
        self._checkpoint_fetch_worker = None

        limit = limit_spin.value()
        batch_size = batch_spin.value()
        workers = workers_spin.value()

        # Confirmation
        time_est = self._estimate_time(limit, batch_size)
        checkpoint_id, checkpoint_date = checkpoint_state['id'], checkpoint_state['date']
        if checkpoint_id:
            checkpoint_note = f"Resuming from COD ID {int(checkpoint_id):,} (checkpoint from {checkpoint_date or 'unknown date'}) -- not starting over."
        else:
            checkpoint_note = "No checkpoint yet -- this will scan from the beginning of the COD database."
        msg = (
            f"Update parameters:\n\n"
            f"Database: {os.path.basename(db_path)}\n"
            f"Checkpoint: {checkpoint_note}\n"
            f"Limit: {'Unlimited' if limit == 0 else limit}\n"
            f"Batch size: {batch_size} CIFs\n"
            f"Workers: {workers}\n\n"
            f"Estimated time: {time_est}\n\n"
            "The updater compares the online COD ID list with this database and processes only missing entries. "
            "It resumes automatically from the checkpoint above -- you do NOT need to reset it between runs. "
            "Only use 'Reset Sync Checkpoint' if you specifically want to force a full re-scan from ID 0, "
            "which can take many hours."
        )

        reply = QMessageBox.question(
            self,
            "Confirm Update",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Start the worker
        self.btn_incremental_update.setEnabled(False)
        self.btn_build_local_cifs.setEnabled(False)
        self.btn_abort_sync.setEnabled(True)
        self.db_progress.setValue(0)

        self._incremental_worker = CODIncrementalUpdaterWorker(
            db_path,
            limit=limit,
            batch_size=batch_size,
            workers=workers
        )
        self._incremental_worker.progress.connect(self.on_incremental_progress)
        self._incremental_worker.finished_update.connect(self.on_incremental_finished)
        self._incremental_worker.error.connect(self.on_incremental_error)
        self._incremental_worker.reload_request.connect(lambda: self.update_db_labels(silent=True))
        self._incremental_worker.start()

    def _estimate_time(self, limit, batch_size):
        """Estimate time needed for the update."""
        if limit == 0:
            return "depends on how many COD entries are missing; the first full sync can take many hours, later syncs should be much faster"

        # Rough estimate: ~2 seconds per CIF with batch processing
        seconds = limit * 2 / batch_size

        if seconds < 60:
            return f"{int(seconds)} seconds"
        elif seconds < 3600:
            minutes = int(seconds / 60)
            return f"{minutes} minute{'s' if minutes > 1 else ''}"
        else:
            hours = int(seconds / 3600)
            minutes = int((seconds % 3600) / 60)
            return f"{hours} hour{'s' if hours > 1 else ''} and {minutes} minute{'s' if minutes > 1 else ''}"

    def on_incremental_progress(self, current, total, message):
        """Handle incremental update progress."""
        if total > 0:
            self.db_progress.setValue(int(current / total * 100))
        self.btn_incremental_update.setText(message[:40])
        self._show_status(message)

    def on_incremental_finished(self, added, failed, message):
        """Handle incremental update completion."""
        print(f"DEBUG: on_incremental_finished called with added={added}, failed={failed}")
        print(f"DEBUG: message={message}")

        self.btn_incremental_update.setEnabled(True)
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(100)

        self.btn_incremental_update.setText("Incremental Update from COD")
        self._show_status("Incremental update finished.", 5000)
        QMessageBox.information(self, "COD Incremental Update", message)

        self.update_db_labels(silent=True)

        if added > 0:
            for db_path in self.db_paths:
                try:
                    self.migrate_database_to_compact(db_path)
                except Exception as e:
                    print(f"Migration error after incremental: {e}")

        self._incremental_worker = None
        QApplication.processEvents()

    def on_incremental_error(self, err_msg):
        """Handle incremental update error."""
        print(f"Incremental error: {err_msg}")

        self.btn_incremental_update.setEnabled(True)
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(0)

        self.btn_incremental_update.setText("Incremental Update from COD")
        self.update_db_labels(silent=True)
        self._show_status("Incremental update stopped.")
        self._incremental_worker = None

        if "paused by user" in err_msg.lower() or "interrupted by user" in err_msg.lower():
            try:
                entry_count = self._get_db_entry_count()
                info_msg = f"The update was stopped by the user.\n\nProgress has been saved. Current database has {entry_count} entries.\nRestart the update to continue."
            except Exception:
                info_msg = "The update was stopped by the user.\n\nProgress has been saved. Restart the update to continue."
            QMessageBox.information(self, "Update Interrupted", info_msg)
        else:
            QMessageBox.warning(self, "Incremental Update Error", err_msg)

    # ============================================================
    # Event Handlers
    # ============================================================

    def on_header_clicked(self, logicalIndex):
        """Handle table header click."""
        if logicalIndex == 0:
            self.table.selectAll()

    def on_cell_changed(self, row, col):
        """Handle table cell changes."""
        if col == 0:
            sel_rows = {it.row() for it in self.table.selectedItems()}
            if row in sel_rows and len(sel_rows) > 1:
                state = self.table.item(row, 0).checkState()
                self.table.blockSignals(True)
                for r in sel_rows:
                    if r != row:
                        self.table.item(r, 0).setCheckState(state)
                self.table.blockSignals(False)
        if col == 0:
            self._sync_target_to_single_visible()
        self.update_plot_keep_zoom()
        self.update_peak_confirmation_banner()
        if col == 0:
            # A scan hidden with its checkbox leaves the series just as a
            # removed one does, so the derived plots follow that too.
            self.refresh_derived_plots()

    def on_rad_changed(self):
        """Handle radiation combo box change."""
        txt = self.combo_rad.currentText()
        self.spin_lambda.setEnabled("User Defined" in txt)
        if "User Defined" not in txt:
            self.spin_lambda.setValue(float(txt.split("(")[1].split(" ")[0]))
        self._apply_radiation_to_selected_ds()

    def _apply_radiation_to_selected_ds(self):
        """Push the Tab 1 radiation/wavelength controls onto whichever
        dataset row(s) are currently selected in the file table, so each
        loaded file keeps its own radiation independent of the others (a
        file measured with Mo and one measured with Cu can be open at the
        same time, each converting its own d-spacing/2theta correctly)."""
        if not hasattr(self, 'table'):
            return
        rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        if not rows:
            return
        lam = self.spin_lambda.value()
        rad_index = self.combo_rad.currentIndex()
        changed = False
        for r in rows:
            if 0 <= r < len(self.datasets):
                self.datasets[r]["lambda"] = lam
                self.datasets[r]["rad_index"] = rad_index
                changed = True
        if changed:
            self.update_plot_keep_zoom()

    def _on_file_table_selection_changed(self):
        """Mirror the selected dataset's own radiation/wavelength into the
        Tab 1 controls, so they show and edit THAT file's setting rather
        than a single workspace-wide value. With zero or multiple rows
        selected, the controls are left alone (editing then applies to all
        of the selected rows via _apply_radiation_to_selected_ds)."""
        rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        if len(rows) != 1 or rows[0] >= len(self.datasets):
            return
        ds = self.datasets[rows[0]]
        rad_index = ds.get("rad_index", self.combo_rad.currentIndex())
        lam = ds.get("lambda", self.spin_lambda.value())
        self.combo_rad.blockSignals(True)
        self.spin_lambda.blockSignals(True)
        self.combo_rad.setCurrentIndex(rad_index)
        self.spin_lambda.setValue(lam)
        self.spin_lambda.setEnabled("User Defined" in self.combo_rad.currentText())
        self.combo_rad.blockSignals(False)
        self.spin_lambda.blockSignals(False)

    # ============================================================
    # Drag and Drop Handlers
    # ============================================================

    def dragEnterEvent(self, event):
        """Handle drag enter event."""
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Handle drop event."""
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if not files:
            return
        mol_exts = ['.mol', '.xyz', '.pdb']
        mol_files = [f for f in files if any(f.lower().endswith(ext) for ext in mol_exts)]
        xrd_files = [f for f in files if not any(f.lower().endswith(ext) for ext in mol_exts)]
        if mol_files:
            self.process_molecule_file(mol_files[0])
        if xrd_files:
            if len(self.datasets) > 0:
                reply = QMessageBox.question(self, "Workspace",
                                             "Clear the existing workspace before loading new files?\n\nYes: Starts a new project.\nNo: Appends to existing files.",
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.Yes:
                    self.clear_all_workspace()
            self.process_loaded_files(xrd_files)

    # ============================================================
    # Data Loading Methods
    # ============================================================

    def load_data(self):
        """Load XRD data files via file dialog."""
        last_dir = self.settings.value("last_dir", "")
        # The numbered pattern matches a STOE non-ambient series (name.001,
        # name.002, ...), whose scans would otherwise be invisible here and
        # force the user over to "All Files" to load a temperature run.
        numbered = "*.[0-9][0-9][0-9]"
        options = QFileDialog.Option.DontUseNativeDialog
        if sys.platform == "win32":
            # Qt's own dialog has no Network entry, so shared folders
            # (\\server\share) could not be browsed. The Windows one has it,
            # but knows only * and ? as wildcards.
            numbered = " ".join(f"*.{d}??" for d in range(10))
            options = QFileDialog.Option(0)
        files, _ = QFileDialog.getOpenFileNames(
            self, "Open XRD Data", last_dir,
            f"XRD Data (*.xyd *.xy *.xye *.txt *.csv *.dat *.raw {numbered});;"
            f"STOE series scans ({numbered});;"
            "All Files (*)",
            options=options)
        if files:
            self.settings.setValue("last_dir", os.path.dirname(files[0]))
            if len(self.datasets) > 0:
                reply = QMessageBox.question(self, "Workspace",
                                             "Clear the existing workspace before loading new files?\n\nYes: Starts a new project.\nNo: Appends to existing files.",
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.Yes:
                    self.clear_all_workspace()
            self.process_loaded_files(files)

    def clear_all_workspace(self):
        """Clear all loaded data and reset workspace."""
        self.datasets.clear()
        self.confirmed_phases.clear()
        self.search_results_memory.clear()
        self._last_kinetics_data = None
        self.table.setRowCount(0)
        self.table_matches.setRowCount(0)
        self.table_extracted_peaks.setRowCount(0)
        self.table_rir.setRowCount(0)
        self.table_micro.setRowCount(0)
        self.table_fits.setRowCount(0)
        self.list_confirmed.clear()
        # Not a plain "if set: .remove()" -- update_plot() (called just before
        # this in remove_data()'s last-dataset path) already clears self.ax,
        # which detaches this same artist from the axes without going
        # through its own remove() or resetting this reference. Calling
        # .remove() again on an already-detached artist is exactly what threw
        # "NotImplementedError: cannot remove artist" here (reported by a
        # user, reproduced by that exact sequence). clear_peak_overlay()
        # already has the right defensive handling for this; reuse it
        # instead of duplicating a second, unguarded copy of the same logic.
        self.clear_peak_overlay()
        self.ax.clear()
        self.ax_wh.clear()
        self.figure_insitu.clf()
        if hasattr(self, 'fig_kin'):
            self.fig_kin.clf()
        self.update_combo_search()
        self.canvas.draw_idle()
        self.canvas_wh.draw_idle()
        self.canvas_insitu.draw_idle()
        if hasattr(self, 'canvas_kin'):
            self.canvas_kin.draw_idle()

    def process_loaded_files(self, files):
        """Process a list of loaded data files."""
        if not files:
            return

        # Everything below reads the files on this thread, which is fine for
        # local ones and freezes the window for a cloud placeholder: the first
        # read blocks until the whole file has been fetched. Fetch them first,
        # in the background, so the wait is visible and cancellable instead of
        # looking like a crash.
        if not self._fetch_cloud_files(files):
            return

        # One spelling per file. Qt hands over "C:/data/scan.raw" on Windows
        # while os.path.join() below builds "C:/data\\scan.raw"; compared as
        # text they are two files, so a dropped scan was loaded twice.
        unique = {}
        for f in files:
            path = os.path.normpath(f)
            unique.setdefault(os.path.normcase(path), path)
        files = list(unique.values())

        # Detect whether the selected file(s) belong to a numbered series
        # (e.g. sample_001.xy, sample_002.xy, ... -- typical of an in-situ /
        # temperature-series run) by finding sibling files in the same folder
        # matching the same prefix/extension pattern.
        expanded = dict(unique)
        for f in files:
            dir_name, base_name = os.path.dirname(f), os.path.basename(f)
            match = re.search(r'^(.*?)_?(\d+)([a-zA-Z]*)\.([a-zA-Z0-9]+)$', base_name)
            if match:
                prefix, _, suffix, ext = match.groups()
                pattern = re.compile(rf'^{re.escape(prefix)}_?(\d+){re.escape(suffix)}\.{re.escape(ext)}$', re.IGNORECASE)
                for fname in os.listdir(dir_name or "."):
                    if pattern.match(fname):
                        path = os.path.normpath(os.path.join(dir_name, fname))
                        expanded.setdefault(os.path.normcase(path), path)
        expanded_files = list(expanded.values())

        def natural_sort_key(s):
            return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

        # Only ask when there's actually a choice to make: additional sibling
        # files were found beyond what the user explicitly selected. This
        # used to expand silently and unconditionally, which surprised users
        # who genuinely wanted just the one file they picked (e.g. loading a
        # single reference scan named like a series member).
        if len(expanded_files) > len(files):
            n_extra = len(expanded_files) - len(files)
            extra = sorted((os.path.basename(p) for k, p in expanded.items() if k not in unique),
                           key=natural_sort_key)
            shown = ", ".join(extra[:4]) + (", ..." if n_extra > 4 else "")
            box = QMessageBox(self)
            box.setWindowTitle("Numbered File Series Detected")
            box.setText(
                f"{n_extra} other file{'s' if n_extra != 1 else ''} in the same folder "
                f"{'have' if n_extra != 1 else 'has'} the same name with a different number:\n\n{shown}\n\n"
                "If they are the scans of one series (in situ, temperature...), they can all be loaded together."
            )
            btn_series = box.addButton(f"Load Entire Series ({len(expanded_files)} files)", QMessageBox.ButtonRole.AcceptRole)
            btn_only = box.addButton(f"Load Only Selected ({len(files)} file{'s' if len(files) != 1 else ''})", QMessageBox.ButtonRole.RejectRole)
            # What was asked for is the default: instruments also number
            # unrelated measurements in sequence.
            box.setDefaultButton(btn_only)
            box.exec()
            files_to_load = sorted(list(expanded_files), key=natural_sort_key) if box.clickedButton() is btn_series else sorted(files, key=natural_sort_key)
        else:
            files_to_load = sorted(list(expanded_files), key=natural_sort_key)

        sorted_files = files_to_load

        # An instrument file that states its own wavelength does not need the
        # user to retype it: the header is read up front (before anything is
        # loaded) and, when every file in the batch agrees on a Kalpha1 that
        # matches one of the listed sources, that source is applied silently
        # and the radiation dialog is skipped altogether. Getting this wrong
        # is expensive -- every d-spacing, search-match hit and lattice
        # parameter derives from lambda -- and a STOE capillary run on Ag
        # Kalpha1 defaulting to Cu is not a subtle error.
        #
        # Only Kalpha1 is used. A STOE header also carries a Kalpha2 field,
        # but it holds WinXPOW's template value and says nothing about
        # whether the beam was actually monochromated -- which it commonly
        # is, leaving Kalpha1 alone in the data. Guessing a weighted average
        # from it would silently shift every d-spacing.
        peeked = self.peek_file_wavelength(sorted_files)
        lam_hint, lam_kind = peeked if peeked else (None, "ka1")
        auto_index = self._radiation_index_for_lambda(lam_hint, lam_kind) if lam_hint else None

        if auto_index is not None:
            batch_rad_index, batch_lam = auto_index, lam_hint
            self.statusBar().showMessage(
                f"Radiation read from the file header: "
                f"{self.combo_rad.itemText(auto_index)}", 8000)
        else:
            # Otherwise ask, as before. This is confirmed for every batch and
            # not just the first load into an empty workspace: different
            # loaded files can genuinely have been measured with different
            # radiation (e.g. a Cu dataset and a Mo dataset worked on side by
            # side), and each newly loaded batch remembers its own choice on
            # ds["lambda"]/ds["rad_index"] below rather than sharing one
            # workspace-wide value. Seeded with the current Tab 1 values, so
            # the common case of "same radiation as before" is just hitting OK.
            dialog = RadiationDialog()
            dialog.combo_rad.setCurrentIndex(self.combo_rad.currentIndex())
            dialog.spin_lambda.setValue(self.spin_lambda.value())
            # A header wavelength that matches no listed source still seeds
            # the custom-lambda box, so it only has to be confirmed.
            if lam_hint:
                dialog.spin_lambda.setValue(lam_hint)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            batch_rad_index, batch_lam = dialog.get_values()

        self.combo_rad.blockSignals(True)
        self.spin_lambda.blockSignals(True)
        self.combo_rad.setCurrentIndex(batch_rad_index)
        self.spin_lambda.setValue(batch_lam)
        self.combo_rad.blockSignals(False)
        self.spin_lambda.blockSignals(False)

        # The Kalpha2/Kalpha1 ratio follows the instrument, not the file
        # extension: both STOE and Bruker write ".raw". A STOE beam is
        # normally monochromated, leaving no Kalpha2 to strip, while a Bruker
        # laboratory instrument normally has both components present.
        magics, raw1_ratio = [], None
        for f in sorted_files:
            try:
                with open(f, 'rb') as fh:
                    head = fh.read(self.RAW1_OFF_KA2_RATIO + 8)
            except OSError:
                continue
            magics.append(head[:8])
            # RAW1.01 records the ratio its instrument works with, so it is
            # read rather than assumed.
            if head.startswith(self.BRUKER_RAW1_MAGIC) and len(head) >= self.RAW1_OFF_KA2_RATIO + 8:
                try:
                    r = struct.unpack_from('<d', head, self.RAW1_OFF_KA2_RATIO)[0]
                except struct.error:
                    r = None
                if r is not None and math.isfinite(r) and 0.0 <= r <= 1.0:
                    raw1_ratio = float(r)
        if any(m.startswith(self.STOE_MAGIC) for m in magics):
            self.spin_ka2_ratio.setValue(0.0)
        elif any(m.startswith(self.BRUKER_RAW4_MAGIC) or m.startswith(self.BRUKER_RAW2_MAGIC)
                 or m.startswith(self.BRUKER_RAW1_MAGIC) for m in magics):
            if auto_index is not None and lam_kind == "ka1":
                raw1_ratio = 0.0    # the header describes a Kalpha1-only beam
            self.spin_ka2_ratio.setValue(raw1_ratio if raw1_ratio is not None else 0.5)

        # Whether anything was already loaded decides whether the
        # peak-detection range may be narrowed afterwards or only widened.
        had_datasets = len(self.datasets) > 0

        # Load each file
        standard_colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']
        for f in sorted_files:
            name = os.path.basename(f)
            try:
                scans = self._read_scans(f)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to load file {name}:\n{e}")
                continue
            for data, meta in scans:
                name = os.path.basename(f)
                if meta.get("n_ranges", 1) > 1:
                    name = f"{name} [{meta['range_index']}]"
                color = standard_colors[len(self.datasets) % len(standard_colors)]
                self.datasets.append({
                    "x": data[:, 0], "y": data[:, 1], "y_orig": np.copy(data[:, 1]), "label": name, "color": color,
                    "peak_x_vals": set(), "bg_anchors": [], "fits": [],
                    "lambda": batch_lam, "rad_index": batch_rad_index,
                })
                # A STOE non-ambient series stores its temperatures in the
                # sibling .natc programme rather than in the scan files, whose
                # names are only sequence numbers. Where that was read, the
                # value is kept on the dataset and shown in the label, so the
                # series axis is right without the user renaming 13 files.
                if meta.get("series_value") is not None:
                    ds_new = self.datasets[-1]
                    ds_new["series_value"] = float(meta["series_value"])
                    ds_new["series_unit"] = meta.get("series_unit") or ""
                    unit_txt = ds_new["series_unit"]
                    ds_new["label"] = f"{name} ({ds_new['series_value']:g}{' ' + unit_txt if unit_txt else ''})"
                    name = ds_new["label"]
                row = self.table.rowCount()
                self.table.insertRow(row)
                chk = QTableWidgetItem()
                chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                chk.setCheckState(Qt.CheckState.Checked)
                self.table.setItem(row, 0, chk)
                item_file = QTableWidgetItem(name)
                item_file.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(row, 1, item_file)
                self.table.setItem(row, 2, QTableWidgetItem(name))
                btn_color = QPushButton("Color")
                btn_color.setStyleSheet(f"background-color: {color}; color: white;")
                btn_color.clicked.connect(self.pick_color_clicked)
                self.table.setCellWidget(row, 3, btn_color)

        try:
            self.table.cellChanged.disconnect()
        except Exception:
            pass
        self.table.cellChanged.connect(self.on_cell_changed)
        self._fit_peak_range_to_data(extend_only=had_datasets)
        self.update_combo_search()
        self._keep_zoom = False
        self.update_plot()

    def _ds_doublet(self, ds):
        """(lam1, lam2, ratio) when this dataset still carries an unstripped
        Kalpha1/Kalpha2 doublet, otherwise None.

        Three conditions, all necessary: the radiation has to be a Kalpha
        weighted average (a monochromated Kalpha1 measurement has no companion
        to model), the Kalpha2/Kalpha1 ratio has to be non-zero, and the pattern
        must not already have been stripped -- the spin box keeps the ratio it
        stripped with, so only the flag set at stripping time can rule that out.
        """
        if ds is None:
            return None
        if ds.get("ka2_stripped"):
            return None
        ratio = float(self.spin_ka2_ratio.value())
        if ratio <= 0.0:
            return None
        rad_txt = self._ds_radiation_text(ds)
        if "weighted avg" not in rad_txt:
            return None
        # Both components from the anode's own pair. The dataset's wavelength
        # is the weighted AVERAGE here, not Kalpha1, and using it as lam1 put
        # the companion a third too close to its parent (Cu: 1.54439/1.54184
        # instead of 1.54439/1.54056).
        anode = next((k for k in self.KALPHA_PAIRS if k in rad_txt), None)
        if anode is None:
            return None
        lam1, lam2 = self.KALPHA_PAIRS[anode]
        return lam1, lam2, ratio

    def _drop_kalpha2_companions(self, positions, heights, lam1, lam2, tol_deg=0.12):
        """Local maxima that are the Kalpha2 companion of a stronger neighbour.

        The companion is a real feature of the data, so the profile finder is
        right to see it; it just must not be counted as a reflection of its own
        when setting up the fit, or the coupled model would place a second
        doublet on top of the companion it already generates.
        """
        pos = np.asarray(positions, dtype=float)
        hts = np.asarray(heights, dtype=float)
        drop = set()
        for i in range(pos.size):
            partner = kalpha2_partner_two_theta(float(pos[i]), lam1, lam2)
            if partner is None:
                continue
            for j in range(pos.size):
                if j == i or float(pos[j]) in drop:
                    continue
                if abs(pos[j] - partner) <= tol_deg and hts[j] < hts[i]:
                    drop.add(float(pos[j]))
        return drop

    def _parse_search_element_filters(self):
        """The Include/Exclude Elements boxes read as boolean composition
        queries, in the same syntax the database-lookup box accepts.

        Those two boxes used to be split on commas alone, so every token had to
        be a bare element symbol. Writing the alternation the other box
        documents -- "Al|Zn|Ca" for a mixture whose phases share no element --
        produced one nonsense token that matched nothing, and the search
        returned zero candidates with nothing to say why. Verified on the
        CPD-1e three-phase standard: "Al|Zn|Ca" returned no candidates at all,
        where it should return corundum, zincite and fluorite.

        Returns (include_groups, exclude_elements), where each include group is
        a list of alternatives that any one of satisfies it. A "-Cl" or "not Cl"
        term in the include box adds to the exclusions, since that is plainly
        what it means.
        """
        inc_text = self.input_include_els.text().strip()
        exc_text = self.input_exclude_els.text().strip()
        groups, excluded = [], []

        parsed = self.parse_element_query(inc_text) if inc_text else None
        if parsed is not None:
            groups, excluded = [list(g) for g in parsed[0]], list(parsed[1])
        elif inc_text:
            # Not a recognisable composition (a single bare symbol, or
            # something that is not an element at all): fall back to the old
            # comma split so nothing that used to work stops working.
            groups = [[x] for x in inc_text.replace(' ', '').split(',') if x]

        parsed_exc = self.parse_element_query(exc_text) if exc_text else None
        if parsed_exc is not None:
            # Everything named in the exclude box is excluded, whichever side of
            # its own operators it sits on.
            for grp in parsed_exc[0]:
                excluded.extend(grp)
            excluded.extend(parsed_exc[1])
        elif exc_text:
            excluded.extend(x for x in exc_text.replace(' ', '').split(',') if x)

        seen = set()
        exc_unique = [e for e in excluded if not (e in seen or seen.add(e))]
        return groups, exc_unique

    def _fetch_cloud_files(self, files):
        """Downloads any cloud-only files among `files` before they are read,
        showing progress. Returns False if the user cancelled.

        Reading a cloud placeholder blocks until the operating system has
        fetched it, and every read below this point happens on the GUI thread,
        so opening a file kept online-only froze the whole window for as long as
        the download took -- long enough for macOS to mark the app as not
        responding, with nothing on screen to say a download was under way.
        Nothing here is faster; it is the same wait, made visible and
        interruptible.
        """
        pending = dataless_cloud_files(files)
        if not pending:
            return True

        dlg = QProgressDialog(
            "Fetching files kept online-only by your cloud storage...",
            "Cancel", 0, len(pending), self)
        dlg.setWindowTitle("Downloading from cloud storage")
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setValue(0)

        state = {'failed': None}
        worker = CloudFileMaterialiser(pending)
        worker.progress.connect(
            lambda i, n, name: (dlg.setValue(i - 1),
                                dlg.setLabelText(f"Downloading {name}\n({i} of {n})")))
        worker.finished_all.connect(lambda f: state.__setitem__('failed', f))
        worker.start()
        while worker.isRunning():
            QApplication.processEvents()
            if dlg.wasCanceled():
                worker.stop()
                break
            worker.wait(50)
        # A read already in flight cannot be interrupted, so give it a moment to
        # return rather than dropping the last Python reference to a running
        # QThread, which aborts the process.
        worker.wait(30000)
        dlg.close()

        if dlg.wasCanceled():
            self._show_status("File loading cancelled while downloading from cloud storage.", 5000)
            return False
        failed = state.get('failed') or []
        if failed:
            QMessageBox.warning(
                self, "Cloud storage",
                "These files could not be downloaded and will be skipped:\n\n"
                + "\n".join(os.path.basename(p) for p in failed[:10]))
        return True

    def _fit_peak_range_to_data(self, extend_only=False):
        """Sets the peak-detection 2theta bounds from the loaded data.

        Peak detection is restricted to these bounds, so anything outside them
        never becomes a peak and therefore never reaches search-match, the
        Williamson-Hall fit or the RIR intensities. The upper bound used to be a
        fixed 100 degrees, which silently discarded the high-angle half of an
        ordinary scan: on the Al2O3/TiO2/NaCl dataset, measured to 131.5
        degrees, a search ran on the 44 peaks below 100 and ignored everything
        above, with nothing on screen indicating a limit had been applied.

        Fitting the bounds to the measured span instead makes them describe the
        data, and keeps them meaningful across wavelengths -- a silver or
        molybdenum scan covers a quite different angular range from a copper
        one, so no single default could suit both.

        With `extend_only` the bounds are widened but never pulled in, which is
        what appending files to an existing workspace should do: a range the
        user narrowed deliberately is left alone, while data outside it still
        cannot go unnoticed.
        """
        spans = [(float(np.min(ds["x"])), float(np.max(ds["x"])))
                 for ds in self.datasets
                 if ds.get("x") is not None and len(ds["x"])]
        if not spans:
            return
        lo = min(s[0] for s in spans)
        hi = max(s[1] for s in spans)
        # Rounded outward, so the bound can never fall just inside the first or
        # last measured point and clip a reflection sitting on it.
        lo = max(0.0, math.floor(lo * 10.0) / 10.0)
        hi = min(180.0, math.ceil(hi * 10.0) / 10.0)
        if extend_only:
            lo = min(lo, self.spin_peak_min.value())
            hi = max(hi, self.spin_peak_max.value())
        if hi <= lo:
            return
        self.spin_peak_min.setValue(lo)
        self.spin_peak_max.setValue(hi)

    def refresh_derived_plots(self):
        """Redraw the in-situ map and the kinetic evolution from the datasets
        as they stand now.

        Both are produced by an explicit action and were previously left as a
        snapshot of the moment they were made, so removing a scan -- the
        return-to-ambient point of a temperature run, say -- left its point
        sitting on the kinetics plot as though it were still in the series.
        They are refreshed here instead, and only when they already hold
        something, so this costs nothing until they are in use.

        The plot panel does not change tab: the refresh follows an edit in
        Tab 1, and jumping the panel away from what the user is looking at
        would be worse than the stale point it fixes.
        """
        if len(self.datasets) < 2:
            return
        # Never redraw while the table and the dataset list disagree.
        # removeRow() emits cellChanged, which lands here in the middle of
        # remove_data(), with the dataset already dropped and its row still
        # present. is_visible() reads visibility from the table by dataset
        # index, so a redraw at that moment reads the wrong row -- or past the
        # end of the list -- and takes the process down without a traceback.
        if self.table.rowCount() != len(self.datasets):
            return
        if getattr(self, "_refreshing_derived", False):
            return
        self._refreshing_derived = True
        self._suppress_plot_tab_switch = True
        try:
            if getattr(self, "figure_insitu", None) is not None and self.figure_insitu.axes:
                try:
                    # A map of long scans takes a second or more to draw. Not
                    # on screen, it waits until it is (_on_plot_tab_changed).
                    if self.plot_tabs.currentIndex() == 2:
                        self.update_insitu_plot()
                    else:
                        self._insitu_stale = True
                except Exception:
                    pass
            if getattr(self, "_last_kinetics_data", None):
                try:
                    self.extract_kinetics()
                except Exception:
                    pass
        finally:
            self._suppress_plot_tab_switch = False
            self._refreshing_derived = False

    def _on_plot_tab_changed(self, index):
        if index == 2 and self._insitu_stale:
            self._redraw_stale_insitu()

    def _redraw_stale_insitu(self):
        """Bring the in-situ map up to date if datasets changed behind it."""
        if self._insitu_stale:
            before = getattr(self, "_suppress_plot_tab_switch", False)
            self._suppress_plot_tab_switch = True
            try:
                self.update_insitu_plot()
            finally:
                self._suppress_plot_tab_switch = before

    def _set_plot_tab(self, index):
        """Switch the plot panel, unless a background refresh is running."""
        if getattr(self, "_suppress_plot_tab_switch", False):
            return
        self.plot_tabs.setCurrentIndex(index)

    def remove_all_data(self):
        """Empty the workspace, after asking."""
        n = len(self.datasets)
        if not n:
            return
        reply = QMessageBox.question(
            self, "Remove All",
            f"Remove {'the dataset' if n == 1 else f'all {n} datasets'} with the peaks, fits and "
            "confirmed phases? The files themselves are not touched.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.clear_all_workspace()

    def remove_data(self):
        """Remove the selected datasets and what belongs to them alone.

        Confirmed phases, their RIR rows and fitted peaks each belong to one
        dataset. This used to go through clear_confirmed(), which with nothing
        selected in the confirmed list discarded the phases of every dataset,
        and with a phase selected there removed that phase instead, whichever
        dataset it was confirmed on; the RIR and Williamson-Hall tables were
        emptied whatever was removed, while the removed dataset's own fits
        stayed in the fit table.
        """
        rows = sorted({i.row() for i in self.table.selectedIndexes()} or {self.table.currentRow()})
        rows = [r for r in rows if 0 <= r < len(self.datasets)]
        if not rows:
            return
        if len(rows) == len(self.datasets):
            self.clear_all_workspace()
            return

        def selected(combo):
            idx = combo.currentIndex()
            return self.datasets[idx] if 0 <= idx < len(self.datasets) else None

        searched, micro = selected(self.combo_search_ds), selected(self.combo_micro_ds)
        removed = [self.datasets[r] for r in rows]
        # Signals off meanwhile: each removed row moves the selection and
        # reports changed cells, and every one of those redrew the plots.
        self.table.blockSignals(True)
        for r in reversed(rows):
            del self.datasets[r]
            self.table.removeRow(r)
        self.table.blockSignals(False)
        # Matched on the id() of the dataset object; dropped here so that a
        # later dataset reusing that id cannot inherit them.
        ids = {id(ds) for ds in removed}
        gone = {p["name"] for p in self.confirmed_phases if p.get("dataset_id") in ids}
        if gone:
            self.confirmed_phases = [p for p in self.confirmed_phases if p["name"] not in gone]
            for r in range(self.list_confirmed.count() - 1, -1, -1):
                it = self.list_confirmed.item(r)
                if (it.data(Qt.ItemDataRole.UserRole) or it.text()) in gone:
                    self.list_confirmed.takeItem(r)
            for r in range(self.table_rir.rowCount() - 1, -1, -1):
                it = self.table_rir.item(r, 0)
                if it is not None and it.data(Qt.ItemDataRole.UserRole) in gone:
                    self.table_rir.removeRow(r)
            self.calculate_rir()
        labels = {ds.get("label") for ds in removed}
        for r in range(self.table_fits.rowCount() - 1, -1, -1):
            it = self.table_fits.item(r, 7)
            if it is not None and it.text() in labels:
                self.table_fits.removeRow(r)
        # The extracted peaks and search results belong to the dataset being
        # searched: gone with it, kept (and it kept selected) otherwise.
        if any(searched is ds for ds in removed):
            self.table_extracted_peaks.setRowCount(0)
            self.table_matches.setRowCount(0)
            self.clear_peak_overlay()
        # Likewise the Williamson-Hall analysis, of the dataset chosen for it.
        if any(micro is ds for ds in removed):
            self.table_micro.setRowCount(0)
            self._wh_report = None
            self.ax_wh.clear()
            self.canvas_wh.draw_idle()
        self.update_combo_search()
        for combo, keep in ((self.combo_search_ds, searched), (self.combo_micro_ds, micro)):
            idx = next((k for k, d in enumerate(self.datasets) if d is keep), None)
            if idx is not None:
                combo.blockSignals(True)
                combo.setCurrentIndex(idx)
                combo.blockSignals(False)
        self.update_plot()
        self.refresh_derived_plots()

    def _refresh_phase_label_color_button(self):
        """Show the chosen fill on the button itself, so the current colour is
        visible without opening the dialog."""
        col = QColor(self.phase_label_bg_color)
        # Dark fills need light text on the swatch to stay readable.
        fg = "#000000" if (col.red() * 299 + col.green() * 587 + col.blue() * 114) / 1000 > 140 else "#FFFFFF"
        self.btn_phase_label_color.setStyleSheet(
            f"background-color: {col.name()}; color: {fg};")

    def pick_phase_label_color(self):
        """Choose the fill drawn behind the confirmed-phase names."""
        color = QColorDialog.getColor(QColor(self.phase_label_bg_color), self,
                                      "Phase Label Background")
        if color.isValid():
            self.phase_label_bg_color = color.name()
            self._refresh_phase_label_color_button()
            self.update_plot_keep_zoom()

    def pick_color_clicked(self):
        """Open color picker dialog for dataset color."""
        btn = self.sender()
        if btn:
            idx = self.table.indexAt(btn.pos())
            if idx.isValid():
                row = idx.row()
                color = QColorDialog.getColor()
                if color.isValid():
                    self.datasets[row]["color"] = color.name()
                    btn.setStyleSheet(f"background-color: {color.name()}; color: white;")
                    self.update_plot_keep_zoom()

    def update_combo_search(self):
        """Update combo boxes with dataset names."""
        self.combo_search_ds.blockSignals(True)
        self.combo_search_ds.clear()
        self.combo_micro_ds.blockSignals(True)
        self.combo_micro_ds.clear()
        for ds in self.datasets:
            label = ds["label"]
            self.combo_search_ds.addItem(label)
            self.combo_micro_ds.addItem(label)
        self.combo_search_ds.blockSignals(False)
        self.combo_micro_ds.blockSignals(False)
        # Rebuilt with its signals blocked, so the banner is told directly:
        # it used to go on saying "no dataset selected" after files were
        # loaded, until the dataset was chosen again by hand.
        self.update_peak_confirmation_banner()

    def _radiation_index_for_lambda(self, lam, kind="ka1"):
        """Index of the Radiation combo entry matching `lam`, or None.

        `kind` decides which family of entries may match, and it is not a
        detail. A STOE header records the characteristic Kalpha1 line of a
        beam that is usually monochromated, so only the pure Kalpha1 entries
        may match it. A Bruker laboratory instrument is normally run without
        a monochromator, so both components reach the detector and its header
        records their weighted average alongside them -- there the average
        entry is the correct one, and picking Kalpha1 instead would bias
        every derived d-spacing in the opposite direction.

        The tolerance is loose enough to absorb the rounding in both the file
        and the combo label, and far tighter than the gap between any two
        tube materials.
        """
        if not lam:
            return None
        want_avg = (kind == "weighted")
        for i in range(self.combo_rad.count()):
            text = self.combo_rad.itemText(i)
            if "(" not in text:
                continue
            is_avg = "weighted avg" in text
            if is_avg != want_avg:
                continue
            if not is_avg and "Kα1" not in text:
                continue
            try:
                lam_item = float(text.split("(")[1].split(" ")[0])
            except (IndexError, ValueError):
                continue
            if abs(lam_item - lam) < 0.002:
                return i
        return None

    @classmethod
    def peek_file_wavelength(cls, files):
        """(wavelength, kind) recorded in the headers of `files`, or None.

        Reads only the header, so it is cheap enough to run before the files
        themselves are loaded -- which is the point: the radiation has to be
        settled before parsing, not after. `kind` is "ka1" for a STOE file
        and "weighted" for a Bruker one, because the two instruments mean
        different things by the wavelength they record (see
        _radiation_index_for_lambda).

        Returns a value only when every file that states a wavelength states
        the same one, of the same kind; a batch mixing radiations, or mixing
        a monochromated instrument with an unmonochromated one, has no single
        answer and must fall back to asking.
        """
        found = []
        for path in files or []:
            try:
                with open(path, 'rb') as fh:
                    head = fh.read(65536)
            except OSError:
                continue
            val = kind = None
            if head.startswith(cls.STOE_MAGIC) and len(head) > cls.STOE_OFF_LAMBDA1 + 4:
                try:
                    val = struct.unpack_from('<f', head, cls.STOE_OFF_LAMBDA1)[0]
                    kind = "ka1"
                except struct.error:
                    val = None
            elif head.startswith(cls.BRUKER_RAW4_MAGIC):
                source = cls._raw4_source(head)
                val = source.get("lambda_avg")
                kind = cls._bruker_radiation_kind(val, source.get("lambda1"))
            elif head.startswith(cls.BRUKER_RAW1_MAGIC) and len(head) > cls.RAW1_OFF_LAMBDA_AVG + 8:
                try:
                    val = struct.unpack_from('<d', head, cls.RAW1_OFF_LAMBDA_AVG)[0]
                    kind = cls._bruker_radiation_kind(
                        val, struct.unpack_from('<d', head, cls.RAW1_OFF_LAMBDA1)[0])
                except struct.error:
                    val = None
            elif head.startswith(cls.BRUKER_RAW2_MAGIC) and len(head) > cls.RAW2_OFF_LAMBDA2 + 4:
                try:
                    l1 = struct.unpack_from('<f', head, cls.RAW2_OFF_LAMBDA1)[0]
                    l2 = struct.unpack_from('<f', head, cls.RAW2_OFF_LAMBDA2)[0]
                    # RAW2 stores the two components but not their average.
                    if all(math.isfinite(v) and 0.3 < v < 3.0 for v in (l1, l2)):
                        val, kind = (2.0 * l1 + l2) / 3.0, "weighted"
                except struct.error:
                    val = None
            if val is None or kind is None:
                continue
            if math.isfinite(val) and 0.3 < val < 3.0:
                found.append((float(val), kind))
        if not found:
            return None
        kinds = {k for _, k in found}
        vals = [v for v, _ in found]
        if len(kinds) > 1 or max(vals) - min(vals) > 1e-4:
            return None
        return vals[0], kinds.pop()

    @staticmethod
    def _measured_x_bounds(ds, x_mode, lam, fallback_lo, fallback_hi):
        """Range actually covered by `ds`, in the current x-axis coordinate.

        Derived from the dataset's own 2theta values rather than from the
        cached current_x_plot, which belongs to the previous draw and would
        be in the previous axis mode for the one frame after the user
        switches between 2theta, d and 1/Q. Falls back to the range spanned
        by all visible datasets when the owning dataset is gone or empty.

        Both endpoints are converted and then sorted, because d and 1/Q run
        in the opposite direction to 2theta -- taking the converted minimum
        as the lower bound would silently invert the interval and reject
        every line.
        """
        try:
            x_raw = np.asarray(ds["x"], dtype=float)
            x_raw = x_raw[x_raw > 0.001]
            if x_raw.size == 0:
                raise ValueError
            lo_2th, hi_2th = float(np.min(x_raw)), float(np.max(x_raw))
        except (TypeError, KeyError, ValueError, IndexError):
            return fallback_lo, fallback_hi
        if "2θ" in x_mode:
            ends = (lo_2th, hi_2th)
        else:
            sines = [math.sin(math.radians(v / 2.0)) for v in (lo_2th, hi_2th)]
            if min(sines) <= 1e-9:
                return fallback_lo, fallback_hi
            if "d" in x_mode:
                ends = tuple(lam / (2.0 * sv) for sv in sines)
            elif "1/Q" in x_mode:
                ends = tuple(lam / (4.0 * math.pi * sv) for sv in sines)
            else:
                return fallback_lo, fallback_hi
        return min(ends), max(ends)

    def _ds_lambda(self, ds):
        """The wavelength to use for this specific dataset's own physics
        (d-spacing/2theta conversion, Ka2 handling, RIR, TOPAS export,
        search-match, microstructure). Each dataset remembers the radiation
        selected for it at load time (see process_loaded_files), since
        different loaded files can genuinely have been measured with
        different radiation -- falls back to whatever the Tab 1 controls
        currently show for any dataset loaded before this existed."""
        return ds.get("lambda", self.spin_lambda.value()) if ds else self.spin_lambda.value()

    def _ds_radiation_text(self, ds):
        """The Radiation combo box label for this dataset's own recorded
        choice (e.g. deciding which Kalpha1/Kalpha2 pair or weighted-average
        applies for Ka2 handling, or which named source a TOPAS export
        should assume) -- same fallback rationale as _ds_lambda."""
        if not ds or "rad_index" not in ds:
            return self.combo_rad.currentText()
        idx = ds["rad_index"]
        return self.combo_rad.itemText(idx) if 0 <= idx < self.combo_rad.count() else self.combo_rad.currentText()

    # STOE / WinXPOW binary powder data ("RAW_1.0x", internally "Powdat").
    # Layout established by decoding real instrument files against the same
    # measurements exported as ASCII by WinXPOW: the counts recovered from
    # the binary matched the exported values exactly, point for point, for
    # every file checked, and the same offsets held across scans of different
    # length and range.
    STOE_MAGIC = b"RAW_1."
    STOE_OFF_LAMBDA1 = 0x142      # float32, Kalpha1 in angstroms
    STOE_OFF_LAMBDA2 = 0x146      # float32, Kalpha2
    STOE_OFF_NPOINTS = 0x822      # uint32
    STOE_OFF_START = 0x82C        # float32, first 2theta
    STOE_OFF_END = 0x834          # float32, last 2theta
    STOE_OFF_STEP = 0x83C         # float32, 2theta increment
    STOE_OFF_DATA = 0xA00         # uint32 counts, one per point
    STOE_OFF_DATE = 0x10          # NUL-terminated text
    STOE_OFF_TITLE = 0x21         # NUL-terminated text

    # Bruker DIFFRAC .raw. Two generations are in circulation and both are
    # called .raw, so the magic decides which. Offsets below were established
    # by decoding real instrument files and checking the result end to end:
    # the RAW2 layout gives 2theta 10-160 in 6001 steps of 0.025 for a PbSO4
    # standard whose reflections then fall on the calculated anglesite pattern
    # from COD line for line, and the RAW4 layout reproduces the same start,
    # step and point count across six files from two different measurement
    # programmes.
    BRUKER_RAW2_MAGIC = b"RAW2"
    BRUKER_RAW4_MAGIC = b"RAW4.00"
    # RAW1.01 is older than either, written by DIFFRAC-AT: a 712-byte file
    # header, then one range header per scan whose own length is its first
    # field, then float32 counts. Decoded from an instrument file of 2003
    # (d5_05005-2.raw): header length 304 and 4001 steps from 10 degrees in
    # 0.02, which accounts for the file to the byte (712 + 304 + 4001 x 4 =
    # 17020), and the wavelengths in the file header read 1.5418, 1.54056,
    # 1.54439 and 1.39222 -- the Cu average, Kalpha1, Kalpha2 and Kbeta.
    BRUKER_RAW1_MAGIC = b"RAW1.01"
    RAW1_FILE_HEADER = 712
    RAW1_OFF_RANGE_COUNT = 0x0C   # uint32
    RAW1_OFF_LAMBDA_AVG = 0x0268  # float64
    RAW1_OFF_LAMBDA1 = 0x0270     # float64
    RAW1_OFF_LAMBDA2 = 0x0278     # float64
    RAW1_OFF_KA2_RATIO = 0x0288   # float64, Kalpha2/Kalpha1
    RAW1_REL_STEPS = 4            # uint32, within the range header
    RAW1_REL_START_2TH = 16       # float64
    RAW1_REL_STEP = 176           # float64
    # RAW2: a 256-byte file header, then a range header whose own length is
    # its first field, then float32 counts.
    RAW2_OFF_LAMBDA1 = 0x00BE    # float32
    RAW2_OFF_LAMBDA2 = 0x00C2    # float32
    RAW2_OFF_RANGE = 0x0100      # uint16 header length, uint16 point count
    RAW2_OFF_STEP = 0x010C       # float32
    RAW2_OFF_START = 0x0110      # float32, 2theta (0x0114 holds theta, half of it)
    # RAW4: a 61-byte file header, then a chain of records, each opening with
    # its type and its own length (uint32 both). Type 30 describes the X-ray
    # source; types 0 and 160 open a measured range: a 160-byte range header,
    # its supplementary records, then the data, after which the chain goes on
    # with the next range. Checked on 45 instrument files written by five
    # different Bruker programs between 2005 and 2023: following the chain
    # accounts for every one of them to the last byte.
    RAW4_FILE_HEADER = 61
    RAW4_SOURCE_RECORD = 30
    RAW4_RANGE_RECORDS = (0, 160)
    RAW4_SRC_LAMBDA_AVG = 72     # float64, within the source record
    RAW4_SRC_LAMBDA1 = 80        # float64
    RAW4_SRC_LAMBDA2 = 88        # float64
    RAW4_RANGE_HEADER = 160
    RAW4_REL_START = 72          # float64, within the range header
    RAW4_REL_STEP = 80           # float64
    RAW4_REL_COUNT = 88          # uint32, points measured
    RAW4_REL_DATUM = 136         # uint32, bytes per point
    RAW4_REL_SUPP = 140          # uint32, length of the supplementary records
    # RAW1.01 range header, beyond the fields above.
    RAW1_REL_TEMPERATURE = 212   # float32, K
    RAW1_REL_SUPP = 256          # uint32, length of the supplementary headers

    @classmethod
    def _raw4_source(cls, b):
        """{lambda_avg, lambda1, lambda2} from a RAW4 source record.

        The record sits wherever the variable-length ones before it leave it,
        so it has to be reached through the chain."""
        pos, out = cls.RAW4_FILE_HEADER, {}
        while pos + 8 <= len(b):
            rec_type, rec_len = struct.unpack_from('<II', b, pos)
            if rec_type in cls.RAW4_RANGE_RECORDS or rec_len < 8:
                break
            if rec_type == cls.RAW4_SOURCE_RECORD:
                for key, o in (("lambda_avg", cls.RAW4_SRC_LAMBDA_AVG),
                               ("lambda1", cls.RAW4_SRC_LAMBDA1),
                               ("lambda2", cls.RAW4_SRC_LAMBDA2)):
                    if pos + o + 8 <= len(b):
                        v = struct.unpack_from('<d', b, pos + o)[0]
                        if math.isfinite(v) and 0.3 < v < 3.0:
                            out[key] = float(v)
                break
            pos += rec_len
        return out

    @classmethod
    def _bruker_ranges_raw1(cls, b):
        """[(start, step, counts, temperature or None), ...] of a RAW1.01 file."""
        n_ranges = struct.unpack_from('<I', b, cls.RAW1_OFF_RANGE_COUNT)[0]
        pos, out = cls.RAW1_FILE_HEADER, []
        while pos + 260 <= len(b) and len(out) < max(n_ranges, 1):
            hdr_len, count = struct.unpack_from('<II', b, pos)
            start = struct.unpack_from('<d', b, pos + cls.RAW1_REL_START_2TH)[0]
            step = struct.unpack_from('<d', b, pos + cls.RAW1_REL_STEP)[0]
            supp = struct.unpack_from('<I', b, pos + cls.RAW1_REL_SUPP)[0]
            off = pos + hdr_len + supp
            if (not 0 < count <= 10_000_000 or not (-180.0 <= start < 180.0)
                    or not (1e-5 < step < 10.0) or off + 4 * count > len(b)):
                break
            temp = struct.unpack_from('<f', b, pos + cls.RAW1_REL_TEMPERATURE)[0]
            temp = float(temp) if math.isfinite(temp) and 1.0 < temp < 4000.0 else None
            out.append((float(start), float(step),
                        np.frombuffer(b, dtype='<f4', count=count, offset=off).astype(float), temp))
            pos = off + 4 * count
        return out

    @classmethod
    def _bruker_ranges_raw2(cls, b):
        """The same for a RAW2 file."""
        n_ranges = struct.unpack_from('<H', b, 4)[0]
        pos, out = cls.RAW2_OFF_RANGE, []
        while pos + 48 <= len(b) and len(out) < max(n_ranges, 1):
            hdr_len, count = struct.unpack_from('<HH', b, pos)
            step = struct.unpack_from('<f', b, pos + cls.RAW2_OFF_STEP - cls.RAW2_OFF_RANGE)[0]
            start = struct.unpack_from('<f', b, pos + cls.RAW2_OFF_START - cls.RAW2_OFF_RANGE)[0]
            off = pos + hdr_len
            if count <= 0 or not (0 < step < 10) or off + 4 * count > len(b):
                break
            out.append((float(start), float(step),
                        np.frombuffer(b, dtype='<f4', count=count, offset=off).astype(float), None))
            pos = off + 4 * count
        return out

    @classmethod
    def _bruker_ranges_raw4(cls, b):
        """The same for a RAW4 file, by following its chain of records.

        The data used to be found by trying every offset up to 8192 bytes,
        which failed on files whose supplementary records alone are longer
        than that (10769 bytes in those written by the current converter), and
        read a file storing two values per point -- the counts and an
        auxiliary one -- as twice as many points, every other one zero."""
        pos, out = cls.RAW4_FILE_HEADER, []
        while pos + 8 <= len(b):
            rec_type, rec_len = struct.unpack_from('<II', b, pos)
            if rec_type not in cls.RAW4_RANGE_RECORDS:
                if rec_len < 8:
                    break
                pos += rec_len
                continue
            if pos + cls.RAW4_RANGE_HEADER > len(b):
                break
            start = struct.unpack_from('<d', b, pos + cls.RAW4_REL_START)[0]
            step = struct.unpack_from('<d', b, pos + cls.RAW4_REL_STEP)[0]
            count = struct.unpack_from('<I', b, pos + cls.RAW4_REL_COUNT)[0]
            datum, supp = struct.unpack_from('<II', b, pos + cls.RAW4_REL_DATUM)
            off = pos + cls.RAW4_RANGE_HEADER + supp
            if datum < 4 or datum % 4 or datum > 1024 or not (math.isfinite(start) and math.isfinite(step)):
                break
            # A scan stopped early may hold fewer points than it announces.
            count = min(count, max(0, (len(b) - off) // datum))
            if count > 0 and 1e-5 < step < 10.0 and -180.0 <= start < 180.0:
                values = np.frombuffer(b, dtype='<f4', count=count * (datum // 4), offset=off)
                out.append((float(start), float(step),
                            values.reshape(count, datum // 4)[:, 0].astype(float), None))
            pos = off + count * datum
        return out

    @classmethod
    def read_bruker_ranges(cls, filepath):
        """Every range of a Bruker DIFFRAC .raw file (RAW1.01, RAW2 or
        RAW4.00), as a list of (two-column array, meta)."""
        with open(filepath, 'rb') as fh:
            b = fh.read()
        common = {"series_value": None, "series_unit": None}

        if b.startswith(cls.BRUKER_RAW1_MAGIC):
            label = "Bruker RAW1.01"
            if len(b) < cls.RAW1_FILE_HEADER + 32:
                raise ValueError("Bruker RAW1.01 file: truncated header.")
            ranges = cls._bruker_ranges_raw1(b)
            for key, o in (("lambda_avg", cls.RAW1_OFF_LAMBDA_AVG),
                           ("lambda1", cls.RAW1_OFF_LAMBDA1),
                           ("lambda2", cls.RAW1_OFF_LAMBDA2)):
                v = struct.unpack_from('<d', b, o)[0]
                if math.isfinite(v) and 0.3 < v < 3.0:
                    common[key] = float(v)
            r = struct.unpack_from('<d', b, cls.RAW1_OFF_KA2_RATIO)[0]
            if math.isfinite(r) and 0.0 <= r <= 1.0:
                common["ka2_ratio"] = float(r)
            common["date"] = b[0x10:0x1A].split(b'\x00')[0].decode('latin-1', 'replace').strip()
        elif b.startswith(cls.BRUKER_RAW4_MAGIC):
            label = "Bruker RAW4.00"
            ranges = cls._bruker_ranges_raw4(b)
            common.update(cls._raw4_source(b))
            common["date"] = b[0x0C:0x16].split(b'\x00')[0].decode('latin-1', 'replace').strip()
        elif b.startswith(cls.BRUKER_RAW2_MAGIC):
            label = "Bruker RAW2"
            ranges = cls._bruker_ranges_raw2(b)
            for key, o in (("lambda1", cls.RAW2_OFF_LAMBDA1),
                           ("lambda2", cls.RAW2_OFF_LAMBDA2)):
                v = struct.unpack_from('<f', b, o)[0]
                if math.isfinite(v) and 0.3 < v < 3.0:
                    common[key] = float(v)
        else:
            raise ValueError("Not a recognised Bruker .raw file.")
        if not ranges:
            raise ValueError(f"{label} file: no readable scan was found in it.")

        # A Bruker laboratory diffractometer is normally run without a
        # monochromator, so both Kalpha1 and Kalpha2 reach the detector and
        # the header records the weighted average alongside them. The
        # radiation to select is therefore the weighted average, not Kalpha1
        # -- the opposite of a STOE file, whose Kalpha2 field is a template
        # value and whose beam is usually monochromated. An "average" equal to
        # Kalpha1 is how the header of a monochromated instrument reads.
        common["radiation_kind"] = cls._bruker_radiation_kind(
            common.get("lambda_avg"), common.get("lambda1"))
        if common.get("lambda_avg"):
            common["lambda_hint"] = common["lambda_avg"]
        elif common.get("lambda1") and common.get("lambda2"):
            common["lambda_hint"] = (2.0 * common["lambda1"] + common["lambda2"]) / 3.0
        else:
            common["lambda_hint"] = common.get("lambda1")

        # The sample temperature is only worth carrying as the series variable
        # when it varies: a fixed value says nothing about the axis.
        temps = [t for _, _, _, t in ranges]
        varying = (len(ranges) > 1 and all(t is not None for t in temps)
                   and max(temps) - min(temps) > 0.5)
        out = []
        for k, (start, step, counts, temp) in enumerate(ranges):
            two_theta = start + np.arange(counts.size, dtype=float) * step
            meta = dict(common)
            meta.update({"format": label, "start": start, "end": float(two_theta[-1]),
                         "step": step, "n_points": int(counts.size),
                         "range_index": k + 1, "n_ranges": len(ranges)})
            if varying:
                meta["series_value"], meta["series_unit"] = temp, "K"
            out.append((np.column_stack((two_theta, counts)), meta))
        return out

    @staticmethod
    def _bruker_radiation_kind(lam_avg, lam1):
        """"ka1" when a Bruker header describes a Kalpha1-only beam."""
        return "ka1" if lam_avg and lam1 and abs(lam_avg - lam1) < 1e-4 else "weighted"

    @classmethod
    def read_bruker_raw(cls, filepath):
        """The first range of a Bruker .raw file, as (array, meta)."""
        return cls.read_bruker_ranges(filepath)[0]

    @staticmethod
    def parse_range_selection(text, n):
        """"1-20, 25, 1-871:10" -> sorted 0-based indices, or None if the text
        is not such a list or names nothing between 1 and n."""
        picked = set()
        for part in re.split(r"[,;\s]+", str(text or "").strip()):
            if not part:
                continue
            if part.lower() == "all":
                picked.update(range(n))
                continue
            m = re.fullmatch(r"(\d+)(?:-(\d+))?(?::(\d+))?", part)
            if not m:
                return None
            lo = int(m.group(1))
            hi = int(m.group(2)) if m.group(2) else lo
            picked.update(k - 1 for k in range(lo, min(hi, n) + 1, max(1, int(m.group(3) or 1))))
        picked = sorted(k for k in picked if 0 <= k < n)
        return picked or None

    # Ranges offered by default. A long parametric run can hold hundreds, and
    # that many curves are neither legible nor quick to draw.
    MAX_DEFAULT_RANGES = 50

    def _choose_ranges(self, name, ranges):
        """Which ranges of a multi-range file to load; None if cancelled."""
        n = len(ranges)
        first, last = ranges[0][1], ranges[-1][1]
        default = "all" if n <= self.MAX_DEFAULT_RANGES else f"1-{n}:{math.ceil(n / self.MAX_DEFAULT_RANGES)}"
        detail = (f"range 1: {first['start']:.2f}–{first['end']:.2f}° 2θ, {first['n_points']} points; "
                  f"range {n}: {last['start']:.2f}–{last['end']:.2f}° 2θ, {last['n_points']} points")
        if first.get("series_value") is not None:
            detail += f"; {first['series_value']:g} K to {last['series_value']:g} K"
        text = default
        while True:
            text, ok = QInputDialog.getText(
                self, "File With Several Ranges",
                f"{name} holds {n} scan ranges.\n({detail})\n\n"
                "Which ones should be loaded, each as its own dataset?\n"
                "Examples:  all      1      1-20      1-20, 35      1-100:5 (every fifth)",
                text=text)
            if not ok:
                return None
            picked = self.parse_range_selection(text, n)
            if picked is not None:
                return picked
            QMessageBox.information(self, "Ranges", f"\"{text}\" does not name any range between 1 and {n}.")

    @staticmethod
    def read_stoe_natc_program(natc_path):
        """Read the temperature programme STOE's NATC controller writes.

        A STOE non-ambient run stores its scans as sequentially numbered
        files (`name.001`, `name.002`, ...) that carry no temperature of
        their own; the programme lives beside them in `name.natc`, an XML
        file against STOE's published natc.xsd schema. Each <step> is either
        a ramp or a hold and records whether a pattern was collected there
        (<btMeasure>) and the temperature it ran at (<fFinalTemp>), so the
        n-th measured step is the temperature of the n-th numbered file.

        Returns (values, unit), values ordered by measurement, or (None, None).
        """
        try:
            root = ET.parse(natc_path).getroot()
        except Exception:
            return None, None
        program = root.find("program")
        if program is None:
            return None, None
        unit = (program.get("unit") or "").strip().lower()
        unit = {"kelvin": "K", "celsius": "C"}.get(unit, unit.upper()[:1] or None)
        values = []
        for step in program.findall("step"):
            if (step.findtext("btMeasure") or "0").strip() != "1":
                continue
            try:
                values.append(float(step.findtext("fFinalTemp")))
            except (TypeError, ValueError):
                return None, None
        return (values, unit) if values else (None, None)

    @classmethod
    def stoe_series_temperature(cls, filepath):
        """Temperature for one scan of a STOE non-ambient series, read from
        the sibling .natc programme. Returns (value, unit) or (None, None)."""
        base, ext = os.path.splitext(filepath)
        digits = ext.lstrip('.')
        if not digits.isdigit():
            return None, None
        natc = base + ".natc"
        if not os.path.exists(natc):
            return None, None
        values, unit = cls.read_stoe_natc_program(natc)
        if not values:
            return None, None
        idx = int(digits) - 1          # .001 is the first measured step
        if 0 <= idx < len(values):
            return values[idx], unit
        return None, None

    @classmethod
    def read_stoe_raw(cls, filepath):
        """Read a STOE/WinXPOW .raw file.

        Returns (data, meta) with data an (N, 2) array of 2theta and counts,
        or raises ValueError if the file is not in this format.
        """
        with open(filepath, 'rb') as fh:
            b = fh.read()
        if not b.startswith(cls.STOE_MAGIC):
            raise ValueError("not a STOE RAW file")
        if len(b) < cls.STOE_OFF_DATA + 4:
            raise ValueError("STOE RAW file is truncated")

        n_points = struct.unpack_from('<I', b, cls.STOE_OFF_NPOINTS)[0]
        start = struct.unpack_from('<f', b, cls.STOE_OFF_START)[0]
        step = struct.unpack_from('<f', b, cls.STOE_OFF_STEP)[0]
        end = struct.unpack_from('<f', b, cls.STOE_OFF_END)[0]

        if not (0 < n_points <= 2_000_000):
            raise ValueError(f"implausible point count in STOE RAW file ({n_points})")
        if not (math.isfinite(start) and math.isfinite(step)) or step <= 0:
            raise ValueError("missing or invalid angular step in STOE RAW file")
        available = (len(b) - cls.STOE_OFF_DATA) // 4
        if available < n_points:
            raise ValueError(
                f"STOE RAW file declares {n_points} points but holds only {available}"
            )

        counts = np.frombuffer(b, dtype='<u4', count=n_points,
                               offset=cls.STOE_OFF_DATA).astype(float)
        two_theta = start + np.arange(n_points, dtype=float) * step

        def _text(offset, limit=64):
            raw = b[offset:offset + limit]
            cut = raw.find(b'\x00')
            if cut >= 0:
                raw = raw[:cut]
            return raw.decode('latin-1', errors='replace').strip()

        series_value, series_unit = cls.stoe_series_temperature(filepath)
        meta = {
            "series_value": series_value,
            "series_unit": series_unit,
            "title": _text(cls.STOE_OFF_TITLE),
            "date": _text(cls.STOE_OFF_DATE, 24),
            "start": float(start),
            "end": float(end),
            "step": float(step),
            "n_points": int(n_points),
        }
        for key, off in (("lambda1", cls.STOE_OFF_LAMBDA1), ("lambda2", cls.STOE_OFF_LAMBDA2)):
            val = struct.unpack_from('<f', b, off)[0]
            if math.isfinite(val) and 0.3 < val < 3.0:
                meta[key] = float(val)
        return np.column_stack((two_theta, counts)), meta

    @staticmethod
    def _split_data_line(line):
        """Split one data line into numeric fields, whatever the locale.

        Whitespace alone is not enough: comma- and semicolon-separated
        exports are common, and in locales that write 10,5 for 10.5 -- which
        is most of continental Europe and South America -- a file straight
        out of the instrument or Excel was rejected outright as "format not
        recognized".

        The comma is ambiguous, so it is resolved per line: a line carrying
        both '.' and ',' uses the comma as a separator (10.0,100), and a line
        whose fields already separate on whitespace or semicolons treats the
        comma as a decimal mark (10,0 100).
        """
        s = line.strip()
        if not s or s[0] in "#;!'\"" and not re.match(r'^[;\s]*[-+0-9]', s):
            return []
        if ';' in s:
            fields = s.split(';')
            decimal_comma = '.' not in s
        elif ',' in s:
            if '.' in s or len(s.split()) < 2:
                fields, decimal_comma = s.split(','), False
            else:
                fields, decimal_comma = s.split(), True
        else:
            fields, decimal_comma = s.split(), False

        out = []
        for f in fields:
            f = f.strip()
            if not f:
                continue
            if decimal_comma:
                f = f.replace(',', '.')
            try:
                out.append(float(f))
            except ValueError:
                return []
        return out

    def _read_scans(self, filepath):
        """[(array, meta), ...] for one file: one scan for every format but a
        Bruker .raw holding several ranges, where the user says which."""
        try:
            with open(filepath, 'rb') as fh:
                magic = fh.read(8)
        except OSError:
            magic = b""
        if magic.startswith((self.BRUKER_RAW1_MAGIC, self.BRUKER_RAW2_MAGIC, self.BRUKER_RAW4_MAGIC)):
            ranges = self.read_bruker_ranges(filepath)
            if len(ranges) > 1:
                picked = self._choose_ranges(os.path.basename(filepath), ranges)
                ranges = [ranges[k] for k in picked] if picked else []
            return ranges
        data = self.robust_text_parser(filepath)
        return [(data, getattr(self, "_last_file_meta", None) or {})]

    def robust_text_parser(self, filepath):
        """Load one diffraction file, whatever format it is in."""
        # Binary instrument formats first: they are identified by their own
        # magic bytes, so this can never misread a text file.
        try:
            with open(filepath, 'rb') as fh:
                magic = fh.read(8)
        except Exception:
            magic = b""
        if magic.startswith(self.STOE_MAGIC):
            data, meta = self.read_stoe_raw(filepath)
            meta.setdefault("radiation_kind", "ka1")
            meta.setdefault("lambda_hint", meta.get("lambda1"))
            self._last_file_meta = meta
            return data
        if (magic.startswith(self.BRUKER_RAW4_MAGIC) or magic.startswith(self.BRUKER_RAW2_MAGIC)
                or magic.startswith(self.BRUKER_RAW1_MAGIC)):
            data, meta = self.read_bruker_raw(filepath)
            self._last_file_meta = meta
            return data
        self._last_file_meta = None

        try:
            data = np.loadtxt(filepath)
            data = np.atleast_2d(data)
            if data.shape[1] >= 2:
                return data
        except Exception:
            pass

        rows = []
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                vals = self._split_data_line(line)
                if len(vals) >= 2:
                    rows.append(vals[:2])
        if rows:
            return np.asarray(rows, dtype=float)
        raise ValueError(
            "Data format not recognized. Expected two columns of numbers "
            "(2theta and intensity), separated by spaces, tabs, commas or "
            "semicolons. Header and comment lines are ignored."
        )

    # ============================================================
    # Signal Processing Methods
    # ============================================================

    def apply_smoothing(self):
        """Apply Savitzky-Golay smoothing to visible datasets."""
        if not self.datasets:
            return
        window = self.spin_sg_w.value()
        poly = self.spin_sg_p.value()
        if window % 2 == 0:
            QMessageBox.warning(self, "Parameter Error", "Window size must be an odd number.")
            return
        if poly >= window:
            QMessageBox.warning(self, "Parameter Error", "Polynomial order must be < window size.")
            return
        try:
            for i, ds in enumerate(self.datasets):
                if not self.is_visible(i):
                    continue
                if len(ds["y"]) > window:
                    # A smooth removes the point-to-point scatter the noise
                    # estimate is read from, and leaves non-integer values that
                    # no longer pass for counts: peak detection would then take
                    # the noise to be a fifth of what it is (0.16-0.29 of the
                    # counting noise on the tutorial patterns) and accept
                    # scatter as peaks. The scale of the data as they were
                    # before the first smoothing is kept for it.
                    ds.setdefault("noise_c_unsmoothed", self.noise_scale(ds["y"]))
                    ds["y"] = savgol_filter(ds["y"].flatten(), window_length=window, polyorder=poly)
            self.update_plot_keep_zoom()
        except Exception as e:
            QMessageBox.critical(self, "Smoothing Error", f"Failed:\n{e}")

    def apply_ka2_stripping(self):
        """Apply Kα2 stripping using Rachinger method."""
        if not self.datasets:
            return
        try:
            ratio = self.spin_ka2_ratio.value()
            if ratio == 0.0:
                return
            skipped = 0
            already = 0
            for i, ds in enumerate(self.datasets):
                if not self.is_visible(i):
                    continue
                if ds.get("ka2_stripped"):
                    # A second pass would subtract a Kalpha2 that is no
                    # longer there, carving a dip beside every reflection.
                    already += 1
                    continue
                rad_txt = self._ds_radiation_text(ds)
                anode = next((k for k in self.KALPHA_PAIRS if k in rad_txt), None)
                if anode is None:
                    skipped += 1
                    continue
                # The anode's Kalpha1, not the dataset's wavelength: for the
                # "weighted avg" radiations that is the Kalpha average, and
                # stripping with it as lam1 misplaced the Kalpha2 it removes
                # by a third of the doublet separation.
                lam1, lam2 = self.KALPHA_PAIRS[anode]
                x_arr, y_arr = ds["x"].flatten(), ds["y"].flatten()
                y_pure = _rachinger_vectorized(x_arr, y_arr, lam1, lam2, ratio)
                # Recorded on the dataset, not inferred from the Kalpha2/Kalpha1
                # spin box: that box keeps its value after stripping (it is the
                # ratio the stripping used), so anything asking "does this
                # pattern still contain a doublet" has no other way to tell.
                # The peak fitting in the microstructure tab needs exactly that.
                ds["ka2_stripped"] = True
                # What is left is a Kalpha1 pattern, so its d-spacings follow
                # from Kalpha1. Kept on the weighted average, every d-spacing,
                # search-match position and cell derived from the stripped
                # pattern carried the average's 0.083% offset (Cu). The
                # previous choice is remembered for Restore Original Data.
                if "weighted avg" in rad_txt:
                    ds["pre_strip_radiation"] = (ds.get("rad_index"), ds.get("lambda"))
                    ka1_index = self._radiation_index_for_lambda(lam1, "ka1")
                    ds["lambda"] = lam1
                    if ka1_index is not None:
                        ds["rad_index"] = ka1_index
                # ds["y_orig"] is the pristine as-loaded curve that
                # restore_original_data() undoes everything back to --
                # overwriting it with the stripped result (as this used to
                # do) silently broke "Restore Original Data" for any dataset
                # that had gone through Kα2 stripping.
                ds["y"] = y_pure
            if skipped:
                QMessageBox.warning(
                    self, "Not Supported",
                    f"Kα2 stripping requires a standard Cu/Mo/Co/Ag radiation; skipped {skipped} "
                    f"visible dataset(s) using a different or user-defined radiation."
                )
            if already:
                self._show_status(
                    f"{already} dataset(s) already Kα2-stripped were left as they are "
                    f"(Restore Original Data undoes a stripping).", 8000)
            # The Tab 1 radiation controls mirror the selected dataset, which
            # may just have moved from the Kalpha average to Kalpha1.
            self._on_file_table_selection_changed()
            self.update_plot_keep_zoom()
        except Exception as e:
            QMessageBox.critical(self, "Stripping Error", f"Failed:\n{e}")

    def apply_zero_shift(self):
        """Correct a diffractometer zero-point (or sample displacement) error
        by shifting the 2θ axis of visible datasets by a fixed amount."""
        if not self.datasets:
            return
        shift = self.spin_zero_shift.value()
        if shift == 0.0:
            return
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            if "x_orig" not in ds:
                ds["x_orig"] = np.copy(ds["x"])
            ds["x"] = ds["x"] - shift
            if "bg_anchors" in ds:
                ds["bg_anchors"] = [(x - shift, y) for x, y in ds["bg_anchors"]]
            # Kept so that Restore Original Data can move the peaks and fits
            # back with the data; they are not recomputed from it.
            ds["zero_shift"] = ds.get("zero_shift", 0.0) + shift
            self._shift_peaks_and_fits(ds, -shift)
            if "current_bg_line" in ds:
                del ds["current_bg_line"]
        self.recalc_scherrer()
        self.update_plot_keep_zoom()

    def _shift_peaks_and_fits(self, ds, delta):
        """Move a dataset's marked peaks and fitted profiles by `delta` in 2θ,
        and the positions the fit table shows for them with them.

        The table's position column is also the key its rows are found by
        (see recalc_scherrer and the fit-deletion paths), so a fit moved
        without its row could no longer be updated or deleted from the plot.
        """
        if "peak_x_vals" in ds:
            ds["peak_x_vals"] = set(x + delta for x in ds["peak_x_vals"])
        moved = {}
        for f in ds.get("fits", []):
            old = f"{f['x0']:.4f}"
            f["x0"] = f["x0"] + delta
            moved[old] = f"{f['x0']:.4f}"
        if not moved:
            return
        for r in range(self.table_fits.rowCount()):
            it_x0, it_ds = self.table_fits.item(r, 0), self.table_fits.item(r, 7)
            if it_x0 is not None and it_ds is not None and it_ds.text() == ds.get("label"):
                new = moved.get(it_x0.text())
                if new is not None:
                    it_x0.setText(new)

    def apply_crop(self):
        """Crop data to specified 2θ range."""
        if not self.datasets:
            return
        c_min, c_max = self.spin_crop_min.value(), self.spin_crop_max.value()
        if c_min >= c_max:
            QMessageBox.warning(self, "Invalid Range", "Min must be less than Max.")
            return
        for ds in self.datasets:
            if "x_orig" not in ds:
                ds["x_orig"] = np.copy(ds["x"])
            mask = (ds["x"] >= c_min) & (ds["x"] <= c_max)
            if not np.any(mask):
                continue
            ds["x"], ds["y"] = ds["x"][mask], ds["y"][mask]
            if "bg_anchors" in ds:
                ds["bg_anchors"] = [pt for pt in ds["bg_anchors"] if c_min <= pt[0] <= c_max]
            if "peak_x_vals" in ds:
                ds["peak_x_vals"] = set(pt for pt in ds["peak_x_vals"] if c_min <= pt <= c_max)
            if "fits" in ds:
                ds["fits"] = [f for f in ds["fits"] if c_min <= f["x0"] <= c_max]
            if "current_bg_line" in ds:
                del ds["current_bg_line"]
        self.table_fits.setRowCount(0)
        self.update_plot()

    def toggle_bg_view(self):
        """Toggle background subtraction view."""
        self._keep_zoom = False
        self.update_plot()
        self.toolbar.update()

    def restore_original_data(self):
        """Restore original raw data (undo all processing)."""
        if not self.datasets:
            return
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            if "y_orig" in ds:
                ds["y"] = np.copy(ds["y_orig"])
            if "x_orig" in ds:
                ds["x"] = np.copy(ds["x_orig"])
            # The peaks and fits were moved with a zero shift that has just
            # been undone; they go back with the data, or they would sit off
            # the reflections they were placed on by the size of the shift.
            zero_shift = ds.pop("zero_shift", 0.0)
            if zero_shift:
                self._shift_peaks_and_fits(ds, zero_shift)
            # The doublet is back with the raw counts, and with it the
            # radiation the data were loaded with (see apply_ka2_stripping).
            ds.pop("ka2_stripped", None)
            ds.pop("noise_c_unsmoothed", None)
            pre_strip = ds.pop("pre_strip_radiation", None)
            if pre_strip is not None:
                rad_index, lam = pre_strip
                if rad_index is not None:
                    ds["rad_index"] = rad_index
                if lam is not None:
                    ds["lambda"] = lam
            if "bg_anchors" in ds:
                ds["bg_anchors"].clear()
            if "current_bg_line" in ds:
                del ds["current_bg_line"]
        self.recalc_scherrer()
        self._on_file_table_selection_changed()
        self.check_apply_bg.setChecked(False)
        self._keep_zoom = False
        self.update_plot()
        self.toolbar.update()

    def auto_find_bg(self):
        """Automatically find background points."""
        if not self.datasets:
            return
        self.check_apply_bg.setChecked(False)
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            mask = ds["x"] > 0.001
            x_raw, y_val = ds["x"][mask], ds["y"][mask]
            window = max(1, len(y_val) // 20)
            min_idx = [np.argmin(y_val[j:j+window]) + j for j in range(0, len(y_val)-window, window)]
            ds["bg_anchors"] = [(x_raw[idx], y_val[idx]) for idx in min_idx]
        self._keep_zoom = False
        self.update_plot()
        self.toolbar.update()

    def clear_all_bg(self):
        """Clear all background anchor points."""
        if not self.datasets:
            return
        for ds in self.datasets:
            ds["bg_anchors"].clear()
        self.check_apply_bg.setChecked(False)
        self._keep_zoom = False
        self.update_plot()
        self.toolbar.update()

    @staticmethod
    def _snip_background(y_raw, n_iter=40):
        """SNIP background estimate (Ryan et al. 1988): each channel is
        repeatedly replaced by the lesser of itself and the mean of two
        channels an equal distance either side, over widening windows, so
        narrow features are clipped away and broad ones survive."""
        bg = np.array(y_raw, dtype=float, copy=True)
        for p in range(1, int(n_iter) + 1):
            if 2 * p >= bg.size:
                break
            temp = np.copy(bg)
            temp[p:-p] = np.minimum(bg[p:-p], (bg[:-2 * p] + bg[2 * p:]) / 2.0)
            bg = temp
        if len(bg) > 11:
            bg = savgol_filter(bg, window_length=11, polyorder=2)
        return bg

    def apply_snip_bg(self):
        """Apply SNIP background subtraction."""
        if not self.datasets:
            return
        n_iter = self.spin_snip_iter.value()
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            mask = ds["x"] > 0.001
            x_raw, y_raw = ds["x"][mask], ds["y"][mask]
            bg = self._snip_background(y_raw, n_iter)
            step = max(1, len(x_raw) // 60)
            ds["bg_anchors"] = [(x_raw[idx], bg[idx]) for idx in range(0, len(x_raw), step)]
            if (x_raw[-1], bg[-1]) not in ds["bg_anchors"]:
                ds["bg_anchors"].append((x_raw[-1], bg[-1]))
        self.check_apply_bg.setChecked(True)
        self.combo_bg_method.setCurrentText("Cubic Spline")
        self._keep_zoom = False
        self.update_plot()
        # Peaks follow straight away, as search-match programs such as
        # Crystallographica and QualX do: a background is subtracted in order to
        # find reflections, and with the threshold stated in units of the noise
        # the same default is sensible for any pattern, so there is no reason
        # to make it a separate step. update_plot has already produced the
        # background line the detection subtracts.
        if self.check_snip_peaks.isChecked():
            self.auto_find_peaks()
            n = sum(len(ds["peak_x_vals"]) for i, ds in enumerate(self.datasets) if self.is_visible(i))
            self._show_status(f"Background subtracted and {n} peaks found (untick \"Also find peaks\" "
                              "to subtract only).", 6000)
        self.toolbar.update()

    def calculate_crystallinity(self):
        """Calculate crystallinity percentage from background."""
        if not self.datasets:
            return
        res = ""
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            if "current_bg_line" not in ds:
                continue
            x_arr = np.asarray(ds.get("x", []), dtype=float).flatten()
            y_src = np.asarray(ds.get("y", ds.get("y_orig", [])), dtype=float).flatten()
            y_bg = np.asarray(ds.get("current_bg_line", []), dtype=float).flatten()
            min_len = min(len(x_arr), len(y_src), len(y_bg))
            if min_len == 0:
                continue
            x_arr = x_arr[:min_len]
            y_src = y_src[:min_len]
            y_bg = y_bg[:min_len]
            mask = x_arr > 0.001
            if np.count_nonzero(mask) < 2:
                continue
            x = x_arr[mask]
            y_tot = y_src[mask]
            y_bg = y_bg[mask]
            trapz = getattr(np, "trapezoid", None) or np.trapz
            area_tot = trapz(y_tot, x)
            area_bg = trapz(y_bg, x)

            # Method A -- counts in Bragg reflections as a fraction of all
            # recorded counts. Validated against synthetic patterns of known
            # crystalline area fraction (100/80/60/40% recovered as
            # 99.5/81.4/63.2/45.0%), so it tracks the true fraction closely.
            # Its weakness is comparability, not accuracy: the denominator
            # includes instrumental background, so the same specimen measured
            # over a different 2theta window or with a higher background
            # returns a different number (measured: 10.2% to 16.9% across
            # windows, and down to 4.4% with 1000 counts of added flat
            # background).
            method_a = None
            if area_tot > 0:
                method_a = max(0.0, min(100.0, ((area_tot - area_bg) / area_tot) * 100.0))

            # Method B -- crystalline against amorphous only. The straight
            # line joining the fitted background at the two ends of the window
            # stands in for the instrumental baseline; what rises above it is
            # the amorphous halo, and what rises above the fitted background is
            # crystalline. Removing the instrumental term makes the result
            # essentially independent of window and background level (measured:
            # 99.9-100.0% across all the cases above), at the cost of a small
            # systematic overestimate of the true fraction (100/80/60/40%
            # recovered as 100.0/83.4/66.0/48.0%).
            baseline = np.interp(x, [x[0], x[-1]], [y_bg[0], y_bg[-1]])
            a_cryst = trapz(np.clip(y_tot - y_bg, 0.0, None), x)
            a_amorph = trapz(np.clip(y_bg - baseline, 0.0, None), x)
            method_b = None
            if (a_cryst + a_amorph) > 0:
                method_b = max(0.0, min(100.0, a_cryst / (a_cryst + a_amorph) * 100.0))

            if method_a is None and method_b is None:
                continue
            res += f"{ds['label']}\n"
            res += f"    vs. total recorded counts : {method_a:.1f}%\n" if method_a is not None else ""
            res += f"    vs. amorphous only        : {method_b:.1f}%\n" if method_b is not None else ""
        if res:
            QMessageBox.information(
                self, "Crystallinity Degree",
                "Two definitions are reported, because they answer different questions "
                "and neither is universally better.\n\n"
                f"{res}\n"
                "vs. total recorded counts — the fraction of all counts that lies in Bragg "
                "reflections. It follows the true crystalline fraction closely, but it counts "
                "instrumental background as non-crystalline, so it drops if the background is "
                "higher or the scanned range is wider. Use it within one measurement setup; do "
                "not compare it across different setups.\n\n"
                "vs. amorphous only — crystalline against the amorphous halo alone, with the "
                "instrumental baseline removed. It is stable against background level and "
                "scanned range, so values from different measurements are comparable, but it "
                "overestimates the true fraction somewhat. Use it to compare specimens.\n\n"
                "Both depend on the fitted background: check the background curve on the plot "
                "before relying on either number."
            )
        else:
            QMessageBox.warning(self, "Missing Data", "Please fit a background line first.")

    # (h1, h2) Kalpha1/Kalpha2 wavelengths, matching apply_ka2_stripping's own
    # lam2_dict exactly -- shared here so the Kalpha2-echo prediction below
    # uses the same physical constants as actual Kalpha2 stripping.
    KALPHA_PAIRS = {"Cu": (1.54056, 1.54439), "Mo": (0.70930, 0.71359), "Co": (1.78896, 1.79285), "Ag": (0.55941, 0.56381)}

    # Kbeta1 wavelengths of the same four anodes. A Kbeta filter or
    # monochromator suppresses this line rather than removing it, so a residue
    # of a few tenths of a percent of Kalpha routinely survives and diffracts,
    # putting a satellite of every strong reflection at LOWER angle (Kbeta is
    # the shorter wavelength). Confirmed on the CPD Y2O3 round-robin pattern:
    # the Kbeta satellite of the strongest reflection was detected at 26.340
    # degrees against 26.307 predicted, 0.20% of that reflection's height, and
    # three of the four strongest reflections had one. It was the only peak in
    # that single-phase pattern the confirmed phase could not account for.
    KBETA_WAVELENGTHS = {"Cu": 1.392218, "Mo": 0.632288, "Co": 1.620790, "Ag": 0.497069}

    def _kalpha2_echo_positions(self, peak_positions, lam1, lam2, tol_deg=0.10):
        """Given detected 2theta positions from data measured with an
        unresolved-doublet source (i.e. NOT Kalpha2-stripped), predicts where
        each peak's Kalpha2 "echo" would fall (Bragg's law: sin(theta2) =
        (lam2/lam1)*sin(theta1), same relation _rachinger_vectorized uses in
        the other direction) and returns the subset of peak_positions that
        land close enough to one of those predictions to be that echo rather
        than an independent reflection. Only ever removes an ALREADY-
        DETECTED peak from automatic detection -- ds["peak_x_vals"] is a
        plain set the user can still add to by hand afterward, so a genuine
        reflection that happens to coincide with a predicted Kalpha2 position
        is never permanently blocked, only skipped by the automatic pass."""
        positions = sorted(peak_positions)
        echoes = set()
        for p1 in positions:
            sin_th2 = (lam2 / lam1) * np.sin(np.radians(p1 / 2.0))
            if sin_th2 > 1.0:
                continue
            predicted_p2 = np.degrees(2.0 * np.arcsin(sin_th2))
            for p2 in positions:
                if p2 <= p1 or p2 in echoes:
                    continue
                if abs(p2 - predicted_p2) <= tol_deg:
                    echoes.add(p2)
        return echoes

    @staticmethod
    def _kbeta_residue(pos, hts, profile_x, profile_y, ratio, tol_deg=0.10, n_parents=5):
        """Upper bound on this pattern's Kbeta/Kalpha height ratio, or None.

        The surviving Kbeta fraction is a property of the tube and its filter
        or monochromator, common to every reflection, so it can be read off the
        pattern itself where it is easiest to see: under the strongest
        reflections. For each of the n_parents strongest detected peaks, the
        profile's maximum within tol_deg of the predicted satellite position,
        divided by the parent's height, bounds the residue from above -- a
        satellite contributes to that maximum, and so may noise, a reflection
        tail, or another reflection that happens to fall there. The smallest of
        those bounds is the estimate: one parent whose satellite position is
        clear is enough, and a coincidence at another can only raise its own
        bound, never lower the minimum."""
        x = np.asarray(profile_x, dtype=float)
        y = np.asarray(profile_y, dtype=float)
        if x.size < 3 or x.size != y.size:
            return None
        bounds = []
        for k in np.argsort(hts)[::-1][:n_parents]:
            if hts[k] <= 0:
                continue
            sin_b = ratio * math.sin(math.radians(pos[k] / 2.0))
            if not (0.0 < sin_b <= 1.0):
                continue
            predicted = math.degrees(2.0 * math.asin(sin_b))
            if predicted - tol_deg < x[0] or predicted + tol_deg > x[-1]:
                continue
            window = (x >= predicted - tol_deg) & (x <= predicted + tol_deg)
            if window.any():
                bounds.append(max(float(np.max(y[window])), 0.0) / float(hts[k]))
        return min(bounds) if bounds else None

    def _kbeta_echo_positions(self, peak_positions, peak_heights, lam_alpha, lam_beta,
                              tol_deg=0.10, max_relative_height=0.20,
                              profile_x=None, profile_y=None, residue_margin=3.0):
        """Detected 2theta positions that are the Kbeta satellite of a stronger
        reflection rather than a reflection of their own.

        Same Bragg relation as the Kalpha2 filter, sin(theta_beta) =
        (lam_beta/lam_alpha) * sin(theta_alpha), but Kbeta is the shorter
        wavelength so its satellite sits at LOWER angle than its parent, not
        higher.

        Two conditions, because position alone is not enough to tell a satellite
        from a genuine reflection that happens to fall there. The candidate must
        be within tol_deg of the predicted position AND no stronger, relative to
        its parent, than surviving Kbeta can make it. max_relative_height (20%)
        is the ceiling when nothing better is known -- generous against the few
        tenths of a percent seen after a working filter, so an instrument with
        poor Kbeta suppression is still handled.

        When the profile is supplied, the ceiling is tightened to
        residue_margin times the residue measured on this pattern (see
        _kbeta_residue). A fixed 20% alone was measured to remove genuine
        reflections: a weak line at the satellite position of a weak parent
        passes it easily, although the satellite that parent could actually
        produce is far below detection. On the Y2O3 round-robin pattern the
        strongest reflection bounds the residue at 0.20%; the one peak there
        at that ratio is the only one of the three the fixed ceiling removed
        that the phase does not explain, while the other two, at 1.7% and 4.0%
        of their supposed parents, are Y2O3 reflections. The margin allows for
        satellite and parent differing in width, and so in height for the same
        integrated intensity.

        Like the Kalpha2 filter, this only skips peaks during automatic
        detection; ds["peak_x_vals"] remains a plain set the user can add to by
        hand, so nothing is permanently blocked.
        """
        pos = np.asarray(list(peak_positions), dtype=float)
        hts = np.asarray(list(peak_heights), dtype=float)
        if pos.size < 2 or hts.size != pos.size:
            return set()
        order = np.argsort(pos)
        pos, hts = pos[order], hts[order]
        ratio = float(lam_beta) / float(lam_alpha)
        if profile_x is not None and profile_y is not None:
            residue = self._kbeta_residue(pos, hts, profile_x, profile_y, ratio, tol_deg)
            if residue is not None:
                max_relative_height = min(max_relative_height, residue_margin * residue)
        echoes = set()
        for k in range(pos.size):
            sin_b = ratio * math.sin(math.radians(pos[k] / 2.0))
            if not (0.0 < sin_b <= 1.0):
                continue
            predicted = math.degrees(2.0 * math.asin(sin_b))
            for j in range(k):
                # Sorted ascending, so everything past k is at higher angle and
                # cannot be this peak's Kbeta satellite.
                if pos[j] in echoes:
                    continue
                if (abs(pos[j] - predicted) <= tol_deg
                        and hts[j] <= max_relative_height * hts[k]):
                    echoes.add(float(pos[j]))
        return echoes

    _PROM_LOG_MIN = -1.0  # log10(0.1), matches spin_peak_prom's minimum
    _PROM_LOG_MAX = 4.0   # log10(10000.0), matches spin_peak_prom's maximum
    _PROM_SLIDER_STEPS = 1000

    def _prom_to_slider(self, value):
        value = max(0.1, min(10000.0, value))
        t = (math.log10(value) - self._PROM_LOG_MIN) / (self._PROM_LOG_MAX - self._PROM_LOG_MIN)
        return int(round(t * self._PROM_SLIDER_STEPS))

    def _slider_to_prom(self, slider_val):
        t = slider_val / self._PROM_SLIDER_STEPS
        return 10 ** (self._PROM_LOG_MIN + t * (self._PROM_LOG_MAX - self._PROM_LOG_MIN))

    def _sync_prom_slider_from_spin(self, value):
        target = self._prom_to_slider(value)
        if self.slider_peak_prom.value() != target:
            self.slider_peak_prom.blockSignals(True)
            self.slider_peak_prom.setValue(target)
            self.slider_peak_prom.blockSignals(False)

    def _sync_prom_spin_from_slider(self, slider_val):
        prom = self._slider_to_prom(slider_val)
        if abs(self.spin_peak_prom.value() - prom) > 1e-6:
            self.spin_peak_prom.blockSignals(True)
            self.spin_peak_prom.setValue(prom)
            self.spin_peak_prom.blockSignals(False)
            self.auto_find_peaks()

    def auto_find_peaks(self):
        """Automatically find peaks in the visible datasets."""
        if not self.datasets:
            return
        prom, search_min, search_max = self.spin_peak_prom.value(), self.spin_peak_min.value(), self.spin_peak_max.value()
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            # Each dataset's own radiation, not whatever the Tab 1 selector
            # shows: that follows the selected row, so with a Cu and a Mo
            # scan open together the Mo scan was filtered for Cu satellites
            # (removing genuine reflections) or the Cu scan for none.
            rad_txt = self._ds_radiation_text(ds)
            kalpha_element = (next((el for el in self.KALPHA_PAIRS if el in rad_txt), None)
                              if "weighted avg" in rad_txt and not ds.get("ka2_stripped") else None)
            # Kbeta is filtered whatever the Kalpha setting: a monochromated Kalpha1
            # beam suppresses Kbeta too, but suppression is never complete, so the
            # satellite can appear either way. Needs only the anode to be known.
            kbeta_element = next((el for el in self.KBETA_WAVELENGTHS if el in rad_txt), None)
            base_mask = ds["x"] > 0.001
            x_raw, y_val = ds["x"][base_mask], np.copy(ds["y"][base_mask])
            if self.check_apply_bg.isChecked() and "current_bg_line" in ds:
                y_val = np.maximum(y_val - ds["current_bg_line"], 0)
            range_mask = (x_raw >= search_min) & (x_raw <= search_max)
            x_search, y_search = x_raw[range_mask], y_val[range_mask]
            if self.check_noise_threshold.isChecked():
                raw_search = np.asarray(ds["y"][base_mask], dtype=float)[range_mask]
                peaks_idx = self._significant_peaks(
                    y_search, raw_search, self.spin_peak_sigma.value(), ds)
            else:
                peaks_idx, _ = find_peaks(y_search, prominence=prom)
            peak_positions = x_search[peaks_idx]
            if kalpha_element is not None:
                # A "weighted avg" radiation means this data was NOT
                # Kalpha2-stripped, so at higher 2theta the doublet can be
                # resolved enough that the prominence-based finder above
                # reports the Kalpha2 satellite as its own separate peak
                # right next to the real (Kalpha1) one.
                lam1, lam2 = self.KALPHA_PAIRS[kalpha_element]
                echoes = self._kalpha2_echo_positions(peak_positions, lam1, lam2)
                if echoes:
                    peak_positions = [p for p in peak_positions if p not in echoes]
            if kbeta_element is not None and self.check_filter_kbeta.isChecked():
                # Heights are read at the same positions the finder reported, off
                # the same (optionally background-subtracted) profile it searched,
                # so the parent/satellite ratio is measured on comparable values.
                pos_list = list(peak_positions)
                if len(pos_list) > 1:
                    height_idx = [int(np.argmin(np.abs(x_search - p))) for p in pos_list]
                    heights = [float(y_search[i2]) for i2 in height_idx]
                    lam_alpha = self._ds_lambda(ds)
                    kb_echoes = self._kbeta_echo_positions(
                        pos_list, heights, lam_alpha,
                        self.KBETA_WAVELENGTHS[kbeta_element],
                        profile_x=x_search, profile_y=y_search)
                    if kb_echoes:
                        peak_positions = [p for p in pos_list if p not in kb_echoes]
            ds["peak_x_vals"] = set(peak_positions)
        self.update_plot_keep_zoom()

    DEFAULT_PEAK_SIGMA = 5.0

    def _sync_threshold_mode(self, *_):
        """Enable the control that the current threshold mode actually reads."""
        noise = self.check_noise_threshold.isChecked()
        self.spin_peak_sigma.setEnabled(noise)
        self.spin_peak_prom.setEnabled(not noise)
        self.slider_peak_prom.setEnabled(not noise)

    @staticmethod
    def noise_scale(raw):
        """Factor c in sigma = c * sqrt(y) for this pattern's noise.

        For raw detector counts the answer is 1: counting noise is Poisson,
        and the standard deviation of a count is its square root. It is kept
        at 1 even though measured scatter can be smaller -- 0.65 to 0.93 on
        six laboratory and round-robin patterns, the Mythen data at the low
        end -- because that shortfall comes from rebinning, which correlates
        neighbouring points: the scatter from one point to the next shrinks,
        but the slow bumps that imitate a peak keep close to the full
        amplitude, and those are what the threshold has to reject.

        Data that are not counts (normalised, averaged, rescaled) have no
        square root with a meaning of its own, so c is estimated from the
        pattern: the high-frequency residual after a Savitzky-Golay smooth,
        median-scaled so that peaks do not inflate it, and corrected for the
        part of the noise the smooth itself removes."""
        raw = np.asarray(raw, dtype=float)
        finite = raw[np.isfinite(raw)]
        if finite.size and np.all(finite >= 0) and np.allclose(finite, np.round(finite)):
            return 1.0
        if raw.size < 25:
            return 1.0
        from scipy.signal import savgol_coeffs, savgol_filter
        h0 = float(savgol_coeffs(11, 3)[5])
        resid = raw - savgol_filter(raw, 11, 3)
        scale = np.sqrt(np.maximum(np.abs(raw), 1e-12))
        ratio = np.abs(resid) / scale
        c = 1.4826 * float(np.median(ratio[np.isfinite(ratio)])) / np.sqrt(max(1.0 - h0, 1e-6))
        return c if np.isfinite(c) and c > 0 else 1.0

    def _significant_peaks(self, net, raw, k_sigma, ds=None):
        """Indices of maxima whose prominence clears k standard deviations.

        Prominence is measured from the base a peak rises out of, so the noise
        that matters is that of the difference between top and base: for
        counts, sqrt(top + base), both in raw (background-included) counts. A
        fixed prominence in counts -- the older mode -- set the same bar for
        every pattern, which on a background of 1900 counts (MAPbI3 with Mo
        radiation) was barely two standard deviations and let the noise past
        169 times, and on a background of 80 was eleven and could hold back
        genuine weak reflections."""
        net = np.asarray(net, dtype=float)
        raw = np.asarray(raw, dtype=float)
        if net.size < 3:
            return np.array([], dtype=int)
        idx, props = find_peaks(net, prominence=0.0)
        if idx.size == 0:
            return idx
        prom = props["prominences"]
        top = raw[idx]
        base = np.maximum(top - prom, 0.0)
        c = (ds.get("noise_c_unsmoothed") if ds is not None else None) or self.noise_scale(raw)
        sigma = c * np.sqrt(np.maximum(top + base, 1e-12))
        keep = prom >= k_sigma * sigma
        if ds is not None:
            # What the threshold amounts to in counts, over this pattern's
            # typical background, so the number on screen is interpretable.
            typical = float(np.median(np.maximum(raw - net, 0.0))) if raw.size else 0.0
            ds["_noise_threshold_info"] = (k_sigma, c, typical,
                                           k_sigma * c * np.sqrt(max(2.0 * typical, 1e-12)))
        return idx[keep]

    def clear_all_peaks(self):
        """Clear all detected peaks."""
        if not self.datasets:
            return
        for ds in self.datasets:
            ds["peak_x_vals"].clear()
        self.update_plot_keep_zoom()

    def _count_confirmed_peaks(self, ds):
        """Count confirmed peaks in a dataset."""
        peaks = ds.get('peak_x_vals', set()) if isinstance(ds, dict) else set()
        return len(peaks) if peaks is not None else 0

    def update_peak_confirmation_banner(self):
        """Update the peak confirmation banner."""
        if not hasattr(self, 'lbl_peak_confirmation'):
            return
        idx = self.combo_search_ds.currentIndex() if hasattr(self, 'combo_search_ds') else -1
        if idx < 0 or idx >= len(self.datasets):
            self.lbl_peak_confirmation.setText('Peak extraction: no dataset selected.')
            self.lbl_peak_confirmation.setStyleSheet('background-color: #eceff1; color: #37474f; border: 1px solid #cfd8dc; padding: 6px; font-weight: bold;')
            return
        ds = self.datasets[idx]
        n = self._count_confirmed_peaks(ds)
        if n > 0:
            self.lbl_peak_confirmation.setText(f'Peak extraction confirmed: {n} peaks ready for Search-Match.')
            self.lbl_peak_confirmation.setStyleSheet('background-color: #e8f5e9; color: #1b5e20; border: 1px solid #a5d6a7; padding: 6px; font-weight: bold;')
        else:
            self.lbl_peak_confirmation.setText('Peak extraction: no peaks confirmed yet.')
            self.lbl_peak_confirmation.setStyleSheet('background-color: #fff3cd; color: #7a4f01; border: 1px solid #ffe69c; padding: 6px; font-weight: bold;')

    def confirm_extracted_peaks(self):
        """Confirm extracted peaks for Search-Match."""
        idx = self.combo_search_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return QMessageBox.information(self, 'Peaks', 'Select a dataset first in Tab 3.')
        ds = self.datasets[idx]
        n = self._count_confirmed_peaks(ds)
        self.update_peak_confirmation_banner()
        if n <= 0:
            return QMessageBox.information(self, 'Peaks', 'No extracted peaks were found for the selected dataset. Run automatic extraction or add peaks manually first.')
        QMessageBox.information(self, 'Peaks confirmed', f'{n} peaks were confirmed and will be used by Search-Match.')

    def _get_search_match_peaks(self, ds):
        """Get peaks formatted for Search-Match."""
        lam = self._ds_lambda(ds)
        x_raw = ds["current_x_raw"] if "current_x_raw" in ds else ds["x"]
        if self.check_apply_bg.isChecked() and "current_bg_subtracted_y" in ds:
            y_val = np.asarray(ds["current_bg_subtracted_y"], dtype=float)
        else:
            y_val = np.asarray(ds["y"][ds["x"] > 0.001], dtype=float)
        peaks_data = []
        for p_x in sorted(ds.get("peak_x_vals", set())):
            p_idx = int(np.argmin(np.abs(x_raw - p_x)))
            intensity = float(y_val[p_idx]) if 0 <= p_idx < len(y_val) else 0.0
            if intensity <= 0:
                continue
            theta_rad = np.radians(p_x / 2.0)
            if theta_rad > 0:
                d_space = lam / (2.0 * np.sin(theta_rad))
                peaks_data.append((p_x, d_space, intensity))
        if not peaks_data:
            return []
        max_int = max(item[2] for item in peaks_data)
        if max_int <= 0:
            return []
        enriched = []
        for twotheta, d_space, intensity in sorted(peaks_data, key=lambda item: item[0]):
            rel_int = (intensity / max_int) * 100.0
            enriched.append((float(twotheta), float(d_space), float(intensity), float(rel_int)))
        return enriched

    def _sync_target_to_single_visible(self):
        """Point Target Dataset at the only visible dataset, when there is one.

        Isolating one scan of a series by unchecking the rest is how a series
        is normally worked through, and it is a clear statement of which one
        is being analysed; leaving the phase-identification tab pointed at a
        different file only produces confusing failures later.
        """
        if not self.datasets or self.combo_search_ds.count() != len(self.datasets):
            return
        visible = [i for i in range(len(self.datasets)) if self.is_visible(i)]
        if len(visible) == 1 and self.combo_search_ds.currentIndex() != visible[0]:
            self.combo_search_ds.setCurrentIndex(visible[0])

    def _datasets_with_peaks(self):
        """Indices of the loaded datasets that currently hold detected peaks."""
        return [i for i, d in enumerate(self.datasets) if d.get("peak_x_vals")]

    def populate_peak_table(self, *args, quiet=False):
        """Populate the peak table with extracted peaks.

        quiet=True suppresses the dialogs and reports on the status bar
        instead. Everything that calls this as a side effect passes it: the
        Target Dataset combo re-points itself whenever a single scan is left
        visible, and a modal dialog raised from that signal cannot be got rid
        of -- dismissing it lets the next checkbox or index change raise it
        again, with the tab unusable in between. A dialog here is for someone
        who has just asked for the peaks by pressing Extract Peaks."""
        self.update_peak_confirmation_banner()
        idx = self.combo_search_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return
        ds = self.datasets[idx]
        if not ds["peak_x_vals"]:
            # The peaks are very often there, just on a different scan. Peak
            # detection runs on whichever datasets are VISIBLE, while this
            # tab reads whichever one Target Dataset names, and loading a
            # numbered series leaves that pointing at the first file. Someone
            # working on the sixth scan of a series then gets told to go and
            # detect peaks they have already detected. So say what is
            # actually wrong, and where possible simply do the right thing.
            with_peaks = self._datasets_with_peaks()
            if len(with_peaks) == 1:
                other = with_peaks[0]
                self.combo_search_ds.setCurrentIndex(other)
                idx = other
                ds = self.datasets[idx]
                self._show_status(
                    f"Target Dataset switched to "
                    f"{self.combo_search_ds.itemText(other)}, the only one with detected peaks.",
                    8000)
            elif with_peaks:
                names = "\n".join(f"    • {self.combo_search_ds.itemText(i)}"
                                   for i in with_peaks)
                if quiet:
                    return self._show_status(
                        f"\"{self.combo_search_ds.itemText(idx)}\" has no detected peaks; "
                        f"{len(with_peaks)} other dataset(s) do. Set Target Dataset to one of them.",
                        8000)
                return QMessageBox.information(
                    self, "No Peaks on This Dataset",
                    f"\"{self.combo_search_ds.itemText(idx)}\" has no detected peaks.\n\n"
                    f"These datasets do have them:\n{names}\n\n"
                    f"Set Target Dataset (just above) to the one you want to identify. "
                    f"Peak detection in the Analysis tab works on the datasets that are "
                    f"visible, which need not be the one selected here.")
            else:
                if quiet:
                    return self._show_status(
                        "No detected peaks yet — use Find Peaks Automatically, or Manual "
                        "Peak Edit, in the Analysis tab.", 8000)
                return QMessageBox.information(
                    self, "No Peaks",
                    "No loaded dataset has any detected peaks yet.\n\n"
                    "Use Find Peaks Automatically, or Manual Peak Edit, in the "
                    "Analysis tab first.")
        peaks_data = self._get_search_match_peaks(ds)
        if not peaks_data:
            if quiet:
                return self._show_status("Peak extraction did not produce valid search peaks.", 8000)
            return QMessageBox.information(self, "No Peaks", "Peak extraction did not produce valid search peaks.")
        ds["extracted_d_spacings"] = []
        self.table_extracted_peaks.setRowCount(0)
        explained = self._peaks_explained_by_confirmed(peaks_data, ds)
        for (twotheta, d_space, intensity, rel_int), is_explained in zip(peaks_data, explained):
            ds["extracted_d_spacings"].append((d_space, rel_int))
            row = self.table_extracted_peaks.rowCount()
            self.table_extracted_peaks.insertRow(row)
            items = [
                QTableWidgetItem(f"{twotheta:.3f}"), QTableWidgetItem(f"{d_space:.4f}"),
                QTableWidgetItem(f"{intensity:.1f}"), QTableWidgetItem(f"{rel_int:.1f}"),
            ]
            for col, item in enumerate(items):
                if is_explained:
                    item.setBackground(QColor("#E0E0E0"))
                    item.setToolTip("Already accounted for by a confirmed phase -- excluded from the next Run Search.")
                self.table_extracted_peaks.setItem(row, col, item)

    def stop_search_match(self):
        """Ask the running search to stop; it ends through its usual signal."""
        worker = getattr(self, "search_match_worker", None)
        if worker is not None and worker.isRunning():
            self._search_stopped = True
            self.btn_stop_search.setEnabled(False)
            worker.stop()

    def _reset_search_match_button(self):
        """Reset the Search-Match button to default state."""
        self.btn_stop_search.setEnabled(False)
        self.btn_run_search.setText("Run Search (All Peaks)")
        self.btn_run_search.setEnabled(True)
        self.btn_run_search.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; height: 35px;")

    def on_search_match_progress(self, message):
        """Handle Search-Match progress updates."""
        self.btn_run_search.setText(message if len(message) <= 48 else message[:45] + "...")
        self.statusBar().showMessage(message, 2000)

    def on_search_match_finished(self, results, summary):
        """Handle Search-Match completion."""
        self.table_matches.setRowCount(0)
        self.search_results_memory.clear()
        self._phase_cell_scale = {}

        for name, score, cod_id, d_arr, i_arr, d_scale in results:
            row = self.table_matches.rowCount()
            self.table_matches.insertRow(row)
            self.table_matches.setItem(row, 0, QTableWidgetItem(name))
            self.table_matches.setItem(row, 1, QTableWidgetItem(f"{score:.1f}%"))
            # Reported as the deviation from the entry's own published cell,
            # which is the quantity worth judging: a phase found at its
            # tabulated cell is stronger evidence than one found only after
            # a large stretch, and a value near the allowed maximum is a
            # warning that the limit, not the data, chose the answer.
            delta = (d_scale - 1.0) * 100.0
            cell_txt = "—" if abs(delta) < 0.005 else f"{delta:+.2f}%"
            item = QTableWidgetItem(cell_txt)
            item.setToolTip("Uniform cell scaling applied to this reference "
                            "entry before matching (d_sample / d_reference).")
            self.table_matches.setItem(row, 2, item)
            self.search_results_memory[name] = (d_arr, i_arr, cod_id)
            # Kept separately rather than in the tuple above, which several
            # call sites unpack as exactly three values.
            self._phase_cell_scale[name] = d_scale

        # Properly clean up the worker
        if hasattr(self, 'search_match_worker') and self.search_match_worker is not None:
            # Disconnect signals to avoid any further calls
            try:
                self.search_match_worker.progress.disconnect()
                self.search_match_worker.finished_search.disconnect()
                self.search_match_worker.error.disconnect()
            except Exception:
                pass

            # Wait for the thread to finish
            if self.search_match_worker.isRunning():
                self.search_match_worker.wait()

            # Delete the worker
            self.search_match_worker.deleteLater()
            self.search_match_worker = None

        self._reset_search_match_button()
        self.statusBar().showMessage(summary, 5000)

        if self._search_stopped:
            self._show_status("Search stopped before the end: any candidates listed are incomplete.", 8000)
        elif not results:
            text = "No phases matched the extracted peaks."
            groups = self._parse_search_element_filters()[0]
            if len(groups) > 1:
                names = ", ".join("|".join(g) for g in groups)
                text += (f"\n\nInclude Elements asks for phases that each contain all of {names}. For a "
                         f"mixture, separate the elements with | instead ({'|'.join(e for g in groups for e in g)}) "
                         "and tick \"No other elements than those included\".")
            QMessageBox.information(self, "No Match", text)

    def on_search_match_error(self, err_msg):
        """Handle Search-Match errors."""
        # Properly clean up the worker
        if hasattr(self, 'search_match_worker') and self.search_match_worker is not None:
            try:
                self.search_match_worker.progress.disconnect()
                self.search_match_worker.finished_search.disconnect()
                self.search_match_worker.error.disconnect()
            except Exception:
                pass

            if self.search_match_worker.isRunning():
                self.search_match_worker.wait()

            self.search_match_worker.deleteLater()
            self.search_match_worker = None

        self._reset_search_match_button()
        self.statusBar().showMessage("Search-Match failed.", 5000)
        QMessageBox.warning(self, "Search Error", f"An error occurred:\n{err_msg}")

    def phase_two_theta(self, phase, lam):
        """The 2theta positions of a confirmed phase's reflections.

        Applies the cell scaling that search-match refined when the phase was
        matched. Without it the stored d-spacings are the reference entry's
        own, and every use of them -- which peaks a phase explains, where its
        tick marks go, which line the RIR reads -- is displaced by an amount
        growing as tan(theta), exactly the displacement the refinement existed
        to absorb. Measured on a Bruker PbSO4 scan whose anglesite matched at
        +0.26%: the reflection at 43.700 degrees, 79% of the strongest peak in
        the pattern, was reported as unexplained because the unscaled entry put
        it 0.119 degrees away against a 0.10 degree tolerance.
        """
        d_arr = np.asarray(phase.get("d", []), dtype=float)
        scale = float(phase.get("d_scale") or 1.0)
        valid = np.isfinite(d_arr) & (d_arr > 0)
        d_arr = d_arr[valid] * scale
        d_arr = d_arr[d_arr > lam / 2.0]
        if d_arr.size == 0:
            return np.array([]), valid, scale
        ratio = np.clip(lam / (2.0 * d_arr), -1.0, 1.0)
        return np.degrees(2.0 * np.arcsin(ratio)), valid, scale

    def phase_all_two_theta(self, phase, lam):
        """Every reflection position of a confirmed phase, including the weak
        ones the stored reference pattern does not carry.

        Patterns are compiled into the reference database with reflections below
        1.5% of the strongest discarded, and at most 200 kept. That keeps a
        half-million-entry database to a workable size and costs search-match
        nothing, since scoring rests on the strong lines -- but it makes "which
        peaks does this phase explain" systematically wrong, because a real
        measurement resolves reflections far weaker than 1.5%.

        Measured on the CPD Y2O3 round-robin pattern, a single-phase specimen:
        77 peaks detected, 58 explained by the confirmed Y2O3 and 19 left over,
        so the program never reported the pattern as fully accounted for.
        Recomputing that entry's pattern from its CIF shows 17 of those 19
        sitting within 0.1 degrees of a genuine Y2O3 reflection, with calculated
        intensities of 0.19% to 1.70% -- below the storage cutoff, which is why
        they were missing. The one unexplained peak that did appear in the
        stored pattern is the only one whose calculated intensity exceeds 1.5%.

        The full list costs nothing extra to obtain: HklLookupWorker already
        recomputes each confirmed phase's pattern from its CIF, over the whole
        angular range and with no intensity cutoff, to label reflections with
        their hkl indices. This reads the positions out of that same result,
        applying the refined cell scaling exactly as phase_two_theta does.
        Falls back to the stored pattern when the lookup has not produced
        anything -- an entry with no CIF, or no network to fetch one.
        """
        d_arr = self.phase_all_d_spacings(phase) * float(phase.get("d_scale") or 1.0)
        d_arr = d_arr[d_arr > lam / 2.0]
        if d_arr.size == 0:
            return np.array([])
        ratio = np.clip(lam / (2.0 * d_arr), -1.0, 1.0)
        return np.degrees(2.0 * np.arcsin(ratio))

    def phase_all_d_spacings(self, phase):
        """Every reflection's d-spacing for a confirmed phase, expressed on the
        same cell as the entry's stored pattern so the refined sample scaling
        applies to these exactly as it does to the stored lines.

        Beyond recovering the weak reflections the stored pattern drops, this is
        what makes short-wavelength radiation work at all. A stored pattern is
        compiled over a fixed 2theta range at a copper wavelength, which fixes
        its smallest d-spacing near 0.8 A. That suits copper, where 0.8 A is
        about 155 degrees, and fails silver: the same 0.8 A is only 39 degrees
        there, so a silver measurement running to 111 degrees had reference
        lines for the first third of its range and nothing beyond. Measured on
        a Si NIST standard collected with silver: the stored entry carries 11
        lines reaching 39.4 degrees, the structure itself gives 86 reaching the
        whole range, and 18 of the 29 measured peaks sat past the stored
        pattern's reach.

        Falls back to the stored pattern when no complete list is available.
        """
        hkl_data = phase.get("hkl_data")
        if hkl_data:
            d_arr = np.asarray([row[0] for row in hkl_data], dtype=float)
            d_arr = d_arr[np.isfinite(d_arr) & (d_arr > 0)]
            align = self._cif_to_stored_alignment(phase, d_arr)
            if align is not None:
                return d_arr * align
        stored = np.asarray(phase.get("d", []), dtype=float)
        return stored[np.isfinite(stored) & (stored > 0)]

    @staticmethod
    def _cif_to_stored_alignment(phase, d_cif, max_shift=0.02):
        """Factor bringing a freshly computed line list onto the same cell as the
        entry's stored pattern, or None when they cannot be reconciled.

        These two are not interchangeable, which was not obvious and had to be
        measured. For COD 1009013 (Y2O3) every stored d-spacing is 0.0829%
        smaller than the one computed from the CIF held in that same row --
        a constant ratio from d = 4.33 A down to 0.78 A, so a uniform cell
        difference rather than noise: the stored pattern implies a = 10.5968 A
        where the CIF says 10.6056 A. The ratio, 0.99917, is exactly
        1.54056/1.54184: databases up to release 2.1 were compiled by
        computing each pattern at the Cu Kalpha average and converting its
        angles back to d-spacings with Kalpha1, which shrinks every stored
        d-spacing by that factor. (_compile_pattern_job converts with the
        calculator's own wavelength, so entries it adds are unaffected.) A
        pattern and its CIF can also genuinely differ where COD has revised
        a deposition since the pattern was compiled; either way, this
        factor reconciles them.

        Small as it is, 0.083% puts a 130-degree reflection 0.17 degrees out,
        beyond any sensible matching tolerance, and substituting the CIF's lines
        for the stored ones without this correction made the Y2O3 case worse
        rather than better (33 peaks left unexplained against 19 before).

        The factor is the median ratio over the stored pattern's strongest lines
        and their nearest computed counterparts, so it is insensitive to the
        weak lines present in one list and not the other. Refusing anything
        beyond max_shift keeps a genuinely mismatched CIF -- a different
        polymorph, say -- from dragging the whole list somewhere wrong.
        """
        d_stored = np.asarray(phase.get("d", []), dtype=float)
        i_stored = np.asarray(phase.get("i", []), dtype=float)
        d_cif = np.asarray(d_cif, dtype=float)
        if d_stored.size < 3 or d_cif.size < 3:
            return None
        if i_stored.size == d_stored.size:
            keep = np.argsort(i_stored)[::-1][:12]
        else:
            keep = np.arange(min(12, d_stored.size))
        ratios = []
        for d0 in d_stored[keep]:
            if not np.isfinite(d0) or d0 <= 0:
                continue
            j = int(np.abs(d_cif - d0).argmin())
            if d_cif[j] > 0:
                ratios.append(d0 / d_cif[j])
        if len(ratios) < 3:
            return None
        align = float(np.median(ratios))
        if not np.isfinite(align) or abs(align - 1.0) > max_shift:
            return None
        return align

    def _peaks_explained_by_confirmed(self, peaks_data, ds):
        """Mark which of this dataset's extracted (2theta, d, intensity,
        rel_int) peaks are already accounted for by a phase already
        confirmed for THIS SAME dataset (scoped by dataset_id -- see
        confirm_phase -- so confirming a phase for one loaded file never
        suppresses peaks on a different one). This is what turns repeated
        Run Search calls into the iterative residual search that dedicated
        multi-phase search-match tools (QualX, Match!, Crystallographica)
        use for mineral/mixture samples: identify the best phase, confirm
        it, and only the peaks it does not explain are searched for the
        next one, rather than re-scanning the full mixed peak list -- which
        otherwise strongly favors complex, many-line candidates that
        coincidentally overlap a few peaks from EVERY phase in the mixture
        over the true, simpler individual phases.
        Returns a boolean list the same length as peaks_data."""
        target_id = id(ds)
        relevant = [p for p in self.confirmed_phases if p.get("dataset_id") == target_id]
        if not relevant or not peaks_data:
            return [False] * len(peaks_data)
        lam = self._ds_lambda(ds)
        tol = self.spin_2th_tol.value()
        candidate_th2_lists = []
        for phase in relevant:
            # The complete reflection list, not the stored pattern's strong
            # lines only -- see phase_all_two_theta.
            th2_phase = self.phase_all_two_theta(phase, lam)
            if th2_phase.size == 0:
                continue
            candidate_th2_lists.append(th2_phase)
        explained = []
        for twotheta, _, _, _ in peaks_data:
            hit = any(np.any(np.abs(th2_arr - twotheta) <= tol) for th2_arr in candidate_th2_lists)
            explained.append(hit)
        return explained

    def show_about(self):
        """Open the About dialog, telling it what databases are loaded.

        The database line goes into the copied diagnostics because a
        surprising share of reports come down to which database was searched
        and how much of it had compiled patterns."""
        summary = ""
        try:
            parts = []
            for db in self.db_paths:
                conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                try:
                    n = conn.execute("SELECT COUNT(*) FROM id").fetchone()[0]
                finally:
                    conn.close()
                parts.append(f"{os.path.basename(db)}: {n:,} entries")
            summary = "Databases: " + ("; ".join(parts) if parts else "none loaded")
        except Exception as exc:
            summary = f"Databases: unreadable ({str(exc)[:60]})"
        AboutDialog(self, db_summary=summary).exec()

    def check_for_updates(self, silent=False):
        """Ask GitHub for a newer release.

        `silent` is used for the automatic check at startup: it reports only
        when there is actually something new, so a normal launch is never
        interrupted by a dialog (or by a network failure on an offline
        instrument PC).
        """
        if getattr(self, "update_worker", None) is not None and self.update_worker.isRunning():
            return
        self._update_silent = silent
        if not silent:
            self._show_status("Checking for updates...")
        self.update_worker = UpdateCheckWorker(__version__)
        self.update_worker.result.connect(self._on_update_check_result)
        self.update_worker.failed.connect(self._on_update_check_failed)
        self.update_worker.start()

    def _on_update_check_failed(self, message):
        if getattr(self, "_update_silent", False):
            return
        self._show_status("Update check failed.", 5000)
        QMessageBox.information(self, "Check for Updates", message)

    def _on_update_check_result(self, available, version, notes, asset_url):
        if not available:
            if getattr(self, "_update_silent", False):
                return
            self._show_status("Araucaria is up to date.", 5000)
            QMessageBox.information(
                self, "Check for Updates",
                f"Araucaria {__version__} is the latest version."
            )
            return

        self._show_status(f"Update available: {version}", 8000)
        if notes:
            trimmed = notes if len(notes) <= 1200 else notes[:1200] + "\n..."
        else:
            trimmed = "(no release notes provided)"

        box = QMessageBox(self)
        box.setWindowTitle("Update Available")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"Araucaria {version} is available (you have {__version__}).")
        box.setInformativeText(
            "Your databases, settings and workspace are untouched by an update: "
            "they live outside the application itself."
        )
        box.setDetailedText(trimmed)
        btn_download = box.addButton("Download", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Release Page", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_download)
        box.exec()

        clicked = box.clickedButton()
        if clicked is None or clicked.text() == "Later":
            return
        if clicked is btn_download and asset_url:
            self._download_update(asset_url, version)
        else:
            QDesktopServices.openUrl(QUrl(GITHUB_RELEASES_PAGE))

    def _download_update(self, asset_url, version):
        """Fetch the release archive for this platform into a folder the user
        chooses, then reveal it. Installing is left to the user: replacing a
        running application is not something to do behind their back."""
        suggested = os.path.join(
            os.path.expanduser("~/Downloads"),
            os.path.basename(asset_url) or f"Araucaria-{version}.zip",
        )
        installer = suggested.lower().endswith(".exe")
        target, _ = QFileDialog.getSaveFileName(self, "Save Update", suggested,
                                                "Installer (*.exe)" if installer else "Zip archives (*.zip)")
        if not target:
            return

        set_busy_cursor()
        self._show_status(f"Downloading Araucaria {version}...")
        # Written under a temporary name and renamed only once complete: an
        # interrupted download used to be left at the chosen name, a
        # truncated archive indistinguishable from the real one.
        partial = target + ".part"
        try:
            with requests.get(asset_url, timeout=60, stream=True) as r:
                r.raise_for_status()
                total = int(r.headers.get("content-length") or 0)
                written = 0
                with open(partial, "wb") as fh:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        if not chunk:
                            continue
                        fh.write(chunk)
                        written += len(chunk)
                        if total:
                            self._show_status(
                                f"Downloading Araucaria {version}: {100 * written // total}%"
                            )
                        QApplication.processEvents()
                if total and written < total:
                    raise IOError(f"the connection closed after {written:,} of {total:,} bytes")
            os.replace(partial, target)
        except Exception as e:
            try:
                os.remove(partial)
            except OSError:
                pass
            restore_busy_cursor()
            self._show_status("Update download failed.", 5000)
            QMessageBox.warning(self, "Download Failed", f"Could not download the update:\n\n{e}")
            return
        restore_busy_cursor()

        self._show_status(f"Araucaria {version} downloaded.", 8000)
        QMessageBox.information(
            self, "Download Complete",
            f"Araucaria {version} was saved to:\n\n{target}\n\n"
            + ("Quit Araucaria and run this installer. It updates the present "
               "installation: there is no need to uninstall it first."
               if installer else
               "Quit Araucaria, unzip the archive and replace your current "
               "installation with the new one.")
        )
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(target)))

    def _maybe_check_updates_on_startup(self):
        """At most one automatic check per day, and never a dialog unless
        something new exists."""
        try:
            settings = QSettings("LCCEM", "XRDOriginPro")
            if not settings.value("check_updates_on_startup", True, type=bool):
                return
            last = str(settings.value("last_update_check", "") or "")
            today = dt.now().date().isoformat()
            if last == today:
                return
            settings.setValue("last_update_check", today)
            self.check_for_updates(silent=True)
        except Exception:
            pass

    def _offer_to_build_line_index(self):
        """Build the search index for any loaded database still missing one.

        Returns False only if the user cancelled out of the whole search.
        Declining the build is fine -- search-match falls back to the full
        scan, which is correct, just far slower.
        """
        unindexed = [p for p in self.db_paths
                     if p and os.path.exists(p) and not database_has_line_index(p)]
        if not unindexed:
            return True
        if getattr(self, "_line_index_declined", False):
            return True

        names = "\n".join(f"  - {os.path.basename(p)}" for p in unindexed)
        answer = QMessageBox.question(
            self, "Build Search Index?",
            f"{'This database has' if len(unindexed) == 1 else 'These databases have'} no search index:\n\n{names}\n\n"
            "Building it takes about a minute per 500,000 patterns and makes every "
            "later search-match roughly 35x faster, with identical results.\n\n"
            "Build it now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            # Asked once per session; the search still runs, just unindexed.
            self._line_index_declined = True
            return True

        for db_path in unindexed:
            worker = LineIndexBuilderWorker(db_path)
            worker.progress.connect(
                lambda done, total, msg: self._show_status(msg)
            )
            worker.error.connect(
                lambda err: QMessageBox.warning(self, "Index Build Failed", err)
            )
            self._show_status(f"Building search index for {os.path.basename(db_path)}...")
            set_busy_cursor()
            try:
                worker.run()  # synchronous: the search depends on its result
            finally:
                restore_busy_cursor()
        self._show_status("Search index ready.", 5000)
        return True

    def run_search_match(self):
        """Run Search-Match against loaded databases."""
        if not self.db_paths:
            return QMessageBox.warning(self, "Missing Database", "Please load at least one SQLite database first!")

        # Clean up any previous worker
        if hasattr(self, 'search_match_worker') and self.search_match_worker is not None:
            if self.search_match_worker.isRunning():
                self.search_match_worker.stop()
                self.search_match_worker.wait()
            self.search_match_worker.deleteLater()
            self.search_match_worker = None

        self.table_matches.setRowCount(0)
        self.search_results_memory.clear()

        idx = self.combo_search_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return

        ds = self.datasets[idx]
        if "peak_x_vals" not in ds or not ds["peak_x_vals"]:
            return QMessageBox.information(self, "No Peaks", "No peaks to search. Extract peaks first.")

        # Real relative intensities (the same ones shown in the Extracted
        # Peaks table), not a flat weight of 1.0 for every peak. Treating
        # every peak as equally significant silently discarded the single
        # most important signal search-match has for telling a genuine match
        # from a coincidental one: a candidate that only explains a sample's
        # weak/minor lines is not nearly as convincing as one that explains
        # its strongest, most diagnostic reflections. It also unfairly
        # penalized structurally complex phases (e.g. a low-symmetry cell
        # with many legitimate weak high-angle reflections) at generous peak
        # -detection sensitivities, since every extra weak peak they could
        # not be scored against counted as a fully-weighted miss.
        peaks_data = self._get_search_match_peaks(ds)
        if not peaks_data:
            return QMessageBox.information(self, "No Peaks", "Peak extraction did not produce valid search peaks.")

        if not self._offer_to_build_line_index():
            return

        explained = self._peaks_explained_by_confirmed(peaks_data, ds)
        n_confirmed_here = sum(1 for p in self.confirmed_phases if p.get("dataset_id") == id(ds))
        if n_confirmed_here > 0:
            residual = [p for p, e in zip(peaks_data, explained) if not e]
            if not residual:
                return QMessageBox.information(
                    self, "All Peaks Explained",
                    f"All {len(peaks_data)} extracted peaks are already accounted for by the "
                    f"{n_confirmed_here} phase(s) confirmed for this dataset. Nothing left to search -- "
                    "add more peaks, or clear a confirmed phase to search its lines again."
                )
            search_peaks = residual
            self._show_status(
                f"Iterative search: {len(residual)} of {len(peaks_data)} peaks remain unexplained by "
                f"{n_confirmed_here} confirmed phase(s); searching those.", 4000
            )
        else:
            search_peaks = peaks_data

        exp_2th_array = np.array([p[0] for p in search_peaks])
        exp_int_array = np.array([p[2] for p in search_peaks])
        tol_2th = self.spin_2th_tol.value()
        lam = self._ds_lambda(ds)
        inc_els, exc_els = self._parse_search_element_filters()

        self._search_stopped = False
        self.btn_stop_search.setEnabled(True)
        self.btn_run_search.setText("Searching...")
        self.btn_run_search.setEnabled(False)
        self.btn_run_search.setStyleSheet(
            "QPushButton { background-color: #FF9800; color: white; font-weight: bold; height: 35px; } QPushButton:disabled { background-color: #FF9800; color: white; }")
        QApplication.processEvents()

        self.search_match_worker = SearchMatchWorker(
            exp_2th_array,
            exp_int_array,
            self.db_paths,
            tol_2th,
            lam,
            include_elements=inc_els,
            exclude_elements=exc_els,
            max_d_scale=self.spin_cell_scale.value() / 100.0,
            only_elements=([el for grp in inc_els for el in grp] if self.check_only_els.isChecked() else None)
        )
        self.search_match_worker.progress.connect(self.on_search_match_progress)
        self.search_match_worker.finished_search.connect(self.on_search_match_finished)
        self.search_match_worker.error.connect(self.on_search_match_error)
        self.search_match_worker.start()

    def plot_selected_phase(self):
        """Plot the selected phase from search results.

        With nothing selected the preview has to go: returning early instead
        left the last phase's sticks drawn over the pattern with no row
        highlighted to explain them, so they read as a confirmed phase."""
        selected_items = self.table_matches.selectedItems()
        if not selected_items:
            self.clear_peak_overlay()
            return
        phase_name = self.table_matches.item(selected_items[0].row(), 0).text()
        self._plot_phase_from_memory(phase_name)

    def _plot_phase_from_memory(self, name):
        """Preview a search candidate: its row in the reference strip and its
        sticks over the pattern, both drawn by update_plot.

        The redraw is coalesced. A full redraw costs about 100 ms, and the
        arrow keys auto-repeat faster than that, so drawing on every selection
        change would queue work behind a key held down; restarting a short
        timer on each change draws only the row the user stops on."""
        if name not in self.search_results_memory:
            return
        self._preview_phase_name = name
        self._schedule_preview_redraw()

    def _schedule_preview_redraw(self):
        timer = getattr(self, "_preview_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(60)
            timer.timeout.connect(self.update_plot_keep_zoom)
            self._preview_timer = timer
        timer.start()

    def _peak_owners(self, ds):
        """Each extracted peak's 2theta with the index, in confirmed_phases,
        of the first phase for this dataset that explains it, or None.

        The same test as _peaks_explained_by_confirmed -- complete reflection
        list, refined cell scaling, the search tolerance -- kept per phase so
        the reference strip can colour each peak by its owner."""
        peaks = self._get_search_match_peaks(ds) or []
        if not peaks:
            return []
        lam = self._ds_lambda(ds)
        tol = self.spin_2th_tol.value()
        target_id = id(ds)
        lists = []
        for k, phase in enumerate(self.confirmed_phases):
            if phase.get("dataset_id") != target_id:
                continue
            th2 = self.phase_all_two_theta(phase, lam)
            if th2.size:
                lists.append((k, th2))
        owners = []
        for twotheta, *_rest in peaks:
            owner = next((k for k, th2 in lists if np.any(np.abs(th2 - twotheta) <= tol)), None)
            owners.append((twotheta, owner))
        return owners

    def clear_peak_overlay(self):
        """Clear the candidate preview from the plot."""
        if getattr(self, "_preview_phase_name", None) is not None:
            self._preview_phase_name = None
            self._schedule_preview_redraw()
        if self.overlay_lines is not None:
            try:
                self.overlay_lines.remove()
            except (ValueError, NotImplementedError, RuntimeError):
                try:
                    if self.overlay_lines in self.ax.collections:
                        self.ax.collections.remove(self.overlay_lines)
                except Exception:
                    pass
            finally:
                self.overlay_lines = None
        self.canvas.draw_idle()

    def confirm_phase(self):
        """Confirm a selected phase from search results."""
        selected_items = self.table_matches.selectedItems()
        if not selected_items:
            return

        row_idx = selected_items[0].row()
        phase_name = self.table_matches.item(row_idx, 0).text()
        score_text = self.table_matches.item(row_idx, 1).text()

        if phase_name not in self.search_results_memory:
            return

        # Check if already confirmed
        for phase in self.confirmed_phases:
            if phase["name"] == phase_name:
                return

        # The row picked is the entry that fitted the peaks best; another
        # entry of the same phase may carry a better-determined structure,
        # and everything computed from the structure after this point (RIR,
        # the complete reflection list, the TOPAS export) inherits it.
        swapped = None
        if self.check_prefer_best_entry.isChecked():
            better = self._best_determined_duplicate(phase_name)
            if better is not None:
                new_name, new_row, old_q, new_q = better
                swapped = (phase_name, old_q, new_q)
                phase_name, row_idx = new_name, new_row
                score_text = self.table_matches.item(row_idx, 1).text()

        db_d, db_i, cod_id = self.search_results_memory[phase_name]

        # Tagging with the dataset that was actually searched (rather than
        # applying confirmed phases to every loaded dataset indiscriminately)
        # is what lets _peaks_explained_by_confirmed correctly scope
        # iterative residual search to just this sample when more than one
        # file is loaded at once.
        search_idx = self.combo_search_ds.currentIndex()
        dataset_id = id(self.datasets[search_idx]) if 0 <= search_idx < len(self.datasets) else None

        # Add to confirmed phases
        self.confirmed_phases.append({"name": phase_name, "d": db_d, "i": db_i, "cod_id": cod_id,
                                      "dataset_id": dataset_id,
                                      "d_scale": getattr(self, "_phase_cell_scale", {}).get(phase_name, 1.0)})
        # Whether the complete reflection list is on its way decides whether the
        # explained check runs now or waits for it (see
        # _settle_pending_explained_check).
        hkl_pending = self._start_hkl_lookup(cod_id)
        if hkl_pending:
            if not hasattr(self, '_pending_explained_cod_ids'):
                self._pending_explained_cod_ids = set()
            self._pending_explained_cod_ids.add(str(cod_id))
        list_item = QListWidgetItem(phase_name)
        list_item.setData(Qt.ItemDataRole.UserRole, phase_name)
        list_item.setFlags(list_item.flags() | Qt.ItemFlag.ItemIsEditable)
        swap_note = ""
        if swapped is not None:
            old_name, old_q, new_q = swapped
            if old_q is None:
                swap_note = (f"Confirmed as {phase_name} ({self._describe_structure_quality(new_q)}) "
                             f"rather than the selected {old_name}, whose structure is not in the "
                             "local database: same phase, and RIR and the complete reflection list "
                             "need the structure.")
            else:
                swap_note = (f"Confirmed as {phase_name} ({self._describe_structure_quality(new_q)}) "
                             f"rather than the selected {old_name} ({self._describe_structure_quality(old_q)}): "
                             "same phase, better-determined structure.")
            list_item.setToolTip(swap_note + "\nDouble-click to edit the label shown on the plot.")
        self.list_confirmed.addItem(list_item)

        # Clear overlay
        self.clear_peak_overlay()

        # The rows removed and inserted below would hand the selection to
        # whichever row takes the vacated place, and that candidate, which
        # nobody selected, would be previewed on the plot.
        signals_were_blocked = self.table_matches.blockSignals(True)

        # Remove the confirmed phase and similar phases from results
        self._remove_similar_phases_from_results(phase_name)

        # Move confirmed phase to top with green background. Found again by
        # name: the rows just removed may have sat above it, which shifts its
        # index -- and after a best-entry swap the selected row is one of them.
        row_idx = next((r for r in range(self.table_matches.rowCount())
                        if self.table_matches.item(r, 0) is not None
                        and self.table_matches.item(r, 0).text() == phase_name), None)
        if row_idx is not None:
            self.table_matches.removeRow(row_idx)
        self.table_matches.insertRow(0)
        item_name = QTableWidgetItem(phase_name)
        item_score = QTableWidgetItem(score_text)
        item_name.setBackground(QColor("#C8E6C9"))
        item_score.setBackground(QColor("#C8E6C9"))
        font = item_name.font()
        font.setBold(True)
        item_name.setFont(font)
        item_score.setFont(font)
        self.table_matches.setItem(0, 0, item_name)
        self.table_matches.setItem(0, 1, item_score)
        # The refined cell scaling is not carried on the confirmed-phase
        # row, so this restored entry gets a blank rather than a stale value.
        item_cell = QTableWidgetItem("")
        item_cell.setBackground(QColor("#C8E6C9"))
        self.table_matches.setItem(0, 2, item_cell)
        self.table_matches.setCurrentCell(-1, -1)
        self.table_matches.clearSelection()
        self.table_matches.blockSignals(signals_were_blocked)

        self._keep_zoom = False
        self.update_plot()

        # Refresh the explained/unexplained shading in the Extracted Peaks
        # table now that a new phase was just confirmed.
        if self.table_extracted_peaks.rowCount() > 0:
            self.populate_peak_table(quiet=True)

        # Check if all peaks are explained. Skipped here when the complete
        # reflection list is still being computed; it runs as soon as that
        # arrives, so the verdict is reached once, on the full list.
        if not hkl_pending:
            self._check_all_peaks_explained()
        else:
            self._show_status(
                "Confirmed. Checking which peaks it accounts for, including its "
                "weak reflections...", 4000)
        if swap_note:
            # Shown after the messages above so that it is the one left on
            # screen: the substitution is what the user did not ask for.
            self._show_status(swap_note, 12000)

    def rename_confirmed_phase_label(self, item):
        """User double-clicked a confirmed-phase entry to edit its on-plot label.
        Only the display text is changed; the internal 'name' used for matching
        (search_results_memory, dedup, TOPAS export) is left untouched.

        Looks the phase up by its UserRole identity key rather than by
        `list_confirmed`'s row index: today row order always matches
        `confirmed_phases`'s order (nothing reorders/sorts the list), but
        matching by identity instead of position costs nothing and removes
        that as a fragile assumption for any future change that touches one
        collection without the other."""
        identity_key = item.data(Qt.ItemDataRole.UserRole)
        if identity_key is not None:
            for phase in self.confirmed_phases:
                if phase["name"] == identity_key:
                    phase["display_label"] = item.text()
                    self._sync_rir_phase_label(phase)
                    self._sync_fit_phase_labels(phase)
                    self.update_plot()
                    return
        # Fallback for the (currently unreachable) case of no UserRole data.
        row = self.list_confirmed.row(item)
        if 0 <= row < len(self.confirmed_phases):
            phase = self.confirmed_phases[row]
            phase["display_label"] = item.text()
            self._sync_rir_phase_label(phase)
            self._sync_fit_phase_labels(phase)
            self.update_plot()

    def _sync_rir_phase_label(self, phase):
        """Carry a renamed phase's label into an already-loaded RIR table.

        The RIR table is filled from confirmed_phases when the user loads it,
        so a rename afterwards would otherwise leave the original
        search-match name sitting in the Phase Name column while the plot and
        the confirmed list show the new one. Only the displayed text changes:
        nothing downstream reads that column, and the quantification keys on
        the phase itself."""
        label = (phase.get("display_label") or phase["name"])[:35]
        for r in range(self.table_rir.rowCount()):
            it = self.table_rir.item(r, 0)
            if it is not None and it.data(Qt.ItemDataRole.UserRole) == phase["name"]:
                was_blocked = self.table_rir.signalsBlocked()
                # cellChanged recomputes the weights; renaming must not.
                self.table_rir.blockSignals(True)
                it.setText(label)
                self.table_rir.blockSignals(was_blocked)
                return

    def _sync_fit_phase_labels(self, phase):
        """Carry a renamed phase's label into the fitted-peak assignment combos.

        Every fitted peak in the microstructure tab is assigned to a phase
        through a combo filled at the moment the peak was fitted. The
        Williamson-Hall results, its legend and the per-peak table all take
        their phase names from that combo's visible text, so without this a
        rename left those three announcing the original search-match name
        for a phase the plot and the confirmed list had already renamed.
        The combo keys on the internal name, which the rename never touches,
        so only the text on screen changes."""
        label = phase.get("display_label") or phase["name"]
        for ds in self.datasets:
            for fit in ds.get("fits", []):
                cmb = fit.get("combo")
                if cmb is None:
                    continue
                try:
                    idx = cmb.findData(phase["name"])
                except RuntimeError:
                    # The row was removed and Qt already deleted the widget.
                    continue
                if idx >= 0:
                    cmb.setItemText(idx, label)

    def _start_hkl_lookup(self, cod_id):
        """Kick off a background HklLookupWorker for a newly confirmed phase,
        so its reference ticks can show hkl/2θ/d on hover once ready. Silently
        does nothing without a cod_id -- hover just won't have hkl for that
        phase."""
        if not cod_id:
            return False
        if not hasattr(self, '_hkl_workers'):
            self._hkl_workers = []
        search_idx = self.combo_search_ds.currentIndex()
        lam = self._ds_lambda(self.datasets[search_idx] if 0 <= search_idx < len(self.datasets) else None)
        worker = HklLookupWorker(cod_id, db_paths=self.db_paths, wavelength=lam)
        worker.finished_hkl.connect(self._on_hkl_lookup_finished)
        worker.error.connect(self._on_hkl_lookup_error)
        self._hkl_workers.append(worker)
        worker.start()
        return True

    def _settle_pending_explained_check(self, cod_id):
        """Runs the deferred "is the pattern fully explained" check once this
        phase's complete reflection list has arrived (or failed to).

        Deferred rather than run straight after confirming, because the full
        list is computed in the background and the check asks a question only
        the full list can answer -- see phase_all_two_theta. Run immediately, it
        would judge the pattern against the stored pattern's strong lines alone
        and report weak reflections of the phase just confirmed as belonging to
        something else."""
        pending = getattr(self, '_pending_explained_cod_ids', None)
        if not pending or str(cod_id) not in pending:
            return
        pending.discard(str(cod_id))
        if self.table_extracted_peaks.rowCount() > 0:
            self.populate_peak_table(quiet=True)
        self._check_all_peaks_explained()

    def _refine_confirmed_scale(self, phase, max_change=0.005, min_matched=5):
        """Refine a confirmed phase's cell scaling against every peak it
        explains, once its complete reflection list is known.

        The scaling search-match refines is a proposal made while ranking
        candidates, from their strongest lines -- the low-angle ones -- and
        good enough for ranking. Where a phase's peaks are placed matters more
        at high angle, where the same fractional error moves a line as
        tan(theta): on the CPD Y2O3 standard, the proposal (+0.025%) left the
        five reflections above 138 degrees 0.1-0.2 degrees from their peaks,
        unexplained, while those peaks call for +0.05%. The value used from
        here on is the median of d_observed / d_reference over the peaks the
        phase matches, iterated to a fixed point (the matched set can grow as
        the scale improves) -- +0.038% there, which explains all 76 peaks.
        The median keeps a peak shared with another phase from pulling it,
        and a change beyond max_change from the proposal is not accepted."""
        target = phase.get("dataset_id")
        ds = next((d for d in self.datasets if id(d) == target), None)
        if ds is None:
            return
        peaks = self._get_search_match_peaks(ds)
        d_ref = self.phase_all_d_spacings(phase)
        if not peaks or d_ref.size == 0:
            return
        lam = self._ds_lambda(ds)
        tol = self.spin_2th_tol.value()
        s0 = float(phase.get("d_scale") or 1.0)
        s = s0
        for _ in range(6):
            with np.errstate(invalid='ignore'):
                th_ref = np.degrees(2.0 * np.arcsin(np.clip(lam / (2.0 * d_ref * s), -1.0, 1.0)))
            ratios = []
            for twotheta, d_obs, *_rest in peaks:
                k = int(np.argmin(np.abs(th_ref - twotheta)))
                if abs(th_ref[k] - twotheta) <= tol:
                    ratios.append(d_obs / d_ref[k])
            if len(ratios) < min_matched:
                return
            s_new = float(np.median(ratios))
            if not np.isfinite(s_new) or abs(s_new - s0) > max_change:
                return
            if abs(s_new - s) < 1e-7:
                break
            s = s_new
        phase.setdefault("d_scale_search", s0)
        phase["d_scale"] = s

    def _on_hkl_lookup_finished(self, cod_id, results):
        updated = False
        for phase in self.confirmed_phases:
            if str(phase.get("cod_id")) == str(cod_id):
                phase["hkl_data"] = results
                self._refine_confirmed_scale(phase)
                updated = True
        self._hkl_workers = [w for w in getattr(self, '_hkl_workers', []) if w.isRunning()]
        if updated:
            # The tick marks were drawn when the phase was confirmed, which is
            # before this list existed, so they show only the stored pattern's
            # lines until the plot is redrawn. Without this the whole point of
            # drawing from the complete list is lost in the running program
            # even though the drawing code is correct -- which is exactly how
            # it shipped: a silver-measured Si standard still showed ticks
            # ending at 39 degrees. Zoom is preserved, since the user may
            # already be looking at a detail of the pattern.
            self.update_plot_keep_zoom()
        self._settle_pending_explained_check(cod_id)

    def _on_hkl_lookup_error(self, cod_id, message):
        print(f"hkl lookup for {cod_id}: {message}")
        self._hkl_workers = [w for w in getattr(self, '_hkl_workers', []) if w.isRunning()]
        # Still settle the check, on the stored pattern: a phase whose CIF could
        # not be read must not leave the user with no answer at all.
        self._settle_pending_explained_check(cod_id)

    def _update_phase_preview(self):
        """Load and show the currently-selected search-match candidate's
        actual atom inventory from its CIF, flagging when it disagrees with
        the formula shown in the results table -- some COD entries' stored
        formula does not always match what the deposited structure actually
        contains, which this surfaces before the phase is confirmed rather
        than only after export. Cached per COD ID so re-selecting an
        already-checked candidate is instant; a stale in-flight lookup for a
        candidate the user has since clicked away from is dropped rather
        than overwriting the panel (see the cod_id check in the finished/
        error handlers below)."""
        selected_items = self.table_matches.selectedItems()
        if not selected_items:
            self._current_preview_cod_id = None
            self.lbl_phase_preview.setText("Select a candidate above to see its actual atom inventory from the CIF.")
            return
        phase_name = self.table_matches.item(selected_items[0].row(), 0).text()
        if phase_name not in self.search_results_memory:
            return
        _, _, cod_id = self.search_results_memory[phase_name]
        if not cod_id:
            self._current_preview_cod_id = None
            self.lbl_phase_preview.setText(
                "No COD identifier for this candidate (e.g. a locally-built entry) -- structure preview unavailable.")
            return
        cache_key = str(cod_id)
        self._current_preview_cod_id = cache_key
        if cache_key in self._phase_preview_cache:
            self._render_phase_preview(self._phase_preview_cache[cache_key])
            return
        self.lbl_phase_preview.setText(f"Loading structure info for COD {cod_id}...")
        # Same base-name cleanup _remove_similar_phases_from_results already
        # applies, so the formula compared against the CIF matches what a
        # user actually reads in the results table (no "[STA]"/"[ID ...]"
        # decoration).
        base_name = re.sub(r'^\[[A-Z]+\]\s*', '', phase_name)
        base_name = re.sub(r'\s*\[ID\s+\d+[^\]]*\]', '', base_name)
        db_formula = base_name.split(" - ")[-1] if " - " in base_name else base_name
        worker = PhasePreviewWorker(cod_id, db_formula, db_paths=self.db_paths)
        worker.finished_preview.connect(self._on_phase_preview_finished)
        worker.error.connect(self._on_phase_preview_error)
        self._phase_preview_workers.append(worker)
        worker.start()

    def _render_phase_preview(self, info):
        elements_str = ", ".join(info['elements']) if info['elements'] else "?"
        a, b, c, alpha, beta, gamma = info['lattice']
        lattice_str = f"a={a:.4f}, b={b:.4f}, c={c:.4f} Å; α={alpha:.2f}°, β={beta:.2f}°, γ={gamma:.2f}°"
        warn = ""
        if info.get('mismatch'):
            warn = ("<br><b style='color:#b71c1c;'>⚠ Possible mismatch:</b> the database formula's "
                    "elements do not match the CIF's actual atom list.")
        self.lbl_phase_preview.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_phase_preview.setText(
            f"<b>Formula (from CIF):</b> {info['cif_formula']} &nbsp; "
            f"<b>Space group:</b> {info['space_group']}<br>"
            f"<b>Lattice:</b> {lattice_str}<br>"
            f"<b>Elements:</b> {elements_str}{warn}"
        )

    def _on_phase_preview_finished(self, cod_id, info):
        self._phase_preview_cache[str(cod_id)] = info
        self._phase_preview_workers = [w for w in getattr(self, '_phase_preview_workers', []) if w.isRunning()]
        if getattr(self, '_current_preview_cod_id', None) == str(cod_id):
            self._render_phase_preview(info)

    def _on_phase_preview_error(self, cod_id, message):
        self._phase_preview_workers = [w for w in getattr(self, '_phase_preview_workers', []) if w.isRunning()]
        if getattr(self, '_current_preview_cod_id', None) == str(cod_id):
            self.lbl_phase_preview.setText(f"Could not load structure preview for COD {cod_id}: {message}")

    @staticmethod
    def _result_base_formula(name):
        """The formula part of a search-result name: no database prefix like
        "[STA] ", no " [ID 9008081]" suffix, no mineral name, and no
        parenthesised note after it. A group inside the formula stays: it
        used to be removed too, so Ca(OH)2 and Ca(NO3)2 both read "Ca2", and
        confirming one removed the other from the results."""
        base = re.sub(r'^\[[A-Z]+\]\s*', '', name)
        base = re.sub(r'\s*\[ID\s+\d+[^\]]*\]', '', base)
        if " - " in base:
            base = base.split(" - ")[-1]
        base = re.sub(r'\s+\([^)]*\)', '', base)
        return base.strip()

    @staticmethod
    def _cif_loop_column(cif_txt, tag):
        """Every value of one looped CIF item, as strings ([] if absent)."""
        return cif_loop_table(cif_txt, tag).get(tag.lower(), [])

    @classmethod
    def _cif_structure_quality(cls, cif_txt):
        """What a CIF says about how well its structure was determined, and
        under what conditions: displacement parameters present, reported R
        factor, publication year, and whether it was measured at ambient
        pressure and temperature. Missing information counts as unknown, not
        as bad -- except for displacement parameters, whose absence is itself
        the information."""
        def number(v):
            try:
                return float(re.sub(r'\(.*?\)', '', str(v)))
            except ValueError:
                return None

        def item(tag):
            m = re.search(r'^\s*' + re.escape(tag) + r'\s+(\S+)', cif_txt, re.I | re.M)
            return number(m.group(1).strip("'\"")) if m else None

        # Displacement parameters count only if they are usable, the same
        # test _cif_debye_waller applies: every site with a positive
        # isotropic value or a positive-definite anisotropic tensor.
        col = lambda tag: cls._cif_loop_column(cif_txt, tag)
        sites = col("_atom_site_label")
        iso = col("_atom_site_U_iso_or_equiv") or col("_atom_site_B_iso_or_equiv")
        usable = {lab for lab, v in zip(sites, iso) if (number(v) or 0.0) > 0.0}
        kind = "U" if col("_atom_site_aniso_U_11") else ("B" if col("_atom_site_aniso_B_11") else None)
        if kind:
            comps = [col(f"_atom_site_aniso_{kind}_{ij}") for ij in ("11", "22", "33", "12", "13", "23")]
            for k, lab in enumerate(col("_atom_site_aniso_label")):
                try:
                    u11, u22, u33, u12, u13, u23 = (number(c[k]) for c in comps)
                    tensor = np.array([[u11, u12, u13], [u12, u22, u23], [u13, u23, u33]], dtype=float)
                    if np.all(np.linalg.eigvalsh(tensor) > 0.0):
                        usable.add(lab)
                except (IndexError, TypeError, ValueError, np.linalg.LinAlgError):
                    continue
        adp = bool(sites) and all(lab in usable for lab in sites)
        r = item("_refine_ls_R_factor_gt")
        if r is None:
            r = item("_refine_ls_R_factor_all")
        if r is not None and r > 1.0:      # occasionally given in per cent
            r /= 100.0
        year = item("_journal_year")
        pressure = item("_diffrn_ambient_pressure")          # kPa
        temperature = item("_diffrn_ambient_temperature")    # K
        if temperature is None:
            temperature = item("_cell_measurement_temperature")
        ambient = ((pressure is None or pressure <= 1000.0)
                   and (temperature is None or 250.0 <= temperature <= 320.0))
        m = re.search(r'^\s*(?:_space_group_IT_number|_symmetry_Int_Tables_number)\s+(\d+)',
                      cif_txt, re.I | re.M)
        if m:
            sg = m.group(1)
        else:
            m = re.search(r'^\s*(?:_space_group_name_H-M_alt|_symmetry_space_group_name_H-M)\s+(.+)$',
                          cif_txt, re.I | re.M)
            # The setting suffix (":R" vs ":H", origin choice) names the same group.
            sg = re.sub(r'[\s\'"]', '', m.group(1).split(":")[0]).lower() if m else None
        return {"adp": adp, "r": r, "year": int(year) if year else None,
                "ambient": ambient, "space_group": sg}

    @staticmethod
    def _structure_rank(q):
        """Sort key, higher is better: displacement parameters first, then a
        reported R factor (lower is better), then the more recent work."""
        if q is None:
            return (False, False, 0.0, 0)
        return (q["adp"], q["r"] is not None, -(q["r"] or 0.0), q["year"] or 0)

    # Share of the selected entry's score a better-determined one must reach.
    # Sound entries of one phase score within a few per cent of each other
    # when they need the same cell; the wrong silicon entry reached 60%.
    BEST_ENTRY_MIN_SCORE_SHARE = 0.9

    def _best_determined_duplicate(self, phase_name):
        """Another entry of the same phase in the current results whose
        structure is better determined than the selected one, or None.

        COD holds most compounds many times over, from a 1920s powder study
        to a modern Rietveld or single-crystal refinement, and the search
        ranks them on peak positions, where they are all alike. Anything
        computed from the structure is not alike: on the Al2O3/TiO2/NaCl
        mixture the top corundum entry is a 1928 determination with no
        displacement parameters, whose calculated strongest line is 7% more
        intense than that of any of the modern ones (which agree with one
        another to 0.2%), and taking it moved corundum's RIR weight fraction
        by four percentage points. The same phase means the same element set,
        the same space group and a cell needing no larger adjustment to fit
        these peaks than the selected entry's, so an isostructural compound
        (Ho2O3 beside Y2O3) is never substituted. Pattern similarity is
        deliberately not the test while the selected entry's structure can be
        read (it is the fallback when it cannot): it weighs intensities, and differing
        calculated intensities are exactly what makes one entry worse than
        another -- the 1928 corundum fails it against every modern one.
        Entries measured away from ambient conditions are not considered
        either: a high-pressure ruby is the same phase and the wrong
        structure. Nor are entries that match these peaks clearly worse than
        the selected one: COD 4507226 lists silicon at the wrong origin of its
        space group, which doubles the atoms in the cell and loses the (220)
        line, yet it is recent and carries displacement parameters."""
        entry = self.search_results_memory.get(phase_name)
        if entry is None:
            return None

        def score_in_row(row):
            cell = self.table_matches.item(row, 1)
            try:
                return float(cell.text().rstrip("% "))
            except (AttributeError, ValueError):
                return None

        selected_score = next((score_in_row(r) for r in range(self.table_matches.rowCount())
                               if self.table_matches.item(r, 0) is not None
                               and self.table_matches.item(r, 0).text() == phase_name), None)
        elements = set(re.findall(r'[A-Z][a-z]*', self._result_base_formula(phase_name)))
        if not elements:
            return None
        scales = getattr(self, "_phase_cell_scale", {})
        allowed = abs(scales.get(phase_name, 1.0) - 1.0) + 0.0005
        confirmed_names = {p["name"] for p in self.confirmed_phases}

        def quality(cod_id):
            cif = load_cif_from_local_dbs(self.db_paths, cod_id)
            return self._cif_structure_quality(cif) if cif else None

        selected_q = quality(entry[2])
        selected_sg = selected_q["space_group"] if selected_q else None
        ref_lines = None
        if selected_sg is None:
            # No structure to read a space group from -- typically an entry
            # whose CIF is not in the local database, which is also the case
            # where a substitute helps most. Identity then falls back on the
            # calculated pattern, as the dedup below judges it.
            search_idx = self.combo_search_ds.currentIndex()
            lam = self._ds_lambda(self.datasets[search_idx] if 0 <= search_idx < len(self.datasets) else None)
            ref_lines = _cluster_top_lines(entry[0], entry[1], lam)
            if ref_lines is None:
                return None
        best_q = selected_q
        best = None
        checked = 0
        for r in range(self.table_matches.rowCount()):
            it = self.table_matches.item(r, 0)
            if it is None:
                continue
            name = it.text()
            if name == phase_name or name in confirmed_names:
                continue
            if set(re.findall(r'[A-Z][a-z]*', self._result_base_formula(name))) != elements:
                continue
            other = self.search_results_memory.get(name)
            if other is None or abs(scales.get(name, 1.0) - 1.0) > allowed:
                continue
            score = score_in_row(r)
            if (selected_score is not None and score is not None
                    and score < self.BEST_ENTRY_MIN_SCORE_SHARE * selected_score):
                continue
            checked += 1
            if checked > 60:
                break
            q = quality(other[2])
            if q is None or not q["ambient"]:
                continue
            if selected_sg is not None:
                if q["space_group"] != selected_sg:
                    continue
            else:
                lines = _cluster_top_lines(other[0], other[1], lam)
                if lines is None or _pattern_similarity(ref_lines, lines) < CLUSTER_SIMILARITY_THRESHOLD:
                    continue
            if self._structure_rank(q) > self._structure_rank(best_q):
                best, best_q = (name, r, q), q
        if best is None:
            return None
        return best[0], best[1], selected_q, best[2]

    @staticmethod
    def _describe_structure_quality(q):
        if q is None:
            return "no local CIF"
        parts = [str(q["year"]) if q["year"] else "year not given",
                 "with displacement parameters" if q["adp"] else "no displacement parameters"]
        if q["r"] is not None:
            parts.append(f"R = {q['r']:.3f}")
        return ", ".join(parts)

    def _remove_similar_phases_from_results(self, phase_name):
        """Remove similar phases from search results to avoid duplicates."""
        base_name = self._result_base_formula(phase_name)

        # Get list of confirmed phase names to avoid removing them
        confirmed_names = [phase["name"] for phase in self.confirmed_phases]

        # Pattern-based dedup (below) catches genuinely different formulas
        # whose calculated pattern is nearly indistinguishable from the
        # just-confirmed phase's own -- isostructural solid solutions (e.g.
        # Ho2O3 sitting next to a confirmed Y2O3) or a doped variant
        # deposited under its own COD entry -- which the formula/element-set
        # checks below can never catch since their formulas are genuinely
        # different. Search results deliberately keep every pattern-similar
        # candidate individually visible (no hidden "+N similar" grouping)
        # so this is the only place such duplicates get cleaned up, and only
        # once the user has picked which one is actually correct.
        search_idx = self.combo_search_ds.currentIndex()
        lam = self._ds_lambda(self.datasets[search_idx] if 0 <= search_idx < len(self.datasets) else None)
        confirmed_entry = self.search_results_memory.get(phase_name)
        confirmed_lines = _cluster_top_lines(confirmed_entry[0], confirmed_entry[1], lam) if confirmed_entry else None
        # Cell scaling allowed when asking whether a record of the same
        # composition is the same phase: the search's own allowance, and at
        # least enough for the spread between room-temperature records.
        max_scale = max(self.spin_cell_scale.value() / 100.0, 0.005)

        # Collect rows to remove
        rows_to_remove = []
        for r in range(self.table_matches.rowCount()):
            item = self.table_matches.item(r, 0)
            if item is None:
                continue
            current_name = item.text()

            # Skip if it's a confirmed phase
            if current_name in confirmed_names:
                continue

            row_entry = self.search_results_memory.get(current_name)
            if confirmed_entry is None or row_entry is None:
                continue

            # Another record of the same composition -- the same formula, or
            # the same elements written in another order or notation -- goes
            # only when its pattern is the confirmed one's up to a uniform
            # cell scaling, i.e. when it is the same phase. Composition alone
            # used to be enough, which removed every polymorph with it:
            # confirming rutile took anatase and brookite out of the list,
            # calcite took aragonite, in exactly the mixtures where both are
            # present. (The element sets must match exactly, not merely
            # overlap: sharing {Ti, O} does not make MgTiO3 a record of
            # CaTiO3.)
            current_base = self._result_base_formula(current_name)
            same_composition = current_base.lower() == base_name.lower()
            if not same_composition and len(current_base) > 3 and len(base_name) > 3:
                current_elements = set(re.findall(r'[A-Z][a-z]*', current_base))
                base_elements = set(re.findall(r'[A-Z][a-z]*', base_name))
                same_composition = len(base_elements) >= 2 and current_elements == base_elements
            if same_composition:
                if _scaled_pattern_similarity(confirmed_entry, row_entry, lam,
                                              max_scale) >= CLUSTER_SIMILARITY_THRESHOLD:
                    rows_to_remove.append(r)
                continue

            if confirmed_lines is not None:
                row_lines = _cluster_top_lines(row_entry[0], row_entry[1], lam)
                if row_lines is not None and _pattern_similarity(confirmed_lines, row_lines) >= CLUSTER_SIMILARITY_THRESHOLD:
                    rows_to_remove.append(r)

        # Remove rows from bottom to top to avoid index shifting
        for r in sorted(set(rows_to_remove), reverse=True):
            self.table_matches.removeRow(r)

        # Update status
        remaining = self.table_matches.rowCount()
        if remaining > 0:
            self._show_status(f"Phase confirmed. {remaining} candidate(s) remaining in search results.", 3000)

    def _check_all_peaks_explained(self):
        """Check if all extracted peaks have been explained by phases
        confirmed for this same dataset, and let the user know how much of
        the pattern is still unaccounted for -- this is also exactly the
        residual set the next Run Search will use (see
        _peaks_explained_by_confirmed / run_search_match)."""
        idx = self.combo_search_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return

        ds = self.datasets[idx]
        if not ds.get("peak_x_vals"):
            return

        peaks_data = self._get_search_match_peaks(ds)
        if not peaks_data:
            return
        explained = self._peaks_explained_by_confirmed(peaks_data, ds)
        if not any(explained):
            return

        total_peaks = len(peaks_data)
        matched_count = sum(explained)

        if total_peaks > 0:
            if matched_count == total_peaks:
                QMessageBox.information(
                    self,
                    "Analysis Complete",
                    f"Success! All {total_peaks} extracted peaks have been explained by the confirmed phases."
                )
            elif matched_count >= total_peaks * 0.8:
                remaining = total_peaks - matched_count
                QMessageBox.information(
                    self,
                    "Partial Analysis",
                    f"{matched_count} out of {total_peaks} peaks explained.\n"
                    f"{remaining} peak(s) remaining - may belong to minor phases or noise."
                )

    def skip_phase(self):
        """Skip/ignore a selected phase (remove it from results)."""
        selected_items = self.table_matches.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "No Selection", "Please select a phase to skip.")
            return

        row_idx = selected_items[0].row()
        phase_name = self.table_matches.item(row_idx, 0).text()

        # Check if this phase has already been confirmed
        # A phase is confirmed if it has a green background (or is in the confirmed list)
        is_confirmed = False
        item = self.table_matches.item(row_idx, 0)
        if item and item.background() == QColor("#C8E6C9"):
            is_confirmed = True

        # Also check if it's in the confirmed phases list
        for phase in self.confirmed_phases:
            if phase["name"] == phase_name:
                is_confirmed = True
                break

        if is_confirmed:
            QMessageBox.information(
                self,
                "Cannot Skip",
                f"'{phase_name}' has already been confirmed.\n"
                "Use 'Clear Confirmed' to remove it from the confirmed list."
            )
            return

        # Ask for confirmation
        reply = QMessageBox.question(
            self,
            "Skip Phase",
            f"Are you sure you want to remove '{phase_name}' from the search results?\n\n"
            "This will hide this phase from the list (it won't be confirmed).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Remove the selected row first
        self.table_matches.removeRow(row_idx)

        # Then remove similar phases (but skip confirmed ones)
        self._remove_similar_phases_from_results(phase_name)

        self._show_status(f"Skipped: {phase_name}", 3000)

        # Check if any results remain
        if self.table_matches.rowCount() <= 1:  # Only the confirmed phases at top
            QMessageBox.information(
                self,
                "All Phases Processed",
                "All candidate phases have been processed (confirmed or skipped)."
            )

    def clear_confirmed(self):
        """Clear confirmed phases."""
        selected_items = self.list_confirmed.selectedItems()
        if selected_items:
            removed = set()
            for item in selected_items:
                phase_name = item.data(Qt.ItemDataRole.UserRole) or item.text()
                removed.add(phase_name)
                self.confirmed_phases = [p for p in self.confirmed_phases if p["name"] != phase_name]
                row = self.list_confirmed.row(item)
                self.list_confirmed.takeItem(row)
            # A removed phase leaves the quantification too. Left in the RIR
            # table, its stale row kept taking a share of the weight fractions.
            for r in range(self.table_rir.rowCount() - 1, -1, -1):
                it = self.table_rir.item(r, 0)
                if it is not None and it.data(Qt.ItemDataRole.UserRole) in removed:
                    self.table_rir.removeRow(r)
            self.calculate_rir()
            self.clear_peak_overlay()
            self._keep_zoom = False
            self.update_plot()
        else:
            self.confirmed_phases.clear()
            self.list_confirmed.clear()
            self.table_matches.setRowCount(0)
            self.table_rir.setRowCount(0)
            self.search_results_memory.clear()
            self._keep_zoom = False
            self.update_plot()

    # ============================================================
    # RIR Analysis Methods
    # ============================================================

    @staticmethod
    def _cif_debye_waller(cif_txt, structure, default_B=0.30):
        """Per-element isotropic B from the CIF, anisotropic parameters
        included as their isotropic equivalent, falling back to `default_B`.

        Not an optional refinement. Without any thermal damping the
        calculated intensities of near-degenerate reflections can rank in the
        wrong order, and the RIR is defined on whichever line is strongest:
        for corundum the two candidates differ by 1.4% without it, and the
        calculation picks the reflection at 57.48 degrees, while the measured
        pattern of a real corundum-bearing mixture puts 43.34 degrees clearly
        strongest (100 against 82). A modest B resolves it correctly.

        The fallback is of the same magnitude as the displacement parameters
        of the corundum standard the RIR scale is defined against (0.19 and
        0.23 A^2, see CORUNDUM_STANDARD). That matters more than its exact
        value: when a structure reporting nothing is compared against a
        reference carrying real parameters, the two sides are damped
        differently and the ratio picks up several per cent that has nothing
        to do with either structure -- a corundum entry with no reported
        parameters read 0.972 against the standard at the previous fallback
        of 0.5, and reads 0.994 at this one. (That was the 1990 entry, whose
        parameters are anisotropic and were not read at the time; it now
        uses its own, reads 1.012, and its three strongest lines fall within
        4% of one another, so that which of them counts as strongest is
        itself decided by fractions of a per cent.) It is also consistent with what
        powder refinement of these materials returns: on the mixtures of
        Section 3 the refined values run from 0.18 to 0.86, with the oxides
        at the lower end. A phase whose CIF does report its own parameters is
        unaffected by this number.
        """
        found = {}
        try:
            site = (cif_loop_table(cif_txt, "_atom_site_label")
                    or cif_loop_table(cif_txt, "_atom_site_type_symbol"))
            symbols = site.get("_atom_site_type_symbol") or site.get("_atom_site_label") or []
            b_col = site.get("_atom_site_b_iso_or_equiv")
            u_col = site.get("_atom_site_u_iso_or_equiv")
            for text, raw in zip(symbols, b_col if b_col is not None else (u_col or [])):
                sym = re.match(r"[A-Z][a-z]?", text)
                try:
                    val = float(raw.split("(")[0])
                except ValueError:
                    val = None
                if sym and val is not None:
                    # U is the mean-square displacement; B = 8 pi^2 U.
                    if b_col is None:
                        val *= 8.0 * math.pi ** 2
                    if 0.0 <= val < 8.0:
                        found.setdefault(sym.group(0), val)
            # An element whose sites carry only anisotropic parameters would
            # otherwise fall back to default_B although its entry reports its
            # displacements in full -- the 1990 corundum and 1991 rutile
            # entries among them. Each is reduced to the isotropic equivalent
            # a structure report quotes, U_eq = (1/3) sum_ij U_ij a*_i a*_j
            # (a_i . a_j), which is exact for any cell.
            missing = {str(e.symbol) for e in structure.composition.elements} - set(found)
            if missing:
                def col(tag):
                    return XRDOriginPro._cif_loop_column(cif_txt, tag)
                labels = col("_atom_site_aniso_label")
                kind = "U" if col("_atom_site_aniso_U_11") else ("B" if col("_atom_site_aniso_B_11") else None)
                if labels and kind:
                    comps = {ij: col(f"_atom_site_aniso_{kind}_{ij}")
                             for ij in ("11", "22", "33", "12", "13", "23")}
                    site_labels = col("_atom_site_label")
                    site_types = col("_atom_site_type_symbol")
                    label_type = (dict(zip(site_labels, site_types))
                                  if len(site_types) == len(site_labels) else {})
                    metric = np.asarray(structure.lattice.metric_tensor, dtype=float)
                    astar = np.asarray(structure.lattice.reciprocal_lattice_crystallographic.abc, dtype=float)
                    for k, lab in enumerate(labels):
                        try:
                            u = {ij: float(re.sub(r'\(.*?\)', '', comps[ij][k])) for ij in comps}
                        except (ValueError, IndexError):
                            continue
                        tensor = np.array([[u["11"], u["12"], u["13"]],
                                           [u["12"], u["22"], u["23"]],
                                           [u["13"], u["23"], u["33"]]])
                        # A displacement tensor is positive definite. One
                        # that is not was mis-transcribed -- AMCSD-derived
                        # COD entries have been found with the six values in
                        # U11 U12 U13 U22 U23 U33 order under U11 U22 U33
                        # U12 U13 U23 labels -- and is ignored, not averaged.
                        if not np.all(np.linalg.eigvalsh(tensor) > 0.0):
                            continue
                        eq = float(np.sum(tensor * np.outer(astar, astar) * metric) / 3.0)
                        val = eq * 8.0 * math.pi ** 2 if kind == "U" else eq
                        sym = re.match(r"[A-Z][a-z]?", label_type.get(lab, lab))
                        if sym and sym.group(0) in missing and 0.0 <= val < 8.0:
                            found.setdefault(sym.group(0), val)
        except Exception:
            found = {}
        return {str(e.symbol): found.get(str(e.symbol), default_B)
                for e in structure.composition.elements}

    @classmethod
    def rir_from_cif(cls, cif_txt, wavelength="CuKa1", with_lines=False):
        """(I/Ic numerator, 2theta of the strongest line) for one structure,
        and with_lines=True adds every calculated line as (2theta array,
        weight-normalised intensity array) in the same units as the
        numerator, for the multi-line intensity estimate.

        The reference intensity ratio of a phase is the intensity of its
        strongest line relative to corundum's in a 1:1 mixture by weight. For
        a Rietveld scale factor S = w / (rho V^2) and rho = m_cell / (N_A V),
        the weight-normalised intensity of a line reduces to

            |F|^2 . m . LP / (V . m_cell)

        so the ratio of that quantity to corundum's is the RIR, with every
        constant cancelling. Returns the numerator; the caller divides by the
        corundum value.
        """
        from pymatgen.analysis.diffraction.xrd import XRDCalculator as _XRD
        st, _how = structure_from_cif(cif_txt)
        if st is None:
            raise ValueError(_how)
        dw = cls._cif_debye_waller(cif_txt, st)
        pattern = _XRD(wavelength=wavelength, debye_waller_factors=dw).get_pattern(
            st, scaled=False, two_theta_range=(5, 90))
        if len(pattern.y) == 0:
            return None
        mass = sum(sp.atomic_mass * amt for sp, amt in st.composition.items())
        if mass <= 0 or st.volume <= 0:
            return None
        k = int(np.argmax(pattern.y))
        numer = float(np.max(pattern.y)) / (st.volume * mass)
        if with_lines:
            return (numer, float(pattern.x[k]),
                    (np.asarray(pattern.x, dtype=float),
                     np.asarray(pattern.y, dtype=float) / (st.volume * mass)))
        return numer, float(pattern.x[k])

    def _fetch_cif_for_cod(self, cod_id):
        """The stored CIF text for a COD id, from any loaded database."""
        for db in self.db_paths:
            try:
                conn = sqlite3.connect(db)
                try:
                    conn.execute("PRAGMA query_only = ON")
                    cur = conn.cursor()
                    cur.execute("PRAGMA table_info(id)")
                    if not any(c[1].lower() == "cif" for c in cur.fetchall()):
                        continue
                    cur.execute("SELECT cif FROM id WHERE id=? OR rowid=? LIMIT 1",
                                (cod_id, cod_id))
                    row = cur.fetchone()
                    if row and row[0]:
                        return row[0]
                finally:
                    conn.close()
            except Exception:
                continue
        return None

    # The measured intensity is taken from several lines, not one. I/Ic is
    # defined on the strongest line, but a well-determined corundum has three
    # lines within 4% of one another (57.48, 43.34 and 35.14 degrees), so
    # which one is "strongest" is decided by fractions of a per cent, while
    # the measured ratios between them in a real mixture depart from the
    # calculated ones by several per cent (orientation, microabsorption,
    # counting statistics). Read from one line, six sound COD entries of
    # corundum put its weight fraction in the Al2O3/TiO2/NaCl mixture between
    # 31.7% and 35.0%; read from several, between 35.8% and 36.3%. Summing the measured areas of the strongest clean lines and dividing by
    # the sum of their calculated intensities averages over those departures
    # instead of betting on one of them.
    RIR_LINE_FRACTION = 0.25    # lines at least this share of the strongest
    RIR_MAX_LINES = 6
    RIR_OVERLAP_FRACTION = 0.02  # another phase's line this strong spoils a window

    def _rir_line_groups(self, r, calc, half, x_data):
        """[(centre 2theta, calculated intensity inside its window)] for the
        lines of confirmed phase r that take part in its intensity estimate.

        A line qualifies when it is at least RIR_LINE_FRACTION of the phase's
        strongest, its whole window lies inside the data, no other confirmed
        phase has a line inside that window of RIR_OVERLAP_FRACTION or more of
        its own strongest -- the measured area would contain it -- and the
        window does not overlap one already taken. Lines of the same phase
        that share a window are counted together, since the measured area
        contains all of them. If nothing qualifies, the strongest line alone
        is used, as before this estimate existed."""
        _numer, th2_strong, x_c, y_c = calc[r]
        lo, hi = float(np.min(x_data)), float(np.max(x_data))

        def inside(c):
            win = (x_data >= c - half) & (x_data <= c + half)
            return c - half >= lo and c + half <= hi and np.count_nonzero(win) >= 3

        def clean(c):
            for r2, (_n2, _t2, x2, y2) in calc.items():
                if r2 == r or y2.size == 0:
                    continue
                near = np.abs(x2 - c) <= half
                if np.any(y2[near] >= self.RIR_OVERLAP_FRACTION * float(np.max(y2))):
                    return False
            return True

        def own(c):
            return float(np.sum(y_c[np.abs(x_c - c) <= half]))

        groups = []
        y_max = float(np.max(y_c))
        for k in np.argsort(y_c)[::-1]:
            if y_c[k] < self.RIR_LINE_FRACTION * y_max or len(groups) >= self.RIR_MAX_LINES:
                break
            c = float(x_c[k])
            if any(abs(c - g) <= 2.0 * half for g, _ in groups):
                continue
            if inside(c) and clean(c):
                groups.append((c, own(c)))
        if not groups and inside(th2_strong):
            groups = [(th2_strong, own(th2_strong))]
        return groups

    def compute_rir_from_structures(self):
        """Fill the RIR table from the phases' own crystal structures.

        Both columns are written together on purpose. I/Ic is defined on
        INTEGRATED intensities, and pairing a computed ratio with a peak
        HEIGHT is not a small inconsistency: on the 1:1:1 Al2O3/TiO2/NaCl
        mixture, heights put the composition 6.2 points away from the nominal
        33.3% while the integrated intensities of the very same lines land
        within 1.6. The difference is largest for a phase whose reflections
        are broadened -- the halite there is ground by hand and carries
        microstrain, so the same area arrives as a lower peak.
        """
        if not self.confirmed_phases:
            return QMessageBox.warning(
                self, "No Phases", "Confirm phases in the Phase ID tab first.")
        if not self.db_paths:
            return QMessageBox.warning(
                self, "No Database", "Load the database the phases came from.")
        idx = self.combo_search_ds.currentIndex()
        ds = self.datasets[idx] if 0 <= idx < len(self.datasets) else None
        if ds is None:
            return QMessageBox.warning(self, "No Dataset", "Select a target dataset first.")
        # A named anode is calculated at its Kalpha1, as before; any other
        # radiation at the dataset's own wavelength. The calculated lines are
        # what place the integration windows on the measured pattern, so they
        # have to fall where this measurement puts them -- and this used to
        # fall back to Cu Kalpha1 for everything that is not Cu, Mo, Co or Ag,
        # so on synchrotron, Cr or Fe data every window landed on the wrong
        # part of the pattern and the weight fractions came from whatever
        # intensity happened to be there.
        rad_txt = self._ds_radiation_text(ds)
        anode = next((el for el in ("Cu", "Mo", "Co", "Ag") if el in rad_txt), None)
        wl = f"{anode}Ka1" if anode else float(self._ds_lambda(ds))

        set_busy_cursor()
        try:
            # Corundum sets the scale, by definition. Its own structure is
            # taken from the loaded database so the same scattering factors,
            # wavelength and thermal treatment apply to numerator and
            # denominator alike, and every constant cancels.
            ref = self._corundum_rir_reference(wl)
            if ref is None:
                restore_busy_cursor()
                return QMessageBox.warning(
                    self, "No Corundum Reference",
                    "RIR is defined relative to corundum, and no Al2O3 entry with a "
                    "stored CIF was found in the loaded database(s). Sync or enrich "
                    "the database, or enter the RIR values by hand.")
            x_raw = ds.get("current_x_raw")
            if x_raw is None:
                x_raw = ds["x"][ds["x"] > 0.001]
            if self.check_apply_bg.isChecked() and "current_bg_subtracted_y" in ds:
                y_raw = ds["current_bg_subtracted_y"]
            else:
                y_raw = ds["y"][ds["x"] > 0.001]
            y_net = np.clip(np.asarray(y_raw, dtype=float), 0.0, None)
            x_raw = np.asarray(x_raw, dtype=float)

            done, skipped = [], []
            # First pass: every phase's calculated lines, placed where they
            # sit in THIS sample (cell scaling included), since deciding
            # whether a line is clean needs the other phases' lines too.
            # Keyed by the RIR table row each phase occupies, found through
            # the phase's identity stored on the row (see load_rir_phases),
            # not by its position in confirmed_phases: removing a confirmed
            # phase does not rebuild this table, and positional pairing then
            # wrote one phase's I/Ic and intensity into another's row.
            row_of = {}
            for row in range(self.table_rir.rowCount()):
                it = self.table_rir.item(row, 0)
                if it is not None and it.data(Qt.ItemDataRole.UserRole) is not None:
                    row_of[it.data(Qt.ItemDataRole.UserRole)] = row
            phase_at = {}
            calc = {}
            for phase in self.confirmed_phases:
                r = row_of.get(phase["name"])
                if r is None:
                    continue
                phase_at[r] = phase
                cif = self._fetch_cif_for_cod(phase.get("cod_id"))
                if not cif:
                    skipped.append((phase["name"], "no CIF stored for this entry"))
                    continue
                try:
                    got = self.rir_from_cif(cif, wl, with_lines=True)
                except Exception as exc:
                    skipped.append((phase["name"], str(exc)[:60]))
                    continue
                if not got:
                    skipped.append((phase["name"], "no reflections calculated"))
                    continue
                numer, th2_calc, (x_c, y_c) = got
                scale = float(phase.get("d_scale") or 1.0)
                if abs(scale - 1.0) > 1e-9:
                    sin_s = np.clip(np.sin(np.radians(x_c / 2.0)) / scale, -1.0, 1.0)
                    x_c = np.degrees(2.0 * np.arcsin(sin_s))
                    sin_s = np.clip(np.sin(np.radians(th2_calc / 2.0)) / scale, -1.0, 1.0)
                    th2_calc = float(np.degrees(2.0 * np.arcsin(sin_s)))
                calc[r] = (numer, th2_calc, x_c, y_c)

            half = max(3.0 * self.spin_2th_tol.value(), 0.3)
            self.table_rir.blockSignals(True)
            for r, (numer, th2_obs, x_c, y_c) in calc.items():
                phase = phase_at[r]
                rir = numer / ref
                groups = self._rir_line_groups(r, calc, half, x_raw)
                if not groups:
                    skipped.append((phase["name"], f"line at {th2_obs:.2f} deg is outside the data"))
                    continue
                area_sum = calc_sum = 0.0
                for centre, calc_i in groups:
                    sel = (x_raw >= centre - half) & (x_raw <= centre + half)
                    area_sum += float(np.trapezoid(y_net[sel], x_raw[sel]))
                    calc_sum += calc_i
                # The integrated intensity the strongest line would have,
                # estimated from all the lines used: their measured areas in
                # the proportion the structure predicts. I/Ic keeps its
                # conventional one-line definition, so a value typed over it
                # from a table still pairs with this column correctly.
                equiv = area_sum * numer / calc_sum
                it_i = QTableWidgetItem(f"{equiv:.1f}")
                it_r = QTableWidgetItem(f"{rir:.3f}")
                where = ", ".join(f"{c:.2f}" for c, _ in groups)
                it_i.setToolTip(
                    f"Integrated intensity of the strongest line ({th2_obs:.3f}° 2θ), "
                    f"estimated from {len(groups)} line(s) at {where}° measured over "
                    f"±{half:.2f}° each and scaled by their calculated share.")
                it_r.setToolTip(
                    f"Computed from the deposited structure: the strongest line, at "
                    f"{th2_obs:.3f}° 2θ, relative to corundum's.")
                self.table_rir.setItem(r, 1, it_i)
                self.table_rir.setItem(r, 2, it_r)
                done.append((phase["name"], rir, th2_obs, equiv, len(groups)))
            self.table_rir.blockSignals(False)
            self.calculate_rir()
        finally:
            restore_busy_cursor()

        if not done:
            return QMessageBox.warning(
                self, "Nothing Computed",
                "No phase could be handled:\n\n" +
                "\n".join(f"• {n}: {why}" for n, why in skipped))
        msg = ("I/Ic computed from each phase's own structure, paired with the "
               "integrated intensity of its strongest line, estimated from its "
               "strongest clean lines together:\n\n")
        for n, rir, t2, area, n_lines in done:
            msg += (f"    {n[:34]:<34}  I/Ic = {rir:.3f}   at {t2:.3f}°   "
                    f"I = {area:.1f}  ({n_lines} line{'s' if n_lines != 1 else ''})\n")
        msg += ("\nCorundum is 1.000 by definition and sets the scale. These are "
                "calculated for an ideal randomly oriented powder: preferred "
                "orientation, microabsorption and a poor background estimate all "
                "act on the measured intensity and not on the ratio, so treat the "
                "result as semi-quantitative.")
        if skipped:
            msg += "\n\nNot computed:\n" + "\n".join(f"    {n}: {why}" for n, why in skipped)
        QMessageBox.information(self, "RIR from Structures", msg)

    # The corundum that defines the RIR scale is a property of the method,
    # not of the user's database. Picking it from the database -- the first
    # Al2O3 entry whose cell looked like corundum -- made the scale depend on
    # row order and on what each depositor happened to report: the entry it
    # met first carried no displacement parameters and fell back to the
    # default B, so a confirmed corundum that did carry them came out at
    # 1.048 instead of 1. These are alpha-Al2O3 in R-3c at room temperature,
    # agreeing with the deposited determinations to within 0.05% in cell and
    # 0.0002 in the free coordinates, with isotropic displacement parameters
    # of 0.19 and 0.23 A^2.
    CORUNDUM_STANDARD = {
        "a": 4.75870, "c": 12.99290,
        "z_Al": 0.35216, "x_O": 0.30624,
        "B": {"Al": 0.19, "O": 0.23},
    }

    def _corundum_rir_reference(self, wavelength):
        """The corundum numerator that defines the RIR scale.

        Computed from the built-in standard above, so that the same phase
        measured on the same instrument yields the same I/Ic whatever
        database it was matched against. Note what this number does and does
        not affect: it scales every phase's RIR alike, so it cancels out of
        the normalised weight fractions entirely -- changing it moves the
        reported I/Ic values, not the composition.
        """
        cached = getattr(self, "_rir_ref_cache", {}).get(wavelength)
        if cached:
            return cached
        try:
            from pymatgen.core import Lattice as _Lattice, Structure as _Structure
            from pymatgen.analysis.diffraction.xrd import (
                WAVELENGTHS as _WAVELENGTHS, XRDCalculator as _XRD)
            spec = self.CORUNDUM_STANDARD
            st = _Structure.from_spacegroup(
                "R-3c", _Lattice.hexagonal(spec["a"], spec["c"]),
                ["Al", "O"],
                [[0.0, 0.0, spec["z_Al"]], [spec["x_O"], 0.0, 0.25]])
            pattern = _XRD(wavelength=wavelength,
                           debye_waller_factors=spec["B"]).get_pattern(
                st, scaled=False, two_theta_range=(5, 90))
            if len(pattern.y) == 0:
                return None
            mass = sum(sp.atomic_mass * amt for sp, amt in st.composition.items())
            # Pinned to corundum's (113), d = 2.0855 A: that is the line a
            # measured corundum pattern shows strongest, and the line the
            # I/Ic convention is built on. Taking the calculated maximum
            # instead puts the scale on a knife edge -- with these
            # displacement parameters the (116) at 57.5 degrees computes
            # 0.2% above the (113), reversing an ordering that the
            # measurement puts at 100 against 90.
            d_113 = 2.0855
            # The callers name the radiation ("CuKa1"), which pymatgen
            # understands but arithmetic does not.
            lam = (_WAVELENGTHS[wavelength] if isinstance(wavelength, str)
                   else float(wavelength))
            d_vals = lam / (2.0 * np.sin(np.radians(pattern.x) / 2.0))
            k = int(np.argmin(np.abs(d_vals - d_113)))
            if abs(d_vals[k] - d_113) > 0.01:
                k = int(np.argmax(pattern.y))
            value = float(pattern.y[k]) / (st.volume * mass)
        except Exception:
            return None
        if not hasattr(self, "_rir_ref_cache"):
            self._rir_ref_cache = {}
        self._rir_ref_cache[wavelength] = value
        return value

    def load_rir_phases(self):
        """Load confirmed phases into RIR table."""
        if not self.confirmed_phases:
            return QMessageBox.warning(self, "Empty", "Please confirm phases in 'Phase ID' tab first.")
        self.table_rir.blockSignals(True)
        self.table_rir.setRowCount(0)
        idx = self.combo_search_ds.currentIndex()
        ds = self.datasets[idx] if (0 <= idx < len(self.datasets)) else None
        lam = self._ds_lambda(ds)
        tol = self.spin_2th_tol.value()
        for phase in self.confirmed_phases:
            r = self.table_rir.rowCount()
            self.table_rir.insertRow(r)
            it_name = QTableWidgetItem((phase.get("display_label") or phase["name"])[:35])
            # Key the row to the phase's identity, not to its position, so a
            # later rename can find its row without assuming the table and
            # confirmed_phases stayed in step.
            it_name.setData(Qt.ItemDataRole.UserRole, phase["name"])
            it_name.setFlags(Qt.ItemFlag.ItemIsEnabled)
            it_name.setBackground(QColor("#F5F5F5"))
            exp_int = 100.0
            if ds and len(phase["i"]) > 0:
                max_i_idx = np.argmax(phase["i"])
                # The refined cell scaling applies here too: the strongest
                # line has to be looked for where the match actually put it.
                d_100 = phase["d"][max_i_idx] * float(phase.get("d_scale") or 1.0)
                if d_100 > lam / 2.0:
                    th2_100 = np.degrees(2.0 * np.arcsin(lam / (2.0 * d_100)))
                    x_raw = ds["current_x_raw"] if "current_x_raw" in ds else ds["x"]
                    y_raw = ds["current_bg_subtracted_y"] if self.check_apply_bg.isChecked() and "current_bg_subtracted_y" in ds else ds["y"][ds["x"] > 0.001]
                    matched_peak_x = None
                    if "peak_x_vals" in ds and len(ds["peak_x_vals"]) > 0:
                        peaks = np.array(list(ds["peak_x_vals"]))
                        diffs = np.abs(peaks - th2_100)
                        min_idx = np.argmin(diffs)
                        if diffs[min_idx] <= tol:
                            matched_peak_x = peaks[min_idx]
                    if matched_peak_x is not None:
                        nearest_idx = np.argmin(np.abs(x_raw - matched_peak_x))
                        exp_int = y_raw[nearest_idx]
                    else:
                        nearest_idx = np.argmin(np.abs(x_raw - th2_100))
                        if np.abs(x_raw[nearest_idx] - th2_100) <= 0.5:
                            exp_int = y_raw[nearest_idx]
            it_i = QTableWidgetItem(f"{exp_int:.1f}")
            it_rir = QTableWidgetItem("1.00")
            it_wt = QTableWidgetItem("0.0 %")
            it_wt.setFlags(Qt.ItemFlag.ItemIsEnabled)
            it_wt.setBackground(QColor("#FFF9C4"))
            font = it_wt.font()
            font.setBold(True)
            it_wt.setFont(font)
            self.table_rir.setItem(r, 0, it_name)
            self.table_rir.setItem(r, 1, it_i)
            self.table_rir.setItem(r, 2, it_rir)
            self.table_rir.setItem(r, 3, it_wt)
        self.table_rir.blockSignals(False)
        self.calculate_rir()

    def calculate_rir(self, row=None, col=None):
        """Calculate RIR weights dynamically."""
        sum_i_rir = 0.0
        valid_rows = []
        for r in range(self.table_rir.rowCount()):
            try:
                i_val = float(self.table_rir.item(r, 1).text())
                rir_val = float(self.table_rir.item(r, 2).text())
                if rir_val > 0:
                    term = i_val / rir_val
                    sum_i_rir += term
                    valid_rows.append((r, term))
            except ValueError:
                pass
        self.table_rir.blockSignals(True)
        for r, term in valid_rows:
            if sum_i_rir > 0:
                wt_pct = (term / sum_i_rir) * 100.0
                self.table_rir.item(r, 3).setText(f"{wt_pct:.2f} %")
            else:
                self.table_rir.item(r, 3).setText("0.00 %")
        self.table_rir.blockSignals(False)

    # ============================================================
    # TOPAS Export Methods
    # ============================================================

    @staticmethod
    def _topas_phase_label(phase):
        """The name a phase is written under in a TOPAS file.

        It is the name the confirmed list shows: the user's label if they
        renamed the phase, otherwise the search-match name without its
        "[ID nnnn]" disambiguator, which identifies a database record rather
        than the phase. Characters TOPAS would choke on inside a quoted name
        are dropped. Used for both the header and every STR block, so the
        two can no longer disagree about what a phase is called."""
        shown = phase.get("display_label") or re.sub(
            r'\s*\[ID\s+\d+[^\]]*\]', '', str(phase.get("name") or ""))
        return re.sub(r'[^a-zA-Z0-9_\s-]', '', shown).strip()

    def export_to_topas(self):
        """Export confirmed phases to TOPAS .inp file."""
        if not self.confirmed_phases:
            return QMessageBox.warning(self, "Warning", "No phases confirmed!")

        idx = self.combo_search_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return

        ds = self.datasets[idx]
        f_dir = QFileDialog.getExistingDirectory(self, "Save TOPAS Project")
        if not f_dir:
            return

        self.btn_export_topas.setText("DOWNLOADING CIFs...")
        self.btn_export_topas.setEnabled(False)

        self._topas_worker = TopasExportWorker(
            self.confirmed_phases,
            ds,
            f_dir,
            db_paths=self.db_paths
        )

        self._topas_worker.progress.connect(
            lambda value, total, msg: self.btn_export_topas.setText(msg)
        )
        self._topas_worker.finished_export.connect(self._on_topas_done)
        self._topas_worker.error.connect(self._on_topas_error)
        self._topas_worker.start()

    def _on_topas_done(self, cif_data, ds, f_dir):
        """Handle TOPAS export completion - generates complete INP with all phases."""
        self.btn_export_topas.setText("BUILDING .INP...")
        QApplication.processEvents()

        try:
            o_fn = ds['label']
            base_name = o_fn.split('.')[0]

            # Generate INP file only - NO CIF file creation
            inp_fp = os.path.join(f_dir, f"{base_name}_Rietveld.inp")
            missing_cifs = []

            rad, lam = self._ds_radiation_text(ds), self._ds_lambda(ds)
            U, V, W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()

            # The laboratory's calibrated instrument blocks (Stoe STADI-P), picked
            # from the data file name. Only a monochromated Kalpha1 of Cu, Mo or
            # Ag belongs to that instrument: a pattern that still carries its
            # Kalpha2, or any other radiation, keeps the generic block below.
            anode = next((a for a in ("Cu", "Mo", "Ag") if a in rad), None)
            stadip_block = None
            inst_mode = self.combo_instrument.currentData()
            if inst_mode != "blank" and anode is not None and self._ds_doublet(ds) is None:
                parsed_name = stadip_instrument.parse_name(o_fn)
                stadip_block = stadip_instrument.pick_block(
                    anode.lower(), "cap" if parsed_name["kind"] == "cap" else "trans", parsed_name)
                # Automatic: the laboratory's block only for a name that follows
                # the laboratory's convention; any other file gets the template.
                if inst_mode == "auto" and stadip_block is not None and stadip_block[2]:
                    stadip_block = None

            def get_tchz_profile(filename):
                """Get TCHZ profile based on filename pattern."""
                default_tchz = "TCHZ_Peak_Type(pku, 0.00039,pkv, -0.00221,pkw, -0.00146,!pkz, 0.0000,pkx, 0.00957, pky, 0.0001)"
                profiles = {
                    "_fe_fe.": "TCHZ_Peak_Type(!pku, 0.00130319752 min 0,!pkv,  0.000516355932,!pkw, 0.00081649608 min 0,!pkz, 0.0000,!pkx, 0.0238884451,!pky, 0.0001)",
                    "_fe_fl.": "TCHZ_Peak_Type(!pku, 0.00590711399 min 0,!pkv, -0.0133592662,!pkw, 0.00379480658 min 0,!pkz, 0.0000,!pkx, 0.0182574707,!pky, 0.00287813284)",
                    "_fl_fe.": "TCHZ_Peak_Type(!pku, 0.00111794292 min 0,!pkv,  0.00332999143,!pkw, 0.000200615316 min 0,!pkz, 0.0000,!pkx, 0.0258996526,!pky, 0.0001)",
                    "_fl_fl.": "TCHZ_Peak_Type(!pku, 0.00166955289 min 0,!pkv, 0.00313105249,!pkw, 0.000127263586 min 0,!pkz, 0.0000,!pkx, 0.0257846332,!pky, 0.0001)"
                }
                lower_name = filename.lower()
                for pattern, profile in profiles.items():
                    if pattern in lower_name:
                        return profile
                return default_tchz

            with open(inp_fp, 'w', encoding='utf-8') as f:
                # Header
                f.write("'Input file for Rietveld Refinement\n")
                f.write(f"'Created {dt.now().strftime('%d-%b-%Y')} by Araucaria\n")
                f.write("'Phases found: "
                        + ', '.join(self._topas_phase_label(p) or p['name']
                                    for p in self.confirmed_phases) + "\n")
                f.write("r_wp 0\nr_exp 0\nr_p 0\n")
                f.write("weighted_Durbin_Watson 0\n")
                f.write("gof 0\n\n")
                f.write("iters 1000\n")
                f.write("chi2_convergence_criteria 0.001\n")
                f.write("do_errors\n")
                f.write("no_LIMIT_warnings\n\n")

                # CIF macro
                cif_filename = f"{base_name}.cif"
                f.write(f"macro ciffile {{ \"{cif_filename}\" }}\n\n")
                embed_macros = stadip_block is not None and self.check_embed_stadip.isChecked()
                if embed_macros:
                    f.write(stadip_instrument.MACROS + "\n")

                # Data file information
                f.write("'Information on data file here\n")
                f.write(f"xdd {o_fn}\n")
                f.write("\tx_calculation_step = Yobs_dx_at(Xo); convolution_step 4\n")
                f.write("\tbkg @\n    0\n    0\n    0\n    0\n    0\n    0\n\t\n")

                # Radiation settings.
                #
                # These are a description of one real diffractometer, not
                # defaults: the exported file would otherwise hand every
                # user this laboratory's geometry wearing the face of a
                # sensible starting value. The banner below says so inside
                # the .inp itself, where whoever refines it will see it.
                f.write("    '--------------------------------------------------------------\n")
                if stadip_block is not None:
                    text_, note_, warn_ = stadip_block
                    f.write("    'The instrument block below describes ONE SPECIFIC DIFFRACTOMETER:\n")
                    f.write("    'the Stoe STADI-P of the LCCEM (UFABC), Ge(111) incident-beam\n")
                    f.write("    'monochromator, Mythen detector, 191 mm goniometer radius, with\n")
                    f.write("    'lengths, 2theta scale and monochromator angle calibrated on\n")
                    f.write("    'NIST SRM 640d (Cu) and LaB6 660c (Mo, Ag). Widths refined against\n")
                    f.write("    'it are meaningless on another machine: replace the block with\n")
                    f.write("    'your own instrument before trusting any size or strain this\n")
                    f.write("    'refinement reports.\n")
                    f.write(f"    '{'WARNING' if warn_ else 'Block chosen from the data file name'}: {note_}\n")
                else:
                    f.write("    'INSTRUMENT: TO BE FILLED IN. The data file name does not follow the\n")
                    f.write("    'LCCEM convention (or a template was requested), so no calibrated\n")
                    f.write("    'block is written. Complete the commented lines below with the\n")
                    f.write("    'values of YOUR diffractometer before refining.\n")
                f.write("    '--------------------------------------------------------------\n")
                # The emission profile must match what reached the detector.
                # A "weighted avg" radiation that was never Kalpha2-stripped
                # still carries both lines, and refining it against the Kalpha1
                # macro alone misfits every reflection -- worst at high angle,
                # where the doublet splits -- so the pair is written out.
                doublet = self._ds_doublet(ds)

                # Emission line widths (lh, mA) of the Kalpha1 that leaves the
                # Ge(111) monochromator, measured on Si and LaB6 standards on
                # this instrument. The macros below read them from the
                # laboratory's own cuka1/moka1/agka1.lam, as its TOPAS
                # templates do; the .lam files shipped with TOPAS give about
                # 0.50, and refined against that the excess width ends up as
                # microstrain, so the value the file expects is stated beside
                # the macro.
                MONO_KA1_LH = {"Cu": "0.29", "Mo": "0.412", "Ag": "0.117"}

                def emission(anode):
                    if doublet is None:
                        if anode in MONO_KA1_LH and stadip_block is not None:
                            return (f"    {anode}Ka1(0.0001)   ' expects {anode.lower()}ka1.lam with lh "
                                    f"{MONO_KA1_LH[anode]} (measured; stock TOPAS: ~0.50)\n")
                        return f"    {anode}Ka1(0.0001)\n"
                    # An unmonochromated beam carries the tube's natural line
                    # widths; the narrower ones above belong to the
                    # monochromated Kalpha1 only.
                    lam1, lam2, ratio = doublet
                    return ("    'Kalpha1 + Kalpha2: this pattern was not Kalpha2-stripped\n"
                            "    lam ymin_on_ymax 0.0001\n"
                            f"        la 1.0 lo {lam1:.5f} lh 0.5\n"
                            f"        la {ratio:.4f} lo {lam2:.5f} lh 0.5\n")

                if stadip_block is not None:
                    block_text = (stadip_instrument.uses_embedded_macros(stadip_block[0]) if embed_macros
                                  else stadip_block[0])
                    for line_ in block_text.strip("\n").split("\n"):
                        f.write(("    " + line_ if line_.strip() else "") + "\n")
                    if not embed_macros:
                        f.write("    'Needs SS, SS_Capillary, Film_Thickness and Film_Absorption of lccem_stadip.inc "
                                "(TOPAS LCCEM); where it is not included, export again with the macros ticked.\n")
                    f.write(f"    'Kalpha1 line width: {anode}Ka1(0.0001) reads lh from {anode.lower()}ka1.lam, "
                            f"{MONO_KA1_LH[anode]} mA in the laboratory's file (about 0.50 in the one TOPAS ships)\n")
                else:
                    # No calibrated block applies: a template, not values. Every
                    # line that describes the instrument is commented, so the
                    # file cannot be refined by accident with someone else's
                    # geometry; the emission line, which the radiation fixes, is live.
                    em_anode = anode or ("Co" if "Co" in rad else None)
                    if em_anode is not None:
                        f.write(emission(em_anode))
                        f.write("    '(emission profile: check it against your tube and monochromator)\n")
                    else:
                        f.write(f"    'User Defined radiation: {rad}\n")
                        f.write(f"    lam ymin_on_ymax 0.0001 la 1.0 lo {lam:.5f} lh 0.5\n")
                    for line_ in stadip_instrument.TEMPLATE.strip("\n").split("\n"):
                        f.write(("    " + line_ if line_.strip() else "") + "\n")

                f.write("\n")

                # Absorption corrections written as commented options for the generic block;
                # the calibrated blocks carry their own, active ones.
                if stadip_block is None:
                    f.write("    '###Absorption correction for capillaries###\n")
                    f.write("        'prm !packing_density  0.50 min 0.1 max 1.0\n")
                    f.write("        'prm !capdia 0.5 'capillary diameter in mm\n")
                    f.write("        'prm !linab = Get(mixture_MAC) Get(mixture_density_g_on_cm3);:  97.1149244`_0.0257935235\n")
                    f.write("        'prm muR  = (capdia/20)*linab*packing_density;:  1.21393656`_0.000322419043\n")
                    f.write("        'Cylindrical_I_Correction(muR)          ' capillary linear absorption \n")
                    f.write("    \n")
                    # The convergent-beam capillary convolution of Coelho & Rowles
                    # (2017) is the more complete alternative for a capillary: one
                    # or the other, never both. Its focal length was calibrated per
                    # tube in the laboratory's templates (Cu on Si, Ag on LaB6);
                    # for Mo, or any other anode, it defaults to the goniometer
                    # radius and is left commented twice.
                    focal = {"Cu": "        'capillary_focal_length_mm 280 ' calibrated on Si, 0.56 mm capillary\n",
                             "Ag": "        'capillary_focal_length_mm 137 ' calibrated on LaB6, 0.5 mm capillary\n"}
                    cap_anode = next((a for a in ("Cu", "Mo", "Ag") if a in rad), None)
                    f.write("    '###Capillary aberration (Coelho & Rowles 2017), convergent beam -- CAPILLARY SAMPLES ONLY###\n")
                    f.write("    '(more accurate alternative to Cylindrical_I_Correction: use ONE of the two, not both)\n")
                    f.write("        'prm !packing_density_cap  0.50 min 0.1 max 1.0\n")
                    f.write("        'capillary_diameter_mm !capdia_mm 0.5\n")
                    f.write("        'capillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; ' Rietveld (str phases)\n")
                    f.write("        ''capillary_u_cm_inv @ 30 min 0.1 max 500 ' Peak fit / Pawley (no str phase): refine mu (cm-1)\n")
                    f.write("        'capillary_convergent_beam\n")
                    f.write(focal.get(cap_anode,
                                      "        ''capillary_focal_length_mm 191 ' default = goniometer radius (not calibrated)\n"))
                    f.write("        'capillary_xy_n 40\n")
                    f.write("    \n")
                    f.write("    '###Absorption correction for transmission### \n")
                    f.write("        'Absorption_With_Sample_Thickness_mm_Shape_Intensity_Stoe (@, 10 , @ , 0.1)\n\n")

                # Process each confirmed phase
                for i, ph in enumerate(self.confirmed_phases, start=1):
                    cid = str(ph.get("cod_id", ""))
                    name = ph.get("name", f"Phase_{i}")

                    clean_name = re.sub(r'[^a-zA-Z0-9_\s-]', '', name)
                    clean_name = clean_name.strip()
                    if not clean_name:
                        clean_name = f"Phase_{i}"

                    # The phase goes into the refinement under the name the
                    # confirmed list shows: the user's label if they renamed
                    # it, otherwise the search-match name without its
                    # "[ID nnnn]" disambiguator. Only a renamed phase used to
                    # get its name through; any other took the formula the
                    # converter assembles from the CIF's atom sites, in Hill
                    # order, so a phase listed as "Y2O3" -- and headed "Y2O3"
                    # in this same file -- was refined as "O3Y2". Renaming it
                    # to the text it already had did not help either, since
                    # Qt reports no change for an unchanged edit.
                    str_label = self._topas_phase_label(ph) or None

                    cif_text = cif_data.get(cid, "") or cif_data.get(str(cid), "")
                    is_cif = bool(cif_text) and 'data_' in cif_text[:2000]

                    if is_cif:
                        try:
                            str_content = parse_cif_for_topas(cif_text, i, phase_name=str_label)
                            f.write(f"'Structural information from {cid}.cif\n")
                            f.write(str_content)
                            f.write("\n")
                        except Exception as e:
                            print(f"Error parsing CIF for {name}: {e}")
                            missing_cifs.append(f"{name} (COD {cid}) - parsing error")
                            f.write(f"'Phase: {name} (COD {cid}) - MINIMAL STRUCTURE\n")
                            f.write(f"\tSTR(P1:{i}, \"{str_label or clean_name}\")\n")
                            f.write(f"\t\tCubic(lpa{i} 5.000000)\n")
                            f.write("\t\tMVW(0, 0, 0)\n")
                            f.write("\t\tsite Atom1  num_posns 0  x 0.000000 y 0.000000 z 0.000000 occ Atom 1.0000 beq 1\n")
                            f.write("\n")
                    else:
                        missing_cifs.append(f"{name} (COD {cid})")
                        f.write(f"'Phase: {name} (COD {cid}) - NO CIF FOUND\n")
                        f.write(f"\tSTR(P1:{i}, \"{str_label or clean_name}\")\n")
                        f.write(f"\t\tCubic(lpa{i} 5.000000)\n")
                        f.write("\t\tMVW(0, 0, 0)\n")
                        f.write("\t\tsite Atom1  num_posns 0  x 0.000000 y 0.000000 z 0.000000 occ Atom 1.0000 beq 1\n")
                        f.write("\n")

                    f.write("    scale @ 0.0001\n")
                    f.write("    r_bragg 0\n")
                    f.write("    Phase_Density_g_on_cm3(0)\n\n")
                    # "!" marks it fixed. Without it TOPAS treats a `local` as
                    # refinable, and it was: a refinement of the exported file
                    # came back with these written as "1`", the trailing
                    # backtick being how TOPAS marks a parameter it refined.
                    # Nothing reads CIF_PHASE_ID, so the effect was only to
                    # carry three unbounded parameters through every
                    # refinement and into the correlation matrix -- but an
                    # unbounded refined parameter with no purpose has no place
                    # in a file handed to someone else. TOPAS's own templates
                    # write fixed locals this way.
                    f.write(f"    local !CIF_PHASE_ID {i}\n\n")
                    f.write("    'Refine sample size/strain contributions from the pure Fundamental Parameters peak shape (Slit_Width above), not a fitted TCHZ\n")
                    f.write(f"    LVol_FWHM_CS_G_L(1, 100, 0.89, 100, csgc{i}, 100, cslc{i}, 100)\n")
                    f.write(f"    e0_from_Strain( 0.001, sgc{i}, 0.001, slc{i}, 0.001)\n\n")

                # Instrument resolution function. TCHZ_Peak_Type is commented out by
                # default and Slit_Width(0.05) is used instead (added above, in the
                # radiation block): refining an empirical TCHZ profile alongside
                # LVol_FWHM_CS_G_L/e0_from_Strain showed strong correlation with the
                # fitted crystallite size and microstrain, biasing those results.
                # Running pure Fundamental Parameters (no TCHZ) removed that
                # correlation and gave a markedly better refinement on a Si standard.
                # Uncomment the TCHZ_Peak_Type line below to go back to a fitted
                # peak-shape profile if a given sample/instrument needs it.
                tchz_profile = get_tchz_profile(o_fn)

                if abs(U - 0.0059) < 0.0001 and abs(V + 0.0133) < 0.0001 and abs(W - 0.0037) < 0.0001:
                    f.write("  for strs {\n")
                    f.write(f"'    {tchz_profile}\n")
                    f.write("  }\n\n")
                else:
                    f.write("  for strs {\n")
                    f.write(f"'    TCHZ_Peak_Type(!pku, {U:.10f} min 0,!pkv, {V:.10f},!pkw, {W:.10f} min 0,!pkz, 0.0000,!pkx, 0.0182574707,!pky, 0.00287813284)\n")
                    f.write("  }\n\n")

                f.write("'Out_pdCIF(ciffile, \"proc\")\n")

            msg = "TOPAS Project created successfully!"
            msg += "\n\nIMPORTANT: The original data file was NOT modified."
            msg += "\nThe CIF file will be generated by TOPAS during refinement."

            if missing_cifs:
                msg += "\n\nWARNING: CIF not found or parsing error for:\n- " + "\n- ".join(missing_cifs[:10])
                if len(missing_cifs) > 10:
                    msg += f"\n- ... and {len(missing_cifs)-10} more"
                msg += "\n\nThese phases will use minimal structures. Please add CIF manually."

            QMessageBox.information(self, "Success", msg)

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.warning(self, "Export Error", f"Failed:\n{e}")
        finally:
            self.btn_export_topas.setText("EXPORT TO TOPAS (.inp)")
            self.btn_export_topas.setEnabled(True)

    def _on_topas_error(self, err_msg):
        """Handle TOPAS export error."""
        QMessageBox.critical(self, "Error", f"Failed to download CIFs:\n{err_msg}")
        self.btn_export_topas.setText("EXPORT TO TOPAS (.inp)")
        self.btn_export_topas.setEnabled(True)

    # ============================================================
    # Kinetics and Thermal Extraction Methods
    # ============================================================

    def extract_kinetics(self):
        """Extract peak evolution from in-situ datasets."""
        if not self.datasets:
            return QMessageBox.warning(self, "No Data", "Please load in-situ datasets first.")
        targets = []
        if self.chk_kin1.isChecked():
            targets.append((1, self.spin_kin_t1.value()))
        if self.chk_kin2.isChecked():
            targets.append((2, self.spin_kin_t2.value()))
        if self.chk_kin3.isChecked():
            targets.append((3, self.spin_kin_t3.value()))
        if not targets:
            return QMessageBox.warning(self, "No Target", "Enable at least one target peak.")
        window = self.spin_kin_window.value()
        results = {t_id: {'temps': [], 'areas': [], 'shifts': [], 'scans': []} for t_id, _ in targets}
        seen_units = set()
        try:
            integrator = np.trapezoid
        except AttributeError:
            integrator = np.trapz

        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            # Angle and counts masked together. current_x_raw is already
            # masked (x > 0.001) while ds["y"] is not, so pairing the two
            # shifted every count by the number of junk points some formats
            # put at the start of a scan.
            keep = np.asarray(ds["x"]) > 0.001
            x_raw = np.asarray(ds["x"], dtype=float)[keep]
            y_val = np.asarray(ds["y"], dtype=float)[keep]
            if x_raw.size < 2:
                continue

            if ds.get("series_value") is not None:
                temp, series_unit = float(ds["series_value"]), (ds.get("series_unit") or None)
            else:
                temp, series_unit = parse_series_variable(ds['label'], fallback=i + 1)
            if series_unit:
                seen_units.add(series_unit)

            for t_id, target in targets:
                mask = (x_raw >= target - window) & (x_raw <= target + window)
                if not np.any(mask):
                    continue
                xs = x_raw[mask]
                ys = y_val[mask]

                fallback_x0 = xs[np.argmax(ys)] if len(ys) > 0 else target
                fallback_area = integrator(ys, x=xs) if len(ys) > 1 else 0.0

                try:
                    if len(xs) >= 5:
                        idx_max = np.argmax(ys)
                        x0_guess = xs[idx_max]
                        I0_guess = max(ys[idx_max] - np.min(ys), 1e-5)
                        bg_guess = np.min(ys)
                        p0 = [x0_guess, I0_guess, 0.1, 0.5, 0.0, 0.0, bg_guess]
                        b_lower = [x0_guess - window, 0, 0.01, 0.0, -0.9, -np.inf, -np.inf]
                        b_upper = [x0_guess + window, np.inf, 2.0, 1.0, 0.9, np.inf, np.inf]
                        popt, _ = curve_fit(multi_pseudo_voigt, xs, ys, p0=p0, bounds=(b_lower, b_upper), maxfev=2500)
                        px0, pI0, pfwhm, peta, pA = popt[0:5]
                        area = pI0 * (peta * (pfwhm/2) * np.pi + (1-peta) * (pfwhm/2) * np.sqrt(np.pi / np.log(2)))
                        center = px0
                    else:
                        area, center = fallback_area, fallback_x0
                except Exception:
                    area, center = fallback_area, fallback_x0

                results[t_id]['temps'].append(temp)
                results[t_id]['areas'].append(area)
                results[t_id]['shifts'].append(center)
                results[t_id]['scans'].append(i)

        self._last_kinetics_data = results
        # A series labelled in minutes/seconds is isothermal and supports an
        # Avrami fit; one labelled in C/K is a temperature ramp and does not.
        self._kinetics_unit = next(iter(seen_units)) if len(seen_units) == 1 else None
        self.fig_kin.clf()
        ax1 = self.fig_kin.add_subplot(111)
        ax2 = ax1.twinx()
        colors = {1: '#D32F2F', 2: '#1976D2', 3: '#388E3C'}
        active_targets = [(t_id, target) for t_id, target in targets if results[t_id]['temps']]
        relative = len(active_targets) > 1
        lines = []
        for t_id, target in active_targets:
            c = colors[t_id]
            t_data = results[t_id]
            areas = np.array(t_data['areas'])
            shifts = np.array(t_data['shifts'])
            if relative:
                area_plot = 100.0 * areas / areas[0] if areas[0] != 0 else areas
                shift_plot = shifts - shifts[0]
                area_label = f'Area % (Peak ~{target}°)'
                shift_label = f'Δ2θ (Peak ~{target}°)'
            else:
                area_plot = areas
                shift_plot = shifts
                area_label = f'Area (Peak ~{target}°)'
                shift_label = f'Pos ~{target}°'
            l_area, = ax2.plot(t_data['temps'], area_plot, 's-', color=c, label=area_label, linewidth=2)
            l_shift, = ax1.plot(t_data['temps'], shift_plot, 'o--', color=c, alpha=0.4, label=shift_label, linewidth=1)
            lines.extend([l_area, l_shift])
        ax1.set_xlabel(series_axis_label(seen_units), fontsize=self.spin_f_label.value())
        if relative:
            ax1.set_ylabel('Δ2θ from first scan (°)', color='#555555', fontsize=self.spin_f_label.value(), fontweight='bold')
            ax2.set_ylabel('Integrated Area (% of first scan)', color='#111111', fontsize=self.spin_f_label.value(), fontweight='bold')
        else:
            ax1.set_ylabel('Peak position, 2θ (°)', color='#555555', fontsize=self.spin_f_label.value(), fontweight='bold')
            ax2.set_ylabel('Integrated Area (a.u.)', color='#111111', fontsize=self.spin_f_label.value(), fontweight='bold')
        if lines:
            labels = [l.get_label() for l in lines]
            ax1.legend(lines, labels, loc='best', frameon=False, fontsize=8)
        ax1.grid(True, ls=':', alpha=0.6)
        self.canvas_kin.draw_idle()
        self._set_plot_tab(3)

    @staticmethod
    def _transformed_fraction(x, area):
        """Transformed fraction alpha from an integrated peak area series.

        Peak area is proportional to the amount of the phase producing that
        reflection, so alpha is the area normalised between its own start and
        end plateau: a reflection that grows gives alpha rising 0 -> 1, one
        that disappears gives the same curve for the phase consuming it. The
        direction is taken from the data rather than asked of the user.
        """
        x, area = np.asarray(x, float), np.asarray(area, float)
        # Use only the leading monotonic run of the series. A non-ambient run
        # routinely ends by returning to its starting temperature to check
        # reversibility -- STOE's controller writes exactly that programme --
        # and those points belong to a separate branch, not to the ramp. Left
        # in, they put two different areas at one temperature, so the
        # transformed fraction stops being monotonic and every characteristic
        # temperature read off it collapses onto the repeated value (measured:
        # a real 13-point run reported onset, half and end all as 300 K for a
        # transformation that plainly happens between 340 and 370 K).
        if x.size >= 2:
            step = np.sign(x[1] - x[0])
            keep = x.size
            for i in range(1, x.size):
                if step != 0 and np.sign(x[i] - x[i - 1]) != step:
                    keep = i
                    break
            x, area = x[:keep], area[:keep]
        order = np.argsort(x)
        x, area = x[order], area[order]
        if x.size < 3:
            return None
        a_start, a_end = float(area[0]), float(area[-1])
        span = a_end - a_start
        if abs(span) < 1e-12 or not np.isfinite(span):
            return None
        alpha = (area - a_start) / span
        growing = span > 0
        return x, np.clip(alpha, 0.0, 1.0), growing

    def analyse_kinetics(self):
        """Quantify the transformation behind the extracted peak evolution."""
        data = getattr(self, "_last_kinetics_data", None)
        if not data:
            return QMessageBox.information(
                self, "No Kinetics Data",
                "Run 'Extract Peak Evolution' first — this analyses what it produces."
            )

        unit = getattr(self, "_kinetics_unit", None)
        is_time = unit in _TIME_UNITS
        axis_name = {"C": "°C", "K": "K"}.get(unit, unit or "scan index")

        report = []
        for t_id, d in sorted(data.items()):
            if not d.get("temps") or len(d["temps"]) < 3:
                continue
            got = self._transformed_fraction(d["temps"], d["areas"])
            if got is None:
                report.append(f"Target {t_id}: peak area does not change over the series — "
                              f"nothing to analyse (the phase is present and constant, or absent).")
                continue
            x, alpha, growing = got
            direction = "forming" if growing else "disappearing"

            lines = [f"Target {t_id}  ({direction} phase)"]
            # Characteristic points, read off the alpha curve by interpolation.
            # np.interp needs its x-array increasing; alpha comes from real
            # measurements and can dip. Interpolate on the running maximum so
            # a noisy step cannot invert the read-off, and only between the
            # two points that actually bracket the level.
            alpha_mono = np.maximum.accumulate(alpha)
            for frac, name in ((0.05, "onset (α=0.05)"), (0.50, "half (α=0.50)"), (0.95, "end (α=0.95)")):
                if alpha_mono.max() >= frac >= alpha_mono.min():
                    lines.append(f"    {name:<16} {np.interp(frac, alpha_mono, x):.1f} {axis_name}")
                else:
                    lines.append(f"    {name:<16} not reached within the measured series")

            if is_time:
                # Isothermal series -> Avrami/JMAK: alpha = 1 - exp(-(k t)^n).
                # Fitted in the linearised form ln(-ln(1-alpha)) = n ln t + n ln k,
                # restricted to the 0.05-0.95 window where the double logarithm
                # is numerically meaningful and the model is normally applied.
                m = (alpha > 0.05) & (alpha < 0.95) & (x > 0)
                if np.count_nonzero(m) >= 3:
                    yy = np.log(-np.log(1.0 - alpha[m]))
                    xx = np.log(x[m])
                    n, intercept = np.polyfit(xx, yy, 1)
                    k = float(np.exp(intercept / n)) if n != 0 else float("nan")
                    resid = yy - (n * xx + intercept)
                    ss_res = float(np.sum(resid ** 2))
                    ss_tot = float(np.sum((yy - yy.mean()) ** 2))
                    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
                    lines.append(f"    Avrami exponent n = {n:.2f}   rate constant k = {k:.4g} {axis_name}⁻¹   (R² = {r2:.3f})")
                    lines.append(f"    {self._avrami_reading(n)}")
                else:
                    lines.append("    too few points inside 0.05 < α < 0.95 for an Avrami fit")
            report.append("\n".join(lines))

        if not report:
            return QMessageBox.information(
                self, "Kinetics",
                "At least three scans with a measurable peak area are needed."
            )

        note = (
            "\n\nHow to read this\n"
            "α is the transformed fraction, taken as the integrated peak area normalised "
            "between the first and last scan, so α = 0 is the starting state and α = 1 the "
            "final one. It assumes the series brackets the whole transformation: if the peak "
            "is still changing in the last scan, α = 1 marks the end of the measurement, not "
            "the end of the transformation, and every value below is scaled accordingly."
        )
        if is_time:
            note += (
                "\n\nThe Avrami fit\n"
                "The Johnson–Mehl–Avrami–Kolmogorov (JMAK) model describes an isothermal "
                "transformation that proceeds by nucleation and growth as\n"
                "        α(t) = 1 − exp[−(k t)ⁿ]\n"
                "Taking logarithms twice linearises it,\n"
                "        ln[−ln(1−α)] = n ln t + n ln k\n"
                "so n is the slope of that plot and k follows from the intercept. The fit here "
                "uses only 0.05 < α < 0.95, where the double logarithm is numerically stable and "
                "where the model is conventionally applied.\n\n"
                "n carries the mechanism: it is the sum of a growth-dimensionality term (1, 2 or 3) "
                "and a nucleation term (0 for a fixed number of nuclei present from the start, 1 for "
                "nuclei appearing at a constant rate throughout). This is why n ≈ 3 and n ≈ 4 both "
                "indicate three-dimensional growth and differ only in whether nucleation continues. "
                "k is the overall rate constant, in reciprocal units of the series axis.\n\n"
                "Check the R² before quoting either number, and read a visibly curved plot as the "
                "mechanism changing partway through rather than as a fit to be forced — the model "
                "assumes one mechanism, randomly located nuclei and no impingement effects beyond "
                "those it already accounts for.\n\n"
                "References: Kolmogorov (1937) Izv. Akad. Nauk SSSR Ser. Mat. 1, 355; "
                "Johnson & Mehl (1939) Trans. AIME 135, 416; "
                "Avrami (1939) J. Chem. Phys. 7, 1103; (1940) 8, 212; (1941) 9, 177."
            )
        else:
            note += (
                "\n\nThis is a temperature series, so no Avrami analysis is reported: the JMAK "
                "model describes isothermal transformation against time. Quote the characteristic "
                "temperatures instead. To obtain an activation energy, measure the same "
                "transformation at several heating rates and apply a Kissinger or isoconversional "
                "analysis to the resulting shift in transformation temperature."
            )

        QMessageBox.information(self, "Transformation Kinetics", "\n\n".join(report) + note)

    @staticmethod
    def _avrami_reading(n):
        """Plain-language reading of an Avrami exponent, with its caveat."""
        # Deliberately hedged: these assignments are the textbook readings for
        # integer n, and a measured exponent lands between them often enough
        # that stating one mechanism outright would overstate what a single
        # series can support.
        if n < 0.8:
            return "below 1 — diffusion-controlled thickening or coarsening of existing nuclei."
        if n < 1.3:
            return "near 1 — one-dimensional growth with nucleation sites saturated early."
        if n < 1.8:
            return "between 1 and 2 — 1-D growth with some continuing nucleation, or mixed geometry."
        if n < 2.3:
            return "near 2 — two-dimensional (plate or disc) growth from a fixed nuclei count."
        if n < 2.8:
            return "between 2 and 3 — 2-D growth with continuing nucleation, or mixed geometry."
        if n < 3.3:
            return "near 3 — three-dimensional growth from a fixed number of nuclei."
        if n < 3.8:
            return "between 3 and 4 — 3-D growth with some continuing nucleation."
        return "4 or above — three-dimensional growth with continuous nucleation."

    def export_kinetics_csv(self):
        """Export kinetics data to CSV file."""
        if not getattr(self, '_last_kinetics_data', None):
            return QMessageBox.warning(self, "No Data", "Extract peak kinetics first.")
        f, _ = QFileDialog.getSaveFileName(self, "Export Kinetics Data", "Kinetics_Evolution.csv", "CSV Files (*.csv)")
        if not f:
            return
        try:
            with open(f, 'w', encoding='utf-8') as file:
                results = self._last_kinetics_data
                targets = sorted(results.keys())
                header = ["Temperature_or_Scan"]
                for t_id in targets:
                    header.extend([f"T{t_id}_Position_2Theta", f"T{t_id}_Integrated_Area"])
                file.write(",".join(header) + "\n")
                # One row per scan, with each target's values looked up for
                # that scan. A target whose window falls outside some scan has
                # no value there, and pairing the lists by position shifted
                # its later values onto the wrong temperatures.
                temp_of, value_of = {}, {}
                for t_id in targets:
                    r = results[t_id]
                    scans = r.get('scans') or list(range(len(r['temps'])))
                    for k, scan in enumerate(scans):
                        temp_of.setdefault(scan, r['temps'][k])
                        value_of[(t_id, scan)] = (r['shifts'][k], r['areas'][k])
                for scan in sorted(temp_of):
                    row = [f"{temp_of[scan]:.2f}"]
                    for t_id in targets:
                        if (t_id, scan) in value_of:
                            shift, area = value_of[(t_id, scan)]
                            row.extend([f"{shift:.5f}", f"{area:.4f}"])
                        else:
                            row.extend(["", ""])
                    file.write(",".join(row) + "\n")
            QMessageBox.information(self, "Success", "Kinetics data exported.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to export data:\n{e}")

    # ============================================================
    # Microstructure Methods (WH Plot, Scherrer)
    # ============================================================

    @staticmethod
    def weighted_line_fit(x, y, sy=None):
        """Least-squares straight line through (x, y), weighted by 1/sy^2.

        Returns (slope, intercept, sigma_slope, sigma_intercept, chi2_red,
        weighted) -- `weighted` says whether the uncertainties were usable.

        Points whose uncertainty is missing, zero or non-finite make a
        weighted fit meaningless, so the whole set falls back to an ordinary
        unweighted fit rather than silently inventing weights for them. In
        that fallback the scatter about the line is the only error estimate
        there is, and the parameter errors come entirely from it.

        With usable weights the errors are scaled by the square root of the
        reduced chi-squared whenever that exceeds one -- the convention a
        Rietveld esd follows: points scattering by more than their own error
        bars earn the line correspondingly larger errors. Below one the
        scaling is not applied, because a chi-squared under one says the
        data agree with their uncertainties better than expected, not that
        the line is known better than they allow.

        With exactly two points the line passes through them both, dof is
        zero and no uncertainty exists; the errors come back as nan and
        chi2_red as nan, which the caller reports rather than hides.
        """
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        n = x.size
        if n < 2:
            return (np.nan,) * 5 + (False,)
        w = None
        if sy is not None:
            sy = np.asarray(sy, dtype=float)
            if sy.size == n and np.all(np.isfinite(sy)) and np.all(sy > 0):
                w = 1.0 / sy ** 2
        weighted = w is not None
        if w is None:
            w = np.ones(n)
        S = np.sum(w)
        Sx = np.sum(w * x)
        Sy = np.sum(w * y)
        Sxx = np.sum(w * x * x)
        Sxy = np.sum(w * x * y)
        delta = S * Sxx - Sx * Sx
        if abs(delta) < 1e-30:
            return (np.nan,) * 5 + (weighted,)
        slope = (S * Sxy - Sx * Sy) / delta
        intercept = (Sxx * Sy - Sx * Sxy) / delta
        var_slope = S / delta
        var_intercept = Sxx / delta
        dof = n - 2
        resid = y - (slope * x + intercept)
        chi2 = float(np.sum(w * resid ** 2))
        chi2_red = chi2 / dof if dof > 0 else np.nan
        if dof > 0:
            if weighted:
                # Scale the errors up when the points scatter by more than
                # their own error bars, never down. A reduced chi-squared
                # below one means the data agree with their uncertainties
                # better than expected; the errors propagated from the
                # weights alone are then already the honest answer, and
                # multiplying them by that chi-squared understates them.
                # Scaling in both directions produced a three-point fit
                # reported as 61.99 +/- 0.05 nm -- a precision no powder
                # pattern supports -- because its residuals happened to
                # fall well inside the error bars.
                scale = max(chi2_red, 1.0)
            else:
                # Unweighted: the only error estimate available is the
                # scatter of the points about the line itself.
                scale = chi2 / dof
            var_slope *= scale
            var_intercept *= scale
        else:
            var_slope = var_intercept = np.nan
        return (slope, intercept, float(np.sqrt(var_slope)) if np.isfinite(var_slope) else np.nan,
                float(np.sqrt(var_intercept)) if np.isfinite(var_intercept) else np.nan,
                chi2_red, weighted)

    @staticmethod
    def format_with_error(value, sigma, unit="", decimals=None):
        """A value and its uncertainty, with the value rounded to match."""
        if not np.isfinite(value):
            return "N/A"
        if sigma is None or not np.isfinite(sigma) or sigma <= 0:
            return f"{value:.{decimals if decimals is not None else 3}g}{unit}"
        # Round the value to the same decimal place as the first significant
        # figure of the error, which is how an esd is normally quoted.
        import math as _m
        d = max(0, -int(_m.floor(_m.log10(sigma))))
        return f"{value:.{d}f} ± {sigma:.{d}f}{unit}"

    @staticmethod
    def _wh_reading(data, fit, K, lam, U, V, W):
        """A few sentences saying what one phase's Williamson-Hall line means.

        `data` holds the phase's points (x = 4 sin th, y = beta cos th, th2,
        sy); `fit` is (slope, intercept, s_slope, s_intercept, chi2_red,
        weighted) from weighted_line_fit. Only what the fit supports is
        said: a slope or intercept within two standard errors of zero is
        reported as not resolved, with the bound it does set, rather than
        read as a value; the division between size and strain is given only
        when both terms are resolved and positive.
        """
        slope, icpt, s_slope, s_icpt, chi2_red, weighted = fit
        x = np.asarray(data["x"], dtype=float)
        th2 = np.asarray(data["th2"], dtype=float)
        n = x.size
        lo, hi = int(np.argmin(x)), int(np.argmax(x))
        errors = np.isfinite(s_slope) and np.isfinite(s_icpt)
        out = []

        # Lever arm: how well the reflections separate slope from intercept.
        # Their correlation depends on the angles alone, r = -sum(w x) /
        # sqrt(sum(w) sum(w x^2)), and near -1 the line can pivot about the
        # points, so an unresolved slope is then no evidence of zero strain.
        sy = np.asarray(data.get("sy", []), dtype=float)
        w = 1.0 / sy ** 2 if (weighted and sy.size == n and np.all(np.isfinite(sy))
                              and np.all(sy > 0)) else np.ones(n)
        denom = np.sqrt(np.sum(w) * np.sum(w * x * x))
        r = -float(np.sum(w * x)) / float(denom) if (errors and denom > 0) else 0.0
        pivots = abs(r) > 0.95

        # Slope: microstrain.
        if not errors:
            out.append("With two reflections the line passes through both exactly, so "
                       "neither slope nor intercept can be tested against zero.")
        elif slope > 2.0 * s_slope:
            out.append(f"<b>Slope.</b> The broadening grows with angle faster than size "
                       f"alone allows: the positive slope is microstrain, a spread of "
                       f"lattice spacings Δd/d of about {slope * 100:.3f}%.")
        elif slope < -2.0 * s_slope:
            out.append("<b>Slope.</b> Negative beyond its uncertainty, which no physical "
                       "strain produces: the corrected widths shrink with angle. The usual "
                       "causes are an instrumental function that removes too much width at "
                       "high angle (fit U, V, W from a standard measured on this instrument), "
                       "a reflection assigned to the wrong phase, or anisotropic broadening "
                       "folded into one line (set an hkl direction per peak). Neither size "
                       "nor strain from this line should be quoted.")
        else:
            bound = (abs(slope) + 2.0 * s_slope) * 100.0
            if pivots:
                out.append(f"<b>Slope.</b> Zero within its uncertainty, but that is weak "
                           f"evidence here (see leverage): strain up to about {bound:.3f}% "
                           f"would go unnoticed over this angular range.")
            else:
                out.append(f"<b>Slope.</b> Zero within its uncertainty: the widths do not "
                           f"grow with angle beyond what their error bars allow, so no "
                           f"microstrain is resolved (below about {bound:.3f}%), and the "
                           f"broadening is read as size alone.")

        # Intercept: size.
        if errors and not slope < -2.0 * s_slope:
            if icpt <= 2.0 * s_icpt:
                upper = icpt + 2.0 * s_icpt
                bound = f", at least about {K * lam / upper / 10.0:.0f} nm" if upper > 0 else ""
                rest = (" What broadening there is, is strain." if slope > 2.0 * s_slope else
                        " With the slope unresolved too, these peaks are no broader than "
                        "the instrument within their uncertainties.")
                out.append(f"<b>Intercept.</b> Zero within its uncertainty: the crystallites "
                           f"are too large for their size to broaden these peaks measurably"
                           f"{bound}.{rest}")
            else:
                d_nm = K * lam / icpt / 10.0
                th_mid = np.radians(float(np.median(th2)) / 2.0)
                beta_size = np.degrees(icpt / np.cos(th_mid))
                tan_mid = np.tan(th_mid)
                inst = U * tan_mid ** 2 + V * tan_mid + W
                text = (f"<b>Intercept.</b> The angle-independent part gives a crystallite "
                        f"size of {d_nm:.0f} nm, the volume-weighted column length along the "
                        f"diffraction vector for K = {K:.2f}.")
                if inst > 0:
                    ratio = beta_size / np.sqrt(inst)
                    if ratio < 0.25:
                        text += (f" The size broadening is only {ratio * 100:.0f}% of the "
                                 f"instrumental width at {np.median(th2):.0f}° 2θ, near the "
                                 f"limit of what subtracting the instrument can resolve: small "
                                 f"changes in U, V, W move this size a lot.")
                out.append(text)

        # How the physical broadening divides between the two terms.
        if errors and slope > 2.0 * s_slope and icpt > 2.0 * s_icpt and n >= 2:
            f_lo = icpt / (icpt + slope * x[lo]) * 100.0
            f_hi = icpt / (icpt + slope * x[hi]) * 100.0
            out.append(f"<b>Division.</b> Size accounts for {f_lo:.0f}% of the physical "
                       f"broadening at {th2[lo]:.1f}° 2θ and {f_hi:.0f}% at {th2[hi]:.1f}°; "
                       f"strain takes the rest, and more of it the higher the angle.")

        if pivots:
            out.append(f"<b>Leverage.</b> Size and strain are strongly correlated "
                       f"(r = {r:.2f}): the {n} reflections span only {th2[lo]:.1f}–"
                       f"{th2[hi]:.1f}° 2θ, so the line can pivot about them, trading one "
                       f"for the other. A reflection at higher angle would separate them.")

        # Scatter about the line.
        if weighted and np.isfinite(chi2_red):
            if chi2_red > 2.0:
                out.append(f"<b>Scatter.</b> The points lie {np.sqrt(chi2_red):.1f} times "
                           f"further from the line than their error bars predict "
                           f"(χ²<sub>red</sub> = {chi2_red:.1f}): a straight line does not "
                           f"describe them fully — anisotropic broadening, an overlapped or "
                           f"misassigned peak — and the quoted errors were widened to match.")
            elif chi2_red < 0.3:
                out.append(f"<b>Scatter.</b> The points lie closer to the line than their "
                           f"error bars predict (χ²<sub>red</sub> = {chi2_red:.2f}); the peak "
                           f"uncertainties are generous, and the quoted errors are kept at "
                           f"their propagated size rather than shrunk.")
            else:
                out.append(f"<b>Scatter.</b> The points scatter about the line as their "
                           f"error bars predict (χ²<sub>red</sub> = {chi2_red:.2f}).")
        return " ".join(out)

    def calculate_microstructure(self):
        """Calculate microstructure using Williamson-Hall method."""
        idx = self.combo_micro_ds.currentIndex()
        if idx < 0 or idx >= len(self.datasets):
            return
        ds = self.datasets[idx]
        if "fits" not in ds or len(ds["fits"]) == 0:
            return QMessageBox.warning(self, "No Peaks", "Fit a peak first.")
        K, lam = self.spin_k_factor.value(), self._ds_lambda(ds)
        U, V, W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()
        # Refuse to report a size and strain that were silently computed with
        # no instrumental correction. Where U tan^2(th) + V tan(th) + W is
        # negative the width cannot be evaluated and was previously clamped to
        # zero, so every peak in that range was deconvoluted against an
        # instrument contributing nothing -- which makes the crystallite size
        # come out far too small with no indication that anything is wrong.
        bad = self.caglioti_invalid_range(U, V, W)
        if bad is not None:
            fitted = [f["x0"] for f in ds["fits"]
                      if bad[0] <= f.get("x0", -1) <= bad[1]]
            if fitted:
                lo, hi = bad
                # Wording matters here, because the obvious reading of this
                # warning is wrong. A negative interval is the SYMPTOM, not
                # the whole problem: a parabola that dips below zero is
                # under-estimating the instrumental width across its entire
                # span, not only where it goes negative. Checked on a
                # synthetic sample of known size analysed with such a set,
                # the crystallite size came out 12% low even when NOT ONE
                # fitted peak lay inside the negative interval. Telling the
                # user only about the peaks in the interval would invite
                # them to work around it by choosing peaks outside, which
                # does not help.
                if QMessageBox.warning(
                        self, "Instrumental Resolution Is Not Usable",
                        f"U tan²θ + V tanθ + W goes negative between {lo:.1f}° and "
                        f"{hi:.1f}° 2θ, where {len(fitted)} of the {len(ds['fits'])} "
                        f"fitted peaks lie. An instrumental width cannot be negative, "
                        f"so these coefficients do not describe any real "
                        f"diffractometer.\n\n"
                        f"Inside that interval the width is taken as zero and those "
                        f"peaks are not deconvoluted at all. But the interval is only "
                        f"where the failure is visible: a curve that dips below zero "
                        f"is too low everywhere, so the instrumental contribution is "
                        f"under-estimated at every angle and the measured widths are "
                        f"left too broad. The crystallite size therefore comes out too "
                        f"small — on a test sample of known size, by 12 to 16%, and by "
                        f"12% even with no fitted peak inside the interval. Restricting "
                        f"the fit to peaks outside it is not a way round this.\n\n"
                        f"The microstrain is affected far less in absolute terms "
                        f"(of order 0.005%), which matters only when the true strain "
                        f"is itself near zero.\n\n"
                        f"Use \"Fit U,V,W from a Standard...\" with a Si, LaB6 or "
                        f"CeO2 pattern measured in the same geometry. Check the values "
                        f"you entered as well: a set whose U and W are sound but whose "
                        f"V is out by a factor of a few is the usual way this "
                        f"happens.\n\n"
                        f"Continue anyway?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    return
        is_gauss = "Gaussian" in self.combo_profile_shape.currentText()
        self.table_micro.setRowCount(0)
        self.ax_wh.clear()
        phase_groups = {}
        any_anisotropic = False
        # A fit whose asymmetry ended on its bound (+/-0.9) did not determine
        # it, and without it there is no symmetric width: such a peak -- in
        # practice a weak or overlapped one -- is left out and named, rather
        # than entering the line at a width near zero.
        pinned = []
        for fit in ds["fits"]:
            if self.check_sym_width.isChecked() and abs(fit.get("A", 0.0)) >= 0.899:
                pinned.append(fit["x0"])
                continue
            p_name = fit.get("combo").currentText() if fit.get("combo") else "Unknown"
            direction = fit.get("combo_dir").currentText() if fit.get("combo_dir") else "Isotropic"
            if "Iso" not in direction:
                any_anisotropic = True
            group_key = p_name if "Iso" in direction else f"{p_name} {direction.split(' ')[0]}"
            if group_key not in phase_groups:
                phase_groups[group_key] = {"x": [], "y": [], "th2": [], "beta": [],
                                           "sy": [], "sx": []}
            # The width and its error follow the chosen definition (see
            # _fit_width); the instrumental function must share it.
            (obs_fwhm, sig_fwhm), th2 = self._fit_width(fit), fit["x0"]
            sig_th2 = fit.get("sigma_x0")
            th_rad = np.radians(th2 / 2.0)
            tan_th = np.tan(th_rad)
            inst_fwhm = np.sqrt(max(U * (tan_th**2) + V * tan_th + W, 1e-9))
            if is_gauss:
                if obs_fwhm <= inst_fwhm:
                    continue
                beta_deg = np.sqrt(obs_fwhm**2 - inst_fwhm**2)
            else:
                beta_deg = obs_fwhm - inst_fwhm
                if beta_deg <= 0:
                    continue
            beta_rad = np.radians(beta_deg)
            x_val = 4.0 * np.sin(th_rad)
            y_val = beta_rad * np.cos(th_rad)
            # Propagate the profile fit's own standard errors through the
            # same two steps. The instrumental width is treated as exact:
            # it comes from a curve refined against many standard peaks, so
            # its contribution is small beside the per-peak fit error, and
            # carrying it would need the U, V, W covariance the Caglioti fit
            # does not currently keep.
            sy_val = sx_val = float('nan')
            if sig_fwhm is not None and np.isfinite(sig_fwhm):
                if is_gauss:
                    # beta = sqrt(FWHM^2 - inst^2)  ->  dbeta/dFWHM = FWHM/beta
                    dbeta = (obs_fwhm / beta_deg) * sig_fwhm if beta_deg > 1e-9 else np.nan
                else:
                    dbeta = sig_fwhm          # beta = FWHM - inst
                if np.isfinite(dbeta):
                    dbeta_rad = np.radians(dbeta)
                    sth_rad = (np.radians(sig_th2 / 2.0)
                               if sig_th2 is not None and np.isfinite(sig_th2) else 0.0)
                    # y = beta cos(th):  both terms kept, though the angular
                    # one is normally negligible against the width one.
                    sy_val = float(np.hypot(np.cos(th_rad) * dbeta_rad,
                                            beta_rad * np.sin(th_rad) * sth_rad))
                    sx_val = float(4.0 * np.cos(th_rad) * sth_rad)
            phase_groups[group_key]["x"].append(x_val)
            phase_groups[group_key]["y"].append(y_val)
            phase_groups[group_key]["th2"].append(th2)
            phase_groups[group_key]["beta"].append(beta_deg)
            phase_groups[group_key]["sy"].append(sy_val)
            phase_groups[group_key]["sx"].append(sx_val)
            r = self.table_micro.rowCount()
            self.table_micro.insertRow(r)
            self.table_micro.setItem(r, 0, QTableWidgetItem(group_key[:30]))
            self.table_micro.setItem(r, 1, QTableWidgetItem(f"{th2:.3f}"))
            self.table_micro.setItem(r, 2, QTableWidgetItem(f"{beta_deg:.4f}"))
            self.table_micro.setItem(r, 3, QTableWidgetItem(f"{y_val:.5f}"))
            self.table_micro.setItem(r, 4, QTableWidgetItem(f"{x_val:.5f}"))
        if not phase_groups:
            return QMessageBox.warning(self, "Error", "No valid peaks for W-H.")
        if pinned:
            reading_pinned = (
                f"<p><i>Left out: {len(pinned)} fitted peak{'s' if len(pinned) > 1 else ''} "
                f"at {', '.join(f'{p:.2f}' for p in sorted(pinned))}° 2θ, whose asymmetry "
                f"reached its limit in the fit, so that no symmetric width could be "
                f"measured. Refit {'them' if len(pinned) > 1 else 'it'} with a narrower "
                f"window, or untick symmetric widths to use full widths.</i></p>")
        else:
            reading_pinned = ""
        colors = ['blue', 'red', 'green', 'purple', 'orange', 'cyan', 'magenta']
        res_text = "<b>Results W-H:</b><br>"
        reading = []
        report_phases = []   # (name, result line, reading), for the PDF report
        color_idx = 0
        for g_key, data in phase_groups.items():
            if not data["x"]:
                continue
            col = colors[color_idx % len(colors)]
            color_idx += 1
            X_wh, Y_wh = np.array(data["x"]), np.array(data["y"])
            SY_plot = np.array(data["sy"], dtype=float)
            SX_plot = np.array(data["sx"], dtype=float)
            if np.all(np.isfinite(SY_plot)):
                # Horizontal bars are drawn too, and are normally invisible:
                # that is the point. A reflection's POSITION is known far
                # better than its width, and the plot should show it.
                self.ax_wh.errorbar(X_wh, Y_wh,
                                    yerr=SY_plot,
                                    xerr=np.where(np.isfinite(SX_plot), SX_plot, 0.0),
                                    fmt='o', color=col, label=formula_with_subscripts(g_key[:28]),
                                    markersize=7, capsize=3, elinewidth=1.0,
                                    ecolor=col, alpha=0.9)
            else:
                self.ax_wh.plot(X_wh, Y_wh, 'o', color=col, label=formula_with_subscripts(g_key[:28]),
                                markersize=8)
            if len(X_wh) == 1:
                th_rad = np.radians(data["th2"][0] / 2.0)
                beta_rad = np.radians(data["beta"][0])
                denom = beta_rad * np.cos(th_rad)
                # cos(th_rad) -> 0 as 2-theta approaches 180 degrees (the
                # physical backscattering limit); guarding avoids a silent
                # inf/nan and a RuntimeWarning for a peak at that extreme.
                D = (K * lam) / denom if abs(denom) > 1e-9 else float('inf')
                # One reflection gives a Scherrer size but no line, so the
                # only uncertainty available is the one on that peak's own
                # width.
                sD = ""
                sy0 = data["sy"][0] if data["sy"] else float('nan')
                y0 = data["y"][0]
                if np.isfinite(sy0) and y0 > 0 and np.isfinite(D):
                    sD = f" ± {D / 10.0 * (sy0 / y0):.1f}"
                res_text += (f"<font color='{col}'><b>{formula_with_subscripts(g_key)}:</b></font> "
                             f"Size: {D/10.0:.1f}{sD} nm | Strain: N/A "
                             f"<i>(one reflection: no strain separable)</i><br>")
                one_line = ("One reflection, so this is a Scherrer size: all of its broadening "
                            "is attributed to size, none to strain. If the phase carries any "
                            "strain the true size is larger. Fit two or more reflections of it "
                            "for a line.")
                reading.append(f"<p><font color='{col}'><b>{formula_with_subscripts(g_key)}</b></font> — "
                               f"{one_line}</p>")
                report_phases.append((g_key, f"Size: {D/10.0:.1f}{sD} nm | Strain: N/A "
                                             f"(one reflection)", one_line))
            else:
                SY = np.array(data["sy"], dtype=float)
                strain, intercept, s_strain, s_int, chi2_red, weighted = \
                    self.weighted_line_fit(X_wh, Y_wh, SY)
                D_nm = (K * lam / intercept) / 10.0 if intercept > 0 else float('inf')
                # D = K*lam/intercept, so the relative error carries straight
                # across: sigma_D/D = sigma_intercept/intercept.
                s_D = (D_nm * s_int / intercept
                       if np.isfinite(s_int) and intercept > 0 else float('nan'))
                size_txt = self.format_with_error(D_nm, s_D, " nm")
                strain_txt = self.format_with_error(strain * 100.0,
                                                    s_strain * 100.0 if np.isfinite(s_strain) else None,
                                                    " %")
                # The two silent cases are the ones worth naming. With two
                # reflections the line is fixed by the points themselves and
                # no uncertainty exists at all, which otherwise shows only as
                # a missing "±" the reader has to account for.
                if not np.isfinite(chi2_red):
                    note = (" <i>(two reflections: the line passes exactly "
                            "through them, so no uncertainty can be derived "
                            "— fit a third peak)</i>")
                elif not weighted:
                    note = " <i>(unweighted: peak uncertainties unavailable)</i>"
                else:
                    chi_txt = f"{chi2_red:.2f}" if chi2_red >= 0.01 else f"{chi2_red:.1e}"
                    note = f" <i>(&chi;&sup2;<sub>red</sub> = {chi_txt})</i>"
                res_text += (f"<font color='{col}'><b>{formula_with_subscripts(g_key)}:</b></font> "
                             f"Size: {size_txt} | Strain: {strain_txt}{note}<br>")
                phase_reading = self._wh_reading(
                    data, (strain, intercept, s_strain, s_int, chi2_red, weighted), K, lam, U, V, W)
                reading.append(f"<p><font color='{col}'><b>{formula_with_subscripts(g_key)}</b></font> — "
                               f"{phase_reading}</p>")
                report_phases.append((g_key, f"Size: {size_txt} | Strain: {strain_txt}{note}",
                                      phase_reading))
                xf = np.linspace(0, max(X_wh) * 1.1, 100)
                self.ax_wh.plot(xf, strain * xf + intercept, '--', color=col, alpha=0.7)
        self.lbl_micro_res.setText(res_text)
        model = ("Lorentzian: β = FWHM − FWHM<sub>inst</sub>" if not is_gauss else
                 "Gaussian: β² = FWHM² − FWHM<sub>inst</sub>²")
        model += ("; widths are each profile's symmetric core, twice its narrower half-width"
                  if self.check_sym_width.isChecked() else "; widths are full widths")
        self.lbl_micro_reading.setText(
            "<b>Reading the fit</b><br><i>Each line is β cosθ = Kλ/D + ε·4 sinθ: the "
            "intercept is set by the crystallite size D, which broadens every reflection "
            "alike in these coordinates, and the slope by the microstrain ε, whose "
            f"broadening grows with angle. Instrument removed with U, V, W; {model}.</i>" +
            reading_pinned + "".join(reading))
        self.lbl_micro_reading.show()
        self._wh_report = {
            "dataset": self.combo_micro_ds.currentText(),
            "settings": (f"K = {K:.2f}, λ = {lam:.5f} Å; instrument U = {U:.6f}, "
                         f"V = {V:.6f}, W = {W:.6f}; {model}"),
            "phases": report_phases,
        }
        self.ax_wh.set_xlabel(r'$4 \sin(\theta)$')
        self.ax_wh.set_ylabel(r'$\beta \cos(\theta)$')
        self.ax_wh.set_title(f"Williamson-Hall Plot ({'Anisotropic' if any_anisotropic else 'Isotropic'})")
        self.ax_wh.legend()
        self.ax_wh.grid(True, ls=':', alpha=0.6)
        self.ax_wh.set_xlim(left=0)
        self.ax_wh.set_ylim(bottom=0)
        self.canvas_wh.draw_idle()
        self.plot_tabs.setCurrentIndex(1)

    def export_wh_csv(self):
        """Export Williamson-Hall data to CSV."""
        if self.table_micro.rowCount() == 0:
            return QMessageBox.warning(self, "No Data", "Calculate W-H first.")
        f, _ = QFileDialog.getSaveFileName(self, "Export W-H Data", "Microstructure_WH.csv", "CSV Files (*.csv)")
        if not f:
            return
        try:
            with open(f, 'w', encoding='utf-8') as file:
                file.write("Phase,2Theta,FWHM_Corr,Beta_cos_theta,4_sin_theta\n")
                for r in range(self.table_micro.rowCount()):
                    file.write(",".join([self.table_micro.item(r, c).text() if self.table_micro.item(r, c) else "" for c in range(5)]) + "\n")
            QMessageBox.information(self, "Success", "Williamson-Hall data exported.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to export data:\n{e}")

    # ============================================================
    # In-Situ Plotting Methods
    # ============================================================

    def update_insitu_plot(self):
        """Update the in-situ plot (2D map, 3D waterfall, or 3D surface)."""
        self._insitu_stale = False
        self.figure_insitu.clf()
        if not self.datasets:
            self.canvas_insitu.draw_idle()
            return
        plot_type = self.combo_insitu_type.currentText()
        cmap = self.combo_insitu_cmap.currentText()
        normalize = self.check_insitu_norm.isChecked()
        visible = [(i, ds) for i, ds in enumerate(self.datasets) if self.is_visible(i)]
        if not visible:
            self.canvas_insitu.draw_idle()
            return
        # Interpolate onto the first VISIBLE scan's axis, not self.datasets[0]:
        # with the first scan unchecked, that one is not even on the plot, and
        # anything outside its range is filled with zeros.
        common_x = visible[0][1]["current_x_plot"]
        # current_y_plot carries the main plot's waterfall offset, i times
        # the Offset setting, which is no part of the intensity: left in, it
        # raised each scan's colour by its position in the list and flattened
        # every normalised row.
        offset = self.spin_offset.value()

        rows, series_units = [], set()
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            x_data, y_data = ds["current_x_plot"], ds["current_y_plot"] - i * offset
            f_interp = interp1d(x_data, y_data, bounds_error=False, fill_value=0)
            z_row = f_interp(common_x)
            if normalize:
                z_max = np.max(z_row)
                if z_max > 0:
                    z_row = z_row / z_max
            if ds.get("series_value") is not None:
                y_val, unit = float(ds["series_value"]), (ds.get("series_unit") or None)
            else:
                y_val, unit = parse_series_variable(ds['label'], fallback=i + 1)
            series_units.add(unit)
            # The colour travels with its own row. Indexing self.datasets by
            # the row counter instead gave every curve the colour of a
            # different scan as soon as any scan was unchecked.
            rows.append((y_val, z_row, ds.get("color", "#1f77b4")))
        if not rows:
            self.canvas_insitu.draw_idle()
            return

        # pcolormesh and plot_surface both need the series axis monotonic;
        # out-of-order scans otherwise produce a scrambled map.
        rows.sort(key=lambda r: r[0])
        Y_indices = [r[0] for r in rows]
        Z = np.array([r[1] for r in rows])
        row_colors = [r[2] for r in rows]
        X, Y = np.meshgrid(common_x, Y_indices)
        # Axis titles name the quantities and their units, as a figure taken
        # straight into a paper needs, rather than listing the alternatives.
        x_mode = self.combo_xaxis.currentText()
        x_title = "2θ (°)" if "2θ" in x_mode else ("1/Q (Å)" if "1/Q" in x_mode else "d (Å)")
        y_title = series_axis_label(series_units)
        if "3D" in plot_type:
            ax = self.figure_insitu.add_subplot(111, projection='3d')
            # axlim_clip: unlike a 2D axes, a 3D one does not clip its data to
            # the axis limits. Narrowing the 2-theta range from the toolbar's
            # axis editor moved the ticks and left every curve drawn at full
            # length, running out of the box and across the scan axis. With
            # the flag, whatever lies outside the current limits is hidden
            # at draw time, so it follows any later change of limits too.
            if "Surface" in plot_type:
                # plot_surface decimates to 50 x 50 samples unless told
                # otherwise: a 3780-point scan was drawn from 50 points along
                # 2-theta, so most narrow reflections vanished or showed at the
                # wrong height, and colours, averaged over faces that wide,
                # topped out at 0.13 of a normalised maximum of 1. Every scan
                # and every point is drawn now (0.2 s a redraw for 16 scans),
                # thinned along 2-theta only past about 300 000 faces.
                n_rows, n_cols = Z.shape
                cols = min(n_cols, max(50, 300000 // max(n_rows, 1)))
                surf = ax.plot_surface(X, Y, Z, cmap=cmap, edgecolor='none', axlim_clip=True,
                                       rcount=n_rows, ccount=cols)
                self.figure_insitu.colorbar(surf, ax=ax, shrink=0.6, aspect=20)
            else:
                for idx in range(len(Y_indices)):
                    ax.plot(X[idx], Z[idx], zs=Y_indices[idx], zdir='y', color=row_colors[idx],
                            axlim_clip=True)
            ax.set_zlabel('Intensity' + (' (Norm)' if normalize else ''))
            ax.set_ylabel(y_title)
            ax.set_xlabel(x_title)
        else:
            ax = self.figure_insitu.add_subplot(111)
            c = ax.pcolormesh(X, Y, Z, cmap=cmap, shading='auto')
            self.figure_insitu.colorbar(c, ax=ax, label='Intensity' + (' (Norm)' if normalize else ''))
            ax.set_ylabel(y_title)
            ax.set_xlabel(x_title)
        self.canvas_insitu.draw_idle()
        self._set_plot_tab(2)

    def on_insitu_click(self, event):
        """Handle click on in-situ plot to select kinetic targets."""
        if event.inaxes is None or self.toolbar_insitu.mode != "":
            return
        # A 3D axes reports projected screen coordinates, not data, so a
        # click there names no angle.
        if getattr(event.inaxes, "name", "") == "3d" or event.xdata is None:
            return
        if event.button == 1:
            # The map is drawn on the main plot's x axis, which may be d or
            # 1/Q; the targets are angles. Converted with the wavelength of
            # the first visible scan, whose axis the map is drawn on.
            x = float(event.xdata)
            x_mode = self.combo_xaxis.currentText()
            if "2θ" not in x_mode:
                ref = next((ds for i, ds in enumerate(self.datasets) if self.is_visible(i)), None)
                lam = self._ds_lambda(ref)
                s = lam / (2.0 * x) if "d" in x_mode else lam / (4.0 * np.pi * x)
                if x <= 0 or not 0.0 < s < 1.0:
                    return
                x = 2.0 * np.degrees(np.arcsin(s))
            clicked_2th = round(x, 2)
            if not self.chk_kin1.isChecked():
                self.chk_kin1.setChecked(True)
                self.spin_kin_t1.setValue(clicked_2th)
            elif not self.chk_kin2.isChecked():
                self.chk_kin2.setChecked(True)
                self.spin_kin_t2.setValue(clicked_2th)
            elif not self.chk_kin3.isChecked():
                self.chk_kin3.setChecked(True)
                self.spin_kin_t3.setValue(clicked_2th)
            else:
                self.spin_kin_t1.setValue(clicked_2th)
            self.btn_kin_extract.setText(f"Target Set: {clicked_2th}° - Click to Extract")
            self.btn_kin_extract.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
            QTimer.singleShot(2000, lambda: self.btn_kin_extract.setText("Extract Peak Evolution"))
            QTimer.singleShot(2000, lambda: self.btn_kin_extract.setStyleSheet("background-color: #E91E63; color: white; font-weight: bold;"))

    # ============================================================
    # Plot Interaction Methods
    # ============================================================

    def deactivate_mpl_tools(self):
        """Deactivate matplotlib toolbar tools."""
        if self.toolbar.mode == 'zoom rect':
            self._zoom_before_edit = True
            self.toolbar.zoom()
        elif self.toolbar.mode == 'pan/zoom':
            self.toolbar.pan()

    def _restore_zoom_tool(self):
        """Give the zoom tool back once the last editing mode is switched off."""
        editing = any(b.isChecked() for b in (self.btn_edit_bg, self.btn_edit_peaks, self.btn_fit_mode))
        if self._zoom_before_edit and not editing:
            self._zoom_before_edit = False
            if self.toolbar.mode == '':
                self.toolbar.zoom()

    def update_plot_keep_zoom(self, *args):
        """Update plot while preserving zoom state."""
        self._keep_zoom = True
        self.update_plot()

    def home(self):
        """Reset plot to home view with full data range."""
        self._keep_zoom = False
        self.update_plot()
        self.canvas.draw_idle()
        self._show_status("Reset to home view", 1500)


    def on_scroll(self, event):
        """Handle mouse scroll for zoom with smooth scaling."""
        # `is None`, not falsy-check: event.xdata == 0.0 is a valid cursor
        # position (e.g. near the low edge of a 2-theta/d/1/Q axis), and
        # `not event.xdata` would wrongly treat that as "no position" and
        # silently do nothing on scroll there.
        if event.inaxes != self.ax or event.xdata is None:
            return

        # Zoom factor - smaller for finer control
        base_scale = 1.15
        scale_factor = 1 / base_scale if event.button == 'up' else base_scale

        xlim, ylim = self.ax.get_xlim(), self.ax.get_ylim()

        # Calculate new limits centered on mouse position
        x_center = event.xdata
        y_center = event.ydata

        new_width = (xlim[1] - xlim[0]) * scale_factor
        new_height = (ylim[1] - ylim[0]) * scale_factor

        # Set new limits centered on mouse position
        self.ax.set_xlim([x_center - new_width * 0.5, x_center + new_width * 0.5])
        self.ax.set_ylim([y_center - new_height * 0.5, y_center + new_height * 0.5])

        self._keep_zoom = True
        self.canvas.draw_idle()

        # Show zoom level in status bar
        new_xlim = self.ax.get_xlim()
        self._show_status(f"Zoom: {new_xlim[1] - new_xlim[0]:.2f}° 2θ range", 1500)

    # ============================================================
    # Toggle Modes (Peak, Background, Fit)
    # ============================================================

    def toggle_peak_edit(self):
        """Toggle manual peak editing mode."""
        if self.btn_edit_peaks.isChecked():
            self.deactivate_mpl_tools()
            self.btn_edit_bg.setChecked(False)
            self.btn_edit_bg.setText("Manual BG Edit: OFF")
            self.btn_edit_bg.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_fit_mode.setChecked(False)
            self.btn_fit_mode.setText("Interactive Peak Fitting: OFF")
            self.btn_fit_mode.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_edit_peaks.setText("Manual Peak Edit: ON")
            self.btn_edit_peaks.setStyleSheet("background-color: #ff9800; color: white; font-weight: bold;")
            self.lbl_instr.setText("<i>Left Click: Add | Right Click: Remove</i>")
            self.lbl_instr.setVisible(True)
        else:
            self.btn_edit_peaks.setText("Manual Peak Edit: OFF")
            self.btn_edit_peaks.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.lbl_instr.setVisible(False)
            self._clear_peak_crosshair()
            self._restore_zoom_tool()
        self.update_plot_keep_zoom()

    def _clear_peak_crosshair(self):
        """Remove the crosshair guide lines drawn during Manual Peak Edit,
        if present. Safe to call even when they were never created, or were
        already invalidated by a full plot redraw (update_plot clears and
        rebuilds self.ax's artists, which silently orphans any Line2D added
        directly to it -- see on_mouse_move's own staleness check)."""
        redraw = False
        for attr in ('_peak_crosshair_v', '_peak_crosshair_h'):
            line = getattr(self, attr, None)
            if line is not None:
                try:
                    line.remove()
                    redraw = True
                except Exception:
                    pass
                setattr(self, attr, None)
        if redraw:
            self._blit_crosshair()

    def _on_canvas_drawn(self, _event=None):
        """Keep a copy of the plot as just drawn, for _blit_crosshair."""
        self._plot_background = None
        if self.btn_edit_peaks.isChecked():
            self._plot_background = self.canvas.copy_from_bbox(self.ax.bbox)
            self._draw_crosshair_lines()

    def _draw_crosshair_lines(self):
        for line in (self._peak_crosshair_v, self._peak_crosshair_h):
            if line is not None and line.axes is self.ax:
                self.ax.draw_artist(line)

    def _blit_crosshair(self):
        """Move the guide lines over a stored image of the plot.

        Redrawing the whole plot for each movement of the mouse took longer
        than the movement with many long patterns loaded, and the clicks that
        add or remove a peak waited behind the queue of redraws."""
        if self._plot_background is None:
            self.canvas.draw_idle()
            return
        self.canvas.restore_region(self._plot_background)
        self._draw_crosshair_lines()
        self.canvas.blit(self.ax.bbox)

    def _find_peak_snap_point(self, event):
        """Returns the (plot_x, plot_y) of the actual data point a click at
        this event would snap to in Manual Peak Edit mode, or None if no
        visible dataset has plotted data under the cursor. Mirrors on_click's
        own is_peak_mode selection exactly: the visible dataset whose curve
        is closest in y to the cursor at this x (so an overlaid/offset
        dataset is picked correctly), then the nearest actual sample on that
        curve -- kept as a separate read-only lookup (not shared code with
        on_click) so this purely-visual helper can never itself affect which
        point actually gets inserted on click."""
        best_ds_idx, min_dy = -1, float('inf')
        for i, ds in enumerate(self.datasets):
            if not self.is_visible(i):
                continue
            if "current_x_plot" not in ds:
                continue
            x_p, y_p = ds["current_x_plot"], ds["current_y_plot"]
            if len(x_p) == 0 or not (np.min(x_p) <= event.xdata <= np.max(x_p)):
                continue
            sort_idx = np.argsort(x_p)
            interp_y = np.interp(event.xdata, x_p[sort_idx], y_p[sort_idx])
            dy = abs(interp_y - event.ydata)
            if dy < min_dy:
                min_dy, best_ds_idx = dy, i
        if best_ds_idx == -1:
            return None
        ds = self.datasets[best_ds_idx]
        x_p, y_p = ds["current_x_plot"], ds["current_y_plot"]
        nearest_idx = int(np.argmin(np.abs(x_p - event.xdata)))
        return float(x_p[nearest_idx]), float(y_p[nearest_idx])

    def toggle_bg_edit(self):
        """Toggle manual background editing mode."""
        if self.btn_edit_bg.isChecked():
            self.deactivate_mpl_tools()
            self.btn_edit_peaks.setChecked(False)
            self.btn_edit_peaks.setText("Manual Peak Edit: OFF")
            self.btn_edit_peaks.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_fit_mode.setChecked(False)
            self.btn_fit_mode.setText("Interactive Peak Fitting: OFF")
            self.btn_fit_mode.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_edit_bg.setText("Manual BG Edit: ON")
            self.btn_edit_bg.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
            self.lbl_instr.setText("<i>Left Click: Add/Drag point | Right Click: Remove</i>")
            self.lbl_instr.setVisible(True)
            self.check_apply_bg.setChecked(False)
            self.check_apply_bg.setEnabled(False)
        else:
            self.btn_edit_bg.setText("Manual BG Edit: OFF")
            self.btn_edit_bg.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.lbl_instr.setVisible(False)
            self.check_apply_bg.setEnabled(True)
            self._restore_zoom_tool()
        self.update_plot_keep_zoom()

    def toggle_fit_mode(self):
        """Toggle interactive peak fitting mode."""
        if self.btn_fit_mode.isChecked():
            self.deactivate_mpl_tools()
            self.btn_edit_bg.setChecked(False)
            self.btn_edit_bg.setText("Manual BG Edit: OFF")
            self.btn_edit_bg.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_edit_peaks.setChecked(False)
            self.btn_edit_peaks.setText("Manual Peak Edit: OFF")
            self.btn_edit_peaks.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.btn_fit_mode.setText("Interactive Peak Fitting: ON")
            self.btn_fit_mode.setStyleSheet("background-color: #E91E63; color: white; font-weight: bold;")
            self.lbl_instr.setText("<i>Left Click on a peak to Fit | Right Click to Remove Fit</i>")
            self.lbl_instr.setVisible(True)
            self.plot_tabs.setCurrentIndex(0)
        else:
            self.btn_fit_mode.setText("Interactive Peak Fitting: OFF")
            self.btn_fit_mode.setStyleSheet("background-color: #f1f1f1; font-weight: bold;")
            self.lbl_instr.setVisible(False)
            self._restore_zoom_tool()
        self.update_plot_keep_zoom()

    # ============================================================
    # Fit Management Methods
    # ============================================================

    def clear_fits(self):
        """Clear fitted peaks."""
        selected_rows = sorted(list(set(item.row() for item in self.table_fits.selectedItems())), reverse=True)
        if selected_rows:
            for row in selected_rows:
                item_x0 = self.table_fits.item(row, 0)
                item_ds = self.table_fits.item(row, 7)
                if item_x0 and item_ds:
                    x0_str = item_x0.text()
                    ds_label = item_ds.text()
                    for ds in self.datasets:
                        if ds["label"] == ds_label and "fits" in ds:
                            ds["fits"] = [f for f in ds["fits"] if f"{f['x0']:.4f}" != x0_str]
                self.table_fits.removeRow(row)
            self.update_plot_keep_zoom()
        else:
            for ds in self.datasets:
                if "fits" in ds:
                    ds["fits"].clear()
            self.table_fits.setRowCount(0)
            self.update_plot_keep_zoom()

    # Caglioti coefficients refined from the laboratory's NIST Si standard in
    # its usual transmission geometry (Si_trans_FE_FL), once for each width
    # definition: symmetric core widths (the default, see symmetric_fwhm)
    # and full widths. Nine reflections from 28.4 to 114.1 degrees 2theta;
    # both sets are positive at every angle. A set refined on one definition
    # does not describe the other: at 28.4 degrees the full width of the
    # standard is 0.049 degrees and its symmetric width 0.035.
    UVW_DEFAULT_SYMMETRIC = (0.001223, 0.002649, 0.000345)
    UVW_DEFAULT_FULL = (0.003985, -0.002134, 0.002643)

    def _fit_width(self, fit):
        """(width, standard error) of a fitted peak as size and strain use it:
        its symmetric core with "Symmetric widths" ticked (see
        symmetric_fwhm), its full width otherwise."""
        fwhm, sig = fit["fwhm"], fit.get("sigma_fwhm")
        if not self.check_sym_width.isChecked():
            return fwhm, (sig if sig is not None else float('nan'))
        return symmetric_fwhm(fwhm, fit.get("A", 0.0), sig,
                              fit.get("sigma_A"), fit.get("cov_fwhm_A", 0.0))

    def _on_width_mode_changed(self, checked):
        """Keep the instrumental function on the width definition just chosen.

        The shipped coefficients are swapped for the other definition's; ones
        the user fitted cannot be converted, so they are left and the user is
        told to refit them from the standard."""
        new, other = ((self.UVW_DEFAULT_SYMMETRIC, self.UVW_DEFAULT_FULL) if checked
                      else (self.UVW_DEFAULT_FULL, self.UVW_DEFAULT_SYMMETRIC))
        current = tuple(round(s.value(), 6) for s in (self.spin_u, self.spin_v, self.spin_w))
        if current == tuple(round(v, 6) for v in other):
            for spin, val in zip((self.spin_u, self.spin_v, self.spin_w), new):
                spin.setValue(val)
            self._show_status("Default U, V, W switched to the set refined with this width "
                              "definition.", 6000)
        elif current != tuple(round(v, 6) for v in new):
            QMessageBox.information(
                self, "Refit U, V, W",
                "The instrumental U, V, W in use were not refined with this width "
                "definition, and cannot be converted to it. Run \"Fit U,V,W from a "
                "Standard...\" again on your standard before calculating size and strain.")
        self.recalc_scherrer()

    @staticmethod
    def caglioti_invalid_range(U, V, W):
        """The 2theta interval over which U tan^2(th) + V tan(th) + W < 0.

        Returns (lo, hi) in degrees, or None when the instrumental width is
        positive at every angle. A refined instrumental resolution function
        must be positive everywhere it is used: where it is not, the width
        cannot be evaluated and the code silently clamps it to zero, so every
        peak in that range is deconvoluted against an instrument that
        contributes nothing. Measured on a real case -- U=0.0059, V=-0.0133,
        W=0.0037, taken from a Rietveld refinement -- the expression is
        negative from 36.0 to 125.2 degrees, which is nearly the whole of a
        typical lab scan.
        """
        if abs(U) < 1e-12:
            if abs(V) < 1e-12:
                return None if W >= 0 else (0.0, 180.0)
            root = -W / V
            if root <= 0:
                return None if (V > 0 or W >= 0) else (0.0, 180.0)
            edge = 2.0 * math.degrees(math.atan(root))
            return (0.0, edge) if V > 0 else (edge, 180.0)
        disc = V * V - 4.0 * U * W
        if disc <= 0:
            # No real root: the parabola never crosses zero, so its sign is
            # the sign of U everywhere.
            return None if U > 0 else (0.0, 180.0)
        r1 = (-V - math.sqrt(disc)) / (2.0 * U)
        r2 = (-V + math.sqrt(disc)) / (2.0 * U)
        lo_t, hi_t = min(r1, r2), max(r1, r2)
        if U > 0:
            # Negative strictly between the roots.
            if hi_t <= 0:
                return None
            lo_t = max(lo_t, 0.0)
            return (2.0 * math.degrees(math.atan(lo_t)),
                    2.0 * math.degrees(math.atan(hi_t)))
        # U < 0: negative outside the roots, so it always fails at high angle.
        return (2.0 * math.degrees(math.atan(max(hi_t, 0.0))), 180.0)

    def refresh_uvw_status(self):
        """Say plainly whether the current U, V, W can be used at all."""
        if not hasattr(self, "lbl_uvw_status"):
            return
        U, V, W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()
        bad = self.caglioti_invalid_range(U, V, W)
        if bad is None:
            self.lbl_uvw_status.setText(
                "<span style='color:#2E7D32;'>Instrumental width is positive at every angle.</span>")
            return
        lo, hi = bad
        self.lbl_uvw_status.setText(
            f"<span style='color:#C62828;'><b>Warning:</b> U tan²θ + V tanθ + W goes negative "
            f"between {lo:.1f}° and {hi:.1f}° 2θ, so these coefficients do not describe a real "
            f"instrument. A curve that dips below zero is too low at every angle, not only "
            f"there, so the instrumental width is under-estimated throughout and the "
            f"crystallite size comes out too small — choosing peaks outside the interval does "
            f"not avoid it. Fit U, V, W against a standard.</span>")

    def fit_uvw_from_standard(self):
        """Refine U, V, W against a standard measured on the same instrument.

        The peaks of a line-width standard carry no sample broadening worth
        speaking of, so their fitted widths ARE the instrumental resolution
        function; least-squares of FWHM^2 against tan(theta) then gives the
        three Caglioti coefficients directly. This replaces typing in values
        from elsewhere, which is where the silently-negative case comes from.
        """
        if not self.datasets:
            QMessageBox.warning(self, "No Data", "Load the standard's pattern first.")
            return
        # Numbered, so two files with the same name can still be told apart.
        names = [f"{i + 1}. {ds.get('label') or 'Dataset'}"
                 for i, ds in enumerate(self.datasets)]
        name, ok = QInputDialog.getItem(
            self, "Fit U, V, W from a Standard",
            "Which loaded dataset is the line-width standard\n"
            "(Si, LaB6, CeO2 ... measured in the same geometry)?",
            names, 0, False)
        if not ok:
            return
        ds = self.datasets[names.index(name)]
        lam = self._ds_lambda(ds)
        res = self._caglioti_from_pattern(ds)
        if res is None:
            QMessageBox.warning(
                self, "Not Enough Peaks",
                "Fewer than three peaks could be fitted in that pattern, which is "
                "not enough to determine three coefficients. Check that it is the "
                "right dataset and that it covers a reasonable angular range.")
            return
        U, V, W, rms, npk, lo2th, hi2th, fw_lo, fw_hi = res
        bad = self.caglioti_invalid_range(U, V, W)
        warn = ""
        if bad is not None:
            warn = (f"\n\nNote: even the fitted values go negative between "
                    f"{bad[0]:.1f}° and {bad[1]:.1f}° 2θ, which usually means the "
                    f"standard's peaks were poorly fitted or span too narrow a range.")
        cur_U, cur_V, cur_W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()
        kind = ("symmetric widths (twice the narrower half-width)"
                if self.check_sym_width.isChecked() else "full widths")
        msg = (f"Fitted to {npk} peaks of \"{name}\" over {lo2th:.1f}-{hi2th:.1f}° 2θ "
               f"(λ = {lam:.5f} Å), whose {kind} run {fw_lo:.4f}-{fw_hi:.4f}°.\n\n"
               f"    U = {U:+.6f}\n    V = {V:+.6f}\n    W = {W:+.6f}\n\n"
               f"Agreement: rms(observed − calculated FWHM) = {rms:.4f}°.\n\n"
               f"Current values are U = {cur_U:+.6f}, V = {cur_V:+.6f}, W = {cur_W:+.6f}."
               f"{warn}\n\nApply the fitted values?")
        if QMessageBox.question(self, "Fitted Instrumental Resolution", msg,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.Yes) != QMessageBox.StandardButton.Yes:
            return
        for spin, val in ((self.spin_u, U), (self.spin_v, V), (self.spin_w, W)):
            spin.setValue(val)
        self.refresh_uvw_status()
        self.statusBar().showMessage(
            f"Instrumental U, V, W fitted to {npk} peaks of {name} (rms {rms:.4f}°)", 8000)

    def _caglioti_from_pattern(self, ds):
        """Fit every resolvable peak of `ds` and least-square the Caglioti
        equation to their widths. Returns None if too few peaks survive."""
        x = np.asarray(ds["x"], dtype=float)
        y = np.asarray(ds["y"], dtype=float)
        keep = x > 0.001
        x, y = x[keep], y[keep]
        if x.size < 50:
            return None
        net = np.clip(y - self._snip_background(y), 0.0, None)
        if not np.isfinite(net).any() or net.max() <= 0:
            return None
        idx, _ = find_peaks(net, height=0.02 * net.max(), distance=10)
        # A pattern that carries its Kalpha2 shows every reflection twice, and a
        # stripped one still keeps a few per cent of each Kalpha2 where the
        # Rachinger subtraction leaves it. Those maxima are not reflections:
        # fitted as if they were, each with a companion of its own, they gave
        # widths from 0.01 to 0.8 degrees on a corundum standard and a
        # resolution function that described nothing. A maximum that sits where
        # a clearly stronger one has its Kalpha2 (within 0.04 degrees, and below
        # 70% of its height, the Kalpha2/Kalpha1 ratio being about 0.5) is
        # skipped.
        pair = None
        dbl = self._ds_doublet(ds)
        if dbl is not None:
            pair = (dbl[0], dbl[1])
        elif ds.get("ka2_stripped"):
            el = next((e for e in self.KALPHA_PAIRS if e in self._ds_radiation_text(ds)), None)
            if el is not None:
                pair = self.KALPHA_PAIRS[el]
        if pair is not None and idx.size > 1:
            lam1_p, lam2_p = pair
            heights = net[idx]
            drop = set()
            for a in np.argsort(heights)[::-1]:
                if idx[a] in drop:
                    continue
                sin2 = (lam2_p / lam1_p) * np.sin(np.radians(x[idx[a]] / 2.0))
                if sin2 >= 1.0:
                    continue
                echo = 2.0 * np.degrees(np.arcsin(sin2))
                for b in range(idx.size):
                    if b != a and idx[b] not in drop and abs(x[idx[b]] - echo) <= 0.04 \
                            and heights[b] < 0.7 * heights[a]:
                        drop.add(idx[b])
            idx = np.array([i for i in idx if i not in drop], dtype=int)
        # Widths on the definition size and strain will use (_fit_width), and
        # on an unstripped Kalpha pattern each line with its own companion,
        # as the interactive fit does -- fitted alone, the unresolved pair
        # passed for one broader line and inflated the low-angle widths.
        symmetric = self.check_sym_width.isChecked()
        doublet = self._ds_doublet(ds)
        if doublet is not None:
            pair = make_kalpha_doublet_model(1, *doublet)

            def model(xx, x0, I0, fwhm, eta, asym):
                return pair(xx, x0, I0, fwhm, eta, asym, 0.0, 0.0)
        else:
            model = pseudo_voigt
        centres, widths = [], []
        for i in idx:
            c = x[i]
            m = (x > c - 0.8) & (x < c + 0.8)
            xs, ys = x[m], net[m]
            if xs.size < 10 or ys.max() <= 0:
                continue
            try:
                q, _ = curve_fit(model, xs, ys,
                                 p0=[c, ys.max(), 0.1, 0.5, 0.0],
                                 bounds=([c - 0.3, 0, 0.005, 0.0, -0.9],
                                         [c + 0.3, ys.max() * 2.0, 3.0, 1.0, 0.9]),
                                 maxfev=8000)
            except Exception:
                continue
            if abs(q[0] - c) > 0.3 or not (0.005 < q[2] < 3.0):
                continue
            # An asymmetry that ended on its bound was not determined, and
            # without it there is no symmetric width (the same rule the
            # Williamson-Hall analysis applies to a fitted peak).
            if symmetric and abs(q[4]) >= 0.899:
                continue
            centres.append(q[0])
            widths.append(symmetric_fwhm(q[2], q[4])[0] if symmetric else q[2])
        if len(centres) < 3:
            return None
        t2 = np.asarray(centres)
        fw = np.asarray(widths)
        tn = np.tan(np.radians(t2 / 2.0))
        A = np.vstack([tn ** 2, tn, np.ones_like(tn)]).T
        # Least squares with outlier rejection: a weak or overlapped line fits
        # badly, and one such width bends a three-parameter parabola over the
        # rest. Widths further than three robust standard deviations from the
        # curve (never less than 0.003 degrees) are left out and the curve is
        # refitted, until the set stops changing.
        keep = np.ones(fw.size, dtype=bool)
        sol = None
        try:
            for _ in range(8):
                sol, *_ = np.linalg.lstsq(A[keep], fw[keep] ** 2, rcond=None)
                pred = np.sqrt(np.clip(A @ sol, 1e-12, None))
                resid = fw - pred
                mad = 1.4826 * float(np.median(np.abs(resid[keep] - np.median(resid[keep]))))
                new = np.abs(resid) <= max(3.0 * mad, 0.003)
                if new.sum() < 3 or np.array_equal(new, keep):
                    break
                keep = new
        except np.linalg.LinAlgError:
            return None
        pred = np.sqrt(np.clip(A @ sol, 1e-12, None))
        rms = float(np.sqrt(np.mean((fw[keep] - pred[keep]) ** 2)))
        return (float(sol[0]), float(sol[1]), float(sol[2]), rms, int(keep.sum()),
                float(t2[keep].min()), float(t2[keep].max()), float(fw[keep].min()), float(fw[keep].max()))

    def recalc_scherrer(self):
        """Recalculate Scherrer size for all fitted peaks."""
        K_sch = self.spin_k_factor.value()
        U, V, W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()
        is_gauss = "Gaussian" in self.combo_profile_shape.currentText()
        selected_idx = self.combo_micro_ds.currentIndex()
        # Rows are found by what they show -- position and dataset, the pair
        # the delete paths match on too -- not counted off in dataset order:
        # the table lists fits in the order they were made, across every
        # dataset, so counting wrote one peak's size into another's row as
        # soon as fits from two datasets were interleaved or one dataset was
        # selected.
        row_of = {}
        for r in range(self.table_fits.rowCount()):
            it_x0, it_ds = self.table_fits.item(r, 0), self.table_fits.item(r, 7)
            if it_x0 is not None and it_ds is not None:
                row_of[(it_x0.text(), it_ds.text())] = r
        for ds_idx, ds in enumerate(self.datasets):
            if "fits" not in ds:
                continue
            if selected_idx >= 0 and ds_idx != selected_idx:
                continue
            lam = self._ds_lambda(ds)
            for fit in ds["fits"]:
                pfwhm = self._fit_width(fit)[0]
                px0 = fit["x0"]
                th_rad = np.radians(px0 / 2.0)
                tan_th = np.tan(th_rad)
                inst_fwhm = np.sqrt(max(U * (tan_th**2) + V * tan_th + W, 1e-9))
                if is_gauss:
                    beta_deg = np.sqrt(max(pfwhm**2 - inst_fwhm**2, 1e-6))
                else:
                    beta_deg = max(pfwhm - inst_fwhm, 1e-6)
                beta_rad = np.radians(beta_deg)
                size_nm = (K_sch * lam) / (beta_rad * np.cos(th_rad)) / 10.0 if beta_deg > 1e-5 and abs(np.cos(th_rad)) > 1e-9 else 0.0
                row = row_of.get((f"{px0:.4f}", ds["label"]))
                if row is not None:
                    self.table_fits.setItem(row, 4, QTableWidgetItem(f"{size_nm:.1f}"))

    # ============================================================
    # Mouse Event Handlers
    # ============================================================

    @staticmethod
    def _noise_level(y):
        """Standard deviation of the point-to-point noise of a pattern slice.

        From the departure of each point from the mean of its neighbours, with
        the median so that the few points on a sharp peak do not count."""
        y = np.asarray(y, dtype=float)
        if y.size < 5:
            return 0.0
        dev = y[1:-1] - 0.5 * (y[:-2] + y[2:])
        return float(1.4826 * np.median(np.abs(dev - np.median(dev))) / np.sqrt(1.5))

    @staticmethod
    def _reflections_to_fit(x, y, maxima, click_x, companions=(), clear=()):
        """Which maxima of a window to fit together, and which one was clicked.

        At most three: the clicked one and the two strongest others. The
        clicked one is the nearest maximum within 0.25 degrees that stands
        clear of the noise or, when none does, the highest point around it:
        without that, clicking a weak line beside strong ones fitted a strong
        one instead. A click on a Kalpha2 companion means its parent."""
        maxima = [int(i) for i in maxima]
        near = [int(i) for i in clear if abs(x[i] - click_x) <= 0.25]
        if not near and any(abs(c - click_x) <= 0.25 for c in companions):
            near = [i for i in maxima if x[i] < click_x]
        if near:
            target = min(near, key=lambda i: abs(x[i] - click_x))
        else:
            around = np.flatnonzero(np.abs(x - click_x) <= 0.15)
            if around.size == 0:
                around = np.array([int(np.argmin(np.abs(x - click_x)))])
            target = int(around[np.argmax(y[around])])
        return XRDOriginPro._with_target(y, maxima, target), target

    @staticmethod
    def _with_target(y, maxima, target):
        """The clicked maximum and the two strongest of the others."""
        others = sorted((int(i) for i in maxima if i != target), key=lambda i: y[i], reverse=True)[:2]
        return sorted(others + [int(target)])

    @staticmethod
    def _misled_by_noise(full, clear):
        """Whether a fit with every maximum disagrees with the one that counts
        only those clear of the noise: a width more than 15% away, or an
        asymmetry that ended on its bound. Below that the fuller model, which
        may hold a weak but real neighbour, is kept."""
        f, a = full[0][5 * full[2] + 2], full[0][5 * full[2] + 4]
        c = clear[0][5 * clear[2] + 2]
        return abs(f - c) > 0.15 * c or abs(a) >= 0.899

    @staticmethod
    def _fit_reflections(x, y, centres, doublet, target, maxfev=600):
        """Least-squares fit of one to three reflections on a linear background.

        Returns (parameters, covariance, index of the reflection at `target`),
        or None when it does not converge or that reflection comes out narrower
        than the step of the data, which is a noise spike and not a peak."""
        n = len(centres)
        if x.size <= 5 * n + 2:
            return None
        bg_guess, max_I = float(np.min(y)), float(np.max(y))
        p0, lower, upper = [], [], []
        for c in centres:
            height = max(float(y[int(np.argmin(np.abs(x - c)))]) - bg_guess, 1e-5)
            p0.extend([c, height, 0.15, 0.5, -0.1])
            lower.extend([c - 0.25, 0, 0.01, 0.0, -0.9])
            upper.extend([c + 0.25, max(max_I * 1.5, height * 1.5), 3.0, 1.0, 0.9])
        p0.extend([0.0, bg_guess])
        lower.extend([-np.inf, -np.inf])
        upper.extend([np.inf, np.inf])
        model = make_kalpha_doublet_model(n, *doublet) if doublet is not None else multi_pseudo_voigt
        try:
            popt, pcov = curve_fit(model, x, y, p0=p0, bounds=(lower, upper), maxfev=maxfev)
        except (RuntimeError, ValueError):
            return None
        best = min(range(n), key=lambda k: abs(popt[5 * k] - target))
        width, asym = popt[5 * best + 2], popt[5 * best + 4]
        step = float(np.median(np.abs(np.diff(x))))
        if popt[5 * best + 1] <= 0 or symmetric_fwhm(width, asym)[0] < max(step, 0.0101):
            return None
        return popt, pcov, best

    def on_click(self, event):
        """Handle mouse click events on the plot with improved pan support."""
        if event.inaxes != self.ax or (self.toolbar.mode != "" and event.button != 2):
            return

        is_bg_mode = self.btn_edit_bg.isChecked()
        is_peak_mode = self.btn_edit_peaks.isChecked()
        is_fit_mode = self.btn_fit_mode.isChecked()

        # Middle click or left click without edit mode = pan
        if event.button == 2 or (event.button == 1 and not (is_bg_mode or is_peak_mode or is_fit_mode)):
            self._pan_start = (event.x, event.y)
            self._pan_start_xlim = self.ax.get_xlim()
            self._pan_start_ylim = self.ax.get_ylim()
            self._pan_transform = self.ax.transData.inverted().frozen()
            # Set cursor to hand for pan indication
            self._set_canvas_cursor(Qt.CursorShape.ClosedHandCursor)
            return

        if not (is_bg_mode or is_peak_mode or is_fit_mode) or not self.datasets:
            return
        offset = self.spin_offset.value()
        y_trans = self.combo_ys.currentText()
        mouse_x, mouse_y = event.x, event.y
        if event.button == 1:
            best_ds_idx, best_anchor_idx, min_pixel_dist = -1, -1, float('inf')
            if is_bg_mode:
                for i, ds in enumerate(self.datasets):
                    if not self.is_visible(i):
                        continue
                    if "current_x_plot" not in ds:
                        continue
                    x_raw, x_p = ds["current_x_raw"], ds["current_x_plot"]
                    for j, (r_x, r_y) in enumerate(ds["bg_anchors"]):
                        sort_idx = np.argsort(x_raw)
                        px = np.interp(r_x, x_raw[sort_idx], x_p[sort_idx])
                        py = self._y_to_display(r_y, ds.get("_norm_factor", 1.0)) + (i * offset)
                        screen_pt = self.ax.transData.transform((px, py))
                        dist = np.sqrt((screen_pt[0] - mouse_x) ** 2 + (screen_pt[1] - mouse_y) ** 2)
                        if dist < min_pixel_dist:
                            min_pixel_dist, best_ds_idx, best_anchor_idx = dist, i, j
                if min_pixel_dist < 15 and best_ds_idx != -1:
                    self._drag_bg_pt = (best_ds_idx, best_anchor_idx)
                    return
            best_ds_idx, min_dy = -1, float('inf')
            for i, ds in enumerate(self.datasets):
                if not self.is_visible(i):
                    continue
                if "current_x_plot" not in ds:
                    continue
                x_p, y_p = ds["current_x_plot"], ds["current_y_plot"]
                if not (np.min(x_p) <= event.xdata <= np.max(x_p)):
                    continue
                sort_idx = np.argsort(x_p)
                interp_y = np.interp(event.xdata, x_p[sort_idx], y_p[sort_idx])
                dy = abs(interp_y - event.ydata)
                if dy < min_dy:
                    min_dy, best_ds_idx = dy, i
            if best_ds_idx != -1:
                ds = self.datasets[best_ds_idx]
                x_raw = ds["current_x_raw"]
                sort_idx = np.argsort(ds["current_x_plot"])
                click_x_raw = np.interp(event.xdata, ds["current_x_plot"][sort_idx], x_raw[sort_idx])
                if is_bg_mode:
                    clicked_trans_y = event.ydata - (best_ds_idx * offset)
                    raw_y = self._y_from_display(clicked_trans_y, ds.get("_norm_factor", 1.0))
                    ds["bg_anchors"].append((click_x_raw, raw_y))
                    self.update_plot_keep_zoom()
                elif is_peak_mode:
                    nearest_idx = np.argmin(np.abs(x_raw - click_x_raw))
                    ds["peak_x_vals"].add(x_raw[nearest_idx])
                    self.update_plot_keep_zoom()
                elif is_fit_mode:
                    if self.check_apply_bg.isChecked() and "current_bg_subtracted_y" in ds:
                        y_raw = ds["current_bg_subtracted_y"]
                    else:
                        y_raw = ds["y"][ds["x"] > 0.001]
                    # A wider window when a Kalpha2 companion is modelled. The
                    # doublet separates with angle -- 0.33 degrees at 99, 0.48
                    # at 118 -- so at high angle a 1.0 degree window clips a
                    # reflection whose companion, or whose own parent, lies just
                    # outside it, and the model then places intensity the data
                    # does not have there. Measured on the CPD Y2O3 pattern at
                    # 99.3 degrees: the fit residual falls from 16.7% to 5.7%
                    # on widening to 1.5, and low-angle fits are unaffected.
                    doublet = self._ds_doublet(ds)
                    half_win = 1.5 if doublet is not None else 1.0
                    mask = (x_raw > click_x_raw - half_win) & (x_raw < click_x_raw + half_win)
                    if np.any(mask):
                        x_slice, y_slice = x_raw[mask], y_raw[mask]
                        local_peaks_idx, _ = find_peaks(
                            y_slice, prominence=max(np.max(y_slice) * 0.02, 1e-5))
                        companions = set()
                        # On an unstripped pattern each reflection brings its own
                        # Kalpha2 companion, modelled as part of it rather than
                        # as a separate reflection -- see
                        # make_kalpha_doublet_model.
                        if doublet is not None and len(local_peaks_idx) > 1:
                            lam1_d, lam2_d, _r = doublet
                            companions = self._drop_kalpha2_companions(
                                [x_slice[i] for i in local_peaks_idx],
                                [y_slice[i] for i in local_peaks_idx], lam1_d, lam2_d)
                            kept = [i for i in local_peaks_idx
                                    if float(x_slice[i]) not in companions]
                            if kept:
                                local_peaks_idx = kept
                        # The same, counting only the maxima that stand clear
                        # of the noise.
                        clear, _ = find_peaks(y_slice, prominence=6.0 * self._noise_level(y_slice))
                        clear = [i for i in local_peaks_idx if i in set(clear.tolist())]
                        local_peaks_idx, target_idx = self._reflections_to_fit(
                            x_slice, y_slice, local_peaks_idx, click_x_raw, companions, clear)
                        clear = self._with_target(y_slice, clear, target_idx)
                        # Five parameters per reflection either way; what the
                        # coupled model changes is that the companion is not one
                        # of them.
                        n_par = 5
                        # Three models, from the fullest to the simplest: with
                        # every neighbouring maximum, with those clear of the
                        # noise, and the reflection by itself in a window that
                        # leaves the neighbours out.
                        near = np.abs(x_slice - x_slice[target_idx]) <= half_win / 2.0
                        attempts = [(x_slice, y_slice, [x_slice[i] for i in local_peaks_idx])]
                        if clear != local_peaks_idx:
                            attempts.append((x_slice, y_slice, [x_slice[i] for i in clear]))
                        attempts.append((x_slice[near], y_slice[near], [x_slice[target_idx]]))
                        try:
                            fitted = None
                            for k_try, (x_try, y_try, centres) in enumerate(attempts):
                                result = self._fit_reflections(x_try, y_try, centres, doublet,
                                                               x_slice[target_idx])
                                if result is None:
                                    continue
                                if fitted is None:
                                    fitted, x_fit, y_fit = result, x_try, y_try
                                    # Only the fullest model can have been
                                    # misled by noise; the others stand.
                                    if k_try > 0 or len(attempts) < 3:
                                        break
                                    continue
                                # Noise taken for neighbours can also converge,
                                # with a width that is wrong: on CeO2 at 107
                                # degrees it came out twice that of the lines
                                # around it.
                                if self._misled_by_noise(fitted, result):
                                    fitted, x_fit, y_fit = result, x_try, y_try
                                break
                            if fitted is not None:
                                x_slice, y_slice = x_fit, y_fit
                            if fitted is None:
                                self._show_status(
                                    f"No peak could be fitted at {click_x_raw:.2f}°: it is too weak "
                                    "or too overlapped. Zoom in and click on its top.", 8000)
                                return
                            popt, pcov, best_peak_idx = fitted
                            # Standard errors on the fitted parameters. A
                            # poorly conditioned fit returns inf or nan here,
                            # which must not propagate silently into an
                            # error bar -- those peaks are marked as having
                            # no usable uncertainty instead.
                            try:
                                perr = np.sqrt(np.diag(pcov))
                            except (ValueError, np.linalg.LinAlgError):
                                perr = np.full(len(popt), np.nan)
                            px0, pI0, pfwhm, peta, pA = popt[best_peak_idx * n_par:(best_peak_idx + 1) * n_par]
                            sx0, sfwhm = perr[best_peak_idx * n_par], perr[best_peak_idx * n_par + 2]
                            if not (np.isfinite(sx0) and np.isfinite(sfwhm)):
                                sx0 = sfwhm = float('nan')
                            # The asymmetry's error and its covariance with the
                            # width, for the error of the symmetric width.
                            k_f, k_a = best_peak_idx * n_par + 2, best_peak_idx * n_par + 4
                            try:
                                sA, cov_fa = float(perr[k_a]), float(pcov[k_f, k_a])
                            except (IndexError, TypeError, ValueError):
                                sA = cov_fa = float('nan')
                            if not (np.isfinite(sA) and np.isfinite(cov_fa)):
                                sA = cov_fa = float('nan')
                            area = pI0 * (peta * (pfwhm / 2) * np.pi + (1 - peta) * (pfwhm / 2) * np.sqrt(np.pi / np.log(2)))
                            lam = self._ds_lambda(ds)
                            K_sch = self.spin_k_factor.value()
                            U, V, W = self.spin_u.value(), self.spin_v.value(), self.spin_w.value()
                            is_gauss = "Gaussian" in self.combo_profile_shape.currentText()
                            th_rad = np.radians(px0 / 2.0)
                            tan_th = np.tan(th_rad)
                            inst_fwhm = np.sqrt(max(U * (tan_th**2) + V * tan_th + W, 1e-9))
                            width = self._fit_width({"fwhm": pfwhm, "A": pA})[0]
                            if is_gauss:
                                beta_deg = np.sqrt(max(width**2 - inst_fwhm**2, 1e-6))
                            else:
                                beta_deg = max(width - inst_fwhm, 1e-6)
                            beta_rad = np.radians(beta_deg)
                            size_nm = (K_sch * lam) / (beta_rad * np.cos(th_rad)) / 10.0 if beta_deg > 1e-5 and abs(np.cos(th_rad)) > 1e-9 else 0.0
                            best_phase = "Unknown"
                            min_diff = 0.5
                            for ph in self.confirmed_phases:
                                th2_ph, _, _ = self.phase_two_theta(ph, lam)
                                if th2_ph.size > 0:
                                    diffs = np.abs(th2_ph - px0)
                                    if np.min(diffs) < min_diff:
                                        min_diff = np.min(diffs)
                                        best_phase = ph["name"]
                            # The combo shows each phase's label but carries
                            # its internal name in the item data, so a later
                            # rename in the confirmed list can find its
                            # entries again (see _sync_fit_phase_labels).
                            cmb_phase = QComboBox()
                            cmb_phase.addItem("Unknown", None)
                            for ph in self.confirmed_phases:
                                cmb_phase.addItem(ph.get("display_label") or ph["name"], ph["name"])
                            best_idx = cmb_phase.findData(best_phase)
                            cmb_phase.setCurrentIndex(best_idx if best_idx >= 0 else 0)
                            cmb_dir = QComboBox()
                            cmb_dir.addItems(["Isotropic", "[00l] (c-axis)", "[hk0] (ab-plane)"])
                            if "fits" not in ds:
                                ds["fits"] = []
                            if doublet is not None:
                                # Drawn with its companion, so the curve on
                                # screen is what was actually fitted to the data
                                # rather than half of it.
                                lam1_d, lam2_d, ratio_d = doublet
                                y_indiv_fit = make_kalpha_doublet_model(
                                    1, lam1_d, lam2_d, ratio_d)(
                                    x_slice, px0, pI0, pfwhm, peta, pA, 0.0, 0.0)
                            else:
                                y_indiv_fit = pseudo_voigt(x_slice, px0, pI0, pfwhm, peta, pA)
                            ds["fits"].append({"x0": px0, "I0": pI0, "fwhm": pfwhm, "eta": peta, "A": pA, "area": area,
                                               "sigma_x0": sx0, "sigma_fwhm": sfwhm,
                                               "sigma_A": sA, "cov_fwhm_A": cov_fa,
                                               "x_slice": x_slice, "y_fit": y_indiv_fit, "combo": cmb_phase,
                                               "combo_dir": cmb_dir})
                            r = self.table_fits.rowCount()
                            self.table_fits.insertRow(r)
                            self.table_fits.setItem(r, 0, QTableWidgetItem(f"{px0:.4f}"))
                            self.table_fits.setItem(r, 1, QTableWidgetItem(f"{pfwhm:.4f}"))
                            self.table_fits.setItem(r, 2, QTableWidgetItem(f"{area:.1f}"))
                            self.table_fits.setItem(r, 3, QTableWidgetItem(f"{peta:.2f}"))
                            self.table_fits.setItem(r, 4, QTableWidgetItem(f"{size_nm:.1f}"))
                            self.table_fits.setCellWidget(r, 5, cmb_phase)
                            self.table_fits.setCellWidget(r, 6, cmb_dir)
                            self.table_fits.setItem(r, 7, QTableWidgetItem(ds["label"]))
                            ds_idx = self.datasets.index(ds) if ds in self.datasets else -1
                            if ds_idx >= 0:
                                self.combo_micro_ds.setCurrentIndex(ds_idx)
                            self.update_plot_keep_zoom()
                        except Exception as exc:
                            # Never silently: a click that does nothing reads
                            # as a click that was not registered.
                            self._show_status(
                                f"The peak at {click_x_raw:.2f}° could not be fitted: {exc}", 8000)
        elif event.button == 3:
            if event.xdata is None or event.ydata is None:
                return
            if is_bg_mode:
                best_ds_idx, best_val, min_pixel_dist = -1, None, float('inf')
                for i, ds in enumerate(self.datasets):
                    if not self.is_visible(i):
                        continue
                    if "current_x_plot" not in ds:
                        continue
                    x_raw, x_p, y_p = ds["current_x_raw"], ds["current_x_plot"], ds["current_y_plot"]
                    for j, (r_x, r_y) in enumerate(ds["bg_anchors"]):
                        sort_idx = np.argsort(x_raw)
                        px = np.interp(r_x, x_raw[sort_idx], x_p[sort_idx])
                        py = self._y_to_display(r_y, ds.get("_norm_factor", 1.0)) + (i * offset)
                        screen_pt = self.ax.transData.transform((px, py))
                        dist = np.sqrt((screen_pt[0] - mouse_x) ** 2 + (screen_pt[1] - mouse_y) ** 2)
                        if dist < min_pixel_dist:
                            min_pixel_dist, best_ds_idx, best_val = dist, i, j
                if min_pixel_dist < 30 and best_ds_idx != -1:
                    del self.datasets[best_ds_idx]["bg_anchors"][best_val]
                    self.update_plot_keep_zoom()
            else:
                best_ds_idx, best_val, min_dist_x = -1, None, float('inf')
                for i, ds in enumerate(self.datasets):
                    if not self.is_visible(i):
                        continue
                    if is_peak_mode and "peak_x_vals" in ds:
                        for p_val in list(ds["peak_x_vals"]):
                            dist = abs(p_val - event.xdata)
                            if dist < min_dist_x:
                                min_dist_x, best_ds_idx, best_val = dist, i, p_val
                    elif is_fit_mode and "fits" in ds:
                        for j, fit in enumerate(ds["fits"]):
                            dist = abs(fit["x0"] - event.xdata)
                            if dist < min_dist_x:
                                min_dist_x, best_ds_idx, best_val = dist, i, j
                if min_dist_x < 1.0 and best_ds_idx != -1:
                    if is_peak_mode:
                        self.datasets[best_ds_idx]["peak_x_vals"].remove(best_val)
                    elif is_fit_mode:
                        deleted_fit = self.datasets[best_ds_idx]["fits"].pop(best_val)
                        target_x0 = f"{deleted_fit['x0']:.4f}"
                        target_ds_label = self.datasets[best_ds_idx]["label"]
                        for row in range(self.table_fits.rowCount()):
                            item_x0 = self.table_fits.item(row, 0)
                            item_ds = self.table_fits.item(row, 7)
                            if item_x0 and item_ds and item_x0.text() == target_x0 and item_ds.text() == target_ds_label:
                                self.table_fits.removeRow(row)
                                break
                    self.update_plot_keep_zoom()

    def _set_canvas_cursor(self, shape):
        """Set the plot cursor, but only when the shape actually changes.

        on_mouse_move fires for every pixel the pointer travels, and it used
        to call setCursor on each one -- thousands of times a second of
        movement, almost always to the shape already in force. That is waste
        on any platform, and on this one it is worse than waste: Qt 6.11 on
        macOS 26 crashes inside QImage::toCGImage() while building the
        cursor bitmap (CoreGraphics rejects the colour space), taking the
        whole application down mid-session. The crash cannot be caught from
        Python -- it arrives as SIGTRAP from CoreGraphics, not as an
        exception -- so the only defence is to stop asking Qt to do the work
        when nothing has changed, which takes the number of calls from
        thousands to a handful.
        """
        if getattr(self, "_canvas_cursor_shape", None) == shape:
            return
        self._canvas_cursor_shape = shape
        try:
            self.canvas.setCursor(shape)
        except Exception:
            pass

    def on_mouse_move(self, event):
        """Handle mouse move events for dragging and cursor updates."""
        # Update cursor for pan mode
        if hasattr(self, '_pan_start') and self._pan_start is not None:
            x0, y0 = self._pan_start
            to_data = self._pan_transform.transform
            (xa, ya), (xb, yb) = to_data((x0, y0)), to_data((event.x, event.y))
            self.ax.set_xlim(*(v + xa - xb for v in self._pan_start_xlim))
            self.ax.set_ylim(*(v + ya - yb for v in self._pan_start_ylim))
            self.canvas.draw_idle()
            return

        # Handle background point dragging - FIX: check if _drag_bg_pt is not None
        if getattr(self, '_drag_bg_pt', None) is not None and event.inaxes == self.ax:
            ds_idx, anchor_idx = self._drag_bg_pt
            ds = self.datasets[ds_idx]
            offset, y_trans = self.spin_offset.value(), self.combo_ys.currentText()
            sort_idx = np.argsort(ds["current_x_plot"])
            raw_x = np.interp(event.xdata, ds["current_x_plot"][sort_idx], ds["current_x_raw"][sort_idx])
            clicked_trans_y = event.ydata - (ds_idx * offset)
            norm = ds.get("_norm_factor", 1.0)
            raw_y = self._y_from_display(clicked_trans_y, norm)
            ds["bg_anchors"][anchor_idx] = (raw_x, raw_y)
            bg_method = self.combo_bg_method.currentText()
            bg_deg = self.spin_bg_deg.value()
            x_raw = ds["current_x_raw"]
            bg_anchors = ds["bg_anchors"]
            bg_anchors_sorted = sorted(bg_anchors, key=lambda pt: pt[0])
            xa = np.array([pt[0] for pt in bg_anchors_sorted])
            ya = np.array([pt[1] for pt in bg_anchors_sorted])
            xa, unique_idx = np.unique(xa, return_index=True)
            ya = ya[unique_idx]
            if len(xa) > 1:
                if "Poly" in bg_method:
                    bg_line = np.polyval(np.polyfit(xa, ya, min(bg_deg, len(xa) - 1)), x_raw)
                elif "Cubic" in bg_method:
                    bg_line = CubicSpline(xa, ya, bc_type='natural')(x_raw) if len(xa) >= 4 else interp1d(xa, ya,
                                                                                                          kind='linear',
                                                                                                          fill_value="extrapolate")(
                        x_raw)
                elif "Linear" in bg_method:
                    bg_line = interp1d(xa, ya, kind='linear', fill_value="extrapolate")(x_raw)
            else:
                bg_line = np.ones_like(x_raw) * ya[0]
            ds["current_bg_line"] = bg_line
            if "_bg_line_artist" in ds and ds["_bg_line_artist"]:
                new_y = self._y_to_display(bg_line, norm)
                ds["_bg_line_artist"].set_ydata(new_y + (ds_idx * offset))
            if "_bg_scat_artist" in ds and ds["_bg_scat_artist"]:
                anchor_plot_x, anchor_plot_y = [], []
                x_plot = ds["current_x_plot"]
                for ax_raw, ay_raw in bg_anchors:
                    s_idx = np.argsort(x_raw)
                    px = np.interp(ax_raw, x_raw[s_idx], x_plot[s_idx])
                    py = self._y_to_display(ay_raw, norm)
                    anchor_plot_x.append(px)
                    anchor_plot_y.append(py + (ds_idx * offset))
                ds["_bg_scat_artist"].set_data(anchor_plot_x, anchor_plot_y)
            self.canvas.draw_idle()
            return

        # Update cursor for different modes
        if event.inaxes == self.ax:
            is_bg_mode = self.btn_edit_bg.isChecked()
            is_peak_mode = self.btn_edit_peaks.isChecked()
            is_fit_mode = self.btn_fit_mode.isChecked()

            if is_bg_mode or is_peak_mode or is_fit_mode:
                self._set_canvas_cursor(Qt.CursorShape.CrossCursor)
            else:
                self._set_canvas_cursor(Qt.CursorShape.ArrowCursor)
                self._update_phase_tick_tooltip(event)

            if is_peak_mode and event.xdata is not None and event.ydata is not None:
                # Full-height/width guide lines (not just the small fixed-size
                # CrossCursor icon) so the exact insertion point is visible
                # even zoomed out or far from the cursor. Snapped to the
                # nearest actual data point (see _find_peak_snap_point),
                # not just the raw cursor position -- a first version drew
                # this at the literal mouse coordinates, which meant the
                # crosshair's intersection didn't actually mark where a
                # click would insert a peak, only where the mouse happened
                # to be (reported directly: clicking at the crosshair's
                # intersection over a peak's top did not place the peak
                # there).
                snap = self._find_peak_snap_point(event)
                snap_x, snap_y = snap if snap is not None else (event.xdata, event.ydata)
                v_line = self._peak_crosshair_v
                h_line = self._peak_crosshair_h
                if v_line is None or v_line.axes is not self.ax:
                    self._peak_crosshair_v = self.ax.axvline(
                        snap_x, color='0.4', linestyle=':', linewidth=0.8, zorder=10, animated=True)
                    self._peak_crosshair_h = self.ax.axhline(
                        snap_y, color='0.4', linestyle=':', linewidth=0.8, zorder=10, animated=True)
                else:
                    v_line.set_xdata([snap_x, snap_x])
                    h_line.set_ydata([snap_y, snap_y])
                self._blit_crosshair()
            else:
                self._clear_peak_crosshair()
        else:
            QToolTip.hideText()
            self._clear_peak_crosshair()

    def _update_phase_tick_tooltip(self, event):
        """Show hkl/2θ/d for the nearest reflection when hovering over a
        confirmed-phase reference tick (the small vertical marks below the
        pattern). Degrades silently (no tooltip) if that phase's
        HklLookupWorker hasn't finished yet, or has no cod_id to look up."""
        if event.xdata is None or event.ydata is None:
            QToolTip.hideText()
            return
        for y_lo, y_hi, phase in getattr(self, '_phase_tick_regions', []):
            if not (y_lo <= event.ydata <= y_hi):
                continue
            hkl_data = phase.get("hkl_data")
            if not hkl_data:
                QToolTip.hideText()
                return
            x_mode = self.combo_xaxis.currentText()
            best, best_dist = None, None
            for d, two_theta, hkl_str in hkl_data:
                if "2θ" in x_mode:
                    val = two_theta
                elif "d" in x_mode:
                    val = d
                elif "1/Q" in x_mode:
                    val = d / (2.0 * np.pi)
                else:
                    val = two_theta
                dist = abs(val - event.xdata)
                if best_dist is None or dist < best_dist:
                    best_dist, best = dist, (d, two_theta, hkl_str)
            if best is None:
                QToolTip.hideText()
                return
            # Gate on proximity so the tooltip only appears near an actual
            # reflection, not anywhere along the whole tick band.
            xlim = self.ax.get_xlim()
            axis_span = abs(xlim[1] - xlim[0]) or 1.0
            if best_dist / axis_span > 0.01:
                QToolTip.hideText()
                return
            d, two_theta, hkl_str = best
            label = phase.get("display_label") or phase["name"]
            text = f"{label}\nhkl: {hkl_str or '?'}\n2θ = {two_theta:.3f}°\nd = {d:.4f} Å"
            QToolTip.showText(QCursor.pos(), text, self.canvas)
            return
        QToolTip.hideText()

    def on_release(self, event):
        """Handle mouse release events."""
        self._drag_bg_pt = None
        self._shift_pressed = False

        # Reset pan cursor
        if hasattr(self, '_pan_start'):
            self._pan_start = None
            self._set_canvas_cursor(Qt.CursorShape.ArrowCursor)

        # If we were panning, redraw with zoom preserved
        if hasattr(self, '_pan_start_xlim') and hasattr(self, '_pan_start_ylim'):
            self._keep_zoom = True
            self.canvas.draw_idle()

    @staticmethod
    def follow_current_row(table):
        """Keep the row the keyboard has moved to on screen.

        These tables run with autoScroll off, and in Qt that one property also
        governs whether the view follows its current item: with it off, the
        arrow keys moved the selection -- and redrew the purple preview for the
        new candidate -- while the list itself stayed put, so the row being
        previewed could be out of sight with nothing to say which it was. The
        property stays off, since turning it back on would also let a click on
        a wide cell drag the view sideways; this restores only the following.
        EnsureVisible scrolls just far enough, so a row already in view does not
        move and the list does not jump when the mouse is used."""
        def follow(row, column, *_):
            if row < 0:
                return
            index = table.model().index(row, max(column, 0))
            table.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
        table.currentCellChanged.connect(follow)

    def install_proportional_columns(self, table, shares, floors,
                                     ceilings=None, elastic=0):
        """Let a table's columns follow the width of the panel they sit in.

        Qt's own modes are each wrong here in a different way. Interactive
        leaves every column at its starting width, so widening the panel only
        adds empty space on the right. Stretch divides the width evenly, which
        gives a two-character column as much room as a phase name. Stretching
        the last section grows that one column and freezes the rest.

        So each column takes `shares[i]` of the viewport, bounded by its own
        floor and ceiling -- a percentage needs a floor to stay readable and a
        ceiling past which more width is only white space -- and the `elastic`
        column absorbs whatever is left over, which is also what keeps the
        total exact to the pixel.

        Dragging a divider changes those proportions rather than replacing
        them with fixed widths, so the table goes on following the panel
        under the ratio the user chose. Freezing the widths instead, as this
        first did, meant that touching a divider once -- the natural thing to
        do when a column is too narrow to read -- silently stopped the table
        resizing for the rest of the session, with nothing on screen to say
        so and no way back short of restarting.

        `shares` entries may be None for the elastic column, whose width is
        never a share of anything.
        """
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setMinimumSectionSize(min(floors) if floors else 40)
        table._auto_columns = {
            "shares": shares,
            "floors": floors,
            "ceilings": ceilings or [None] * len(shares),
            "elastic": elastic,
            "user_sized": False,
            "applying": False,
        }
        if not hasattr(self, "_proportional_tables"):
            self._proportional_tables = []
        self._proportional_tables.append(table)
        header.sectionResized.connect(
            lambda *_, t=table: self._on_auto_section_resized(t))
        table.viewport().installEventFilter(self)
        self.autosize_table_columns(table)

    def _on_auto_section_resized(self, table):
        """Re-express a user's drag as the proportions to keep from now on.

        The widths they dragged to are read back as shares of the width the
        table has at this moment, so the ratio survives every later resize
        while the table still grows and shrinks with the panel. Ceilings are
        dropped once the user has spoken -- they have just asked for a width,
        which is not for this to overrule -- and a floor gives way to a
        narrower column if that is what they chose."""
        spec = getattr(table, "_auto_columns", None)
        if spec is None or spec["applying"]:
            return
        total = table.viewport().width()
        if total <= 0:
            return
        widths = [table.columnWidth(i) for i in range(table.columnCount())]
        spec["shares"] = [None if i == spec["elastic"] else w / total
                          for i, w in enumerate(widths)]
        spec["ceilings"] = [None] * len(widths)
        spec["floors"] = [min(spec["floors"][i], w) for i, w in enumerate(widths)]
        spec["user_sized"] = True

    def autosize_table_columns(self, table):
        """Recompute one registered table's column widths for its width now."""
        spec = getattr(table, "_auto_columns", None)
        if spec is None:
            return
        spec["applying"] = True
        try:
            total = table.viewport().width()
            elastic = spec["elastic"]
            widths = []
            for i, share in enumerate(spec["shares"]):
                if i == elastic or share is None:
                    widths.append(0)
                    continue
                w = total * share
                ceiling = spec["ceilings"][i]
                if ceiling is not None:
                    w = min(ceiling, w)
                widths.append(int(max(spec["floors"][i], w)))
            widths[elastic] = max(spec["floors"][elastic],
                                  total - sum(widths) + widths[elastic])
            for i, w in enumerate(widths):
                table.setColumnWidth(i, w)
        finally:
            spec["applying"] = False

    def eventFilter(self, obj, event):
        """Filter events to capture keyboard events before matplotlib."""
        if event.type() == event.Type.Resize:
            for table in getattr(self, "_proportional_tables", ()):
                try:
                    viewport = table.viewport()
                except RuntimeError:
                    # The window is being torn down: Qt can still deliver
                    # events after the C++ side of a child widget is gone, and
                    # touching it here raises rather than returning None.
                    continue
                if obj is viewport:
                    self.autosize_table_columns(table)
                    return False
        # The matches table is built before the plot canvas, and its first
        # resize arrives in between, so the canvas cannot be assumed to exist.
        canvas = getattr(self, "canvas", None)
        if canvas is None:
            return super().eventFilter(obj, event)
        if obj == canvas and event.type() == event.Type.KeyPress:
            key = event.key()

            if key == Qt.Key.Key_Left:
                self._move_plot(-1, 0)
                return True
            elif key == Qt.Key.Key_Right:
                self._move_plot(1, 0)
                return True
            elif key == Qt.Key.Key_Up:
                self._move_plot(0, 1)
                return True
            elif key == Qt.Key.Key_Down:
                self._move_plot(0, -1)
                return True
            elif key == Qt.Key.Key_Shift:
                self._shift_pressed = True
                return False
        elif obj == canvas and event.type() == event.Type.KeyRelease:
            if event.key() == Qt.Key.Key_Shift:
                self._shift_pressed = False
                return False

        return super().eventFilter(obj, event)

    def _move_plot(self, dx_dir, dy_dir):
        """Move the plot in the specified direction."""
        if not hasattr(self, "ax") or self.ax is None:
            return

        try:
            x_min, x_max = self.ax.get_xlim()
            y_min, y_max = self.ax.get_ylim()
        except Exception:
            return

        # Speed: 10% normal, 30% with Shift
        speed_factor = 0.3 if self._shift_pressed else 0.1

        dx = (x_max - x_min) * speed_factor
        dy = (y_max - y_min) * speed_factor

        if dx_dir != 0:
            # Check inverted mode (d-spacing or 1/Q)
            x_mode = self.combo_xaxis.currentText()
            is_inverted = "d" in x_mode or "1/Q" in x_mode

            if is_inverted:
                dx_dir = -dx_dir

            new_xmin = x_min + (dx * dx_dir)
            new_xmax = x_max + (dx * dx_dir)
            self.ax.set_xlim(new_xmin, new_xmax)

        if dy_dir != 0:
            new_ymin = y_min + (dy * dy_dir)
            new_ymax = y_max + (dy * dy_dir)
            self.ax.set_ylim(new_ymin, new_ymax)

        self._keep_zoom = True
        self.canvas.draw_idle()

        # Update status bar
        x_mode = self.combo_xaxis.currentText()
        if "2θ" in x_mode:
            x_label = "2θ"
        elif "d" in x_mode:
            x_label = "d"
        else:
            x_label = "1/Q"

        final_xlim = self.ax.get_xlim()
        final_ylim = self.ax.get_ylim()
        self._show_status(
            f"View: {x_label} {final_xlim[0]:.3f} - {final_xlim[1]:.3f}, "
            f"Intensity {final_ylim[0]:.2f} - {final_ylim[1]:.2f}",
            2000
        )

    # ============================================================
    # Main Update Plot Method
    # ============================================================

    def _norm_basis(self, ds):
        """The 2-theta and intensity a dataset is drawn from: its measured
        counts, or the background-subtracted ones when that is applied."""
        mask = ds["x"] > 0.001
        x_raw = np.asarray(ds["x"], dtype=float)[mask]
        y = np.asarray(ds["y"], dtype=float)[mask]
        if self.check_apply_bg.isChecked() and ds.get("bg_anchors") \
                and len(ds.get("current_bg_subtracted_y", ())) == len(y):
            y = np.asarray(ds["current_bg_subtracted_y"], dtype=float)
        return x_raw, y

    def _norm_factor(self, x_raw, y, mode=None):
        """Factor that brings a pattern to the selected normalization; 1.0
        for none, or when the quantity it divides by is not positive (an
        empty reference window, a pattern of zeros)."""
        mode = mode or self.combo_norm.currentText()
        if len(y) == 0 or mode.startswith("None"):
            return 1.0
        if mode.startswith("Maximum"):
            ref = float(np.max(y))
        elif mode.startswith("Integrated"):
            # Mean intensity over the pattern, as the integral over its
            # angular span: unlike a sum of points it does not depend on the
            # step size, so patterns measured with different steps compare.
            order = np.argsort(x_raw)
            xs, ys = x_raw[order], y[order]
            span = xs[-1] - xs[0]
            ref = float(np.trapezoid(ys, xs) / span) if span > 0 else float(np.mean(ys))
        else:
            c, w = self.spin_norm_ref.value(), self.spin_norm_win.value()
            sel = (x_raw >= c - w) & (x_raw <= c + w)
            ref = float(np.max(y[sel])) if np.any(sel) else 0.0
        return 1.0 / ref if ref > 0 else 1.0

    def _y_to_display(self, y, factor=1.0):
        """Measured intensity (array or scalar) to the plotted value: scaled
        by the normalization factor, then the Y-axis transform. The waterfall
        offset is added by the caller."""
        y_trans = self.combo_ys.currentText()
        yv = np.asarray(y, dtype=float) * factor
        if "Log10" in y_trans:
            yv = np.log10(np.where(yv <= 0, 1e-6, yv))
        elif "sqrt" in y_trans:
            yv = np.sqrt(np.where(yv < 0, 0, yv))
        return yv if np.ndim(y) else float(yv)

    def _y_from_display(self, yd, factor=1.0):
        """Inverse of _y_to_display, for a point clicked or dragged on the
        plot (offset already removed)."""
        y_trans = self.combo_ys.currentText()
        if "Log10" in y_trans:
            y = 10 ** yd
        elif "sqrt" in y_trans:
            y = max(yd, 0) ** 2
        else:
            y = yd
        return y / factor if factor else y

    def _on_normalization_changed(self, *args):
        """Switch normalization, keeping the stacked patterns as far apart on
        screen as they were: the vertical offset is in plotted units, so it is
        rescaled by the change in the first visible pattern's factor rather
        than left at a value that would now be thousands of times too large,
        or too small."""
        new_mode = self.combo_norm.currentText()
        is_ref = new_mode.startswith("Reference")
        self.spin_norm_ref.setEnabled(is_ref)
        self.spin_norm_win.setEnabled(is_ref)
        old_mode = getattr(self, "_norm_mode_shown", "None")
        first = next((ds for i, ds in enumerate(self.datasets) if self.is_visible(i)), None)
        offset = self.spin_offset.value()
        normalized = not new_mode.startswith("None")
        self.spin_offset.blockSignals(True)
        # Precision first: set after the value, a two-decimal box would round
        # an offset of 0.19 to 0.2, and the trip back to counts would land
        # visibly off the spacing the user had.
        self.spin_offset.setDecimals(5 if normalized else 2)
        self.spin_offset.setSingleStep(0.1 if normalized else 500)
        if first is not None and offset > 0 and "Linear" in self.combo_ys.currentText():
            x_raw, y = self._norm_basis(first)
            f_old, f_new = self._norm_factor(x_raw, y, old_mode), self._norm_factor(x_raw, y, new_mode)
            self.spin_offset.setValue(offset * f_new / f_old)
        self.spin_offset.blockSignals(False)
        self._norm_mode_shown = new_mode
        self.update_plot()

    def update_plot(self):
        """Update the main XRD plot with zoom preservation."""
        # Save current limits before clearing
        if self._keep_zoom and getattr(self, 'ax', None) is not None:
            try:
                saved_xlim = self.ax.get_xlim()
                saved_ylim = self.ax.get_ylim()
            except Exception:
                saved_xlim, saved_ylim = None, None
        else:
            saved_xlim, saved_ylim = None, None

        self.ax.clear()

        if not self.datasets:
            self.canvas.draw_idle()
            return

        try:
            offset = self.spin_offset.value()
            lam = self.spin_lambda.value()
            y_trans = self.combo_ys.currentText()
            x_mode = self.combo_xaxis.currentText()
            bg_method = self.combo_bg_method.currentText()
            bg_deg = self.spin_bg_deg.value()
            apply_bg = self.check_apply_bg.isChecked()
            show_crosses = self.check_show_peak_marks.isChecked()
            show_labels = self.check_show_peak_labels.isChecked()

            if "2θ" in x_mode:
                xlabel = f"2θ (°, λ = {lam:.5f} Å)"
            elif "d" in x_mode:
                xlabel = "d (Å)"
            elif "1/Q" in x_mode:
                xlabel = "1/Q (Å)"

            global_max_y = 0
            label_x, label_y = [], []
            global_min_x, global_max_x = float('inf'), float('-inf')
            visible_count = 0
            lowest_tick = 0
            tick_height = 0
            tick_step = 0

            for i, data in enumerate(self.datasets):
                if not self.is_visible(i):
                    continue
                visible_count += 1
                table_item = self.table.item(i, 2)
                label_text = table_item.text() if table_item else data["label"]
                mask = data["x"] > 0.001
                x_raw, y_raw = data["x"][mask], data["y"][mask]
                y_val = np.copy(y_raw)
                bg_line = np.zeros_like(y_val)
                bg_anchors = data.get("bg_anchors", [])

                if len(bg_anchors) > 0:
                    bg_anchors_sorted = sorted(bg_anchors, key=lambda pt: pt[0])
                    xa = np.array([pt[0] for pt in bg_anchors_sorted])
                    ya = np.array([pt[1] for pt in bg_anchors_sorted])
                    xa, unique_idx = np.unique(xa, return_index=True)
                    ya = ya[unique_idx]
                    if len(xa) > 1:
                        if "Poly" in bg_method:
                            bg_line = np.polyval(np.polyfit(xa, ya, min(bg_deg, len(xa) - 1)), x_raw)
                        elif "Cubic" in bg_method:
                            bg_line = CubicSpline(xa, ya, bc_type='natural')(x_raw) if len(xa) >= 4 else interp1d(xa,
                                                                                                                  ya,
                                                                                                                  kind='linear',
                                                                                                                  fill_value="extrapolate")(
                                x_raw)
                        elif "Linear" in bg_method:
                            bg_line = interp1d(xa, ya, kind='linear', fill_value="extrapolate")(x_raw)
                    else:
                        bg_line = np.ones_like(x_raw) * ya[0]
                    data["current_bg_line"] = bg_line

                if len(bg_anchors) > 0:
                    data["current_bg_subtracted_y"] = np.maximum(y_val - bg_line, 0)
                else:
                    data["current_bg_subtracted_y"] = y_val

                if apply_bg and len(bg_anchors) > 0:
                    y_val = data["current_bg_subtracted_y"]

                norm = self._norm_factor(x_raw, y_val)
                data["_norm_factor"] = norm
                y_val = self._y_to_display(y_val, norm)
                if not apply_bg and len(bg_anchors) > 0:
                    bg_line = self._y_to_display(bg_line, norm)

                # Each dataset converts with its OWN wavelength (see
                # _ds_lambda) rather than the single Tab 1 value, since two
                # loaded files can genuinely have been measured with
                # different radiation -- only 2theta mode plots the raw
                # angle directly and needs no wavelength at all.
                lam_i = self._ds_lambda(data)
                if "2θ" in x_mode:
                    x_plot = x_raw
                elif "d" in x_mode:
                    x_plot = lam_i / (2.0 * np.sin(np.radians(x_raw / 2.0)))
                elif "1/Q" in x_mode:
                    x_plot = lam_i / (4.0 * np.pi * np.sin(np.radians(x_raw / 2.0)))

                base_y = y_val + (i * offset)
                data["current_x_plot"], data["current_y_plot"], data["current_x_raw"] = x_plot, base_y, x_raw

                if len(x_plot) > 0:
                    global_min_x = min(global_min_x, np.min(x_plot))
                    global_max_x = max(global_max_x, np.max(x_plot))
                # base_y is empty exactly when x_plot is (same mask/length):
                # e.g. a Crop range narrow enough to isolate only the
                # x<=0.001 junk point some instrument formats include, which
                # the `mask = data["x"] > 0.001` filter above then strips down
                # to nothing. max() on an empty array raises ValueError,
                # which -- since self.ax.clear() already ran but
                # canvas.draw_idle() hasn't -- previously left a stale plot
                # frozen on screen with only a console print, no visible error.
                if len(base_y) > 0:
                    global_max_y = max(global_max_y, float(np.max(base_y)))

                x_vis, y_vis = downsample(x_plot, base_y, max_points=4000)
                self.ax.plot(x_vis, y_vis, label=label_text, color=data["color"], linewidth=self.spin_line_w.value())

                if not apply_bg and len(bg_anchors) > 0:
                    line_artist, = self.ax.plot(x_plot, bg_line + (i * offset), '--', color='gray', linewidth=1.5,
                                                alpha=0.8)
                    anchor_plot_x, anchor_plot_y = [], []
                    for ax_raw, ay_raw in bg_anchors:
                        sort_idx = np.argsort(x_raw)
                        px = np.interp(ax_raw, x_raw[sort_idx], x_plot[sort_idx])
                        py = self._y_to_display(ay_raw, norm)
                        anchor_plot_x.append(px)
                        anchor_plot_y.append(py + (i * offset))
                    scat_artist, = self.ax.plot(anchor_plot_x, anchor_plot_y, 's', color='#2196F3', markersize=6)
                    data["_bg_line_artist"] = line_artist
                    data["_bg_scat_artist"] = scat_artist

                peak_indices = [np.argmin(np.abs(x_raw - p_val)) for p_val in data["peak_x_vals"]]
                if peak_indices:
                    if show_crosses:
                        self.ax.plot(x_plot[peak_indices], base_y[peak_indices], "x", color="red", markersize=6)
                    if show_labels:
                        label_x.extend(x_plot[peak_indices])
                        label_y.extend(base_y[peak_indices])

                if "fits" in data:
                    for fit in data["fits"]:
                        fx_raw, fy_raw = fit["x_slice"], fit["y_fit"]
                        if "2θ" in x_mode:
                            fx_plot = fx_raw
                        elif "d" in x_mode:
                            fx_plot = lam_i / (2.0 * np.sin(np.radians(fx_raw / 2.0)))
                        elif "1/Q" in x_mode:
                            fx_plot = lam_i / (4.0 * np.pi * np.sin(np.radians(fx_raw / 2.0)))
                        f_bg = None
                        if not apply_bg and len(bg_anchors) > 0:
                            f_bg = interp1d(x_raw, bg_line, bounds_error=False, fill_value="extrapolate")
                            fy_raw = fy_raw + f_bg(fx_raw)
                        fy_raw = self._y_to_display(fy_raw, norm)
                        fy_plot = fy_raw + (i * offset)
                        self.ax.plot(fx_plot, fy_plot, color='#E91E63', linewidth=2.0)
                        if apply_bg or f_bg is None:
                            fill_base = np.full_like(fy_raw, i * offset, dtype=float)
                        else:
                            base_raw = self._y_to_display(f_bg(fx_raw), norm)
                            fill_base = base_raw + (i * offset)
                        self.ax.fill_between(fx_plot, fill_base, fy_plot, color='#E91E63', alpha=0.3)

            if label_x:
                self.ax.add_artist(PeakLabels(label_x, label_y))

            if global_min_x == float('inf'):
                global_min_x, global_max_x = 0, 180

            # Reference strip below the pattern: which extracted peak belongs to
            # which phase, and what the candidate under the cursor would add.
            #
            # The candidate preview used to be drawn only as purple sticks over
            # the pattern, the same colour for every candidate. With one phase
            # that reads well; with a second or third to find, its sticks land
            # among reflections already accounted for, and nothing on the plot
            # says which of them are new -- which is the only question the
            # search for an additional phase is asking. The strip answers it
            # directly: row 0 marks every extracted peak in the colour of the
            # phase that explains it, black while nothing does, and the
            # candidate's own row grades each of its reflections by whether it
            # lands on a still-unexplained peak, on an explained one, or on
            # nothing. Purple is reserved for the candidate, so it can never be
            # mistaken for a confirmed phase.
            self._phase_tick_regions = []
            tick_colors = ['#e41a1c', '#377eb8', '#4daf4a', '#ff7f00', '#a65628', '#f781bf']
            candidate_color = '#7b1fa2'
            unexplained_color = '#212121'
            preview_name = getattr(self, "_preview_phase_name", None)
            if preview_name not in self.search_results_memory:
                preview_name = None

            search_idx = self.combo_search_ds.currentIndex()
            sds = self.datasets[search_idx] if 0 <= search_idx < len(self.datasets) else None
            lam_s = self._ds_lambda(sds)
            peak_owners = self._peak_owners(sds) if sds is not None else []

            def to_plot_x(two_theta, lam):
                """A 2theta position in whichever abscissa is on screen."""
                if "2θ" in x_mode:
                    return two_theta
                th = np.radians(two_theta / 2.0)
                if th <= 0:
                    return None
                d = lam / (2.0 * np.sin(th))
                if "d" in x_mode:
                    return d
                if "1/Q" in x_mode:
                    return d / (2.0 * np.pi)
                return two_theta

            show_peak_row = bool(peak_owners) and (bool(self.confirmed_phases) or preview_name is not None)
            n_rows = (1 if show_peak_row else 0) + len(self.confirmed_phases) + (1 if preview_name else 0)
            strip_shown = n_rows > 0
            if strip_shown:
                tick_height = global_max_y * 0.03
                tick_step = global_max_y * 0.05
                lowest_tick = - (n_rows + 1) * tick_step
                trans_blended = transforms.blended_transform_factory(self.ax.transAxes, self.ax.transData)
                xlim = self.ax.get_xlim()
                label_x = self.spin_phase_label_x.value()
                label_ha = 'right' if label_x > 0.6 else ('left' if label_x < 0.4 else 'center')

                def row_label(text, y_base, color):
                    # At either extreme the label is placed just outside the
                    # axes, in the margin, rather than over the row's own
                    # ticks: on an opaque background it was hiding the very
                    # reflections it names, at the high-angle end above all,
                    # where the default position sits. The layout engine sees
                    # the text (clip_on False, in_layout True) and reserves
                    # the room. Anywhere between the extremes the label is
                    # where the user asked for it, over the data.
                    bbox_cfg = None
                    if self.check_phase_label_bg.isChecked() or self.check_phase_label_border.isChecked():
                        bbox_cfg = dict(
                            facecolor=(self.phase_label_bg_color
                                       if self.check_phase_label_bg.isChecked() else 'none'),
                            edgecolor=(color if self.check_phase_label_border.isChecked() else 'none'),
                            linewidth=0.8, pad=4.0)
                    outside = label_x >= 0.97 or label_x <= 0.03
                    x_pos = (1.01 if label_x >= 0.97 else -0.01) if outside else label_x
                    ha = ('left' if label_x >= 0.97 else 'right') if outside else label_ha
                    self.ax.text(x_pos, y_base + tick_height / 2, text, color=color, va='center',
                                 ha=ha, fontsize=9, transform=trans_blended, zorder=5,
                                 bbox=bbox_cfg, clip_on=False)

                row = 0
                # --- row 0: the extracted peaks, coloured by owner ------------
                if show_peak_row:
                    y_base = - (row + 1) * tick_step
                    lo, hi = self._measured_x_bounds(sds, x_mode, lam_s, global_min_x, global_max_x)
                    lo, hi = max(lo, xlim[0]), min(hi, xlim[1])
                    for owner in [None] + list(range(len(self.confirmed_phases))):
                        xs = [to_plot_x(tt, lam_s) for tt, o in peak_owners if o == owner]
                        xs = [v for v in xs if v is not None and lo <= v <= hi]
                        if not xs:
                            continue
                        if owner is None:
                            self.ax.vlines(x=xs, ymin=y_base, ymax=y_base + tick_height,
                                           color=unexplained_color, linewidth=1.8, zorder=4)
                        else:
                            self.ax.vlines(x=xs, ymin=y_base, ymax=y_base + tick_height,
                                           color=tick_colors[owner % len(tick_colors)],
                                           linewidth=1.2, alpha=0.85, zorder=3)
                    n_open = sum(1 for _, o in peak_owners if o is None)
                    row_label(f"Extracted peaks ({n_open} unexplained)" if n_open
                              else "Extracted peaks (all explained)",
                              y_base, unexplained_color)
                    row += 1

                # --- one row per confirmed phase ----------------------------
                for k, phase in enumerate(self.confirmed_phases):
                    color, y_base = tick_colors[k % len(tick_colors)], - (row + 1) * tick_step
                    row += 1
                    owner_ds = next((d for d in self.datasets if id(d) == phase.get("dataset_id")), None)
                    lam_phase = self._ds_lambda(owner_ds)
                    # Bounded by the range actually MEASURED, not the axis
                    # limits: a calculated pattern runs to 150 degrees, and a
                    # scan ending earlier would otherwise trail ticks over empty
                    # axis, predicting reflections that were never scanned.
                    tick_lo, tick_hi = self._measured_x_bounds(
                        owner_ds, x_mode, lam_phase, global_min_x, global_max_x)
                    tick_lo, tick_hi = max(tick_lo, xlim[0]), min(tick_hi, xlim[1])
                    # Every reflection the structure has, at the cell scaling
                    # the match refined -- the same list the completeness check
                    # uses (see phase_all_d_spacings, phase_two_theta).
                    ph_scale = float(phase.get("d_scale") or 1.0)
                    plot_x = []
                    for d_raw in self.phase_all_d_spacings(phase):
                        d = d_raw * ph_scale
                        val = None
                        if "2θ" in x_mode and d > lam_phase / 2.0:
                            val = np.degrees(2.0 * np.arcsin(lam_phase / (2.0 * d)))
                        elif "d" in x_mode:
                            val = d
                        elif "1/Q" in x_mode:
                            val = d / (2.0 * np.pi)
                        if val is not None and tick_lo <= val <= tick_hi:
                            plot_x.append(val)
                    if plot_x:
                        self.ax.vlines(x=plot_x, ymin=y_base, ymax=y_base + tick_height, color=color, linewidth=1.5)
                        label_text = phase.get("display_label") or phase["name"]
                        row_label(formula_with_subscripts(label_text[:25]), y_base, color)
                        self._phase_tick_regions.append((y_base, y_base + tick_height, phase))

                # --- the candidate under the cursor, graded by coincidence ---
                if preview_name is not None:
                    y_base = - (row + 1) * tick_step
                    db_d, db_i, _cid = self.search_results_memory[preview_name]
                    c_scale = float(getattr(self, "_phase_cell_scale", {}).get(preview_name, 1.0))
                    tol = self.spin_2th_tol.value()
                    lo, hi = self._measured_x_bounds(sds, x_mode, lam_s, global_min_x, global_max_x)
                    lo, hi = max(lo, xlim[0]), min(hi, xlim[1])
                    peaks_tt = np.array([tt for tt, _ in peak_owners], dtype=float)
                    owners = [o for _, o in peak_owners]
                    graded = {"new": [], "shared": [], "none": []}
                    hit_open = set()
                    stick_x, stick_y = [], []
                    for d, inten in zip(np.asarray(db_d, dtype=float), np.asarray(db_i, dtype=float)):
                        d = d * c_scale
                        if not np.isfinite(d) or d <= lam_s / 2.0:
                            continue
                        tt = float(np.degrees(2.0 * np.arcsin(lam_s / (2.0 * d))))
                        val = to_plot_x(tt, lam_s)
                        if val is None or not (lo <= val <= hi):
                            continue
                        stick_x.append(val)
                        stick_y.append((inten / 1000.0) * global_max_y)
                        cls = "none"
                        if peaks_tt.size:
                            j = int(np.argmin(np.abs(peaks_tt - tt)))
                            if abs(peaks_tt[j] - tt) <= tol:
                                if owners[j] is None:
                                    cls = "new"
                                    hit_open.add(j)
                                else:
                                    cls = "shared"
                        graded[cls].append(val)
                    style = {"new": (1.0, 2.2, 1.0), "shared": (0.55, 1.2, 0.55), "none": (0.3, 1.0, 0.3)}
                    for cls, xs in graded.items():
                        if xs:
                            frac, lw, alpha = style[cls]
                            self.ax.vlines(x=xs, ymin=y_base, ymax=y_base + frac * tick_height,
                                           color=candidate_color, linewidth=lw, alpha=alpha, zorder=4)
                    n_open = sum(1 for o in owners if o is None)
                    tag = (f"  – explains {len(hit_open)} of {n_open} unexplained"
                           if show_peak_row and n_open else "")
                    # The "[ID nnnn]" disambiguator is dropped here: the row is
                    # for reading which reflections are new, and the ID was
                    # what pushed the count off the end of the label.
                    short = re.sub(r'\s*\[ID\s+\d+[^\]]*\]', '', preview_name)
                    short = short if len(short) <= 30 else short[:29] + "…"
                    short = formula_with_subscripts(short)
                    row_label(f"▸ {short}{tag}", y_base, candidate_color)
                    # The stick pattern stays over the data as well, lighter, for
                    # the intensity comparison the strip cannot show.
                    if stick_x:
                        self.overlay_lines = self.ax.vlines(x=stick_x, ymin=0, ymax=stick_y,
                                                            color=candidate_color, linewidth=1.5,
                                                            alpha=0.35, zorder=2)
            else:
                lowest_tick = 0

            # Axis labels and formatting
            self.ax.set_xlabel(xlabel, fontsize=self.spin_f_label.value())
            normalized = not self.combo_norm.currentText().startswith("None")
            unit_str = "arb. units" if (offset > 0 and visible_count > 1) else "counts"
            base_lbl = "Normalized intensity" if normalized else "Intensity"
            unit_part = f" ({unit_str})" if not normalized or (offset > 0 and visible_count > 1) else ""
            lbl = base_lbl.lower() if normalized else base_lbl
            if "Log10" in y_trans:
                ylbl_final = f"Log10 {lbl}{unit_part}"
            elif "sqrt" in y_trans:
                ylbl_final = f"Sqrt {lbl}{unit_part}"
            else:
                ylbl_final = f"{base_lbl}{unit_part}"
            self.ax.set_ylabel(ylbl_final, fontsize=self.spin_f_label.value())

            aw = self.spin_axis_w.value()
            self.ax.tick_params(which='both', direction='in', top=True, right=True, labelsize=self.spin_f_ticks.value(),
                                width=aw)
            for spine in self.ax.spines.values():
                spine.set_linewidth(aw)

            if self.check_minor.isChecked():
                self.ax.xaxis.set_minor_locator(AutoMinorLocator())
                self.ax.yaxis.set_minor_locator(AutoMinorLocator())
                self.ax.tick_params(which='minor', direction='in', length=3, top=True, right=True)

            # Set limits - with zoom preservation
            if self._keep_zoom and saved_xlim is not None and saved_ylim is not None:
                try:
                    # Ensure limits are valid (min < max)
                    if saved_xlim[0] < saved_xlim[1] and saved_ylim[0] < saved_ylim[1]:
                        self.ax.set_xlim(saved_xlim[0], saved_xlim[1])
                        self.ax.set_ylim(saved_ylim[0], saved_ylim[1])
                        self._keep_zoom = False
                except Exception as e:
                    print(f"Error restoring zoom: {e}")
                    self._keep_zoom = False
            else:
                # Auto-scale if no zoom preserved
                self.ax.autoscale(enable=True, axis='both', tight=None)

                # Adjust bottom for confirmed phases
                if strip_shown and tick_height > 0:
                    current_bottom = self.ax.get_ylim()[0]
                    new_bottom = min(current_bottom, lowest_tick - tick_height * 0.5)
                    self.ax.set_ylim(bottom=new_bottom)

                # Apply user-defined ranges if set
                try:
                    if self.x_range.text().strip():
                        x_range = list(map(float, self.x_range.text().split(',')))
                        if len(x_range) == 2 and x_range[0] < x_range[1]:
                            self.ax.set_xlim(x_range[0], x_range[1])
                    if self.y_range.text().strip():
                        y_range = list(map(float, self.y_range.text().split(',')))
                        if len(y_range) == 2 and y_range[0] < y_range[1]:
                            self.ax.set_ylim(y_range[0], y_range[1])
                except Exception:
                    pass

            # Legend
            try:
                leg_size = self.spin_leg_font.value()
                leg_style = self.combo_leg_style.currentText()
                leg_mode = self.combo_leg_mode.currentText()
                wgt = 'bold' if leg_style == 'bold' else 'normal'
                sty = 'italic' if leg_style == 'italic' else 'normal'
                legend_handles, legend_labels = self.ax.get_legend_handles_labels()
                if legend_handles:
                    if getattr(self.ax, 'legend_', None):
                        self.ax.legend_.remove()
                    leg = None
                    ncol = self.spin_leg_ncol.value()
                    if leg_mode == 'Auto':
                        auto_ncol = max(1, visible_count // 12)
                        leg = self.ax.legend(legend_handles, legend_labels, loc='upper right',
                                             frameon=self.check_leg_frame.isChecked(), ncol=max(ncol, auto_ncol),
                                             prop={'size': leg_size, 'weight': wgt, 'style': sty}, borderaxespad=0.3,
                                             handlelength=1.6, labelspacing=0.25)
                    elif leg_mode == 'Inset Right':
                        x0 = self.spin_leg_x.value()
                        y0 = self.spin_leg_y.value()
                        leg = self.ax.legend(legend_handles, legend_labels, loc='upper right', bbox_to_anchor=(x0, y0),
                                             bbox_transform=self.ax.transAxes, frameon=self.check_leg_frame.isChecked(),
                                             ncol=ncol, prop={'size': leg_size, 'weight': wgt, 'style': sty},
                                             borderaxespad=0.15, handlelength=1.4, labelspacing=0.2)
                    elif leg_mode == 'Inset Left':
                        x0 = self.spin_leg_x.value()
                        y0 = self.spin_leg_y.value()
                        leg = self.ax.legend(legend_handles, legend_labels, loc='upper left', bbox_to_anchor=(x0, y0),
                                             bbox_transform=self.ax.transAxes, frameon=self.check_leg_frame.isChecked(),
                                             ncol=ncol, prop={'size': leg_size, 'weight': wgt, 'style': sty},
                                             borderaxespad=0.15, handlelength=1.4, labelspacing=0.2)
                    elif leg_mode == 'Top Outside':
                        leg = self.ax.legend(legend_handles, legend_labels, loc='lower center',
                                             bbox_to_anchor=(0.5, 1.02), bbox_transform=self.ax.transAxes,
                                             frameon=self.check_leg_frame.isChecked(),
                                             ncol=max(ncol, min(4, max(1, visible_count // 8))),
                                             prop={'size': leg_size, 'weight': wgt, 'style': sty}, borderaxespad=0.2,
                                             handlelength=1.5, columnspacing=0.8, labelspacing=0.25)
                    if leg:
                        leg.set_in_layout(False)
                        try:
                            leg.get_frame().set_alpha(0.85)
                        except Exception:
                            pass
                        if self.check_drag_leg.isChecked():
                            leg.set_draggable(True)
            except AttributeError:
                self.ax.legend(loc='upper right', fontsize=10, frameon=False)

            self.canvas.draw_idle()
        except Exception as e:
            print(f"Plot error: {e}")

    # ============================================================
    # Export Methods
    # ============================================================

    def export_plot(self):
        """Export the current plot to file."""
        if not self.datasets:
            return
        f, _ = QFileDialog.getSaveFileName(self, "Export Plot", "xrd_plot.png", "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if f:
            orig_size = self.figure.get_size_inches()
            try:
                self.figure.set_size_inches(self.spin_fig_w.value() / 25.4, self.spin_fig_h.value() / 25.4)
                self.figure.savefig(f, dpi=600)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Export failed:\n{e}")
                return
            finally:
                # Back to the window's size whether or not the file was
                # written; a failed save used to leave the on-screen plot
                # drawn at the export size.
                self.figure.set_size_inches(orig_size)
                self.canvas.draw_idle()
            QMessageBox.information(self, "Success", "Plot exported successfully at 600 DPI.")

    @staticmethod
    def _html_to_plain(text):
        """The rich text shown on screen as plain text for the PDF: the chi2
        'red' subscript run on, any other written with an underscore, line
        breaks kept, tags dropped, entities decoded."""
        import html as _html
        t = re.sub(r"<sub>(.*?)</sub>",
                   lambda m: m.group(1) if m.group(1) == "red" else "_" + m.group(1), text)
        t = re.sub(r"<br\s*/?>", "\n", t)
        t = re.sub(r"<[^>]+>", "", t)
        return _html.unescape(t)

    def _pdf_wh_reading_pages(self, pdf, wh):
        """Williamson-Hall results and their reading, as A4 text pages.

        The report used to carry only the per-peak table, so the size and
        strain themselves, and what the fit does and does not support, were
        on screen but not in the document that leaves the lab. The reading
        is the same text the Microstructure tab shows, one paragraph per
        heading, wrapped and continued onto further pages as needed."""
        import textwrap
        width = 92
        head = [("Microstructure (Williamson-Hall): results and reading", "title")]
        head.append((f"Dataset: {wh.get('dataset', '')}", "small"))
        for ln in textwrap.wrap(self._html_to_plain(wh.get("settings", "")), width):
            head.append((ln, "small"))
        head.append(("", "gap"))
        intro = ("Each line is β·cosθ = Kλ/D + ε·4 sinθ: the intercept is set by the crystallite "
                 "size D, which broadens every reflection alike in these coordinates, and the "
                 "slope by the microstrain ε, whose broadening grows with angle. The reading "
                 "below says, for each phase, what its line supports.")
        for ln in textwrap.wrap(intro, width):
            head.append((ln, "italic"))
        # One block per phase, kept on one page when it fits on one.
        blocks = [head]
        for name, result, reading in wh["phases"]:
            block = [("", "gap"), (name, "head")]
            for ln in textwrap.wrap(self._html_to_plain(result), width):
                block.append((ln, "result"))
            for part in re.split(r"(?=<b>)", reading):
                plain = self._html_to_plain(part).strip()
                if not plain:
                    continue
                block.append(("", "pgap"))
                for ln in textwrap.wrap(plain, width):
                    block.append((ln, "body"))
            blocks.append(block)
        style = {"title": dict(fontsize=13, fontweight="bold"),
                 "head": dict(fontsize=10.5, fontweight="bold"),
                 "result": dict(fontsize=9.5, fontweight="bold", color="#333333"),
                 "body": dict(fontsize=9),
                 "small": dict(fontsize=8.5, color="#444444"),
                 "italic": dict(fontsize=9, style="italic", color="#444444"),
                 "gap": dict(fontsize=9), "pgap": dict(fontsize=9)}
        step = {"title": 0.032, "head": 0.024, "gap": 0.010, "pgap": 0.004}
        top, bottom = 0.95, 0.05
        page = None
        y = 0.0

        def new_page():
            nonlocal page, y
            if page is not None:
                pdf.savefig(page)
                plt.close(page)
            page = plt.figure(figsize=(8.27, 11.69))
            y = top

        for block in blocks:
            height = sum(step.get(kind, 0.0175) for _, kind in block)
            if page is None or (y - height < bottom and height <= top - bottom):
                new_page()
            for text, kind in block:
                if y < bottom:
                    new_page()
                if text:
                    page.text(0.08, y, text, ha="left", va="top", **style[kind])
                y -= step.get(kind, 0.0175)
        if page is not None:
            pdf.savefig(page)
            plt.close(page)

    def _report_radiation_text(self):
        """The radiation line of the PDF report.

        Radiation is recorded per dataset, and this used to print the Tab 1
        selector instead -- which shows whichever file happens to be selected
        -- so a report on data from two sources named one of them for both.
        One line when every dataset shares a source, otherwise one per
        source with the datasets measured with it; a user-defined wavelength
        is given as a number.
        """
        groups = {}
        for ds in self.datasets:
            text = self._ds_radiation_text(ds)
            if "Å" not in text:
                text = f"{text} ({self._ds_lambda(ds):.5f} Å)"
            groups.setdefault(text, []).append(ds.get("label", ""))
        if len(groups) <= 1:
            return f"Radiation: {next(iter(groups), self.combo_rad.currentText())}"
        lines = []
        for text, labels in groups.items():
            names = ", ".join(labels[:3])
            if len(labels) > 3:
                names += f" and {len(labels) - 3} more"
            lines.append(f"{text}: {names}")
        return "Radiation:\n" + "\n".join(lines)

    def export_pdf_report(self):
        """Generate a full PDF report with all plots and tables."""
        if not self.datasets:
            return QMessageBox.warning(self, "Empty", "Please load and analyze data before generating a report.")
        f, _ = QFileDialog.getSaveFileName(self, "Export PDF Report", "XRD_Analysis_Report.pdf", "PDF Files (*.pdf)")
        if not f:
            return
        self.btn_export_pdf.setText("Generating PDF...")
        self.btn_export_pdf.setEnabled(False)
        QApplication.processEvents()
        from matplotlib.backends.backend_pdf import PdfPages
        try:
            with PdfPages(f) as pdf:
                self._redraw_stale_insitu()
                for fig, s_w, s_h in [(self.figure, 11.69, 8.27), (self.fig_wh, 8.27, 6.0), (self.figure_insitu, 11.69, 8.27), (self.fig_kin, 8.27, 6.0)]:
                    if getattr(self, 'fig_kin', None) == fig and not (len(fig.axes) > 0 and len(fig.axes[0].lines) > 0):
                        continue
                    if getattr(self, 'figure_insitu', None) == fig and not (len(fig.axes) > 0 and (len(fig.axes[0].lines) > 0 or len(fig.axes[0].collections) > 0)):
                        continue
                    if getattr(self, 'fig_wh', None) == fig and not (len(fig.axes) > 0 and len(fig.axes[0].lines) > 0):
                        continue
                    orig = fig.get_size_inches()
                    fig.set_size_inches(s_w, s_h)
                    try:
                        pdf.savefig(fig, dpi=300, bbox_inches='tight')
                    finally:
                        fig.set_size_inches(orig)
                fig_tab, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.27, 11.69))
                ax1.axis('off')
                ax2.axis('off')
                ax1.text(0.5, 1.0, f"XRD Analysis Report\n\nDate: {dt.now().strftime('%Y-%m-%d %H:%M')}\n{self._report_radiation_text()}", fontsize=14, fontweight='bold', ha='center', va='top')
                if self.table_rir.rowCount() > 0:
                    ax1.text(0.5, 0.8, "Semi-Quantitative Analysis (RIR)", fontsize=12, fontweight='bold', ha='center')
                    tab1 = ax1.table(cellText=[[self.table_rir.item(r, c).text() if self.table_rir.item(r, c) else "" for c in range(4)] for r in range(self.table_rir.rowCount())], colLabels=["Phase Name", "Intensity (I)", "RIR Value", "Weight (Wt%)"], loc='center', bbox=[0.0, 0.2, 1.0, 0.5])
                    tab1.auto_set_font_size(False)
                    tab1.set_fontsize(9)
                if self.table_micro.rowCount() > 0:
                    ax2.text(0.5, 0.9, "Microstructure (Williamson-Hall)", fontsize=12, fontweight='bold', ha='center')
                    tab2 = ax2.table(cellText=[[self.table_micro.item(r, c).text() if self.table_micro.item(r, c) else "" for c in range(5)] for r in range(self.table_micro.rowCount())], colLabels=["Phase", "2θ", "FWHM (Corr)", "β*cos(θ)", "4*sin(θ)"], loc='center', bbox=[0.0, 0.3, 1.0, 0.5])
                    tab2.auto_set_font_size(False)
                    tab2.set_fontsize(9)
                pdf.savefig(fig_tab)
                plt.close(fig_tab)
                wh = getattr(self, "_wh_report", None)
                if wh and wh.get("phases") and self.table_micro.rowCount() > 0:
                    self._pdf_wh_reading_pages(pdf, wh)
            QMessageBox.information(self, "Success", "PDF Report successfully generated!")
        except Exception as e:
            QMessageBox.warning(self, "Export Error", f"Failed to generate PDF:\n{e}")
        finally:
            self.btn_export_pdf.setText("GENERATE FULL PDF REPORT")
            self.btn_export_pdf.setEnabled(True)

    # ============================================================
    # Database and STR Loading Methods
    # ============================================================

    def load_sqlite_database(self):
        """Load SQLite database files."""
        files, _ = QFileDialog.getOpenFileNames(self, "Open Databases", "", "SQLite Database (*.sq *.sqlite *.db)")
        if files:
            for f in files:
                if f not in self.db_paths:
                    self.db_paths.append(f)
                    self.migrate_database_to_compact(f)
            self.settings.setValue("db_paths", self.db_paths)
            self.update_db_labels(silent=False)

    def clear_databases(self):
        """Clear all loaded databases."""
        self.db_paths.clear()
        self.settings.setValue("db_paths", [])
        self.lbl_dbs.setText("No DBs loaded")
        self.lbl_dbs.setStyleSheet("color: #555; font-style: italic; font-weight: bold;")
        if hasattr(self, 'btn_run_search'):
            self.btn_run_search.setEnabled(False)
        QMessageBox.information(self, "Databases", "Database list cleared.")

    # ============================================================
    # Quick Search Methods
    # ============================================================

    # Every element symbol, so a formula can be decomposed exactly rather
    # than by substring. Substring matching is what makes "%Cs%" also hit the
    # "CS" in HgCSNCl; splitting the formula into real symbols does not.
    ELEMENT_SYMBOLS = frozenset("""
        H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co
        Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb
        Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re
        Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es
        Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og
    """.split())

    # Matches both the old and the current CIF spellings of each item.
    _CIF_SG_RE = re.compile(
        r"_(?:symmetry_space_group_name_H-M|space_group_name_H-M_alt)[^\S\n]*"
        r"[ \t]*['\"]?([^\n\r'\"]+)", re.I)

    @staticmethod
    def _cif_number(cif_txt, tag):
        """One numeric CIF value, with any standard uncertainty stripped."""
        m = re.search(rf"^{re.escape(tag)}[ \t]+([-\d.eE+]+)", cif_txt, re.M)
        if not m:
            return None
        try:
            return float(m.group(1))
        except ValueError:
            return None

    @classmethod
    def cif_summary(cls, cif_txt):
        """Space group and cell of a CIF, read straight out of the text.

        Deliberately a regex pass and not a full structure parse: this runs
        once per row of a result list that can hold a hundred entries, where
        building a pymatgen Structure for each would make the lookup
        noticeably slow for information that is sitting in plain text. The
        full parse still happens, once, for whichever row is selected.
        """
        if not cif_txt:
            return None
        m = cls._CIF_SG_RE.search(cif_txt)
        sg = m.group(1).strip() if m else ""
        cell = {k: cls._cif_number(cif_txt, f"_cell_length_{k}") for k in ("a", "b", "c")}
        ang = {k: cls._cif_number(cif_txt, f"_cell_angle_{k}") for k in ("alpha", "beta", "gamma")}
        vol = cls._cif_number(cif_txt, "_cell_volume")
        if vol is None and all(v is not None for v in cell.values()) and all(
                v is not None for v in ang.values()):
            ca, cb, cg = (math.cos(math.radians(ang[k])) for k in ("alpha", "beta", "gamma"))
            fac = 1.0 - ca * ca - cb * cb - cg * cg + 2.0 * ca * cb * cg
            if fac > 0:
                vol = cell["a"] * cell["b"] * cell["c"] * math.sqrt(fac)
        return {"space_group": sg, "a": cell["a"], "b": cell["b"], "c": cell["c"],
                "alpha": ang["alpha"], "beta": ang["beta"], "gamma": ang["gamma"],
                "volume": vol}

    @staticmethod
    def format_cell(info):
        """A compact one-line cell description for a table cell."""
        if not info:
            return ""
        a, b, c = info.get("a"), info.get("b"), info.get("c")
        if a is None or b is None or c is None:
            return ""
        al, be, ga = info.get("alpha"), info.get("beta"), info.get("gamma")
        txt = f"{a:.4f}  {b:.4f}  {c:.4f}"
        # Only show angles that are not the right angles a reader assumes.
        odd = [(n, v) for n, v in (("α", al), ("β", be), ("γ", ga))
               if v is not None and abs(v - 90.0) > 0.01]
        if odd:
            txt += "   " + " ".join(f"{n}={v:.2f}°" for n, v in odd)
        return txt

    @classmethod
    def formula_elements(cls, formula):
        """The distinct element symbols appearing in a chemical formula.

        Two-letter symbols are matched before one-letter ones, so CsSnCl3
        decomposes as {Cs, Sn, Cl} and not as {C, S, N, l...}. Anything that
        is not a real symbol is ignored rather than guessed at.
        """
        found = set()
        for token in re.findall(r"[A-Z][a-z]?", str(formula or "")):
            if token in cls.ELEMENT_SYMBOLS:
                found.add(token)
            elif token[0] in cls.ELEMENT_SYMBOLS:
                # e.g. "Xx" is not an element but "X" may be: keep the part
                # that is real rather than discarding the site entirely.
                found.add(token[0])
        return found

    @classmethod
    def parse_element_query(cls, text):
        """Read a search box as a boolean composition query, or None.

        Returns (groups, excluded), where `groups` is a list of alternative
        sets that must EACH be satisfied and `excluded` a list of elements
        that must be absent -- so the query as a whole reads

            (a1 or a2 ...) and (b1 or b2 ...) and ... and not x and not y

        The syntax stays close to how a chemist would write it:

            Cs, Sn, Cl      all three present
            Cs, Cl|Br       caesium with either chloride or bromide
            Cs, Sn, -O      caesium and tin, no oxygen
            Cs and Sn not O the same, spelled out

        Returns None whenever the text is not unambiguously composed of
        element symbols, so "TiO2" and "Rutile" keep working as the free-text
        formula/name search they have always been. A separator is what marks
        the compositional intent: "Cs, Sn, Cl" is a composition, "CsSnCl3" is
        a formula to look up literally.
        """
        raw = str(text or "").strip()
        if not raw:
            return None
        # Spelled-out operators are accepted as synonyms of the symbols, so a
        # user who writes "Cs and Sn not O" gets what they meant.
        norm = re.sub(r"\s+(?:and|AND|e|E)\s+", ",", raw)
        norm = re.sub(r"\s+(?:not|NOT|sem|SEM)\s+", ",-", norm)
        norm = re.sub(r"\s+(?:or|OR|ou|OU)\s+", "|", norm)
        # Element symbols separated by nothing but spaces ("Ca F Zn O Al") are
        # a composition too: no formula or mineral name reads like that.
        if re.fullmatch(r"-?[A-Z][a-z]?(?:\s+-?[A-Z][a-z]?)+", norm):
            norm = re.sub(r"\s+", ",", norm)
        tokens = [t.strip() for t in re.split(r"[,;]+", norm) if t.strip()]
        if not tokens:
            return None
        groups, excluded = [], []
        for token in tokens:
            negated = token[0] in "-!~"
            body = token[1:].strip() if negated else token
            if not body:
                return None
            alts = [a.strip() for a in body.split("|") if a.strip()]
            if not alts or any(a not in cls.ELEMENT_SYMBOLS for a in alts):
                return None
            if negated:
                # "not (Cl or Br)" means neither, so each alternative of a
                # negated group is excluded on its own.
                for a in alts:
                    if a not in excluded:
                        excluded.append(a)
            else:
                if alts not in groups:
                    groups.append(alts)
        if not groups and not excluded:
            return None
        # A single bare symbol is ambiguous -- "Si" is as likely to mean the
        # formula Si as the element -- so require either more than one term or
        # an explicit operator before treating it as a composition.
        if len(groups) == 1 and len(groups[0]) == 1 and not excluded:
            return None
        return groups, excluded

    def quick_search_db(self):
        """Quick search the database for a phase."""
        if not self.db_paths:
            return QMessageBox.warning(self, "Missing Database", "Please load at least one DB first.")
        query = self.input_quick_search.text().strip()
        n_els_wanted = self.spin_quick_n_els.value()
        if not query or self._quick_worker is not None:
            return
        # Two modes. A comma-separated list of element symbols ("Cs, Sn, Cl")
        # searches by COMPOSITION: every named element must be present.
        # Anything else keeps the original literal formula/name substring
        # search, so "TiO2" and "Rutile" behave as they always have.
        parsed = self.parse_element_query(query)
        required = parsed[0] if parsed else None
        excluded = parsed[1] if parsed else []
        self.table_quick_results.setRowCount(0)
        # Only this lookup's own previous entries are dropped. The Phase ID
        # results table reads the same memory, and clearing all of it left
        # every row of a search-match already on screen unable to preview or
        # be confirmed after a lookup was run in between.
        for key in getattr(self, "_quick_keys", []):
            self.search_results_memory.pop(key, None)
        self._quick_keys = []
        self._quick_detail_cache = {}
        self.lbl_quick_detail.setText("Select an entry to see its full crystallographic details.")
        worker = QuickSearchWorker(self.db_paths, query, parsed, n_els_wanted)
        self._quick_worker = worker
        self.btn_quick_search.setEnabled(False)
        self.btn_quick_stop.setEnabled(True)
        started = time.monotonic()

        def tick():
            self.btn_quick_search.setText(f"Searching... {time.monotonic() - started:.0f} s")
        timer = QTimer(self)
        timer.timeout.connect(tick)
        timer.start(1000)
        tick()

        def done():
            timer.stop()
            timer.deleteLater()
            self.btn_quick_search.setText("Search Database")
            self.btn_quick_search.setEnabled(True)
            self.btn_quick_stop.setEnabled(False)
            self._quick_worker = None
            worker.deleteLater()
            if self._closing:
                return
            self._show_quick_results(worker)
        worker.finished.connect(done)
        worker.start()

    def stop_quick_search(self):
        """Stop the database lookup that is running."""
        if self._quick_worker is not None:
            self.btn_quick_stop.setEnabled(False)
            self._quick_worker.stop()

    def _show_quick_results(self, worker):
        """Fill the lookup table with what a finished QuickSearchWorker read."""
        query, parsed, n_els_wanted = worker.query, worker.parsed, worker.n_els_wanted
        required = parsed[0] if parsed else None
        excluded = parsed[1] if parsed else []
        added_count, scanned = len(worker.rows), worker.scanned
        for cod_id, formula, mineral, db_prefix, dvalue, intensita, blob, info in worker.rows:
            name_key = f"{mineral} - {formula}" if mineral else formula
            if name_key in self.search_results_memory:
                name_key = f"{name_key} [ID {cod_id}]"
            r = self.table_quick_results.rowCount()
            self.table_quick_results.insertRow(r)
            item_formula = QTableWidgetItem(formula)
            item_formula.setData(Qt.ItemDataRole.UserRole, name_key)
            self.table_quick_results.setItem(r, 0, item_formula)
            self.table_quick_results.setItem(r, 1, QTableWidgetItem(mineral))
            self.table_quick_results.setItem(r, 2, QTableWidgetItem((info or {}).get("space_group") or ""))
            self.table_quick_results.setItem(r, 3, QTableWidgetItem(self.format_cell(info)))
            self.table_quick_results.setItem(r, 4, QTableWidgetItem(f"{db_prefix}-{cod_id}"))
            self._quick_detail_cache[name_key] = (info, formula, mineral, cod_id, db_prefix)
            parsed_blob = _blob_to_peak_arrays(blob)
            if parsed_blob is None:
                d_arr, i_arr = _parse_peak_string(dvalue), _parse_peak_string(intensita)
            else:
                d_arr, i_arr, _ = parsed_blob
            self.search_results_memory[name_key] = (d_arr, i_arr, cod_id)
            self._quick_keys.append(name_key)
        if not worker._is_running:
            self._show_status(f"Lookup stopped: {added_count} entries found before that.", 8000)
            return
        if parsed:
            bits = [" or ".join(alts) if len(alts) > 1 else alts[0] for alts in (required or [])]
            detail = ("containing " + " and ".join(bits)) if bits else "matching any composition"
            if excluded:
                detail += (" and " if bits else "") + "without " + ", ".join(excluded)
        else:
            detail = f"matching \"{query}\""
        if n_els_wanted:
            detail += f" with exactly {n_els_wanted} element{'s' if n_els_wanted != 1 else ''}"
        if added_count:
            self.statusBar().showMessage(
                f"{added_count} entr{'ies' if added_count != 1 else 'y'} {detail}"
                + (" (list truncated at 100)" if added_count >= 100 else ""), 8000)
        else:
            QMessageBox.information(
                self, "No Entries Found",
                f"No database entry {detail}.\n\n"
                + (f"{scanned} entries were examined.\n\n" if scanned else "")
                + "To search by composition, list the elements separated by commas "
                  "(for example \"Cs, Sn, Cl\"); every one of them must be present. "
                  "Use | for alternatives and - to exclude, so \"Cs, Cl|Br, -O\" means "
                  "caesium, with chlorine or bromine, and no oxygen. The words and, or "
                  "and not work as well.\n"
                  "Without a separator the text is matched literally against the formula "
                  "and mineral name, so \"TiO2\" and \"Rutile\" both work.\n"
                  "\"# Elements\" additionally requires that many distinct elements "
                  "in total, which is how you separate CsSnCl3 from Cs2CuSbCl6.")

    def plot_quick_phase(self):
        """Plot the selected entry, and show its crystallographic details."""
        selected = self.table_quick_results.selectedItems()
        if not selected:
            return
        r = selected[0].row()
        name_key = self._quick_row_key(r)
        if name_key is None:
            return
        self._render_quick_detail(name_key)
        self._plot_phase_from_memory(name_key)

    def _quick_row_key(self, row):
        """The lookup key stored on a results row when the search filled it.

        Read back rather than rebuilt from the visible text: two entries can
        share a formula and have no mineral name -- the monoclinic and cubic
        CsSnCl3 polymorphs both appear as plain \"CsSnCl3\" -- and a
        reconstructed key would collide, silently showing and plotting the
        first of them for every such row.
        """
        item = self.table_quick_results.item(row, 0)
        if item is None:
            return None
        key = item.data(Qt.ItemDataRole.UserRole)
        if key:
            return key
        mineral = self.table_quick_results.item(row, 1)
        mineral = mineral.text() if mineral else ""
        return f"{mineral} - {item.text()}" if mineral else item.text()

    def _render_quick_detail(self, name_key):
        """Fill the details panel for the selected database entry."""
        if not hasattr(self, "lbl_quick_detail"):
            return
        entry = getattr(self, "_quick_detail_cache", {}).get(name_key)
        if not entry:
            self.lbl_quick_detail.setText("No stored details for this entry.")
            return
        info, formula, mineral, cod_id, db_prefix = entry
        head = f"<b>{formula}</b>"
        if mineral:
            head += f" &nbsp;·&nbsp; {mineral}"
        head += f" &nbsp;·&nbsp; <span style='color:#555;'>COD {cod_id}</span>"
        if not info:
            self.lbl_quick_detail.setText(
                head + "<br><i>This entry has no CIF stored, so no cell or space "
                       "group can be shown. Its calculated pattern is still "
                       "plotted and can be confirmed as a phase.</i>")
            return
        rows = [head]
        sg = info.get("space_group")
        rows.append(f"<b>Space group:</b> {sg if sg else '—'}")
        a, b, c = info.get("a"), info.get("b"), info.get("c")
        if a is not None and b is not None and c is not None:
            rows.append(
                f"<b>Cell:</b> a = {a:.4f} Å, b = {b:.4f} Å, c = {c:.4f} Å")
            al, be, ga = info.get("alpha"), info.get("beta"), info.get("gamma")
            if None not in (al, be, ga):
                rows.append(f"<b>Angles:</b> α = {al:.3f}°, β = {be:.3f}°, γ = {ga:.3f}°")
        if info.get("volume"):
            rows.append(f"<b>Cell volume:</b> {info['volume']:.2f} Å³")
        d_arr = (self.search_results_memory.get(name_key) or (None,))[0]
        if d_arr is not None and len(d_arr):
            rows.append(f"<b>Calculated pattern:</b> {len(d_arr)} reflections, "
                        f"d from {min(d_arr):.4f} to {max(d_arr):.4f} Å")
        self.lbl_quick_detail.setText("<br>".join(rows))

    def add_quick_phase(self):
        """Add selected quick search phase to confirmed phases."""
        selected = self.table_quick_results.selectedItems()
        if not selected:
            return
        r = selected[0].row()
        full_id_str = self.table_quick_results.item(r, 4).text()
        # Split at the last hyphen: the prefix is taken from the database's
        # file name, which may itself contain one.
        cod_id = full_id_str.rsplit('-', 1)[-1]
        # Read back from the row rather than rebuilt: see _quick_row_key.
        name_key = self._quick_row_key(r)
        if name_key is None or name_key not in self.search_results_memory:
            QMessageBox.warning(
                self, "Entry Not Available",
                "That entry's calculated pattern is no longer in memory. "
                "Run the search again and select the row before adding it.")
            return
        db_d, db_i, _ = self.search_results_memory[name_key]
        existing_keys = [self.list_confirmed.item(i).data(Qt.ItemDataRole.UserRole) or self.list_confirmed.item(i).text()
                         for i in range(self.list_confirmed.count())]
        if name_key in existing_keys:
            return
        self.confirmed_phases = [p for p in self.confirmed_phases if p["name"] != name_key]
        # Added straight from the database lookup, at the entry's own
        # published cell: no search-match ran, so there is no refined
        # scaling to carry.
        # Tied to the dataset being identified, as a phase confirmed from
        # search-match is. Without it the phase never counted as explaining
        # any peak (see _peaks_explained_by_confirmed), so its lines were
        # searched again and the pattern never reported as accounted for.
        search_idx = self.combo_search_ds.currentIndex()
        dataset_id = id(self.datasets[search_idx]) if 0 <= search_idx < len(self.datasets) else None
        self.confirmed_phases.append({"name": name_key, "d": db_d, "i": db_i, "cod_id": cod_id,
                                      "dataset_id": dataset_id, "d_scale": 1.0})
        self._start_hkl_lookup(cod_id)
        list_item = QListWidgetItem(name_key)
        list_item.setData(Qt.ItemDataRole.UserRole, name_key)
        list_item.setFlags(list_item.flags() | Qt.ItemFlag.ItemIsEditable)
        self.list_confirmed.addItem(list_item)
        self._keep_zoom = False
        self.update_plot()

    # ============================================================
    # Sync, Build, Enrich, and Molecule Methods
    # ============================================================

    def abort_sync(self):
        """Signal every running sync/build worker to stop.

        Deliberately does NOT call QThread.wait() here: wait() blocks the calling
        thread (the GUI thread, since this runs in a button click handler) until
        the target thread actually returns from run() -- and a worker mid-download
        or mid-compile can legitimately take a while to notice self._is_running
        went False (up to the compile timeout, 120s, or a network timeout). That
        used to freeze the ENTIRE UI (unresponsive, no repaint) for however long
        that took. Each worker already emits its own finished/error signal
        (connected to on_incremental_error, on_db_error, on_enrich_error, etc.)
        when it actually stops, and those handlers already do the button
        re-enabling, label refresh, and "stopped" messaging -- so there is
        nothing left for this method to block on.
        """
        workers = []
        if hasattr(self, 'cif_worker') and self.cif_worker is not None and self.cif_worker.isRunning():
            workers.append(self.cif_worker)
        if hasattr(self, '_incremental_worker') and self._incremental_worker is not None and self._incremental_worker.isRunning():
            workers.append(self._incremental_worker)
        if hasattr(self, '_enrich_worker') and self._enrich_worker is not None and self._enrich_worker.isRunning():
            workers.append(self._enrich_worker)

        if not workers:
            self.btn_abort_sync.setText("Abort")
            self.btn_abort_sync.setEnabled(False)
            return

        self.btn_abort_sync.setEnabled(False)
        self.btn_abort_sync.setText("Stopping...")

        for w in workers:
            w.stop()

        self._show_status(
            "Stopping... this can take a little while if a download or pattern compile "
            "is already in progress; the button and labels will update once it actually stops.",
            8000
        )

    def show_sync_status(self):
        """Show the current sync status in a message box."""
        status = self.check_sync_status()
        QMessageBox.information(self, "Sync Status", status)

    def reset_sync_checkpoint(self):
        """Clear the informational last-processed-ID / last-sync-date record."""
        if not self.db_paths:
            QMessageBox.warning(self, "Error", "No database loaded.")
            return

        db_path = self.db_paths[0]
        checkpoint_id, checkpoint_date = self._get_checkpoint_summary(db_path)
        if checkpoint_id:
            current_state = f"Current checkpoint: COD ID {int(checkpoint_id):,} (last synced {checkpoint_date or 'unknown date'})."
        else:
            current_state = "There is no checkpoint yet, so this has no effect right now."

        reply = QMessageBox.question(
            self,
            "Reset Checkpoint",
            f"{current_state}\n\n"
            "Every Incremental Update already compares the complete current COD entry list "
            "against everything already in this database, so this value no longer controls what "
            "gets scanned -- it's purely an informational record of the last successful run. "
            "Resetting it just clears that record; it will not trigger a longer scan or re-check "
            "already-downloaded entries.\n\nAre you sure you want to clear it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute("DELETE FROM sync_checkpoint WHERE key = 'last_processed_id'")
            cur.execute("DELETE FROM sync_checkpoint WHERE key = 'last_sync_date'")
            conn.commit()
            conn.close()
            QMessageBox.information(self, "Success",
                                    "Sync checkpoint has been reset. The next sync will start from the beginning.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to reset checkpoint:\n{e}")

    def build_db_from_cifs(self):
        """Build database from local CIF files."""
        cif_folder = QFileDialog.getExistingDirectory(self, "Select Folder containing CSD/ICSD .cif files")
        if not cif_folder:
            return
        db_path, _ = QFileDialog.getSaveFileName(self, "Save New Database As", "My_Local_Database.sq",
                                                 "SQLite Database (*.sqlite *.db *.sq)")
        if not db_path:
            return

        if hasattr(self, 'cif_worker') and self.cif_worker.isRunning():
            self.cif_worker.stop()
            self.cif_worker.wait()

        self.btn_build_local_cifs.setEnabled(False)
        self.btn_build_local_cifs.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold; height: 40px;")
        self.btn_abort_sync.setEnabled(True)
        self.db_progress.setValue(0)

        self.cif_worker = LocalCIFBuilderWorker(cif_folder, db_path)
        self.cif_worker.progress.connect(self.on_cif_build_progress)
        self.cif_worker.finished_build.connect(self.on_cif_build_finished)
        self.cif_worker.error.connect(self.on_cif_build_error)
        self.cif_worker.start()

    def on_cif_build_progress(self, current, total, text):
        """Handle CIF build progress."""
        self.btn_build_local_cifs.setText(f"{current}/{total} | {text[:20]}")
        self.db_progress.setValue(int((current / total) * 100))

    def on_cif_build_finished(self, added, msg):
        """Handle CIF build completion.

        The build stores the structures only. Search-match reads the pattern
        computed from each, which the build does not make, so a new database
        returned no candidates at all while the message said it was ready to
        use; the patterns are offered here, straight away."""
        db_path = getattr(self.cif_worker, "db_path", None)
        self.btn_build_local_cifs.setText("Build DB from Local CIF Folder (CSD/ICSD)")
        self.btn_build_local_cifs.setStyleSheet("background-color: #3F51B5; color: white; font-weight: bold; height: 40px;")
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(0)
        self.cif_worker = None
        if not added or not db_path:
            QMessageBox.information(self, "Database Built", msg)
            return
        answer = QMessageBox.question(
            self, "Database Built",
            f"{added} structures were stored in {os.path.basename(db_path)}.\n\n"
            "Search-match needs the diffraction pattern computed from each of them, "
            "which is the next step. Load the database and compute the patterns now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes)
        if answer != QMessageBox.StandardButton.Yes:
            QMessageBox.information(
                self, "Database Built",
                "Load it with Add Database and run Enrich Current DB with XRPD Patterns "
                "before searching it: until then it has no patterns to match.")
            return
        if db_path not in self.db_paths:
            self.db_paths.append(db_path)
            self.settings.setValue("db_paths", self.db_paths)
            self.update_db_labels(silent=True)
        self._start_enrichment(db_path)

    def on_cif_build_error(self, err_msg):
        """Handle CIF build error."""
        self.btn_build_local_cifs.setText("Build DB from Local CIF Folder (CSD/ICSD)")
        self.btn_build_local_cifs.setStyleSheet("background-color: #3F51B5; color: white; font-weight: bold; height: 40px;")
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(0)
        self.cif_worker = None
        QMessageBox.critical(self, "Error", f"Failed to build local DB:\n{err_msg}")

    def enrich_current_database_patterns(self):
        """Enrich current database with XRPD patterns."""
        if not self.db_paths:
            QMessageBox.warning(self, "Missing Database", "Please load at least one DB first.")
            return

        if len(self.db_paths) == 1:
            db_path = self.db_paths[0]
        else:
            items = [os.path.basename(p) for p in self.db_paths]
            item, ok = QInputDialog.getItem(self, "Select DB to Enrich",
                                             "Choose which SQLite DB should be enriched with XRPD patterns:",
                                             items, 0, False)
            if not ok:
                return
            idx = items.index(item)
            db_path = self.db_paths[idx]

        overwrite = QMessageBox.question(self, "Overwrite?",
                                         "Reprocess entries even if they already have XRPD patterns (flag has_pattern=1)?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

        maxrows, ok = QInputDialog.getInt(self, "Batch Size",
                                          "Maximum entries to process in this run (0 = all eligible):",
                                          2000, 0, 1000000, 1)
        if not ok:
            return
        self._start_enrichment(db_path, overwrite, maxrows)

    def _start_enrichment(self, db_path, overwrite=False, maxrows=0):
        """Compute and store the XRPD pattern of every entry of `db_path`
        that lacks one (every entry, with `overwrite`), in the background."""
        self.btn_enrich_current_db.setEnabled(False)
        self.btn_build_local_cifs.setEnabled(False)
        self.btn_abort_sync.setEnabled(True)
        self.db_progress.setValue(0)
        self._show_status(f"Enriching DB '{os.path.basename(db_path)}' with XRPD patterns...")

        self._enrich_worker = DBPatternEnricherWorker(db_path, wavelength=None, overwrite=overwrite, maxrows=maxrows)
        self._enrich_worker.progress.connect(self.on_enrich_progress)
        self._enrich_worker.finished_enrich.connect(self.on_enrich_finished)
        self._enrich_worker.error.connect(self.on_enrich_error)
        self._enrich_worker.start()

    def on_enrich_progress(self, current, total, message):
        """Handle enrichment progress with UI updates."""
        if total > 0:

            progress_pct = int(current / total * 100)
            self.db_progress.setValue(progress_pct)

            status_msg = f"Enriching: {current:,}/{total:,} ({progress_pct}%)"
            self._show_status(status_msg, 5000)

            if current % 50 == 0 or current == total:
                self.update_db_labels(silent=True)
                # Force UI event processing
                QApplication.processEvents()

            if current % 100 == 0:
                print(f"Progress: {current:,}/{total:,} ({progress_pct}%) - {message}")

    def on_enrich_finished(self, done, failed, message):
        """Handle enrichment completion."""
        self.btn_enrich_current_db.setEnabled(True)
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(100)
        self._show_status("Enrich DB finished.")
        QMessageBox.information(self, "XRPD Pattern Enrichment", message)
        self.update_db_labels(silent=True)
        for db_path in self.db_paths:
            self.migrate_database_to_compact(db_path)
        self._enrich_worker = None

    def on_enrich_error(self, msg):
        """Handle enrichment error."""
        self.btn_enrich_current_db.setEnabled(True)
        self.btn_build_local_cifs.setEnabled(True)
        self.btn_abort_sync.setEnabled(False)
        self.db_progress.setValue(0)
        self._show_status("Error in XRPD enrichment.")
        self._enrich_worker = None
        QMessageBox.warning(self, "Error", str(msg))

    def load_molecule_rb(self):
        """Load 3D molecule file for rigid body import."""
        f, _ = QFileDialog.getOpenFileName(self, "Open 3D Molecule", "", "Molecule Files (*.xyz *.pdb *.mol);;All Files (*)")
        if f:
            self.process_molecule_file(f)

    @staticmethod
    def _connectivity_order(mol):
        """Indices of `mol`'s atoms ordered so each follows a neighbour it is
        bonded to, breadth-first from the most connected atom.

        A Z-matrix line places an atom relative to earlier ones, so this is
        what makes those references bonds rather than arbitrary distances.
        Bonding is decided from covalent radii with a 30% tolerance, which is
        the usual criterion and copes with the shortened X-ray C-H distance.
        Any fragment not reachable from the first atom -- a second molecule,
        a counter-ion, a solvent -- is appended afterwards, so nothing is
        silently dropped. Returns (order, parent), the second being the
        bonding tree the Z-matrix references.
        """
        try:
            from pymatgen.core.periodic_table import Element
            coords = np.array([site.coords for site in mol], dtype=float)
            n = coords.shape[0]
            radii = []
            for site in mol:
                try:
                    r = Element(site.species_string.strip()).atomic_radius_calculated
                    if r is None:
                        r = Element(site.species_string.strip()).atomic_radius
                except Exception:
                    r = None
                radii.append(float(r) if r else 0.77)
            radii = np.array(radii)
            d = np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=-1)
            cutoff = 1.3 * (radii[:, None] + radii[None, :])
            bonded = (d > 1e-6) & (d <= cutoff)
        except Exception:
            return list(range(len(mol))), {}

        neighbours = int(np.max(np.count_nonzero(bonded, axis=1))) if n else 0
        if neighbours == 0:
            return list(range(n)), {}
        start = int(np.argmax(np.count_nonzero(bonded, axis=1)))
        order, seen, parent = [], set(), {}
        from collections import deque
        queue = deque([start])
        seen.add(start)
        while queue or len(order) < n:
            if not queue:
                remaining = [i for i in range(n) if i not in seen]
                if not remaining:
                    break
                nxt = remaining[0]
                seen.add(nxt)
                queue.append(nxt)
            i = queue.popleft()
            order.append(i)
            for j in np.nonzero(bonded[i])[0]:
                j = int(j)
                if j not in seen:
                    seen.add(j)
                    parent[j] = i
                    queue.append(j)
        return order, parent

    @staticmethod
    def _molecule_geometry_problems(mol):
        """Reasons to doubt that `mol` carries a real 3D structure in angstroms.

        Returns a list of human-readable problems, empty when the geometry
        looks usable. Two independent tests, because either can occur alone:
        a flat molecule may be genuine, and a properly three-dimensional file
        can still be in a sketcher's screen units.
        """
        problems = []
        try:
            coords = np.array([site.coords for site in mol], dtype=float)
        except Exception:
            return problems
        if coords.shape[0] < 3:
            return problems

        # 1. Planarity. Judged on the smallest principal extent rather than on
        # z alone, so a sketch saved in any orientation is caught.
        centred = coords - coords.mean(axis=0)
        try:
            extent = float(np.linalg.svd(centred, compute_uv=False)[-1])
        except np.linalg.LinAlgError:
            extent = float('nan')
        span = float(np.max(np.linalg.norm(centred, axis=1))) or 1.0
        if np.isfinite(extent) and extent / span < 0.01:
            problems.append(
                "Every atom lies in one plane. A molecule drawn in a 2D sketcher "
                "looks like this; a real structure almost never does.")

        # 2. Scale, judged between HEAVY atoms only. Hydrogen is the wrong
        # ruler here: an X-ray refinement places C-H at about 0.95-0.98 A,
        # because it sees electron density rather than nuclei, which is
        # indistinguishable from a sketcher's 1.000 unit. Between heavy atoms
        # the two separate cleanly -- a real molecule gives 1.2-1.6 A, a
        # sketch still gives 1.000.
        try:
            heavy = np.array([i for i, site in enumerate(mol)
                              if site.species_string.strip().upper() not in ("H", "D")])
        except Exception:
            heavy = np.arange(coords.shape[0])
        pts = coords[heavy] if heavy.size >= 3 else coords
        d = np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=-1)
        np.fill_diagonal(d, np.inf)
        nn = np.min(d, axis=1)
        nn = nn[np.isfinite(nn)]
        if nn.size:
            median_nn = float(np.median(nn))
            if not (1.15 <= median_nn <= 2.6):
                problems.append(
                    f"The distance between neighbouring non-hydrogen atoms is "
                    f"{median_nn:.3f} on average, where a bond between heavy atoms is "
                    f"between about 1.2 and 2.6 angstroms. The coordinates are "
                    f"probably in a drawing program's own units.")
            elif float(np.std(nn)) < 0.02 and nn.size > 3:
                problems.append(
                    f"Every neighbouring distance is {median_nn:.3f}, identical to "
                    f"within {float(np.std(nn)):.3f}. Real bond lengths vary with the "
                    f"atoms and the bond order, so these look schematic.")
        return problems

    def process_molecule_file(self, filepath):
        """Process molecule file and generate TOPAS rigid body code."""
        try:
            from pymatgen.core import Molecule
            ext = filepath.lower().split('.')[-1]
            if ext == 'mol':
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                if len(lines) < 4:
                    raise ValueError("Invalid .mol file structure.")
                num_atoms = int(lines[3][0:3].strip())
                species, coords_list = [], []
                for i in range(4, 4+num_atoms):
                    line = lines[i]
                    if len(line) < 32:
                        continue
                    x, y, z = float(line[0:10]), float(line[10:20]), float(line[20:30])
                    sym = line[31:34].strip()
                    species.append(sym)
                    coords_list.append([x, y, z])
                mol = Molecule(species, coords_list)
            else:
                mol = Molecule.from_file(filepath)
            # A .mol file drawn in a sketcher carries no structure: every z is
            # zero and the "bond lengths" are the drawing program's own screen
            # units. Converting one into a Z-matrix produces a flat molecule
            # with invented distances that TOPAS will happily refine and that
            # cannot be right -- and the only sign of it was the output
            # itself, since the import reported success either way. Both
            # symptoms are checked, because either alone can occur: a genuine
            # planar molecule is possible, and a 3D file can still be in the
            # wrong units.
            problems = self._molecule_geometry_problems(mol)
            if problems:
                detail = "\n\n".join(problems)
                if QMessageBox.warning(
                        self, "This File May Not Hold a 3D Structure",
                        f"{os.path.basename(filepath)}\n\n{detail}\n\n"
                        f"A rigid body built from it would have the wrong shape, the "
                        f"wrong bond lengths, or both. Export the molecule with 3D "
                        f"coordinates in ångströms — from a modelling program, or from "
                        f"a crystal structure — rather than from a 2D sketch.\n\n"
                        f"Build the rigid body anyway?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    return

            # Order the atoms by connectivity before building the Z-matrix.
            # Each line references the previous atoms in the list, so the
            # order decides whether the internal coordinates are chemical
            # bonds or arbitrary distances. A molecule sketched atom by atom
            # usually comes out in a sensible order already, but one taken
            # from a crystal structure comes in crystallographic order:
            # building on that gave a Z-matrix whose "bond lengths" ran from
            # 3.3 to 12.6 angstroms for acetylsalicylic acid -- valid
            # geometry, but useless as a rigid body, since the whole point is
            # to refine and restrain chemically meaningful parameters.
            order, parent = self._connectivity_order(mol)
            sites = [mol[i] for i in order]
            # Position of each original atom in the emitted list, so a parent
            # can be named by the line that already defined it.
            pos = {orig: k for k, orig in enumerate(order)}
            # Chain of already-defined atoms each line refers to: its parent
            # in the bonding tree, then that parent's parent, and so on. Falls
            # back to the nearest preceding atom only where the tree cannot
            # supply one -- at the first atom of a fragment that is not bonded
            # to anything before it, which has no parent by definition.
            def _chain(k, want):
                got = []
                cur = order[k]
                while len(got) < want:
                    par = parent.get(cur)
                    q = pos.get(par) if par is not None else None
                    if q is None or q >= k or q in got:
                        break
                    got.append(q)
                    cur = order[q]
                for q in range(k - 1, -1, -1):
                    if len(got) >= want:
                        break
                    if q not in got:
                        got.append(q)
                return got

            refs = {}
            for k in range(1, len(order)):
                refs[k] = _chain(k, min(3, k))
            out = [f"' === Rigid Body Z-Matrix for {os.path.basename(filepath)} ===", ""]
            out.append("rigid")
            coords = [site.coords for site in sites]
            labels = [f"{site.species_string}{order[i]+1}" for i, site in enumerate(sites)]
            for i in range(len(sites)):
                if i == 0:
                    out.append(f"    z_matrix {labels[i]}")
                elif i == 1:
                    (r1,) = refs[1][:1]
                    d = np.linalg.norm(coords[1] - coords[r1])
                    out.append(f"    z_matrix {labels[1]:<6} {labels[r1]:<6} {d:.5f}")
                elif i == 2:
                    r1, r2 = refs[2][:2]
                    d = np.linalg.norm(coords[2] - coords[r1])
                    v1 = coords[2] - coords[r1]
                    v2 = coords[r2] - coords[r1]
                    denom = np.linalg.norm(v1) * np.linalg.norm(v2)
                    cos_a = np.dot(v1, v2) / denom if denom > 1e-8 else 1.0
                    ang = np.degrees(np.arccos(np.clip(cos_a, -1.0, 1.0)))
                    out.append(f"    z_matrix {labels[2]:<6} {labels[r1]:<6} {d:.5f}  {labels[r2]:<6} {ang:.5f}")
                else:
                    # Reference each atom to its own parent in the bonding
                    # tree, not to whatever happens to sit at i-1. Breadth-
                    # first order puts siblings next to one another -- two
                    # hydrogens on the same carbon, say -- so the positional
                    # reference produced "bonds" of 1.6 angstroms between
                    # atoms that are not bonded at all, and worse further out.
                    r1, r2, r3 = refs[i]
                    d = np.linalg.norm(coords[i] - coords[r1])
                    v1 = coords[i] - coords[r1]
                    v2 = coords[r2] - coords[r1]
                    n1_norm_v = np.linalg.norm(v1) * np.linalg.norm(v2)
                    if n1_norm_v > 1e-8:
                        cos_a = np.dot(v1, v2) / n1_norm_v
                        ang = np.degrees(np.arccos(np.clip(cos_a, -1.0, 1.0)))
                    else:
                        ang = 0.0
                    b1 = coords[r1] - coords[i]
                    b2 = coords[r2] - coords[r1]
                    b3 = coords[r3] - coords[r2]
                    n1 = np.cross(b1, b2)
                    n2 = np.cross(b2, b3)
                    n1_norm = np.linalg.norm(n1)
                    n2_norm = np.linalg.norm(n2)
                    if n1_norm < 1e-5 or n2_norm < 1e-5:
                        dih = 0.0
                    else:
                        n1 /= n1_norm
                        n2 /= n2_norm
                        b2_unit = b2 / np.linalg.norm(b2)
                        m1 = np.cross(n1, b2_unit)
                        x_val = np.dot(n1, n2)
                        # Negated: b1 above runs from the new atom towards its
                        # bonded partner, the reverse of the direction the
                        # standard torsion convention uses, which flips the
                        # sign of the result. Checked against geometries built
                        # with exact known torsions (0, +/-60, 90, 120, 180
                        # degrees): the magnitudes were already right, every
                        # sign was inverted. A sign-flipped torsion describes
                        # the mirror image, so a chiral molecule was exported
                        # as the wrong enantiomer.
                        y_val = -np.dot(m1, n2)
                        dih = np.degrees(np.arctan2(y_val, x_val))
                    out.append(f"    z_matrix {labels[i]:<6} {labels[r1]:<6} {d:.5f}  {labels[r2]:<6} {ang:.5f}  {labels[r3]:<6} {dih:.5f}")
            out.append("")
            out.append("    ' Translation and Rotation of the Rigid Body in the unit cell")
            out.append("    Translate(0, 0, 0)")
            out.append("    Rotate(0, 0, 0)")
            out.append("")
            out.append(f"' Total atoms mathematically translated: {len(mol)}")
            self.text_rb_out.setPlainText("\n".join(out))
            # Tab indices are 0-based over seven tabs, so the Rigid Body tab is
            # 6; setCurrentIndex(7) is out of range and Qt silently ignores it,
            # leaving the user on whatever tab they were on with no sign the
            # import had produced anything.
            self.tabs.setCurrentIndex(6)
            QMessageBox.information(self, "Success", f"Rigid Body successfully created!\nGenerated Z-Matrix for {len(mol)} atoms.")
        except Exception as e:
            QMessageBox.warning(self, "Import Error", f"Failed to parse molecule file:\n{e}")

    def closeEvent(self, event):
        """Handle window close event - ensure all threads are stopped."""
        self._closing = True
        # Stop all worker threads
        workers = [
            self.cif_worker,
            self._incremental_worker,
            self._enrich_worker,
            self.search_match_worker,
            self._topas_worker,
            self._startup_stats_worker,
            self._checkpoint_fetch_worker,
            self._quick_worker,
        ]

        for worker in workers:
            if worker is not None and worker.isRunning():
                worker.stop()
                worker.wait(2000)  # Wait up to 2 seconds for each worker

        # HklLookupWorker instances aren't tracked as single named attributes
        # like the workers above -- one is spawned per confirmed phase (see
        # _start_hkl_lookup) and kept in this list. Closing the window shortly
        # after confirming a phase is a normal workflow, so this list is
        # frequently non-empty; leaving one running while its QThread object
        # is destroyed is the exact "QThread destroyed while thread is still
        # running" failure mode already confirmed to crash this app once.
        for worker in getattr(self, '_hkl_workers', []):
            if worker is not None and worker.isRunning():
                worker.stop()
                worker.wait(2000)

        # Same reasoning as _hkl_workers just above: one PhasePreviewWorker
        # is spawned per search-match candidate selection (see
        # _update_phase_preview) and kept in this list.
        for worker in getattr(self, '_phase_preview_workers', []):
            if worker is not None and worker.isRunning():
                worker.stop()
                worker.wait(2000)

        # Accept the close event
        event.accept()

if __name__ == "__main__":
    # Must be the very first thing that runs, before QApplication or anything
    # else. Without this, a frozen (PyInstaller) build re-launches the WHOLE
    # app -- a new GUI window each time -- for every worker process spawned by
    # any multiprocessing.Pool (used by CODIncrementalUpdaterWorker and
    # DBPatternEnricherWorker to compile XRPD patterns across CPU cores). A
    # frozen executable has no separate "python interpreter" to re-exec as a
    # plain worker, so multiprocessing re-invokes the executable itself; this
    # call is what lets it recognize "I was launched as a Pool worker" and
    # run just that, instead of falling through to the code below and opening
    # a full new instance. Confirmed as the cause of a multi-instance storm
    # (10+ windows) triggered by starting an Incremental Update.
    multiprocessing.freeze_support()

    # macOS (and Linux) launch GUI apps via launchd with a default open-file
    # ceiling of just 256 (`launchctl limit maxfiles` -- confirmed directly),
    # regardless of the much higher default a Terminal shell gets. Araucaria's
    # Incremental Update can have several concurrent HTTP connections, a
    # SQLite connection, and a multiprocessing.Pool's worker pipes open at
    # once, and after enough hours of heavy sync/retry activity in a single
    # session this ceiling is reachable -- observed directly as "Execution
    # Error / Database Locked: [Errno 24] Too many open files" from a run
    # that had nothing wrong with it other than the process having been open
    # a long time. Raising the soft limit to the hard limit (reported as
    # "unlimited" on this platform, but resource.getrlimit still returns a
    # large concrete number for it) removes that ceiling for the rest of the
    # process's life. Windows has no such module/concept, hence the guard.
    try:
        import resource
        _soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    except Exception:
        pass

    # sys, traceback, os, QApplication, Qt, and QIcon are already imported above.
    from PyQt6.QtCore import QCoreApplication

    try:
        try:
            QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        except AttributeError:
            pass

        app = QApplication.instance() or QApplication(sys.argv)
        app.setStyle("Fusion")

        # Computed here (before installing the excepthook below, which
        # references crash_log) rather than after: an exception in the narrow
        # window between installing the hook and the later assignment would
        # hit a NameError while trying to write the crash log, silently
        # swallowed by that hook's own except-block -- the crash would reach
        # stderr but never araucaria_crash.log.
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        crash_log = os.path.join(_log_dir(), "araucaria_crash.log")

        # PyQt6's default behavior for an unhandled Python exception raised
        # inside a Qt slot (e.g. a button click handler) is to call qFatal(),
        # which aborts the ENTIRE process (SIGABRT) with no Python traceback
        # recoverable afterwards -- unlike PyQt5, which just printed and kept
        # going. Installing a custom sys.excepthook is PyQt6's own documented
        # way to opt out of that: log the error and keep the app running
        # instead of losing all in-memory state (e.g. a multi-day sync run)
        # to a single unhandled exception in one button handler.
        def _qt_exception_hook(exc_type, exc_value, exc_tb):
            try:
                tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
                print(tb_text, file=sys.stderr)
                try:
                    with open(crash_log, "a") as f:
                        f.write(f"\n--- {dt.now().strftime('%Y-%m-%d %H:%M:%S')} ---\n{tb_text}")
                except Exception:
                    pass
                try:
                    # QMessageBox (like any widget) must only ever be created on
                    # the main/GUI thread. An exception escaping a background
                    # QThread's run() -- e.g. a worker's own except-block
                    # failing on the emit() call itself -- reaches this same
                    # excepthook, and calling QMessageBox.critical() from that
                    # thread doesn't raise a catchable Python exception: it
                    # aborts the process outright (confirmed by an actual
                    # crash: HklLookupWorker, EXC_CRASH/SIGABRT inside
                    # -[NSAlert init]). Skip the dialog in that case; the
                    # traceback is already on stderr and in the crash log above.
                    is_main_thread = QThread.currentThread() is QApplication.instance().thread()
                    if is_main_thread:
                        QMessageBox.critical(
                            None, "Unexpected Error",
                            f"{exc_type.__name__}: {exc_value}\n\n"
                            "The application will keep running, but this action may not have "
                            f"completed. Details are in {crash_log}"
                        )
                except Exception:
                    pass
            except Exception:
                pass

        sys.excepthook = _qt_exception_hook

        # xrd_icon.* is bundled into the executable's own directory by the
        # PyInstaller spec (datas), so unlike starter_db.sqlite this should NOT
        # walk up to the folder containing the .app -- it lives inside
        # Contents/MacOS/ on macOS, or next to Araucaria.exe on Windows.
        # (base_dir was already computed above, before the excepthook install.)

        # Try multiple icon formats for better compatibility
        # PyInstaller 6 keeps data files in _internal, which sys._MEIPASS names,
        # and not beside the executable: looked for there alone, the icon was
        # never found on Windows and Qt's generic one appeared in the taskbar.
        names = ["xrd_icon.icns", "xrd_icon.png", "xrd_icon.ico", "xrd_icon.iconset/icon_256x256.png"]
        if sys.platform == 'win32':
            names.insert(0, "xrd_icon.ico")
        icon_paths = [os.path.join(root, name)
                      for root in (getattr(sys, "_MEIPASS", None), base_dir) if root
                      for name in names]

        icon_loaded = False
        for icon_path in icon_paths:
            if os.path.exists(icon_path):
                try:
                    icon = QIcon(icon_path)
                    if not icon.isNull():
                        app.setWindowIcon(icon)
                        print(f"Icon loaded: {icon_path}")
                        icon_loaded = True
                        break
                except Exception as e:
                    print(f"Failed to load icon from {icon_path}: {e}")

        if not icon_loaded:
            print("Warning: No icon file found. Using default icon.")

        win = XRDOriginPro()
        win.show()
        if _splash is not None:
            _splash.finish(win)

        if len(sys.argv) > 1:
            win.process_loaded_files(sys.argv[1:])

        sys.exit(app.exec())
    except Exception:
        # No input() here: a windowed PyInstaller bundle has no stdin, so
        # prompting would itself raise and bury the real traceback. The
        # traceback goes to the log file set up by setup_error_logging(),
        # and the user gets a dialog if Qt is far enough along to show one.
        traceback.print_exc()
        try:
            QMessageBox.critical(
                None, "Araucaria - Fatal Error",
                "Araucaria could not start.\n\n"
                f"{traceback.format_exc().strip().splitlines()[-1]}\n\n"
                "Details were written to the log file next to the application."
            )
        except Exception:
            pass
        sys.exit(1)
