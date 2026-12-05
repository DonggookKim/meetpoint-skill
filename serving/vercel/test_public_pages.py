"""Isolated Flask listing-page tests; no staged graph or remote service needed."""
import os
import unittest
from unittest.mock import patch

from flask import Flask
from public_pages import public_pages


class PublicPagesTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(public_pages)
        self.client = app.test_client()

    def test_listing_pages(self):
        for path in ("/about", "/support", "/privacy", "/terms"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "text/html")
                self.assertIn("MeetPoint", response.get_data(as_text=True))
                self.assertIn("default-src 'none'", response.headers["Content-Security-Policy"])
                self.assertNotIn("Set-Cookie", response.headers)
                self.assertEqual(self.client.post(path).status_code, 405)

    def test_privacy_draft_distinguishes_storage_and_hosting(self):
        body = self.client.get("/privacy").get_data(as_text=True)
        for phrase in ("Review draft", "stateless service", "one-hour validity",
                       "Runtime Logs retention is one hour", "international transfers",
                       "private rights-request contact", "does not guarantee"):
            self.assertIn(phrase, body)

    def test_challenge_is_exact(self):
        with patch.dict(os.environ, {"MEETPOINT_OPENAI_APPS_CHALLENGE": "test-token_123"}):
            response = self.client.get("/.well-known/openai-apps-challenge")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, b"test-token_123")
            self.assertEqual(response.mimetype, "text/plain")
            self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_missing_or_malformed_challenge(self):
        for token in ("", "test\n", " test", "x" * 4097):
            with self.subTest(token_length=len(token)):
                with patch.dict(os.environ, {"MEETPOINT_OPENAI_APPS_CHALLENGE": token}):
                    response = self.client.get("/.well-known/openai-apps-challenge")
                    self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
