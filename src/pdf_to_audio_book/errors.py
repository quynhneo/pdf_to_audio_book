class FatalError(Exception):
    """A problem retrying won't fix (bad input, missing OCR backend, no text found...)."""
