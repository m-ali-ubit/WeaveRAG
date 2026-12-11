import logging
import re


class RequestRedaction(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return redact_request(record)


def redact_request(record: logging.LogRecord) -> bool:
    if (
        record.name == "uvicorn.access"
        and isinstance(record.args, tuple)
        and len(record.args) == 5
    ):
        values = list(record.args)
        values[2] = str(values[2]).split("?", 1)[0]
        record.args = tuple(values)
    elif record.name.startswith("httpx"):
        # Source download links can contain short-lived bearer material in their queries.
        record.msg = re.sub(
            r'(https?://[^\s?"\']+)\?[^\s"\']+', r"\1?[redacted]", record.getMessage()
        )
        record.args = ()
    return True


def install_redaction() -> None:
    for name in ("uvicorn.access", "httpx"):
        logger = logging.getLogger(name)
        if not any(isinstance(f, RequestRedaction) for f in logger.filters):
            logger.addFilter(RequestRedaction())
