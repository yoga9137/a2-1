"""업무 규칙. 입력 방법(CLI)과 저장 방법(파일)을 이어 준다."""
from __future__ import annotations

import calendar
import csv
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

"""
현재 파일과 같은 폴더(.)에 있는 storage.py 모듈(파일) 전체를 가져옵니다.
코드 안에서는 storage.함수명() 형태로 사용합니다.
"""
from . import storage

"""
현재 파일과 같은 폴더(.)에 있는 errors.py 파일 안에서 AppError라는
특정 클래스(사용자 정의 예외)만 콕 집어 가져옵니다.
코드 안에서는 파일명을 붙이지 않고 바로 AppError로 사용할 수 있습니다.
"""
from .errors import AppError

"""
현재 파일과 같은 폴더(.)에 있는 models.py 파일에서
데이터 모델 클래스와 입력값 파싱(검증/변환) 함수 여러 개를 가져옵니다.
가져올 항목이 많아 한 줄이 너무 길어질 때, 괄호로 묶어 가져옵니다.
"""
from .models import (Filters, Recurring, Summary, Transaction, parse_amount, parse_date, parse_tags,
                     parse_type)


# CSV 내보내기/가져오기 시 사용할 표준 열(헤더) 순서 정의.
CSV_FIELDS = ("date", "type", "category", "amount", "memo", "tags")


"""
'YYYY-MM' 형식의 월 문자열을 받아 해당 월의 (시작일, 마지막일) 튜플을 반환한다.
예: '2026-02' -> ('2026-02-01', '2026-02-28') (윤년도 자동 계산)
"""
def month_range(month: str) -> tuple[str, str]:
    year, number = map(int, month.split("-"))
    return f"{month}-01", f"{month}-{calendar.monthrange(year, number)[1]:02d}"


"""
가계부의 모든 핵심 기능과 검증 규칙을 총괄하는 서비스 클래스.
"""
class BudgetService:    
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        # 각 도메인별 파일 저장소(Repository/Store) 초기화.
        self.transactions = storage.TransactionRepository(folder)
        self.categories = storage.CategoryStore(folder)
        self.budgets = storage.BudgetStore(folder)
        self.recurring = storage.RecurringStore(folder)

    ###############################################################################################
    # ---- 거래 관리 (CRUD: Create(생성), Read(읽기/조회), Update(수정/갱신), Delete(삭제)) ----
    ###############################################################################################

    #
    # 카테고리가 실제로 등록되어 있는지 검증하고, 공백이 제거된 이름을 반환한다.
    #
    def require_category(self, name: str) -> str:
        name = name.strip()
        names = self.categories.all()
        if name not in names:
            raise AppError(f"등록되지 않은 카테고리입니다: {name or '(빈 값)'}",
                           f"사용 가능: {', '.join(names)} / 추가: python -m budget_app category add")
        return name

    #
    # 새 거래 내역을 검증 후 저장하고 생성된 Transaction 객체를 반환한다.
    #
    def add(self, date: str, type: str, category: str, amount: int, memo: str = "",
            tags: list[str] | None = None) -> Transaction:
        self.require_category(category)

        # 다음 고유 ID 1개를 발급받아 거래 객체 생성 후 저장소에 삽입.
        tx = Transaction(self.transactions.next_ids(1)[0], type, date, amount, category, memo, tags or [])
        self.transactions.rewrite(insert=[tx])
        return tx

    #
    # 조건(Filters)에 맞는 거래를 최신순으로 하나씩 순회하는 이터레이터를 반환한다.
    #
    def search(self, filters: Filters) -> Iterator[Transaction]:
        return filter(filters.match, self.transactions.newest_first())

    #
    # 거래 ID로 단건 조회하며, 없으면 사용자 안내 메시지와 함께 예외를 발생시킨다.
    #
    def find(self, tx_id: str) -> Transaction:
        for tx in self.transactions.newest_first():
            if tx.id == tx_id:
                return tx
        raise AppError(f"없는 데이터입니다: {tx_id}", "python -m budget_app list 로 id를 확인하세요.")

    #
    # 기존 거래의 일부 항목만 수정하여 저장한다.
    #
    def update(self, tx_id: str, changes: dict[str, Any]) -> Transaction:
        if not changes:
            raise AppError("수정할 항목이 없습니다.", "--date, --type, --category, --amount, --memo, --tags 중 하나 이상을 쓰세요.")
        current = self.find(tx_id)

        # 카테고리 변경 시 유효성 재검증.
        if "category" in changes:
            self.require_category(changes["category"])

        # dataclass.replace로 기존 객체를 유지한 채 변경된 필드만 반영된 새 객체 생성.
        updated = replace(current, **changes)

        # 기존 ID 항목을 지우고 수정된 객체를 다시 기록(원자적 갱신).
        self.transactions.rewrite(remove_id=tx_id, insert=[updated])
        return updated

    #
    # 거래 ID가 존재하는지 확인한 뒤 삭제한다.
    # 
    def delete(self, tx_id: str) -> None:
        self.find(tx_id)
        self.transactions.rewrite(remove_id=tx_id)

    ###############################################################################################
    # ---- 요약과 예산 관리 ----
    ###############################################################################################

    #
    # 특정 월의 총수입, 총지출, 거래 건수, 지출 상위 카테고리, 설정 예산을 집계한다.
    #
    def summary(self, month: str, top: int) -> Summary:
        start, end = month_range(month)
        income = expense = count = 0
        by_category: Counter[str] = Counter()

        # 시작일 이후의 거래를 최신순으로 가져오면서 종료일(end)을 초과하는 미래 날짜만 건너뜀.
        for tx in self.search(Filters(date_from=start)):
            if tx.date > end:
                continue
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                by_category[tx.category] += tx.amount

        # 지출 금액 내림차순(-item[1]), 금액이 같으면 카테고리명 오름차순(item[0])으로
        # 정렬 후 상위 top개 추출.
        ranking = sorted(by_category.items(), key=lambda item: (-item[1], item[0]))[:top]
        return Summary(month, count, income, expense, ranking, self.budgets.all().get(month))

    ###############################################################################################
    # ---- 카테고리 관리 ----
    ###############################################################################################

    #
    # 중복 여부를 확인한 후 새 카테고리를 추가한다.
    #
    def add_category(self, name: str) -> None:
        names = self.categories.all()
        if name in names:
            raise AppError(f"이미 있는 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")
        self.categories.save([*names, name])

    #
    # 카테고리를 삭제한다. 사용 중이면 삭제를 막는다. 마지막 하나도 지울 수 없다.
    #
    def remove_category(self, name: str) -> None:
        names = self.categories.all()
        if name not in names:
            raise AppError(f"없는 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")

        # 일반 거래 내역(next(...))이나 반복 규칙(any(...)) 중 한 곳이라도 쓰이고 있으면 삭제 차단.
        if next(self.search(Filters(category=name)), None) or any(r.category == name for r in self.recurring.all()):
            raise AppError(f"사용 중인 카테고리는 삭제할 수 없습니다: {name}",
                f"search --category {name} 로 찾아 update 로 카테고리를 먼저 바꾸세요.")
        if len(names) == 1:
            raise AppError("마지막 카테고리는 삭제할 수 없습니다.", "다른 카테고리를 먼저 추가하세요.")
        self.categories.save(n for n in names if n != name)

    ###############################################################################################
    # ---- CSV 입출력 ----
    ###############################################################################################

    # 
    # 필터 조건에 맞는 거래 내역을 CSV 파일로 내보내고 저장된 건수를 반환한다.
    #
    def export_csv(self, path: Path, filters: Filters) -> int:
        count = 0

        # newline=""은 csv 모듈 사용 시 윈도우/리눅스 간 빈 줄 중복 삽입을 막기 위한 표준 옵션.
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)            
            # 첫 줄에 헤더 기록.
            writer.writerow(CSV_FIELDS)
            for tx in self.search(filters):
                # tags 리스트는 쉼표로 연결된 하나의 문자열로 변환하여 저장.
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
                count += 1
        return count

    #
    # 올바른 행만 한 번에 저장하고, 건너뛴 행은 이유를 돌려준다.
    #
    def import_csv(self, path: Path) -> tuple[int, list[str]]:
        drafts: list[dict[str, Any]] = []       # 검증을 통과한 거래 임시 저장소.
        skipped: list[str] = []                 # 오류가 발생한 행 번호와 사유 기록.
        try:
            # utf-8-sig를 사용해 엑셀 등에서 저장한 BOM(Byte Order Mark) 포함 UTF-8 파일도 안전하게 처리.
            with path.open(encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)

                # 앞의 4개 필드(date, type, category, amount)는 필수 열이므로 누락 여부 검사.
                missing = [f for f in CSV_FIELDS[:4] if f not in (reader.fieldnames or [])]
                if missing:
                    raise AppError(f"CSV에 필수 열이 없습니다: {', '.join(missing)}",
                                   f"첫 줄을 {','.join(CSV_FIELDS)} 로 맞추세요.")
                for row in reader:
                    try:
                        # 각 필드를 파싱 및 검증하여 딕셔너리로 수집.
                        drafts.append({
                            "date": parse_date(row["date"] or ""),
                            "type": parse_type(row["type"] or ""),
                            "category": self.require_category(row["category"] or ""),
                            "amount": parse_amount(row["amount"] or ""),
                            "memo": (row.get("memo") or "").strip(),
                            "tags": parse_tags(row.get("tags") or ""),
                        })
                    except AppError as error:
                        # 특정 행에 오류가 있어도 전체를 중단하지 않고 해당 행만 건너뛰며 사유 기록.
                        skipped.append(f"{reader.line_num}행: {error}")
        except (UnicodeDecodeError, csv.Error):
            raise AppError("CSV를 읽을 수 없습니다.", "UTF-8로 저장한 CSV인지 확인하세요.") from None

        # 검증된 데이터들을 파일 I/O 한 번으로 일괄 저장.
        self._insert_many(drafts)
        return len(drafts), skipped

    #
    # 여러 건의 거래 초안(drafts)에 연속된 ID를 부여하고 한 번에 파일에 기록하는 내부 헬퍼.
    #
    def _insert_many(self, drafts: list[dict[str, Any]]) -> list[Transaction]:
        if not drafts:
            return []
        ids = self.transactions.next_ids(len(drafts))
        created = [Transaction(id=tx_id, **draft) for tx_id, draft in zip(ids, drafts)]
        self.transactions.rewrite(insert=created)
        return created

    ###############################################################################################
    # ---- 반복 내역 관리 (고정 수입/지출) ----
    ###############################################################################################

    #
    # 매월 반복될 고정 거래 규칙을 등록한다 (예: RC-001).
    #
    def add_recurring(self, day: int, type: str, category: str, amount: int, memo: str) -> Recurring:
        self.require_category(category)
        rules = self.recurring.all()

        # 기존 'RC-001' 형식의 ID에서 숫자만 뽑아 최댓값 + 1 계산 (삭제된 번호가 있어도 충돌 방지).
        number = max((int(r.id.removeprefix("RC-")) for r in rules), default=0) + 1
        rule = Recurring(f"RC-{number:03d}", day, type, amount, category, memo)
        self.recurring.save([*rules, rule])
        return rule

    #
    # 반복 규칙 ID를 찾아 삭제하며, 대상이 없으면 예외를 발생시킨다.
    #
    def remove_recurring(self, rule_id: str) -> None:
        rules = self.recurring.all()
        kept = [r for r in rules if r.id != rule_id]
        if len(kept) == len(rules):
            raise AppError(f"없는 데이터입니다: {rule_id}", "recurring list 로 id를 확인하세요.")
        self.recurring.save(kept)

    # 규칙대로 그 달의 거래를 만든다. 두 번 실행해도 중복 생성하지 않는다.
    # 만든 거래에 'recurring:RC-001' 태그를 붙여 이미 만들었는지 확인한다.
    # 31일 규칙은 그 달의 마지막 날로 맞춘다.
    def apply_recurring(self, month: str) -> list[Transaction]:
        start, end = month_range(month)

        # 해당 월에 이미 생성된 거래들의 모든 태그를 집합(set)으로 수집 (O(1) 중복 조회용).
        done = {tag for tx in self.search(Filters(date_from=start, date_to=end)) for tag in tx.tags}
        drafts = []
        for rule in self.recurring.all():
            tag = f"recurring:{rule.id}"
            if tag not in done:
                drafts.append({"date": min(f"{month}-{rule.day:02d}", end), "type": rule.type,
                               "category": rule.category, "amount": rule.amount, "memo": rule.memo, "tags": [tag]})
        return self._insert_many(drafts)
