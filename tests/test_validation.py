import unittest

from nexonplug.validation import MAX_URL_LENGTH, redact_url, validate_callback_url


class CallbackValidationTests(unittest.TestCase):
    def test_accepts_ngm(self):
        ok, error = validate_callback_url("ngm://login/callback?state=abc")
        self.assertTrue(ok)
        self.assertEqual(error, "")

    def test_accepts_nexonplug(self):
        ok, _ = validate_callback_url("nexonplug://auth?code=abc")
        self.assertTrue(ok)

    def test_rejects_empty(self):
        ok, _ = validate_callback_url("")
        self.assertFalse(ok)

    def test_rejects_https(self):
        ok, _ = validate_callback_url("https://example.com/")
        self.assertFalse(ok)

    def test_rejects_whitespace(self):
        ok, _ = validate_callback_url("ngm://a b")
        self.assertFalse(ok)

    def test_rejects_quotes(self):
        ok, _ = validate_callback_url('ngm://a"b')
        self.assertFalse(ok)
        ok, _ = validate_callback_url("ngm://a'b")
        self.assertFalse(ok)

    def test_rejects_backslash(self):
        ok, _ = validate_callback_url(r"ngm://a\b")
        self.assertFalse(ok)

    def test_rejects_too_long(self):
        ok, _ = validate_callback_url("ngm://" + ("a" * MAX_URL_LENGTH))
        self.assertFalse(ok)

    def test_redact_does_not_keep_token(self):
        text = redact_url("ngm://login?token=secret-value")
        self.assertNotIn("secret-value", text)
        self.assertIn("[redacted]", text)


if __name__ == "__main__":
    unittest.main()
