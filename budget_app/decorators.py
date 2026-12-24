"""여러 명령에 공통으로 필요한 일을 명령 코드에서 떼어 낸다."""
from __future__ import annotations

import functools
import logging
import sys
import time
from collections.abc import Callable
from typing import ParamSpec

from .errors import AppError

P = ParamSpec("P")
logger = logging.getLogger("budget_app")


def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    """예외를 '원인 + 힌트'와 종료 코드로 바꾼다. 스택트레이스는 로그 파일에만 남긴다."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as error:
            cause, hint, code = str(error), error.hint, 1
        except (KeyboardInterrupt, EOFError):
            cause, hint, code = "입력이 중단되었습니다.", "저장하지 않았습니다. 명령을 다시 실행하세요.", 130
        except OSError as error:
            cause = f"파일을 처리할 수 없습니다: {error.strerror or error} ({error.filename or '-'})"
            hint, code = "경로와 읽기/쓰기 권한을 확인하세요.", 1
        except Exception:
            logger.exception("예상하지 못한 오류")
            cause, hint, code = "예상하지 못한 오류가 발생했습니다.", "데이터 폴더의 budget.log를 확인하세요.", 1
        print(f"[오류] {cause}\n[힌트] {hint}", file=sys.stderr)
        return code

    return wrapper


def log_execution(func: Callable[P, int]) -> Callable[P, int]:
    """어떤 명령이 얼마나 걸려 끝났는지 기록한다. 금액이나 메모는 남기지 않는다."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        started = time.perf_counter()
        result = "실패"
        try:
            code = func(*args, **kwargs)
            result = f"종료코드 {code}"
            return code
        finally:
            logger.info("%s %s %.1fms", func.__name__, result, (time.perf_counter() - started) * 1000)

    return wrapper
