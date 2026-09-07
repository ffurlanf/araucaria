"""Build the inverted line index used to accelerate search-match.

Without it, every search reads and re-derives 2theta for every pattern in the
database (525k entries, up to 200 lines each -- ~10^8 Python-level iterations,
measured at ~92 s per search). The index inverts that: each entry contributes
only its strongest lines, keyed by d-spacing, so a search looks up the handful
of entries that actually have a line near each experimental peak and scores
only those.

d-spacing is used as the key rather than 2theta because it is
wavelength-independent: one index serves searches run with any radiation.

This mirrors the classic Hanawalt/Fink search indexes used by established
search-match packages, where the strongest lines of each reference pattern
form the lookup key.

Usage: python3 build_line_index.py <db_path> [--lines N] [--rebuild]
"""
import argparse
import sqlite3
import sys
import time

import numpy as np

# Lines kept per entry. Hanawalt's classic index uses the 8 strongest; 12 is
# used here so that a phase whose strongest lines are all overlapped by a
# major phase in a mixture can still be reached through its weaker ones.
DEFAULT_LINES_PER_ENTRY = 12

# d-spacing bucket width in angstroms. 0.002 A is finer than the d-spacing
# uncertainty implied by a typical 0.1 degree 2theta tolerance over the whole
# usable angular range, so bucketing never costs a genuine match; the search
# widens its lookup to whatever range the tolerance actually demands.
D_BUCKET = 0.002
D_SCALE = 1.0 / D_BUCKET

SCHEMA = """
CREATE TABLE IF NOT EXISTS line_index (
    d_key    INTEGER NOT NULL,
    entry_id INTEGER NOT NULL,
    rel_i    INTEGER NOT NULL
);
"""
INDEX_SQL = "CREATE INDEX IF NOT EXISTS idx_line_index_dkey ON line_index(d_key)"


def iter_entry_lines(conn, lines_per_entry):
    cur = conn.cursor()
    cur.execute("SELECT id, peaks_blob FROM id WHERE peaks_blob IS NOT NULL")
    for entry_id, blob in cur:
        if not blob:
            continue
        try:
            arr = np.frombuffer(blob, dtype=np.float32).reshape(-1, 3)
        except Exception:
            continue
        if arr.shape[0] == 0:
            continue
        d_vals = arr[:, 0].astype(float)
        i_vals = arr[:, 1].astype(float)
        good = np.isfinite(d_vals) & np.isfinite(i_vals) & (d_vals > 0.3) & (d_vals < 60.0) & (i_vals > 0)
        d_vals, i_vals = d_vals[good], i_vals[good]
        if d_vals.size == 0:
            continue
        i_max = i_vals.max()
        if i_max <= 0:
            continue
        if d_vals.size > lines_per_entry:
            keep = np.argpartition(i_vals, -lines_per_entry)[-lines_per_entry:]
            d_vals, i_vals = d_vals[keep], i_vals[keep]
        rel = np.rint(i_vals / i_max * 1000.0).astype(int)
        keys = np.rint(d_vals * D_SCALE).astype(int)
        for k, r in zip(keys.tolist(), rel.tolist()):
            yield int(k), int(entry_id), int(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db_path")
    ap.add_argument("--lines", type=int, default=DEFAULT_LINES_PER_ENTRY)
    ap.add_argument("--rebuild", action="store_true",
                    help="drop an existing index and build it from scratch")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db_path, timeout=120)
    cur = conn.cursor()
    if args.rebuild:
        cur.execute("DROP TABLE IF EXISTS line_index")
        conn.commit()
    cur.execute(SCHEMA)
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM line_index")
    if cur.fetchone()[0] > 0 and not args.rebuild:
        print("line_index already populated; pass --rebuild to redo it.", flush=True)
        conn.close()
        return

    t0 = time.time()
    read_conn = sqlite3.connect(args.db_path, timeout=120)
    batch, written = [], 0
    for row in iter_entry_lines(read_conn, args.lines):
        batch.append(row)
        if len(batch) >= 200_000:
            cur.executemany("INSERT INTO line_index (d_key, entry_id, rel_i) VALUES (?, ?, ?)", batch)
            conn.commit()
            written += len(batch)
            batch.clear()
            print(f"{written} index rows written ({time.time()-t0:.0f}s)", flush=True)
    if batch:
        cur.executemany("INSERT INTO line_index (d_key, entry_id, rel_i) VALUES (?, ?, ?)", batch)
        conn.commit()
        written += len(batch)
    read_conn.close()

    print(f"creating index on d_key ({written} rows)...", flush=True)
    cur.execute(INDEX_SQL)
    conn.commit()
    cur.execute("ANALYZE line_index")
    conn.commit()
    conn.close()
    print(f"DONE. {written} index rows in {(time.time()-t0)/60:.1f} min.", flush=True)


if __name__ == "__main__":
    main()
