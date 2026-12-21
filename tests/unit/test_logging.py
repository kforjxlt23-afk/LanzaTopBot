import io
import logging

from app.logging import configure_logging


def test_configure_logging_writes_to_stream_without_duplicate_handlers() -> None:
    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    original_level = root_logger.level
    stream = io.StringIO()

    try:
        configure_logging("INFO", stream=stream)
        configure_logging("INFO", stream=stream)

        logging.getLogger("app.test").info("logging works")

        assert len(root_logger.handlers) == 1
        assert root_logger.level == logging.INFO
        assert "INFO app.test logging works" in stream.getvalue()
    finally:
        root_logger.handlers.clear()
        root_logger.handlers.extend(original_handlers)
        root_logger.setLevel(original_level)
