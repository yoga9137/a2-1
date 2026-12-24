"""파일 입출력. 모든 쓰기는 임시 파일에 쓴 뒤 교체한다(원자적 교체)."""
from __future__ import annotations

import heapq
import json
import os
import shutil
import tempfile
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from .errors import AppError
from .models import Recurring, Transaction

DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")
FILES = ("transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl", "sequence.jsonl")


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """앞에서부터 한 줄씩 읽는 제너레이터. 파일 전체를 메모리에 올리지 않는다."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            if line.strip():
                yield _decode(line, path, f"{number}번째 줄")


def read_jsonl_reversed(path: Path, chunk_size: int = 8192) -> Iterator[dict[str, Any]]:
    """뒤에서부터 한 줄씩 읽는 제너레이터.

    끝에서 조각만큼씩 거꾸로 읽는다. 최신 10건만 필요하면 파일 끝부분만 읽고 멈춘다.
    """
    if not path.exists():
        return
    with path.open("rb") as file:
        position = file.seek(0, os.SEEK_END)
        rest = b""  # 아직 앞부분을 읽지 못한 줄
        while position > 0:
            size = min(chunk_size, position)
            position -= size
            file.seek(position)
            lines = (file.read(size) + rest).split(b"\n")
            rest = lines[0]
            for line in reversed(lines[1:]):
                if line.strip():
                    yield _decode(line, path, "저장된 줄")
        if rest.strip():
            yield _decode(rest, path, "첫 줄")


def _decode(line: str | bytes, path: Path, where: str) -> dict[str, Any]:
    try:
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError
        return row
    except ValueError:
        raise AppError(f"저장 파일이 손상되었습니다: {path.name} ({where})",
                       "backups 폴더의 백업에서 복구하거나 해당 줄을 고치세요.") from None


def write_atomic(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    """같은 폴더의 임시 파일에 모두 쓴 뒤 os.replace로 한 번에 바꾼다.

    도중에 프로그램이 죽어도 원본은 옛 내용 그대로 남는다.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise


class TransactionRepository:
    """거래 파일을 항상 (날짜, 번호) 오름차순으로 유지한다.

    그래서 뒤에서부터 읽기만 하면 최신순이고, 조회할 때 정렬할 필요가 없다.
    """

    def __init__(self, folder: Path) -> None:
        self.path = folder / "transactions.jsonl"
        self._sequence = folder / "sequence.jsonl"

    @staticmethod
    def _load(row: dict[str, Any]) -> Transaction:
        try:
            return Transaction(**row)
        except TypeError:
            raise AppError("저장된 거래의 항목이 올바르지 않습니다.", "transactions.jsonl의 필드 이름을 확인하세요.") from None

    def oldest_first(self) -> Iterator[Transaction]:
        return map(self._load, read_jsonl(self.path))

    def newest_first(self) -> Iterator[Transaction]:
        return map(self._load, read_jsonl_reversed(self.path))

    def next_ids(self, count: int) -> list[str]:
        """번호를 미리 받아 둔다. 삭제한 거래의 번호는 다시 쓰지 않는다."""
        last = next((row["last"] for row in read_jsonl(self._sequence)), None)
        if last is None:  # 번호 파일이 없어졌다면 거래에서 가장 큰 번호를 찾는다
            last = max((tx.sort_key[1] for tx in self.oldest_first()), default=0)
        write_atomic(self._sequence, [{"last": last + count}])
        return [f"TX-{last + i:06d}" for i in range(1, count + 1)]

    def rewrite(self, remove_id: str | None = None, insert: Iterable[Transaction] = ()) -> None:
        """추가·수정·삭제·가져오기가 모두 쓰는 단 하나의 쓰기 경로.

        기존 파일(이미 정렬됨)과 새 거래를 두 줄기로 합치므로 스트리밍이 유지된다.
        """
        kept = (tx for tx in self.oldest_first() if tx.id != remove_id)
        added = sorted(insert, key=lambda tx: tx.sort_key)
        merged = heapq.merge(kept, added, key=lambda tx: tx.sort_key)
        write_atomic(self.path, (tx.to_dict() for tx in merged))


class CategoryStore:
    """카테고리 목록. 파일이 없거나 비어 있으면 기본 카테고리를 만든다(안 A)."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "categories.jsonl"

    def all(self) -> list[str]:
        names = [row["name"] for row in read_jsonl(self.path)]
        if not names:
            names = list(DEFAULT_CATEGORIES)
            self.save(names)
        return names

    def save(self, names: Iterable[str]) -> None:
        write_atomic(self.path, ({"name": name} for name in names))


class BudgetStore:
    """월별 예산."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "budgets.jsonl"

    def all(self) -> dict[str, int]:
        return {row["month"]: row["amount"] for row in read_jsonl(self.path)}

    def set(self, month: str, amount: int) -> None:
        budgets = self.all() | {month: amount}
        write_atomic(self.path, ({"month": m, "amount": budgets[m]} for m in sorted(budgets)))


class RecurringStore:
    """반복 거래 규칙."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "recurring.jsonl"

    def all(self) -> list[Recurring]:
        return [Recurring(**row) for row in read_jsonl(self.path)]

    def save(self, rules: Iterable[Recurring]) -> None:
        write_atomic(self.path, (vars(rule) for rule in rules))


def backup(folder: Path) -> Path:
    """저장 파일을 시각이 붙은 폴더에 복사한다."""
    target = folder / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target.mkdir(parents=True)
    for name in FILES:
        if (folder / name).exists():
            shutil.copy2(folder / name, target / name)
    return target
