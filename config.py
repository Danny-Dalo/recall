import os
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()
class Setings():
    database_url = os.getenv("DATABASE_URL")

settings = Setings()



import logging
from contextlib import contextmanager
from time import perf_counter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)
# __name__ = current file



@contextmanager
def log_process(process_name, *, logger=None, **context):
    """Log when a major process starts and how long it takes, including failures."""

    started_at = perf_counter()
    logger.info(f"{process_name} started | {context}")

    try:
        yield
    except Exception:
        logger.exception(
            f"{process_name} failed after {perf_counter() - started_at:.3f} seconds | {context}"
        )
        raise
    else:
        logger.info(
            f"{process_name} completed in {perf_counter() - started_at:.3f} seconds | {context}"
        )