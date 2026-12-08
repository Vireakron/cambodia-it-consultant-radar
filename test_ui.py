import os
import tempfile
import time
import unittest
from unittest.mock import patch

import app as web_app
import passenger_wsgi
import scraper


class TestRadarWebUI(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_jobs.db")
        self.matches_path = os.path.join(self.tmpdir.name, "matches.txt")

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

        self.flask_app = web_app.create_app(
            db_path=self.db_path,
            matches_path=self.matches_path,
        )
        self.flask_app.config["TESTING"] = True
        self.client = self.flask_app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_passenger_wsgi_exposes_application(self):
        self.assertTrue(callable(passenger_wsgi.application))

    def test_serves_static_ui_files_and_subpath(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Cambodia IT Consultant Radar", resp.data)
        self.assertIn(b'window.APP_BASE = ""', resp.data)

        resp_sub = self.client.get("/", base_url="http://localhost/radar")
        self.assertEqual(resp_sub.status_code, 200)
        self.assertIn(b'href="/radar/static/styles.css"', resp_sub.data)
        self.assertIn(b'window.APP_BASE = "/radar"', resp_sub.data)

        resp_css = self.client.get("/static/styles.css")
        self.assertEqual(resp_css.status_code, 200)
        self.assertIn(b"--accent", resp_css.data)

        resp_js = self.client.get("/static/app.js")
        self.assertEqual(resp_js.status_code, 200)
        self.assertIn(b"/api/state", resp_js.data)

        resp_health = self.client.get("/api/health")
        self.assertEqual(resp_health.status_code, 200)
        self.assertEqual(resp_health.get_json(), {"status": "ok"})

    def test_bootstrap_and_state_endpoint(self):
        resp = self.client.get("/api/state")
        self.assertEqual(resp.status_code, 200)
        state = resp.get_json()

        self.assertEqual(len(state["portals"]), 7)
        urls = {o["url"] for o in state["opportunities"]}
        self.assertIn("https://www.bongthom.com/job_detail/consultancy_website_redesign_999.html", urls)
        self.assertIn("https://www.bongthom.com/job_detail/senior_it_officer_12345.html", urls)
        self.assertEqual(state["stats"]["total"], 2)
        self.assertEqual(state["stats"]["unread"], 1)

    def test_update_opportunity_fields_and_mark_all_read(self):
        target_url = "https://www.bongthom.com/job_detail/consultancy_website_redesign_999.html"
        resp = self.client.post(
            "/api/opportunities/update",
            json={"url": target_url, "bookmarked": True, "notes": "Submit EOI by Friday"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["ok"])

        state = self.client.get("/api/state").get_json()
        opp = next(o for o in state["opportunities"] if o["url"] == target_url)
        self.assertTrue(opp["bookmarked"])
        self.assertEqual(opp["notes"], "Submit EOI by Friday")

        resp2 = self.client.post("/api/opportunities/update", json={"action": "mark_all_read"})
        self.assertEqual(resp2.status_code, 200)
        state2 = self.client.get("/api/state").get_json()
        self.assertEqual(state2["stats"]["unread"], 0)

    def test_keyword_tester_endpoint(self):
        res_match = self.client.post("/api/test-keyword", json={"title": "National ICT & Website Consultant"}).get_json()
        self.assertTrue(res_match["matched"])
        self.assertIn("website", res_match["keywords"])

        res_excl = self.client.post(
            "/api/test-keyword",
            json={"title": "Invitation to Bid for Supply of Motorcycles"},
        ).get_json()
        self.assertFalse(res_excl["matched"])
        self.assertIn("motorcycle", res_excl["excluded_by"])

    def test_scan_endpoint_dry_run_and_live(self):
        fake_listings = [
            {"title": "Fullstack Web Developer", "url": "https://www.jobnet.com.kh/job/fullstack/555", "source": "JobNet"},
            {"title": "Credit Officer", "url": "https://www.jobnet.com.kh/job/credit/556", "source": "JobNet"},
        ]

        with patch.object(scraper, "fetch_all_listings", return_value=fake_listings):
            resp = self.client.post("/api/scan", json={"portals": ["jobnet"], "dry_run": True})
            self.assertEqual(resp.status_code, 202)
            self.assertTrue(resp.get_json()["started"])

            scan_state = {}
            for _ in range(30):
                scan_state = self.client.get("/api/scan/status").get_json()
                if not scan_state["running"]:
                    break
                time.sleep(0.05)

            self.assertFalse(scan_state["running"])
            self.assertTrue(scan_state["dry_run"])
            self.assertEqual(scan_state["total_matches"], 1)
            self.assertEqual(scan_state["new_matches"], 1)

            state_after_dry = self.client.get("/api/state").get_json()
            self.assertNotIn(
                "https://www.jobnet.com.kh/job/fullstack/555",
                {o["url"] for o in state_after_dry["opportunities"]},
            )

            resp2 = self.client.post("/api/scan", json={"portals": ["jobnet"], "dry_run": False})
            self.assertEqual(resp2.status_code, 202)
            for _ in range(30):
                scan_state2 = self.client.get("/api/scan/status").get_json()
                if not scan_state2["running"]:
                    break
                time.sleep(0.05)

            self.assertFalse(scan_state2["running"])
            state_after_live = self.client.get("/api/state").get_json()
            self.assertIn(
                "https://www.jobnet.com.kh/job/fullstack/555",
                {o["url"] for o in state_after_live["opportunities"]},
            )

    def test_export_formats_and_reset_history(self):
        for fmt, expected_marker in [
            ("txt", b"CAMBODIA IT CONSULTANT RADAR"),
            ("csv", b"Title,Portal,Keywords"),
            ("json", b"Consultancy Website Redesign"),
        ]:
            resp = self.client.get(f"/api/export?format={fmt}")
            self.assertEqual(resp.status_code, 200)
            self.assertIn(expected_marker, resp.data)

        resp = self.client.post("/api/history/reset", json={"mark_unread": False})
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(resp.get_json()["cleared_seen_urls"], 1)


if __name__ == "__main__":
    unittest.main()
