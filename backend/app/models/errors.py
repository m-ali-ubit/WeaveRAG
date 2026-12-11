"""Application errors contain safe public messages, never framework exceptions."""


class ApplicationError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class ResourceUnavailable(ApplicationError):
    def __init__(self) -> None:
        super().__init__(404, "Resource unavailable")


class AccessUnavailable(Exception):
    pass


class InvalidAnswer(Exception):
    pass
