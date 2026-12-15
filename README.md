# Nasdaq book replay

Store ten-level LOBSTER depth snapshots as checkpoints and sparse updates, then seek to a timestamp without loading the original CSVs.

The replay matched **all 1,338,904 snapshots** across AAPL, AMZN and MSFT from 21 June 2012. The mapped files occupy **42.0 MB**, compared with **224.9 MB** for dense depth and timestamp arrays, an **81.3% reduction**.

![Checkpoint storage and replay work](results/checkpoints.svg)

## Run

Use Python 3.12 and run commands from the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s lob -v
python -m lob.fetch
python -m lob.run
python -m lob.compare
```

The fetcher downloads the three official ten-level samples and checks their SHA-256 values. The raw ZIPs and generated `.lob` archives stay out of git. Saved verification results and benchmarks are included.

Inspect an archive after `lob.run`:

```sh
python -m lob.cli results/AAPL.lob seek 34200000000000000
python -m lob.cli results/AAPL.lob replay 2046 2051
```

The seek timestamp is an integer number of picoseconds since midnight. The example seeks to 09:30:00. Use `--before` to exclude updates at the exact timestamp. Before the first snapshot, a seek returns `null`.

## Offline book explorer

Open `results/explorer-demo.html` for a five-snapshot synthetic example, clearly labelled as simulated data. Use the slider or Previous/Next to inspect stored levels. Choose 1, 5 or 10 displayed levels for the table and cumulative-depth chart. This choice is bookmarked, while CSV and JSON exports retain all ten original levels. Source timestamps remain exact picosecond strings, with a readable HH:MM:SS clock alongside them. All twelve fractional digits are preserved using integer arithmetic; no timezone conversion is applied. Search with integer picoseconds or HH:MM:SS and up to twelve fractional digits, without timezone conversion or floating-point rounding. Press Enter to search. Go to source row opens an exact archive index within the exported window and rejects unavailable rows without moving the selection. Find timestamps with at-or-before or strictly-before semantics, inspect changes in stored fields versus the preceding cached snapshot (not inferred order events), inspect a clickable raw-spread chart in source-row order (not time-proportional spacing), inspect cumulative depth and quote summaries, and export the selected snapshot as a ten-level CSV with exact timestamp strings (import Time ps as text in spreadsheets), and export exact JSON for the selected snapshot or whole window. A bookmarked quote-condition index helps locate normal, locked, crossed or unavailable best quotes. It pages through all matches in archive order, 100 per page, without filtering statistics or exports, and each row opens its snapshot. Window diagnostics count normal, locked, crossed and unavailable quotes. Spread summaries weight normal/locked cached snapshots equally and exclude crossed/unavailable quotes, with no claim of time-weighting or complete session coverage. Playback has a fixed visual interval, stops at the window end and pauses when hidden; it does not reproduce original feed timing. The address fragment saves the selected source row for bookmarks.

Export a bounded window from your own generated archive:

```sh
python -m lob.dashboard results/AAPL.lob --start 2040 --stop 2100 --output results/book-explorer.html
python -m lob.dashboard --demo --output results/explorer-demo.html
```

Exports default to 200 rows and are limited to 5,000 per file. The original archive and raw CSVs are unchanged. Prices remain raw integer source units. No new hosted service is needed.

## Format

Each book row contains 40 `int32` fields: ask price, ask size, bid price and bid size at each of ten levels. Timestamps use `int64`. The archive stores:

- A full snapshot every 2,048 rows.
- Changed column indices as `uint8` and their deltas as `int32`.
- A `uint32` pointer array locating the updates for each row.
- A small header describing array shapes and types.

`open_mapped` exposes read-only NumPy memory maps. A binary search finds the last source row at or before the requested time, including the final row when timestamps tie. Replay starts at the preceding checkpoint and applies updates through that row. Some source timestamps have 12 fractional digits, which are preserved exactly.

## Verification and trade-off

| Symbol | Snapshots | Dense MB | Mapped MB | Mismatches |
|---|---:|---:|---:|---:|
| AAPL | 400,391 | 67.3 | 19.8 | 0 |
| AMZN | 269,748 | 45.3 | 10.5 | 0 |
| MSFT | 668,765 | 112.4 | 11.8 | 0 |
| Total | 1,338,904 | 224.9 | 42.0 | 0 |

MB means 1,000,000 bytes. The dense comparison includes depth and timestamp arrays. Mapped sizes include array data and headers; this comparison is not against compressed source ZIPs.

The benchmark compares checkpoints every 512, 2,048 and 8,192 rows with 1,000 seeded timestamp queries per symbol. Moving from 8,192 to 512 rows cuts the median rows decoded by about 94%, with about 0.8% more storage. Warm timings are saved too and depend on the machine. Decoded rows measure the amount of reconstruction work.

`lob.run` compares every decoded checkpoint block with its source and independently checks the streamed depth checksum. Unit tests cover tied timestamps, checkpoint boundaries, unchanged books, damaged files and future updates.

## Files and sources

- `lob/replay.py`: source parsing, checkpoint encoding and reconstruction.
- `lob/mapped.py`: atomic archive writer and memory-map reader.
- `lob/run.py`: full snapshot verification and storage totals.
- `lob/compare.py`: checkpoint sweep.
- `lob/cli.py`: timestamp lookup and row-range replay.
- `results/metrics.json`, `results/checkpoint_sweep.json`: saved measurements.

Data: [official LOBSTER samples](https://php.lobsterdata.com/info/DataSamples.php) and [file structure](https://php.lobsterdata.com/info/DataStructure.php). The inputs are published Nasdaq book snapshots. The code reconstructs those snapshots from stored deltas; it does not reconstruct a book from raw exchange messages.


To redraw the saved figure, install `requirements-plots.txt` and run `python -m lob.plot`.





Export matching quote diagnostics CSV to analyse every matching cached snapshot, including rows beyond the displayed index. The export keeps exact picosecond strings, source-row order, raw best-level fields, quote conditions and spreads. Unavailable spreads are blank. Import timestamp columns as text. An empty match produces a header-only CSV.

Export stored-field differences CSV to retain every changed field with both source-row indices and exact timestamps, including tied timestamps. The first cached snapshot has no known predecessor, so export is disabled there. These are raw field differences, not inferred orders or trades.

The cumulative-depth table shows positive stored-size totals and their bid/ask imbalance through each displayed level. An all-zero total has undefined imbalance. Its CSV always retains all ten levels and exact timestamps. This is a stored-size diagnostic, not a claim of executable liquidity, complete market depth or predictive trading value.

Print / save report as PDF pauses playback and retains the selected source row, exact timestamp, level count, quote filter, current index page and exported-window bounds. Print tables preserve data-bearing row buttons. The report distinguishes snapshot diagnostics from window statistics and explicitly limits the printed index to its current page. It does not print every cached snapshot.

Pin current snapshot to compare any later or earlier cached row against a fixed baseline. The comparison and CSV keep both exact source identities and report current-minus-baseline stored-field differences. Level positions may represent different prices, so this is not an attribution of orders or trades. Baselines are page-local and reset on reload.

Adjacent quote-condition diagnostics count all N−1 consecutive cached pairs, including unchanged states and tied timestamps. The 4×4 table and CSV use the full window regardless of the index filter. No transition before the window, elapsed-duration weighting, order-flow attribution or probability estimate is implied.

Each export records a decoded-window SHA-256 in the report and snapshot/window JSON. Reproduce it by hashing UTF-8 bytes of `json.dumps(payload["frames"], separators=(",", ":"), ensure_ascii=True)`. This identifies the exact decoded indices, timestamps and all ten depth levels. It excludes the display label, is not an archive-file hash and does not authenticate a market-data source.


Timestamp-group controls expose the current snapshot’s position among equal-timestamp cached rows, jump to the first/last such row, and export the group as exact JSON. Groups are bounded by the exported window and may be clipped; they retain archive order and do not identify simultaneous order events.

Cached timestamp-gap diagnostics use integer arithmetic for all N−1 adjacent pairs, including zero gaps. Fixed picosecond bands partition the pairs and nearest-rank P50/P90 remain exact integers. CSV keeps both source identities and the window fingerprint. These source gaps are not replay latency measurements or complete order-event timing.

Export a source-row subwindow uses exact inclusive-start/exclusive-stop bounds inside the current export. It preserves every stored level and tied timestamp, independently of quote filters and display depth. JSON identifies the parent via `parent_window_sha256`; that fingerprint does not hash the new subset. Source bounds, original total rows and data remain unchanged.

Stored-field change frequencies classify all N−1 adjacent cached pairs separately for each of the forty raw columns. Changed pairs equal increases plus decreases; changed plus unchanged equals N−1. Display can hide unchanged fields, while CSV always includes all forty with full-precision rates and window identity. Price-level movement means these counts are not order events.

Selected-snapshot consistency checks inspect all ten levels for negative quantities, positive quantities at non-positive prices, and price-ordering failures between adjacent positive-price/positive-size levels. Empty levels are skipped in ordering checks. Findings and CSV retain raw values and exact source identity. No data is repaired, sentinel interpretation inferred or complete validity certified.

Inspection workspace JSON saves the selected row, pinned baseline, displayed levels, quote-condition index page, field-frequency display and playback interval. Restore validates every setting and the exact decoded-window fingerprint before changing the view, then pauses playback. Imported source rows are never used. Mismatches and out-of-window rows leave the current inspection unchanged.

Undo last inspection change restores one prior row, displayed-depth setting, quote condition, index page and pinned baseline, then pauses playback. Automatic playback ticks update the current position without adding undo history. Undo is page-local and clears after use/reload. Export range inputs and field-frequency display are independent controls.

Choose inspection sections focuses the long page on quote diagnostics, stored depth/comparisons, timestamp inspection or exports/workspaces. Navigation and exact source selection remain available. This page-local display setting changes no analysis population, export, bookmark or cached data. Print output includes every section regardless of display focus, with the index still limited to its current labelled page.
