"""Shared release identifier and upload limits (decimal bytes)."""
VERSION = '0.4.0'
MAX_UPLOAD_BYTES = 100_000_000
MAX_JSON_BYTES = 4 * ((MAX_UPLOAD_BYTES + 2) // 3) + 1_000_000
MAX_UNPACKED_BYTES = 600_000_000
