import unittest
import sqlite3
import os
import tempfile
from xml.etree import ElementTree as ET
import scraper

class TestCambodiaITConsultantRadar(unittest.TestCase):

    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.temp_db.close()
        self.conn = scraper.init_db(self.temp_db.name)

    def tearDown(self):
        self.conn.close()
        if os.path.exists(self.temp_db.name):
            os.remove(self.temp_db.name)

    def test_init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='seen_jobs'")
        self.assertIsNotNone(cursor.fetchone())

    def test_keyword_matching_precision(self):
        # Positive matches: IT field, freelance website projects, and ICT/ITC consultants
        self.assertTrue(scraper.is_matching_keyword("IT Specialist"))
        self.assertTrue(scraper.is_matching_keyword("Senior IT Officer"))
        self.assertTrue(scraper.is_matching_keyword("Fullstack Developer"))
        self.assertTrue(scraper.is_matching_keyword("Software Engineer"))
        self.assertTrue(scraper.is_matching_keyword("System Analyst"))
        self.assertTrue(scraper.is_matching_keyword("Freelance Web Developer"))
        self.assertTrue(scraper.is_matching_keyword("Freelancer of Project Website"))
        self.assertTrue(scraper.is_matching_keyword("National Consultant of ITC"))
        self.assertTrue(scraper.is_matching_keyword("ICT and Digitalisation in Agriculture Consultant"))
        self.assertTrue(scraper.is_matching_keyword("Invitation for Bids for the Supply, Installation, and Delivery of IT Equipment"))
        self.assertTrue(scraper.is_matching_keyword("Invitation for Bid of Computer Desktop, Laptop, Tablet"))

        # Negative matches: Non-IT jobs, generic non-IT bids, non-IT consultants
        self.assertFalse(scraper.is_matching_keyword("Credit Officer"))
        self.assertFalse(scraper.is_matching_keyword("Community Development Specialist"))
        self.assertFalse(scraper.is_matching_keyword("Hospitality Waiter"))
        self.assertFalse(scraper.is_matching_keyword("Recruitment Administrator"))
        self.assertFalse(scraper.is_matching_keyword("Security Guard"))
        self.assertFalse(scraper.is_matching_keyword("Primary School Teacher"))
        self.assertFalse(scraper.is_matching_keyword("Invitation to Bidding for Supply of Motorcycles"))
        self.assertFalse(scraper.is_matching_keyword("Invitation To Bid for Purchasing Vehicle Mitsubishi Pajero 2008"))
        self.assertFalse(scraper.is_matching_keyword("Consultant for Gender Equality, Diversity and Social Inclusion Assessment"))
        self.assertFalse(scraper.is_matching_keyword("National Consultant for Identification, Design and Preparation of BoQs for Establishment of Tree Nursery Specialist"))
        self.assertFalse(scraper.is_matching_keyword("Entrepreneurship Ecosystem Specialist"))

    def test_filter_new_matches_and_deduplication(self):
        test_listings = [
            {"title": "Senior IT Officer", "url": "https://www.bongthom.com/job_detail/it_1.html"},
            {"title": "Credit Officer", "url": "https://www.bongthom.com/job_detail/credit_2.html"},
            {"title": "Fullstack Developer", "url": "https://www.bongthom.com/job_detail/dev_3.html"},
        ]

        # First run: should match 2 jobs (IT Officer, Fullstack Developer)
        new_jobs = scraper.filter_new_matches(test_listings, self.conn)
        self.assertEqual(len(new_jobs), 2)
        urls = [j["url"] for j in new_jobs]
        self.assertIn("https://www.bongthom.com/job_detail/it_1.html", urls)
        self.assertIn("https://www.bongthom.com/job_detail/dev_3.html", urls)

        # Second run with same listings: should return 0 (already seen)
        second_run_jobs = scraper.filter_new_matches(test_listings, self.conn)
        self.assertEqual(len(second_run_jobs), 0)

        # New job added
        updated_listings = test_listings + [
            {"title": "IT RFP Specialist", "url": "https://www.bongthom.com/job_detail/rfp_4.html"}
        ]
        third_run_jobs = scraper.filter_new_matches(updated_listings, self.conn)
        self.assertEqual(len(third_run_jobs), 1)
        self.assertEqual(third_run_jobs[0]["title"], "IT RFP Specialist")

    def test_send_telegram_missing_token_or_jobs(self):
        # Should return gracefully without errors
        scraper.send_telegram(None, "12345", [{"title": "Job", "url": "http://example.com"}])
        scraper.send_telegram("token", None, [{"title": "Job", "url": "http://example.com"}])
        scraper.send_telegram("token", "12345", [])

    def test_rss_xml_parsing(self):
        sample_rss = """<?xml version="1.0" encoding="UTF-8" ?>
        <rss version="2.0">
            <channel>
                <item>
                    <title>IT Officer</title>
                    <link>https://www.bongthom.com/job_detail/it_officer_1.html</link>
                </item>
                <item>
                    <title>Software Architect</title>
                    <link>https://www.bongthom.com/job_detail/software_architect_2.html</link>
                </item>
            </channel>
        </rss>
        """
        root = ET.fromstring(sample_rss)
        items = []
        for item in root.findall(".//item"):
            title = item.find("title").text.strip()
            link = item.find("link").text.strip()
            items.append({"title": title, "url": link})

        self.assertEqual(len(items), 2)
        new_jobs = scraper.filter_new_matches(items, self.conn)
        self.assertEqual(len(new_jobs), 2)

    def test_telegram_message_chunking(self):
        jobs = [{"title": f"Job Title [Test] *Number* _{i}", "url": f"https://www.bongthom.com/job_{i}"} for i in range(100)]
        MAX_MESSAGE_LENGTH = 3800
        header = f"🔔 *Cambodia Project Opportunities ({len(jobs)} new)*\n\n"
        current_body = header
        messages = []

        for j in jobs:
            clean_title = (
                j["title"]
                .replace("[", "\\[")
                .replace("]", "\\]")
                .replace("*", "\\*")
                .replace("_", "\\_")
            )
            line = f"• [{clean_title}]({j['url']})\n"
            if len(current_body) + len(line) > MAX_MESSAGE_LENGTH:
                messages.append(current_body.strip())
                current_body = f"🔔 *Cambodia Project Opportunities (Continued)*\n\n{line}"
            else:
                current_body += line

        if current_body.strip():
            messages.append(current_body.strip())

        self.assertGreater(len(messages), 1)
        for msg in messages:
            self.assertLessEqual(len(msg), MAX_MESSAGE_LENGTH)

    def test_save_matches_to_file(self):
        sample_jobs = [
            {"title": "Senior IT Specialist", "url": "https://example.com/job1", "matched_keywords": ["it"]},
            {"title": "RFP Procurement Consultant", "url": "https://example.com/job2", "matched_keywords": ["rfp", "consultant"]},
        ]
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".txt")
        temp_file.close()

        try:
            scraper.save_matches_to_file(sample_jobs, filepath=temp_file.name, title="TEST MATCHES")
            with open(temp_file.name, "r", encoding="utf-8") as f:
                content = f.read()

            self.assertIn("Senior IT Specialist", content)
            self.assertIn("https://example.com/job1", content)
            self.assertIn("RFP Procurement Consultant", content)
            self.assertIn("Total Matches: 2", content)
        finally:
            if os.path.exists(temp_file.name):
                os.remove(temp_file.name)

    def test_portal_source_tracking(self):
        sample_portal_jobs = [
            {"title": "Senior IT Officer", "url": "https://bongthom.com/1", "source": "BongThom"},
            {"title": "ICT Consultant", "url": "https://reliefweb.int/2", "source": "ReliefWeb"},
            {"title": "Web Portal RFP", "url": "https://ccc-cambodia.org/3", "source": "CCC Cambodia"},
            {"title": "Frontend Developer", "url": "https://jobnet.com.kh/4", "source": "JobNet"},
        ]
        matches = scraper.filter_new_matches(sample_portal_jobs, self.conn)
        self.assertEqual(len(matches), 4)
        sources = [m["source"] for m in matches]
        self.assertIn("BongThom", sources)
        self.assertIn("ReliefWeb", sources)
        self.assertIn("CCC Cambodia", sources)
        self.assertIn("JobNet", sources)

if __name__ == "__main__":
    unittest.main()
