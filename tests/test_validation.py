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
        for value in ("ngm://a b", " ngm://a", "ngm://a ", "ngm://a\n"):
            ok, _ = validate_callback_url(value)
            self.assertFalse(ok, value)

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

    def test_exact_max_length_is_accepted(self):
        prefix = "ngm://"
        url = prefix + ("a" * (MAX_URL_LENGTH - len(prefix)))
        self.assertEqual(len(url), MAX_URL_LENGTH)
        ok, _ = validate_callback_url(url)
        self.assertTrue(ok)

    def test_one_over_max_length_is_rejected(self):
        prefix = "ngm://"
        url = prefix + ("a" * (MAX_URL_LENGTH - len(prefix) + 1))
        ok, _ = validate_callback_url(url)
        self.assertFalse(ok)

    def test_scheme_is_case_insensitive(self):
        ok, _ = validate_callback_url("NGM://login/callback")
        self.assertTrue(ok)

    def test_rejects_non_string(self):
        ok, _ = validate_callback_url(None)  # type: ignore[arg-type]
        self.assertFalse(ok)

    def test_rejects_control_characters(self):
        for value in ("ngm://a\nb", "ngm://a\tb", "ngm://a\rb"):
            ok, _ = validate_callback_url(value)
            self.assertFalse(ok, value)

    def test_rejects_other_schemes(self):
        for value in ("javascript:alert(1)", "file:///tmp/x", "http://x"):
            ok, _ = validate_callback_url(value)
            self.assertFalse(ok, value)

    def test_accepts_percent_encoded_callback(self):
        ok, _ = validate_callback_url("ngm://login?state=a%20b&code=c%2Fd")
        self.assertTrue(ok)

    def test_redact_invalid(self):
        self.assertEqual(redact_url("not-a-url"), "invalid")


if __name__ == "__main__":
    unittest.main()
