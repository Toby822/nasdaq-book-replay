"""Export a bounded replay window to an offline order-book explorer."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from .mapped import open_mapped
from .replay import FIELDS, Replay

TEMPLATE = Path(__file__).with_name("web") / "explorer.html"
MAX_ROWS = 5000


def window_payload(book, start, stop, label="Local archive window"):
    if not 0 <= start < stop <= len(book.times):
        raise ValueError("Choose a non-empty row window inside the archive")
    if stop - start > MAX_ROWS:
        raise ValueError(f"Export at most {MAX_ROWS} rows at a time")
    frames = [dict(index=index, time_ps=str(int(book.times[index])), depth=row.tolist())
              for index, row in enumerate(book.iter_rows(start, stop), start)]
    canonical = json.dumps(frames, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    fingerprint = hashlib.sha256(canonical).hexdigest()
    return dict(label=label, total_rows=len(book.times), start=start, stop=stop,
                window_sha256=fingerprint, fingerprint_scope="SHA-256 of compact ASCII JSON frames, not archive bytes",
                timestamp_unit="picoseconds since midnight", frames=frames)


def export(book, output, start=0, stop=None, label="Local archive window"):
    if stop is None:
        stop = min(len(book.times), start + 200)
    payload = window_payload(book, start, stop, label)
    encoded = json.dumps(payload, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__BOOK_DATA__*/", encoded)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return payload


def demo_book():
    depth = np.zeros((5, FIELDS), dtype=np.int32)
    for frame in range(5):
        for level in range(10):
            depth[frame, level*4:level*4+4] = [1000100+level*100, 10+frame+level, 999900-level*100, 12+level]
    times = np.array([34200000000000000,34200000000000001,34200000000000001,
                      34200000000000002,34200000000000003], dtype=np.int64)
    return Replay.encode(times, depth, stride=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--demo", action="store_true", help="Use five synthetic snapshots; no market data")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--output", type=Path, default=Path("results/book-explorer.html"))
    args = parser.parse_args()
    if bool(args.archive) == args.demo:
        parser.error("Supply an archive or --demo, not both")
    book = demo_book() if args.demo else open_mapped(args.archive)
    label = "Synthetic example — not market data" if args.demo else args.archive.name
    payload = export(book, args.output, args.start, args.stop, label)
    print(f"Exported {len(payload['frames'])} snapshots to {args.output}")


if __name__ == "__main__":
    main()

