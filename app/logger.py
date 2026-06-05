import logging
import sys
from datetime import datetime
from pathlib import Path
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
    logger.info(f"USUARIO >>> {query}")

def log_raw_model_output(output: str) -> None:
    logger.info(f"MODELO (crudo) >>> {output}")

def log_tool_call(tool_name: str, args: dict, extra_args: list | None = None) -> None:
    msg = f"HERRAMIENTA={tool_name} | ARGS={args}"
    if extra_args:
        msg += f" | EXTRA_IGNORADOS={extra_args}"
    logger.info(msg)

def log_execution(tool_name: str, success: bool, result: dict, latency_ms: float) -> None:
    status = "OK" if success else "FAIL"
    logger.info(f"EJECUCION={tool_name} | STATUS={status} | RESULT={result} | LATENCY={latency_ms}ms")

def log_error(context: str, error: str) -> None:
    logger.error(f"ERROR | {context} | {error}")

def log_warning(context: str, detail: str) -> None:
    logger.warning(f"WARN | {context} | {detail}")
