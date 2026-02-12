"""
Logging configuration for the Invoice Parser application.
"""

import logging
from config import LOG_LEVEL, LOG_FORMAT

def setup_logger(name: str = "invoice_parser") -> logging.Logger:
    """
    Sets up and returns a logger instance.

    Args:
        name (str): Name of the logger.

    Returns:
        logging.Logger: Configured logger.
    """
    logger = logging.getLogger(name)
    if logger.hasHandlers():
        return logger  # Avoid duplicate handlers

    logger.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(handler)

    return logger
