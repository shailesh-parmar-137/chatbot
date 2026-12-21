class ModelUnavailable(ValueError):
    """The selected installed model could not produce a verified result."""


class ReindexRequired(ValueError):
    """Stored vectors were generated with a different search model."""
