"""Checks run before every build: python tests/test_smoke.py

They exist because release 1.0.1 went out without its STOE reader: the method
had been deleted in a rewrite, and Python only notices when it is called.
"""
import os
import re
import struct
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_out, _err = sys.stdout, sys.stderr
import xrd_pro as xp  # noqa: E402  (it redirects the output to its logs)
sys.stdout, sys.stderr = _out, _err


def check_methods_exist():
    """Every self.method() and cls.method() of the main window is defined."""
    with open(os.path.join(ROOT, "xrd_pro.py"), encoding="utf-8") as fh:
        source = fh.read()
    start = source.index("class XRDOriginPro(")
    end = re.compile(r"^(?:class |if __name__)", re.M).search(source, start + 10).start()
    body = source[start:end]
    called = set(re.findall(r"\b(?:self|cls)\.([A-Za-z_]\w*)\(", body))
    assigned = set(re.findall(r"\bself\.([A-Za-z_]\w*)\b[^=\n(]*=", body))
    missing = sorted(n for n in called - assigned if not hasattr(xp.XRDOriginPro, n))
    assert not missing, f"called but not defined: {missing}"


def check_readers():
    """Each kind of file gives back the points written to it."""
    app = xp.QApplication.instance() or xp.QApplication([])
    w = xp.XRDOriginPro()
    want = [[10.0, 100.0], [10.1, 120.0], [10.2, 90.0]]
    texts = {
        "plain.xy": "10.0 100\n10.1 120\n10.2 90\n",
        "header.xye": "! header\n# more\n10.0 100 10\n10.1 120 11\n10.2 90 9\n",
        "comma.csv": "2theta,I\n10.0,100\n10.1,120\n10.2,90\n",
        "decimal_comma.csv": "2theta;I\n10,0;100\n10,1;120\n10,2;90\n",
        "tab.dat": "Angle\tCounts\n10.0\t100\n10.1\t120\n10.2\t90\n",
    }
    C = xp.XRDOriginPro
    stoe = bytearray(C.STOE_OFF_DATA + 12)
    stoe[:8] = b"RAW_1.06"
    struct.pack_into("<f", stoe, C.STOE_OFF_LAMBDA1, 1.5406)
    struct.pack_into("<I", stoe, C.STOE_OFF_NPOINTS, 3)
    for offset, value in ((C.STOE_OFF_START, 10.0), (C.STOE_OFF_END, 10.2), (C.STOE_OFF_STEP, 0.1)):
        struct.pack_into("<f", stoe, offset, value)
    struct.pack_into("<3I", stoe, C.STOE_OFF_DATA, 100, 120, 90)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in list(texts.items()) + [("stoe.raw", bytes(stoe))]:
            path = os.path.join(folder, name)
            with open(path, "wb") as fh:
                fh.write(content if isinstance(content, bytes) else content.encode())
            (data, _meta), = w._read_scans(path)
            assert xp.np.allclose(xp.np.asarray(data, float)[:, :2], want, atol=1e-4), f"{name} misread"
    del app


def check_doped_filter():
    """Doped entries leave the list only when a pure one matches about as well."""
    doped, pure = ("COD - Cs1Mn0.0998Sn0.9Cl3", 32.9), ("CsSnCl3", 14.0)
    assert xp._without_doped_variants([doped, pure]) == [doped, pure]
    assert xp._without_doped_variants([doped]) == [doped]
    assert xp._without_doped_variants([doped, ("CsSnCl3", 31.0)]) == [("CsSnCl3", 31.0)]
    assert xp._without_doped_variants([]) == []


def check_peak_fit_in_noise():
    """A click on a weak line over a noisy background fits that line."""
    import types
    app = xp.QApplication.instance() or xp.QApplication([])
    np = xp.np
    x = np.arange(60.0, 80.0, 0.02)
    clean = xp.pseudo_voigt(x, 69.4, 400.0, 0.09, 0.5, 0.0) + 900.0
    for seed in range(4):
        w = xp.XRDOriginPro()
        y = clean + np.random.default_rng(seed).normal(0.0, 30.0, x.size)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "weak.xy")
            np.savetxt(path, np.column_stack([x, y]))
            xp.RadiationDialog.exec = lambda self: xp.QDialog.DialogCode.Accepted
            w.process_loaded_files([path])
        w.btn_fit_mode.click()
        for click in (69.4, 69.52):
            w.on_click(types.SimpleNamespace(inaxes=w.ax, button=1, x=0, y=0, xdata=click, ydata=1000.0))
        fits = w.datasets[0].get("fits", [])
        assert len(fits) == 2, f"seed {seed}: {len(fits)} of 2 clicks fitted"
        for fit in fits:
            assert abs(fit["x0"] - 69.4) < 0.03 and 0.05 < fit["fwhm"] < 0.16, f"seed {seed}: {fit['x0']:.3f}, {fit['fwhm']:.3f}"
    del app


if __name__ == "__main__":
    for check in (check_methods_exist, check_readers, check_doped_filter, check_peak_fit_in_noise):
        try:
            check()
        except Exception as exc:
            print(f"FAILED {check.__name__}: {type(exc).__name__}: {exc}", flush=True)
            os._exit(1)
        print(f"ok {check.__name__}", flush=True)
    os._exit(0)
