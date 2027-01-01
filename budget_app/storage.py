"""파일 입출력. 모든 쓰기는 임시 파일에 쓴 뒤 교체한다(원자적 교체)."""
from __future__ import annotations  # 타입 힌트를 문자열처럼 지연 평가하여 순환 참조 및 최신 문법 호환성 확보

import heapq     # 이미 정렬된 두 데이터 스트림을 효율적으로 병합(merge)하기 위한 표준 모듈
import json      # 파이썬 객체와 JSON 문자열 간의 변환을 처리
import os        # 파일 디스크립터, 파일 크기 탐색(seek), 원자적 파일 교체(replace) 등 OS 기능 사용
import shutil    # 백업 시 파일 복사(메타데이터 포함)를 위한 유틸리티
import tempfile  # 안전한 임시 파일 생성을 위한 모듈
from collections.abc import Iterable, Iterator  # 반복 가능 객체와 제너레이터 타입 힌트용
from datetime import datetime  # 백업 폴더명에 현재 시각을 기록하기 위해 사용
from pathlib import Path       # 운영체제에 독립적인 객체 지향 파일 경로 처리
from typing import Any         # 다양한 타입을 허용하는 딕셔너리 값 힌트용

from .errors import AppError              # 같은 패키지의 사용자 정의 예외 클래스
from .models import Recurring, Transaction # 같은 패키지의 데이터 모델 클래스

# 프로그램 최초 실행 시 기본으로 제공되는 카테고리 목록 (수정 불가능한 튜플)
DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")

# 백업 대상이 되는 모든 데이터 파일 이름 목록
FILES = ("transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl", "sequence.jsonl")


# 앞에서부터 한 줄씩 읽는 제너레이터. 파일 전체를 메모리에 올리지 않는다.
def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:    
    # 파일이 아직 생성되지 않았다면 빈 제너레이터로 즉시 종료
    if not path.exists():
        return
    with path.open(encoding="utf-8") as file:
        # enumerate(..., start=1)로 오류 발생 시 몇 번째 줄인지 안내할 수 있도록 줄 번호 추적
        for number, line in enumerate(file, start=1):
            # 공백이나 빈 줄은 건너뛰고 내용이 있는 줄만 JSON 파싱하여 하나씩 반환(yield)
            if line.strip():
                yield _decode(line, path, f"{number}번째 줄")


# 뒤에서부터 한 줄씩 읽는 제너레이터.
# 끝에서 조각(chunk_size, 기본 8KB)만큼씩 거꾸로 읽는다.
# 최신 10건만 필요하면 파일 전체를 읽지 않고 끝부분만 읽고 멈출 수 있어 효율적이다.
def read_jsonl_reversed(path: Path, chunk_size: int = 8192) -> Iterator[dict[str, Any]]:
    if not path.exists():
        return
    # 바이트 단위로 정확한 위치 이동(seek)을 하기 위해 바이너리 읽기 모드("rb")로 열기
    with path.open("rb") as file:
        # 파일 포인터를 맨 끝(SEEK_END)으로 이동시켜 전체 바이트 크기 확보
        position = file.seek(0, os.SEEK_END)
        rest = b""  # 청크 경계에서 잘려 아직 앞부분을 마저 읽지 못한 불완전한 줄 조각
        while position > 0:
            # 남은 파일 크기와 chunk_size 중 작은 값만큼만 뒤로 이동하여 읽기
            size = min(chunk_size, position)
            position -= size
            file.seek(position)
            # 새로 읽은 데이터 뒤에 이전 단계에서 잘린 앞부분(rest)을 이어 붙인 뒤 줄바꿈(\n) 기준으로 분리
            lines = (file.read(size) + rest).split(b"\n")
            # 맨 첫 번째 조각(lines[0])은 더 앞쪽 청크와 이어질 수 있으므로 다음 루프를 위해 보관
            rest = lines[0]
            # 완성된 나머지 줄들(lines[1:])을 역순으로 순회하며 반환
            for line in reversed(lines[1:]):
                if line.strip():
                    yield _decode(line, path, "저장된 줄")
        # 파일의 맨 앞(position == 0)까지 다 읽은 후 남은 첫 줄 처리
        if rest.strip():
            yield _decode(rest, path, "첫 줄")


# 한 줄의 JSON 텍스트(또는 바이트)를 딕셔너리로 변환하고, 손상 시 사용자 친화적 에러를 발생시킨다.
def _decode(line: str | bytes, path: Path, where: str) -> dict[str, Any]:    
    try:
        row = json.loads(line)
        # JSON 형식이 맞더라도 객체(dict)가 아니면 잘못된 데이터로 간주
        if not isinstance(row, dict):
            raise ValueError
        return row
    except ValueError:
        # 내부 파싱 에러(ValueError) 대신 복구 안내가 담긴 AppError로 변환하여 전달
        raise AppError(
            f"저장 파일이 손상되었습니다: {path.name} ({where})",
            "backups 폴더의 백업에서 복구하거나 해당 줄을 고치세요.",
        ) from None


# 같은 폴더의 임시 파일에 모두 쓴 뒤 os.replace로 한 번에 바꾼다(원자적 쓰기).
# 파일을 덮어쓰는 도중에 전원이 꺼지거나 프로그램이 강제 종료되어도
# 원본 파일이 깨지지 않고 옛 내용 그대로 안전하게 유지된다.
def write_atomic(path: Path, rows: Iterable[dict[str, Any]]) -> None:    
    # 대상 폴더가 없으면 부모 폴더까지 한 번에 생성
    path.parent.mkdir(parents=True, exist_ok=True)
    # os.replace가 원자적으로 동작하려면 반드시 대상 파일과 같은 폴더(dir=path.parent)에 임시 파일을 만들어야 함
    handle, temp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        # OS 파일 디스크립터(handle)를 파이썬 파일 객체로 감싸서 UTF-8로 기록
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            for row in rows:
                # 한글 등 유니코드가 깨지지 않게(ensure_ascii=False) 한 줄씩 JSONL 형식으로 기록
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()            # 파이썬 내부 버퍼의 데이터를 OS 버퍼로 밀어냄
            os.fsync(file.fileno()) # OS 버퍼의 데이터를 실제 물리 디스크에 완전히 기록하도록 강제
        # 쓰기가 100% 완료된 임시 파일을 원본 경로로 한 번에 이름 변경(교체)
        os.replace(temp, path)
    except BaseException:
        # 쓰기 도중 어떤 예외라도 발생하면 찌꺼기 임시 파일을 삭제하고 예외를 다시 던짐
        os.unlink(temp)
        raise


# 거래 내역 저장소. 파일을 항상 (날짜, 번호) 오름차순으로 유지한다.
# 미리 정렬된 상태를 유지하므로 뒤에서부터 읽기만 하면 최신순이 되고,
# 조회할 때마다 전체 데이터를 정렬할 필요가 없어 메모리와 속도가 절약된다.
class TransactionRepository:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "transactions.jsonl"    # 실제 거래 내역이 저장되는 파일
        self._sequence = folder / "sequence.jsonl"   # 마지막으로 발급된 거래 번호를 기억하는 파일

    @staticmethod
    def _load(row: dict[str, Any]) -> Transaction:
        """딕셔너리 한 줄을 Transaction 데이터 모델 객체로 변환한다."""
        try:
            return Transaction(**row)
        except TypeError:
            # 딕셔너리 키(필드명)가 모델 정의와 맞지 않을 때 예외 처리
            raise AppError(
                "저장된 거래의 항목이 올바르지 않습니다.",
                "transactions.jsonl의 필드 이름을 확인하세요.",
            ) from None

    def oldest_first(self) -> Iterator[Transaction]:
        """오래된 거래부터 순서대로 스트리밍 조회(앞에서부터 읽기)."""
        return map(self._load, read_jsonl(self.path))

    def newest_first(self) -> Iterator[Transaction]:
        """최신 거래부터 역순으로 스트리밍 조회(뒤에서부터 읽기)."""
        return map(self._load, read_jsonl_reversed(self.path))

    def next_ids(self, count: int) -> list[str]:
        """새 거래에 부여할 고유 번호(예: TX-000001)를 필요한 개수(count)만큼 미리 발급한다.

        한 번 발급된 번호는 sequence.jsonl에 즉시 기록되므로,
        이후 거래를 삭제하더라도 번호가 중복되거나 재사용되지 않는다.
        """
        # sequence.jsonl에서 마지막 번호를 읽어옴 (파일이 없으면 None)
        last = next((row["last"] for row in read_jsonl(self._sequence)), None)
        if last is None:  # 번호 파일이 유실되었다면 기존 거래 내역에서 가장 큰 번호를 찾아 복구
            last = max((tx.sort_key[1] for tx in self.oldest_first()), default=0)
        # 갱신된 마지막 번호를 먼저 안전하게 저장
        write_atomic(self._sequence, [{"last": last + count}])
        # 6자리 0으로 채운 ID 문자열 리스트 반환 (예: ["TX-000001", "TX-000002"])
        return [f"TX-{last + i:06d}" for i in range(1, count + 1)]

    def rewrite(self, remove_id: str | None = None, insert: Iterable[Transaction] = ()) -> None:
        """추가·수정·삭제·가져오기가 모두 사용하는 단 하나의 데이터 갱신 경로.

        기존 파일(이미 정렬됨) 스트림에서 삭제 대상(remove_id)만 걸러낸 뒤,
        정렬된 새 거래(insert)와 병합 정렬(heapq.merge)하여 전체 데이터를 메모리에 다 올리지 않고 스트리밍으로 쓴다.
        """
        # 기존 거래 중 삭제(또는 수정 전 원본 제거)할 ID를 제외한 스트림 생성
        kept = (tx for tx in self.oldest_first() if tx.id != remove_id)
        # 새로 추가할 거래들만 정렬 키(날짜, 번호) 기준으로 정렬
        added = sorted(insert, key=lambda tx: tx.sort_key)
        # 두 정렬된 시퀀스를 순서대로 합쳐서 하나의 정렬된 스트림으로 만듦
        merged = heapq.merge(kept, added, key=lambda tx: tx.sort_key)
        # 합쳐진 결과를 딕셔너리로 변환하며 원자적으로 파일 교체
        write_atomic(self.path, (tx.to_dict() for tx in merged))


# 카테고리 목록 저장소. 파일이 없거나 비어 있으면 기본 카테고리를 자동 생성한다.
class CategoryStore:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "categories.jsonl"

    def all(self) -> list[str]:
        """모든 카테고리 이름 목록을 반환한다."""
        names = [row["name"] for row in read_jsonl(self.path)]
        if not names:
            names = list(DEFAULT_CATEGORIES)
            self.save(names)  # 최초 실행 시 기본 카테고리 파일 생성
        return names

    def save(self, names: Iterable[str]) -> None:
        """카테고리 목록을 파일에 원자적으로 저장한다."""
        write_atomic(self.path, ({"name": name} for name in names))


# 월별 예산 저장소.
class BudgetStore:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "budgets.jsonl"

    def all(self) -> dict[str, int]:
        """{'2026-12': 500000} 형태의 월별 예산 딕셔너리를 반환한다."""
        return {row["month"]: row["amount"] for row in read_jsonl(self.path)}

    def set(self, month: str, amount: int) -> None:
        """특정 월의 예산을 추가하거나 수정한 뒤 월 오름차순으로 정렬하여 저장한다."""
        # 기존 예산 딕셔너리에 새 월별 예산을 병합(| 연산자)
        budgets = self.all() | {month: amount}
        write_atomic(self.path, ({"month": m, "amount": budgets[m]} for m in sorted(budgets)))


# 매월 반복되는 고정 거래 규칙 저장소.
class RecurringStore:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "recurring.jsonl"

    def all(self) -> list[Recurring]:
        """저장된 모든 반복 거래 규칙을 Recurring 객체 리스트로 반환한다."""
        return [Recurring(**row) for row in read_jsonl(self.path)]

    def save(self, rules: Iterable[Recurring]) -> None:
        """반복 거래 규칙 객체들의 속성(vars)을 딕셔너리로 변환하여 저장한다."""
        write_atomic(self.path, (vars(rule) for rule in rules))


# 현재 존재하는 모든 데이터 파일을 시각이 붙은 하위 백업 폴더에 복사한다.
def backup(folder: Path) -> Path:    
    # 마이크로초(%f)까지 포함한 폴더명을 만들어 1초 안에 여러 번 백업해도 충돌 방지
    target = folder / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target.mkdir(parents=True)
    for name in FILES:
        if (folder / name).exists():
            # shutil.copy2는 파일 내용뿐만 아니라 수정 시각 등 메타데이터도 함께 보존하며 복사
            shutil.copy2(folder / name, target / name)
    return target
