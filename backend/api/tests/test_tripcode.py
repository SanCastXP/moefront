"""Tripcode hashing tests (T1).

Spec api-messages: get_tripcode() must return the first 8 hex chars of the
sha256 hash, EXCEPT when TRIPCODE_BYPASS is non-empty AND the value contains
"##" — then the raw segment after "##". It must never raise IndexError and an
empty/None bypass must be treated as unconfigured.
"""

from hashlib import sha256

from django.test import SimpleTestCase, override_settings

from api.tools import get_tripcode


class GetTripcodeTest(SimpleTestCase):
    @override_settings(TRIPCODE_BYPASS="x")
    def test_bypass_with_separator_returns_raw_segment(self):
        self.assertEqual(get_tripcode("name##pass"), "pass")

    @override_settings(TRIPCODE_BYPASS="x")
    def test_bypass_without_separator_hashes_without_crashing(self):
        self.assertEqual(
            get_tripcode("name"),
            sha256(b"name").hexdigest()[:8],
        )

    @override_settings(TRIPCODE_BYPASS="")
    def test_empty_bypass_is_unconfigured_and_hashes(self):
        self.assertEqual(
            get_tripcode("name"),
            sha256(b"name").hexdigest()[:8],
        )

    @override_settings(TRIPCODE_BYPASS="")
    def test_empty_value_returns_empty_string(self):
        self.assertEqual(get_tripcode(""), "")

    @override_settings(TRIPCODE_BYPASS="")
    def test_none_value_returns_empty_string(self):
        self.assertEqual(get_tripcode(None), "")

    @override_settings(TRIPCODE_BYPASS=None)
    def test_none_bypass_is_unconfigured_and_hashes(self):
        self.assertEqual(
            get_tripcode("name"),
            sha256(b"name").hexdigest()[:8],
        )