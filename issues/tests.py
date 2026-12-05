"""Unit and API tests for DevTrack OOP models and endpoints."""

import json
import tempfile
from pathlib import Path

from django.test import Client, SimpleTestCase, override_settings

from issues.models import BaseEntity, CriticalIssue, Issue, LowPriorityIssue, Reporter


class OOPModelTests(SimpleTestCase):
    """Tests for BaseEntity, Reporter, Issue, and priority subclasses."""

    def test_base_entity_is_abstract(self):
        with self.assertRaises(TypeError):
            BaseEntity()

    def test_reporter_validate_and_to_dict(self):
        reporter = Reporter(id=1, name="Ada Lovelace", email="ada@example.com", team="backend")
        reporter.validate()
        self.assertEqual(
            reporter.to_dict(),
            {
                "id": 1,
                "name": "Ada Lovelace",
                "email": "ada@example.com",
                "team": "backend",
            },
        )

    def test_reporter_validation_errors(self):
        invalid_cases = [
            Reporter(id=0, name="Ada", email="ada@example.com", team="backend"),
            Reporter(id=True, name="Ada", email="ada@example.com", team="backend"),
            Reporter(id=1, name="", email="ada@example.com", team="backend"),
            Reporter(id=1, name="Ada", email="invalid-email", team="backend"),
            Reporter(id=1, name="Ada", email="ada@example.com", team="  "),
        ]
        for reporter in invalid_cases:
            with self.assertRaises(ValueError):
                reporter.validate()

    def test_issue_describe_polymorphism(self):
        base_kwargs = {
            "id": 1,
            "title": "Login failure",
            "description": "Tap fails on iOS 17",
            "status": "open",
            "reporter_id": 1,
            "created_at": "2026-12-05 12:00:00",
        }
        medium_issue = Issue(priority="medium", **base_kwargs)
        high_issue = Issue(priority="high", **base_kwargs)
        critical_issue = CriticalIssue(priority="critical", **base_kwargs)
        low_issue = LowPriorityIssue(priority="low", **base_kwargs)

        self.assertEqual(medium_issue.describe(), "Login failure [medium]")
        self.assertEqual(high_issue.describe(), "Login failure [high]")
        self.assertEqual(
            critical_issue.describe(),
            "[URGENT] Login failure — needs immediate attention",
        )
        self.assertEqual(
            low_issue.describe(),
            "Login failure — low priority, handle when free",
        )

    def test_issue_validation_errors(self):
        invalid_cases = [
            Issue(1, "", "desc", "open", "high", 1),
            Issue(1, "Title", "desc", "unknown", "high", 1),
            Issue(1, "Title", "desc", "open", "urgent", 1),
            Issue(1, "Title", None, "open", "high", 1),
            Issue(-1, "Title", "desc", "open", "high", 1),
            Issue(1, "Title", "desc", "open", "high", False),
        ]
        for issue in invalid_cases:
            with self.assertRaises(ValueError):
                issue.validate()


class DevTrackAPITests(SimpleTestCase):
    """Integration tests for /api/reporters/ and /api/issues/ endpoints."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.reporters_path = Path(self.temp_dir.name) / "reporters.json"
        self.issues_path = Path(self.temp_dir.name) / "issues.json"
        self.reporters_path.write_text("[]", encoding="utf-8")
        self.issues_path.write_text("[]", encoding="utf-8")
        self.client = Client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _post_json(self, url, payload):
        return self.client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def _create_sample_reporter(self, reporter_id=1):
        return self._post_json(
            "/api/reporters/",
            {
                "id": reporter_id,
                "name": "Grace Hopper",
                "email": "grace@example.com",
                "team": "backend",
            },
        )

    def test_reporter_crud_and_errors(self):
        with override_settings(REPORTERS_FILE=self.reporters_path, ISSUES_FILE=self.issues_path):
            resp = self._create_sample_reporter(1)
            self.assertEqual(resp.status_code, 201)
            self.assertEqual(resp.json()["name"], "Grace Hopper")

            # Duplicate ID rejected
            dup_resp = self._create_sample_reporter(1)
            self.assertEqual(dup_resp.status_code, 400)

            # Invalid email rejected
            bad_resp = self._post_json(
                "/api/reporters/",
                {"id": 2, "name": "Bob", "email": "not-an-email", "team": "devops"},
            )
            self.assertEqual(bad_resp.status_code, 400)

            # List all reporters
            list_resp = self.client.get("/api/reporters/")
            self.assertEqual(list_resp.status_code, 200)
            self.assertEqual(len(list_resp.json()), 1)

            # Get reporter by ID
            get_resp = self.client.get("/api/reporters/?id=1")
            self.assertEqual(get_resp.status_code, 200)
            self.assertEqual(get_resp.json()["id"], 1)

            # Missing reporter returns 404
            missing_resp = self.client.get("/api/reporters/?id=99")
            self.assertEqual(missing_resp.status_code, 404)

            # Non-integer ID returns 400
            bad_param = self.client.get("/api/reporters/?id=abc")
            self.assertEqual(bad_param.status_code, 400)

    def test_issue_create_priority_messages_and_queries(self):
        with override_settings(REPORTERS_FILE=self.reporters_path, ISSUES_FILE=self.issues_path):
            self._create_sample_reporter(1)

            critical_resp = self._post_json(
                "/api/issues/",
                {
                    "id": 1,
                    "title": "Login button not working on mobile",
                    "description": "Users on iOS 17 cannot tap the login button",
                    "status": "open",
                    "priority": "critical",
                    "reporter_id": 1,
                },
            )
            self.assertEqual(critical_resp.status_code, 201)
            body = critical_resp.json()
            self.assertEqual(
                body["message"],
                "[URGENT] Login button not working on mobile — needs immediate attention",
            )
            self.assertIn("created_at", body)

            low_resp = self._post_json(
                "/api/issues/",
                {
                    "id": 2,
                    "title": "Align footer padding",
                    "description": "Minor 2px offset",
                    "status": "resolved",
                    "priority": "low",
                    "reporter_id": 1,
                },
            )
            self.assertEqual(low_resp.status_code, 201)
            self.assertEqual(
                low_resp.json()["message"],
                "Align footer padding — low priority, handle when free",
            )

            medium_resp = self._post_json(
                "/api/issues/",
                {
                    "id": 3,
                    "title": "Slow search query",
                    "description": "Takes 2s on 10k rows",
                    "status": "open",
                    "priority": "medium",
                    "reporter_id": 1,
                },
            )
            self.assertEqual(medium_resp.status_code, 201)
            self.assertEqual(medium_resp.json()["message"], "Slow search query [medium]")

            # List all issues
            all_resp = self.client.get("/api/issues/")
            self.assertEqual(all_resp.status_code, 200)
            self.assertEqual(len(all_resp.json()), 3)

            # Get single issue
            one_resp = self.client.get("/api/issues/?id=1")
            self.assertEqual(one_resp.status_code, 200)
            self.assertEqual(one_resp.json()["title"], "Login button not working on mobile")

            # Missing issue returns 404
            missing_resp = self.client.get("/api/issues/?id=999")
            self.assertEqual(missing_resp.status_code, 404)

            # Filter by status
            open_resp = self.client.get("/api/issues/?status=open")
            self.assertEqual(open_resp.status_code, 200)
            self.assertEqual(len(open_resp.json()), 2)

            # Invalid status filter returns 400
            bad_status = self.client.get("/api/issues/?status=invalid")
            self.assertEqual(bad_status.status_code, 400)

    def test_issue_validation_and_error_cases(self):
        with override_settings(REPORTERS_FILE=self.reporters_path, ISSUES_FILE=self.issues_path):
            self._create_sample_reporter(1)

            # Empty title -> 400
            empty_title = self._post_json(
                "/api/issues/",
                {
                    "id": 1,
                    "title": "",
                    "description": "Details",
                    "status": "open",
                    "priority": "high",
                    "reporter_id": 1,
                },
            )
            self.assertEqual(empty_title.status_code, 400)
            self.assertEqual(empty_title.json()["error"], "Title cannot be empty")

            # Unknown reporter_id -> 404
            unknown_reporter = self._post_json(
                "/api/issues/",
                {
                    "id": 2,
                    "title": "DB timeout",
                    "description": "Timeout on checkout",
                    "status": "open",
                    "priority": "high",
                    "reporter_id": 42,
                },
            )
            self.assertEqual(unknown_reporter.status_code, 404)
            self.assertEqual(unknown_reporter.json()["error"], "Reporter not found")

            # Malformed JSON -> 400
            bad_json = self.client.post(
                "/api/issues/",
                data="{not-json",
                content_type="application/json",
            )
            self.assertEqual(bad_json.status_code, 400)

            # Disallowed method -> 405
            put_resp = self.client.put("/api/issues/")
            self.assertEqual(put_resp.status_code, 405)
