import json
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib import request as urllib_request

import app as web_app
import scraper


class TestRadarWebUI(unittest.TestCase):
    def setUp(self):
        os.environ["RADAR_UI_QUIET"] = "1"
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_jobs.db")
        self.matches_path = os.path.join(self.tmpdir.name, "matches.txt")

        # Seed legacy seen_jobs + sample matches.txt
        conn = scraper.init_db(self.db_path)
        conn.execute(
            "INSERT INTO seen_jobs VALUES (?)",
            ("https://www.bongthom.com/job_detail/senior_it_officer_12345.html",),
        )
        conn.commit()
        conn.close()

        scraper.save_matches_to_file(
            [
                {
                    "title": "Consultancy Website Redesign and Development",
                    "url": "https://www.bongthom.com/job_detail/consultancy_website_redesign_999.html",
                    "source": "BongThom",
                    "matched_keywords": ["website", "consultant (website)"],
                }
            ],
            filepath=self.matches_path,
            title="NEW MATCHING OPPORTUNITIES",
        )

        self.server = web_app.create_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            matches_path=self.matches_path,
        )
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.opener = urllib_request.build_opener(urllib_request.ProxyHandler({}))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmpdir.cleanup()

    def _get(self, path):
        with self.opener.open(f"{self.base_url}{path}") as resp:
            return resp.status, resp.read(), resp.headers

    def _post_json(self, path, payload):
        data = json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.opener.open(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_serves_static_ui_files(self):
        status, html, _ = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Cambodia IT Consultant Radar", html)

        status_css, css, _ = self._get("/static/styles.css")
        self.assertEqual(status_css, 200)
        self.assertIn(b"--accent", css)

        status_js, js, _ = self._get("/static/app.js")
        self.assertEqual(status_js, 200)
        self.assertIn(b"/api/state", js)

    def test_bootstrap_and_state_endpoint(self):
        status, raw, _ = self._get("/api/state")
        self.assertEqual(status, 200)
        state = json.loads(raw.decode("utf-8"))

        self.assertEqual(len(state["portals"]), 7)
        urls = {o["url"] for o in state["opportunities"]}
        self.assertIn("https://www.bongthom.com/job_detail/consultancy_website_redesign_999.html", urls)
        self.assertIn("https://www.bongthom.com/job_detail/senior_it_officer_12345.html", urls)
        self.assertEqual(state["stats"]["total"], 2)
        self.assertEqual(state["stats"]["unread"], 1)

    def test_update_opportunity_fields_and_mark_all_read(self):
        target_url = "https://www.bongthom.com/job_detail/consultancy_website_redesign_999.html"
        status, res = self._post_json(
            "/api/opportunities/update",
            {"url": target_url, "bookmarked": True, "notes": "Submit EOI by Friday"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(res["ok"])

        _, raw, _ = self._get("/api/state")
        state = json.loads(raw.decode("utf-8"))
        opp = next(o for o in state["opportunities"] if o["url"] == target_url)
        self.assertTrue(opp["bookmarked"])
        self.assertEqual(opp["notes"], "Submit EOI by Friday")

        status2, _ = self._post_json("/api/opportunities/update", {"action": "mark_all_read"})
        self.assertEqual(status2, 200)
        _, raw2, _ = self._get("/api/state")
        state2 = json.loads(raw2.decode("utf-8"))
        self.assertEqual(state2["stats"]["unread"], 0)

    def test_keyword_tester_endpoint(self):
        _, res_match = self._post_json("/api/test-keyword", {"title": "National ICT & Website Consultant"})
        self.assertTrue(res_match["matched"])
        self.assertIn("website", res_match["keywords"])

        _, res_excl = self._post_json("/api/test-keyword", {"title": "Invitation to Bid for Supply of Motorcycles"})
        self.assertFalse(res_excl["matched"])
        self.assertIn("motorcycle", res_excl["excluded_by"])

    def test_scan_endpoint_dry_run_and_live(self):
        fake_listings = [
            {"title": "Fullstack Web Developer", "url": "https://www.jobnet.com.kh/job/fullstack/555", "source": "JobNet"},
            {"title": "Credit Officer", "url": "https://www.jobnet.com.kh/job/credit/556", "source": "JobNet"},
        ]

        with patch.object(scraper, "fetch_all_listings", return_value=fake_listings):
            # 1. Dry-run scan should not persist new URL
            status, started = self._post_json("/api/scan", {"portals": ["jobnet"], "dry_run": True})
            self.assertEqual(status, 202)
            self.assertTrue(started["started"])

            for _ in range(30):
                _, raw_s, _ = self._get("/api/scan/status")
                scan_state = json.loads(raw_s.decode("utf-8"))
                if not scan_state["running"]:
                    break
                time.sleep(0.05)

            self.assertFalse(scan_state["running"])
            self.assertTrue(scan_state["dry_run"])
            self.assertEqual(scan_state["total_matches"], 1)
            self.assertEqual(scan_state["new_matches"], 1)

            _, raw_state, _ = self._get("/api/state")
            state_after_dry = json.loads(raw_state.decode("utf-8"))
            self.assertNotIn("https://www.jobnet.com.kh/job/fullstack/555", {o["url"] for o in state_after_dry["opportunities"]})

            # 2. Live scan should persist new URL into opportunities + seen_jobs
            status2, _ = self._post_json("/api/scan", {"portals": ["jobnet"], "dry_run": False})
            self.assertEqual(status2, 202)
            for _ in range(30):
                _, raw_s2, _ = self._get("/api/scan/status")
                scan_state2 = json.loads(raw_s2.decode("utf-8"))
                if not scan_state2["running"]:
                    break
                time.sleep(0.05)

            self.assertFalse(scan_state2["running"])
            _, raw_state2, _ = self._get("/api/state")
            state_after_live = json.loads(raw_state2.decode("utf-8"))
            self.assertIn("https://www.jobnet.com.kh/job/fullstack/555", {o["url"] for o in state_after_live["opportunities"]})

    def test_export_formats_and_reset_history(self):
        for fmt, expected_marker in [
            ("txt", b"CAMBODIA IT CONSULTANT RADAR"),
            ("csv", b"Title,Portal,Keywords"),
            ("json", b"Consultancy Website Redesign"),
        ]:
            status, body, _ = self._get(f"/api/export?format={fmt}")
            self.assertEqual(status, 200)
            self.assertIn(expected_marker, body)

        status, res = self._post_json("/api/history/reset", {"mark_unread": False})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(res["cleared_seen_urls"], 1)


if __name__ == "__main__":
    unittest.main()
