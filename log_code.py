"""Show progress in the terminal and save it in logs/documind.log."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / "logs" / "documind.log"


def setup_logging(name):
    logger = logging.getLogger("DocuMind." + name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    LOG_FILE.parent.mkdir(exist_ok=True)
    file = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    style = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    for handler in (logging.StreamHandler(), file):
        handler.setFormatter(style)
        logger.addHandler(handler)
    return logger
