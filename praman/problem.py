BUSY = 503  # try again in a moment


class Problem(Exception):
    """Something the caller can fix. The message is shown to them, with the HTTP status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message
