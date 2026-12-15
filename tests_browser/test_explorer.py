"""Check exact timestamp seeks, JSON downloads and playback in an actual browser."""
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright


class BrowserExplorerTests(unittest.TestCase):
    def test_exact_seek_download_playback_and_mobile_layout(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844},accept_downloads=True)
            errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(page.locator("#depth tr").count(),10)
            page.locator("#seek-time").fill("34200000000000001")
            page.locator("#seek").click()
            self.assertIn("Source row 2",page.locator("#time").inner_text())
            self.assertIn("09:30:00.000000000001",page.locator("#time").inner_text())
            with page.expect_download() as download:
                page.locator("#export-snapshot").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"snapshot.json"
                download.value.save_as(path)
                payload=json.loads(path.read_text())
            self.assertEqual(payload["frame"]["time_ps"],"34200000000000001")
            self.assertEqual(payload["frame"]["index"],2)
            page.locator("#next").click()
            self.assertEqual(page.locator("#seek-status").inner_text(),"")
            page.locator("#seek-mode").select_option("before")
            page.locator("#seek").click()
            self.assertIn("Source row 0",page.locator("#time").inner_text())
            page.locator("#position").press("End")
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            page.locator("#play").click()
            self.assertIn("Source row 0",page.locator("#time").inner_text())
            page.locator("#play").click()
            self.assertEqual(page.locator("#play").inner_text(),"Play")
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            self.assertEqual(errors,[])
            browser.close()


    def test_clock_query_with_picosecond_precision(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#seek-time").fill("09:30:00.000000000001")
            page.locator("#seek-time").press("Enter")
            self.assertIn("Source row 2",page.locator("#time").inner_text())
            page.locator("#seek-time").fill("24:00:00")
            page.locator("#seek").click()
            self.assertIn("00–23 hours",page.locator("#seek-status").inner_text())
            self.assertIn("Source row 2",page.locator("#time").inner_text())
            browser.close()

    def test_source_row_jump_and_out_of_window(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#source-row").fill("4")
            page.locator("#source-row").press("Enter")
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            page.locator("#source-row").fill("999999999999999999999")
            page.locator("#jump-row").click()
            self.assertIn("outside",page.locator("#seek-status").inner_text())
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            browser.close()

    def test_preceding_snapshot_changes(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(page.locator("#changes tr").count(),0)
            page.locator("#next").click()
            self.assertEqual(page.locator("#changes tr").count(),10)
            self.assertTrue(all(text=="Ask size" for text in page.locator("#changes tr td:nth-child(2)").all_text_contents()))
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_spread_plot_selects_a_snapshot(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(page.locator("#spread-chart circle").count(),5)
            page.get_by_role("button",name="Inspect source row 3, spread 200",exact=True).click()
            self.assertIn("Source row 3",page.locator("#time").inner_text())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_window_quote_diagnostics(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            text=page.locator("#window-stats").inner_text()
            self.assertIn("5 normal",text)
            self.assertIn("3 picoseconds",text)
            self.assertIn("mean 200.00",text)
            browser.close()

    def test_depth_csv_preserves_exact_timestamp(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#source-row").fill("2")
            page.locator("#jump-row").click()
            with page.expect_download() as download:
                page.locator("#export-depth").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"depth.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),10)
            self.assertTrue(all(row["Time ps"]=="34200000000000001" for row in rows))
            self.assertEqual(rows[-1]["Level"],"10")
            browser.close()

    def test_displayed_depth_levels_are_bookmarked(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#levels").select_option("5")
            self.assertEqual(page.locator("#depth tr").count(),5)
            self.assertEqual(page.locator("#depth-chart rect").count(),10)
            page.reload()
            self.assertEqual(page.locator("#levels").input_value(),"5")
            self.assertEqual(page.locator("#depth tr").count(),5)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_quote_condition_index_preserves_selection(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(page.locator("#window-index tr").count(),5)
            page.locator("#window-index button").nth(4).click()
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            page.locator("#condition").select_option("unavailable")
            self.assertEqual(page.locator("#window-index tr").count(),0)
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            page.reload()
            self.assertEqual(page.locator("#condition").input_value(),"unavailable")
            self.assertIn("Source row 4",page.locator("#time").inner_text())
            browser.close()


    def test_quote_diagnostics_csv_preserves_ties_and_filter(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#condition").select_option("normal")
            with page.expect_download() as download:page.locator("#export-quotes").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"quotes.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual(len(rows),5)
            self.assertEqual(rows[1]["Time ps"],rows[2]["Time ps"])
            self.assertEqual(rows[1]["Clock time"],"09:30:00.000000000001")
            self.assertTrue(all(row["Quote condition"]=="normal" for row in rows))
            browser.close()

    def test_paged_index_reaches_last_cached_row(self):
        html=Path("results/explorer-demo.html").read_text()
        start=html.index("const data = ")+len("const data = ");stop=html.index(";\nconst id",start)
        payload=json.loads(html[start:stop]);frame=payload["frames"][1]
        payload["frames"]=[dict(frame,index=i) for i in range(205)]
        payload.update(start=0,stop=205,total_rows=205)
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
            path=Path(folder)/"large.html";path.write_text(html[:start]+json.dumps(payload)+html[stop:])
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(path.as_uri())
            self.assertEqual(page.locator("#window-index tr").count(),100)
            page.locator("#index-next").click();page.locator("#index-next").click()
            self.assertEqual(page.locator("#window-index tr").count(),5)
            page.locator("#window-index button").last.click()
            self.assertIn("Source row 204",page.locator("#time").inner_text())
            self.assertTrue(page.locator("#index-next").is_disabled())
            page.locator("#condition").select_option("unavailable")
            self.assertEqual(page.locator("#window-index tr").count(),0)
            self.assertTrue(page.locator("#index-previous").is_disabled())
            browser.close()

    def test_stored_difference_csv_keeps_tied_row_identity(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertTrue(page.locator("#export-changes").is_disabled())
            page.locator("#source-row").fill("2");page.locator("#jump-row").click()
            with page.expect_download() as download:page.locator("#export-changes").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"changes.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual(len(rows),10)
            self.assertTrue(all(row["Previous source row"]=="1" and row["Current source row"]=="2" for row in rows))
            self.assertTrue(all(row["Previous time ps"]==row["Current time ps"] for row in rows))
            self.assertTrue(all(row["Difference"]=="1" for row in rows))
            browser.close()

    def test_cumulative_depth_profile_keeps_exported_ten_levels(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=2&levels=1")
            self.assertEqual(page.locator("#profile tr").count(),1)
            with page.expect_download() as download:page.locator("#export-profile").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"profile.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual(len(rows),10)
            self.assertEqual(rows[-1]["Cumulative bid size"],"165")
            self.assertEqual(rows[-1]["Cumulative ask size"],"165")
            self.assertEqual(rows[-1]["Size imbalance"],"0")
            browser.close()

    def test_print_report_preserves_snapshot_and_window_scope(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=2&levels=5&condition=normal")
            page.emulate_media(media="print")
            self.assertFalse(page.locator("#play").is_visible())
            self.assertFalse(page.locator("#export-depth").is_visible())
            self.assertTrue(page.locator("#depth").is_visible())
            self.assertTrue(page.locator("#spread-chart").is_visible())
            context=page.locator("#report-context").inner_text()
            self.assertIn("34200000000000001",context);self.assertIn("5 levels",context)
            self.assertIn("normal, page 1",context);self.assertIn("Synthetic",context)
            pdf=page.pdf(print_background=True);self.assertTrue(pdf.startswith(b"%PDF-"));self.assertGreater(len(pdf),1000)
            browser.close()

    def test_pinned_baseline_survives_navigation_and_clears(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#pin-baseline").click()
            page.locator("#source-row").fill("4");page.locator("#jump-row").click()
            self.assertIn("Baseline row 0",page.locator("#baseline-status").inner_text())
            self.assertEqual(page.locator("#baseline-changes tr").count(),10)
            self.assertTrue(all(x=="4" for x in page.locator("#baseline-changes td:last-child").all_text_contents()))
            page.locator("#clear-baseline").click()
            self.assertEqual(page.locator("#baseline-changes tr").count(),0)
            self.assertTrue(page.locator("#export-baseline").is_disabled())
            browser.close()

    def test_transition_counts_are_window_wide(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertIn("4 adjacent cached pairs",page.locator("#transition-summary").inner_text())
            self.assertIn("1 at identical timestamps",page.locator("#transition-summary").inner_text())
            self.assertEqual(page.locator("#transitions tr").count(),16)
            page.locator("#condition").select_option("unavailable")
            self.assertEqual(sum(int(x) for x in page.locator("#transitions td:nth-child(3)").all_text_contents()),4)
            browser.close()

    def test_content_fingerprint_is_visible_and_exported(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            with page.expect_download() as download:page.locator("#export-window").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"window.json";download.value.save_as(path);payload=json.loads(path.read_text())
            canonical=json.dumps(payload["frames"],separators=(",", ":"),ensure_ascii=True).encode("utf-8")
            self.assertEqual(payload["window_sha256"],hashlib.sha256(canonical).hexdigest())
            self.assertIn(payload["window_sha256"],page.locator("#fingerprint").inner_text())
            browser.close()


    def test_timestamp_group_keeps_source_order(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=2")
            self.assertIn("position 2 of 2",page.locator("#tie-status").inner_text())
            page.locator("#tie-first").click();self.assertIn("Source row 1",page.locator("#time").inner_text())
            page.locator("#tie-last").click();self.assertIn("Source row 2",page.locator("#time").inner_text())
            with page.expect_download() as download:page.locator("#export-ties").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"ties.json";download.value.save_as(path);payload=json.loads(path.read_text())
            self.assertEqual([row["index"] for row in payload["frames"]],[1,2])
            self.assertEqual(payload["frames"][0]["time_ps"],payload["frames"][1]["time_ps"])
            browser.close()

    def test_exact_gap_export_retains_tied_timestamps(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(sum(int(x) for x in page.locator("#gap-bands td:nth-child(2)").all_text_contents()),4)
            with page.expect_download() as download:page.locator("#export-gaps").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"gaps.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual([row["Gap ps"] for row in rows],["1","0","1","1"])
            self.assertEqual(rows[1]["Previous time ps"],"34200000000000001")
            self.assertTrue(all(len(row["Window SHA-256"])==64 for row in rows))
            browser.close()

    def test_source_subwindow_export_is_bounded_and_lossless(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            page.locator("#levels").select_option("1");page.locator("#condition").select_option("unavailable")
            page.locator("#range-start").fill("1");page.locator("#range-stop").fill("3")
            with page.expect_download() as download:page.locator("#export-range").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"range.json";download.value.save_as(path);payload=json.loads(path.read_text())
            self.assertEqual([row["index"] for row in payload["frames"]],[1,2])
            self.assertTrue(all(len(row["depth"])==40 for row in payload["frames"]))
            self.assertNotIn("window_sha256",payload)
            page.locator("#range-stop").fill("6");page.locator("#export-range").click()
            self.assertIn("outside",page.locator("#range-status").inner_text())
            self.assertIn("Source row 0",page.locator("#time").inner_text())
            browser.close()

    def test_field_change_frequency_conserves_pair_counts(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri())
            self.assertEqual(page.locator("#change-frequency tr").count(),10)
            page.locator("#change-fields").select_option("all")
            self.assertEqual(page.locator("#change-frequency tr").count(),40)
            for row in page.locator("#change-frequency tr").all():
                values=row.locator("td").all_text_contents()
                self.assertEqual(int(values[2])+int(values[5]),4)
                self.assertEqual(int(values[3])+int(values[4]),int(values[2]))
            browser.close()

    def test_depth_findings_ignore_displayed_level_limit(self):
        html=Path("results/explorer-demo.html").read_text();start=html.index("const data = ")+len("const data = ");stop=html.index(";\nconst id",start)
        payload=json.loads(html[start:stop]);payload["frames"][0]["depth"][5]=-1;payload["frames"][0]["depth"][6]=payload["frames"][0]["depth"][2]+100
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
            path=Path(folder)/"findings.html";path.write_text(html[:start]+json.dumps(payload)+html[stop:])
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(path.as_uri()+"#levels=1")
            self.assertEqual(page.locator("#depth tr").count(),1)
            self.assertEqual(page.locator("#depth-findings tr").count(),2)
            self.assertTrue(all(x=="2" for x in page.locator("#depth-findings td:first-child").all_text_contents()))
            browser.close()

    def test_workspace_file_round_trip_and_mismatch(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=1&levels=5")
            page.locator("#pin-baseline").click();page.locator("#next").click()
            with page.expect_download() as download:page.locator("#export-workspace").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"workspace.json";download.value.save_as(path)
                page.locator("#next").click();page.locator("#clear-baseline").click()
                page.locator("#restore-workspace").set_input_files(path)
                page.wait_for_function("document.getElementById('workspace-status').textContent.startsWith('Restored')")
                self.assertIn("Source row 2",page.locator("#time").inner_text());self.assertIn("Baseline row 1",page.locator("#baseline-status").inner_text())
                self.assertEqual(page.locator("#play").inner_text(),"Play")
                payload=json.loads(path.read_text());payload["window_sha256"]="wrong";path.write_text(json.dumps(payload))
                page.locator("#restore-workspace").set_input_files(path)
                page.wait_for_function("document.getElementById('workspace-status').textContent.includes('Different')")
                self.assertIn("Source row 2",page.locator("#time").inner_text())
            browser.close()

    def test_inspection_undo_restores_baseline_and_pauses(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=1&levels=5")
            page.locator("#pin-baseline").click();page.locator("#next").click()
            page.locator("#source-row").fill("3");page.locator("#jump-row").click()
            page.locator("#play").click();page.locator("#undo-inspection").click()
            self.assertIn("Source row 2",page.locator("#time").inner_text())
            self.assertIn("Baseline row 1",page.locator("#baseline-status").inner_text())
            self.assertEqual(page.locator("#levels").input_value(),"5")
            self.assertEqual(page.locator("#play").inner_text(),"Play")
            self.assertTrue(page.locator("#undo-inspection").is_disabled())
            browser.close()

    def test_inspection_focus_preserves_selection_and_prints_all_sections(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/explorer-demo.html").resolve().as_uri()+"#row=2")
            before=page.locator("#time").inner_text();page.locator("#inspection-focus").select_option("timing")
            self.assertTrue(page.locator("#tie-status").is_visible());self.assertFalse(page.locator("#depth").is_visible())
            self.assertEqual(page.locator("#time").inner_text(),before)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            page.emulate_media(media="print")
            self.assertTrue(page.locator("#depth").is_visible());self.assertTrue(page.locator("#spread-chart").is_visible())
            self.assertFalse(page.locator("#inspection-focus").is_visible())
            browser.close()
