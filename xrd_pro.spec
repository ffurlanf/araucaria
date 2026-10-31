# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for Araucaria.

One spec file for both macOS and Windows (branches on sys.platform at the
bottom). Build with:

    pyinstaller --clean --noconfirm xrd_pro.spec

Run this from a virtual environment that matches requirements.txt exactly.
A build environment with extra unrelated packages installed (jupyter,
sklearn, dask, sphinx, ...) will get bundled into the executable even though
Araucaria never imports them -- that is what made previous builds balloon to
over a gigabyte. See build.py for an environment sanity check.

starter_db.sqlite is NOT bundled here on purpose: it is a multi-GB research
database, not application code. Copy it next to the built executable
(dist/Araucaria/ on Windows, next to Araucaria.app on macOS) after building --
the app auto-detects it there on first launch.
"""
import os
import re
import sys
from PyInstaller.utils.hooks import collect_all

block_cipher = None
MAIN_SCRIPT = 'xrd_pro.py'


def _read_version(path=MAIN_SCRIPT, default='0.0.0'):
    """Reads __version__ straight out of the source rather than importing it
    (importing the module here would pull in PyQt6 and run its startup code
    inside the build). Kept in sync this way because the bundle version was
    previously hardcoded, so every macOS build shipped as 1.0.0 no matter
    which release it actually was -- making the installed app's version
    useless for telling builds apart."""
    try:
        with open(path, encoding='utf-8') as fh:
            for line in fh:
                m = re.match(r'''^__version__\s*=\s*["']([^"']+)["']''', line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return default


APP_VERSION = _read_version()
print(f"[spec] bundling version {APP_VERSION} from {MAIN_SCRIPT}")

datas = []
binaries = []
hiddenimports = [
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
    'PyQt6.QtPrintSupport',
    'PyQt6.sip',
    'matplotlib.backends.backend_qtagg',
    'matplotlib.backends.backend_qt5agg',
    # gemmi is imported lazily, inside the CIF repair fallback
    # (_structure_from_repaired_cif), and its compiled core is loaded by a
    # relative import from gemmi/__init__.py. Listed explicitly so the bundle
    # never ships without it: without gemmi every CIF pymatgen rejects is
    # simply lost instead of repaired.
    'gemmi',
    'gemmi.gemmi_ext',
]

# pymatgen ships reference data (periodic_table.json, ionic radii, Bond
# valence params, etc.) that PyInstaller's import-following analysis cannot
# discover on its own -- it has to be collected explicitly.
pmg_datas, pmg_binaries, pmg_hidden = collect_all('pymatgen')
datas += pmg_datas
binaries += pmg_binaries
hiddenimports += pmg_hidden

# Icons (optional -- build still works without them, just without a custom icon)
if os.path.exists('xrd_icon.icns'):
    datas.append(('xrd_icon.icns', '.'))
# The About dialog shows the laboratory's logo; without this the dialog
# still opens, just without it.
if os.path.exists('lccem_logo.png'):
    datas.append(('lccem_logo.png', '.'))
if os.path.exists('xrd_icon.ico'):
    datas.append(('xrd_icon.ico', '.'))

# Explicit excludes. Two purposes:
# 1. Safety net against a contaminated build environment (belt-and-suspenders
#    even when using a clean venv).
# 2. PyQt6 ships as ONE monolithic wheel containing every Qt6 module
#    (WebEngine, 3D, Multimedia, Bluetooth, QML/Quick, ...) whether you use
#    them or not -- there is no "install only QtWidgets" option. Araucaria only
#    uses QtCore/QtGui/QtWidgets/QtPrintSupport, so everything else is
#    excluded here to avoid bundling hundreds of MB of unused Qt binaries.
excludes = [
    # Unrelated GUI toolkits / notebook stack
    'PyQt5', 'PySide2', 'PySide6', 'tkinter',
    'IPython', 'jupyter', 'jupyterlab', 'notebook', 'nbconvert', 'nbformat',
    'pytest', 'sphinx', 'black', 'mypy',
    # Unrelated heavy scientific/data stack sometimes pulled in by a dirty env
    'sklearn', 'dask', 'distributed', 'astropy', 'bokeh', 'panel',
    'flask', 'werkzeug', 'twisted', 'botocore', 'boto3', 'h5py', 'pyarrow',
    # NOTE: do NOT exclude numpy.distutils/numpy.f2py here. They look like
    # unused legacy build tooling, but scipy 1.16's array_api_compat shim
    # triggers numpy's lazy __getattr__ in a way that imports numpy.f2py at
    # runtime even though the app never calls it directly -- excluding it
    # crashes the app at startup with ModuleNotFoundError. Confirmed by an
    # actual build+launch test, not just reasoning about it.
    # PyQt6 submodules Araucaria never imports
    'PyQt6.QtWebEngineCore', 'PyQt6.QtWebEngineWidgets', 'PyQt6.QtWebEngineQuick',
    'PyQt6.QtMultimedia', 'PyQt6.QtMultimediaWidgets',
    'PyQt6.QtBluetooth', 'PyQt6.QtNfc', 'PyQt6.QtPositioning', 'PyQt6.QtSensors',
    'PyQt6.QtSerialPort', 'PyQt6.QtRemoteObjects',
    'PyQt6.QtPdf', 'PyQt6.QtPdfWidgets',
    'PyQt6.QtHelp', 'PyQt6.QtDesigner', 'PyQt6.QtTest',
    'PyQt6.QtStateMachine', 'PyQt6.QtTextToSpeech', 'PyQt6.QtSpatialAudio',
    'PyQt6.QtQml', 'PyQt6.QtQuick', 'PyQt6.QtQuickWidgets',
    'PyQt6.QtCharts', 'PyQt6.QtDataVisualization', 'PyQt6.QtScxml',
    'PyQt6.Qt3DCore', 'PyQt6.Qt3DRender', 'PyQt6.Qt3DInput',
    'PyQt6.Qt3DLogic', 'PyQt6.Qt3DAnimation', 'PyQt6.Qt3DExtras',
]

a = Analysis(
    [MAIN_SCRIPT],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure, cipher=block_cipher)

_icon = None
if sys.platform == 'darwin' and os.path.exists('xrd_icon.icns'):
    _icon = 'xrd_icon.icns'
elif sys.platform == 'win32' and os.path.exists('xrd_icon.ico'):
    _icon = 'xrd_icon.ico'

# upx=False explicitly: UPX compression shrinks the build on disk but adds
# decompression cost to every single launch, which fights the goal of a fast
# cold start. (upx isn't even installed on the current build machine, so this
# was already a no-op -- set explicitly so it stays that way if it ever is.)
#
# console: normally False (no console window, needed for a proper double-
# clickable desktop app). Set XRD_DEBUG_CONSOLE=1 in the build environment to
# flip it on for a one-off diagnostic build -- with console=False on Windows,
# stdout/stderr (all of this app's print()-based DEBUG logging) go nowhere at
# all, even if the .exe is launched from an existing terminal, which makes a
# silent hang impossible to diagnose without this.
console = os.environ.get('XRD_DEBUG_CONSOLE') == '1'
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Araucaria',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=console,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Araucaria',
)

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='Araucaria.app',
        icon='xrd_icon.icns' if os.path.exists('xrd_icon.icns') else None,
        bundle_identifier='com.lccem.araucaria',
        info_plist={
            'NSHighResolutionCapable': 'True',
            'CFBundleName': 'Araucaria',
            'CFBundleDisplayName': 'Araucaria X-ray Diffraction Analysis',
            'CFBundleVersion': APP_VERSION,
            'CFBundleShortVersionString': APP_VERSION,
            'NSHumanReadableCopyright': 'LCCEM',
            'LSMinimumSystemVersion': '11.0.0',
            # Deliberately NOT registering CFBundleDocumentTypes for extensions like
            # .txt/.csv/.dat/.raw: those are far too generic. Declaring them as a
            # "Viewer" role made macOS treat Araucaria as a candidate app for opening
            # such files system-wide, which caused a storm of instances (10+ seen)
            # each launched with a file path in argv, each hitting `if len(sys.argv)
            # > 1` at startup and popping the radiation dialog unprompted. Users load
            # data through the app's own "Add Files" / drag-and-drop UI, not by
            # double-clicking data files in Finder, so no OS-level association is
            # actually needed here.
        },
    )
