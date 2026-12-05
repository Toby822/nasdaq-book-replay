"""Check bounded exports and exact integer timestamps using synthetic books."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from lob.dashboard import demo_book, export, window_payload
from lob.replay import FIELDS, Replay


class DashboardTests(unittest.TestCase):
    def test_window_matches_decoded_book_and_keeps_exact_timestamps(self):
        book=demo_book()
        payload=window_payload(book,1,4)
        self.assertEqual([row["time_ps"] for row in payload["frames"]], ["34200000000000001","34200000000000001","34200000000000002"])
        np.testing.assert_array_equal([row["depth"] for row in payload["frames"]],list(book.iter_rows(1,4)))
        self.assertEqual([row["index"] for row in payload["frames"]],[1,2,3])

    def test_empty_outside_and_oversized_windows_are_rejected(self):
        book=demo_book()
        for start,stop in [(0,0),(-1,2),(4,6)]:
            with self.assertRaises(ValueError): window_payload(book,start,stop)
        large=Replay.encode(np.arange(5001,dtype=np.int64),np.zeros((5001,FIELDS),dtype=np.int32))
        with self.assertRaisesRegex(ValueError,"5000"): window_payload(large,0,5001)

    def test_html_payload_cannot_close_script(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"demo.html"
            export(demo_book(),path,label="</script><script>bad()</script>")
            html=path.read_text()
            raw=html.split("const data = ",1)[1].split(";\nconst id",1)[0]
            self.assertNotIn("</script>",raw)
            self.assertEqual(json.loads(raw)["label"],"</script><script>bad()</script>")
