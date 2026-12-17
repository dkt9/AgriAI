import logging
import re
from typing import Iterable


_SECRET_PATTERNS: Iterable[re.Pattern[str]] = (
    re.compile(r"(://[^:\s]+:)([^@\s]+)(@)"),
    re.compile(r"(api[_-]?key|token|password|secret)\s*[:=]\s*([^\s,;]+)", re.IGNORECASE),
)


class SecretRedactingFilter(logging.Filter):
    """Mask accidental credentials or connection-string passwords in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern in _SECRET_PATTERNS:
                if pattern.groups == 3:
                    msg = pattern.sub(r"\1***\3", msg)
                else:
                    msg = pattern.sub(r"\1=***", msg)
            record.msg = msg
        return True


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure application logging with credential redaction."""
    root_logger = logging.getLogger("agriai")
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return root_logger


logger = configure_logging()
