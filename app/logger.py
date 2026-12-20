import logging
import sys
from datetime import datetime
from app.config import LOGS_DIR

log_filename = LOGS_DIR / f"fc_{datetime.now().strftime('%Y%m%d')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("FunctionCalling")


def log_user_query(query: str) -> None:
    logger.info("User query received")


def log_raw_model_output(output: str) -> None:
    logger.info("Model response received")


def log_tool_call(tool_name: str, args: dict, extra_args: list | None = None) -> None:
    logger.info("Tool call received")


def log_execution(tool_name: str, success: bool, result: dict, latency_ms: float) -> None:
    logger.info("Tool execution success=%s latency_ms=%s", success, latency_ms)


def log_error(context: str, error: str) -> None:
    logger.error("Error in %s", context)


def log_warning(context: str, detail: str) -> None:
    logger.warning("Warning in %s", context)
