"""P5 — structured stage logging.

Never pass raw question text here. PII is logged only as a type.
"""

import json
import logging

logger = logging.getLogger("mf_faq")
logger.setLevel(logging.INFO)

if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
logger.propagate = False


def log_stage(request_id: str, stage: str, **fields) -> None:
    """Emit one JSON line per stage. Never pass raw question text."""
    logger.info(
        json.dumps(
            {"request_id": request_id, "stage": stage, **fields},
            default=str,
        )
    )
