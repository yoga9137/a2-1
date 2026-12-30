"""명령행 해석과 대화형 입력. 계산과 저장은 서비스에 맡긴다."""
from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from itertools import islice
from pathlib import Path
from typing import Any, NoReturn, TypeVar

from . import models, storage
from .decorators import handle_errors, log_execution
from .errors import AppError
from .formatter import summary_lines, table
from .models import Filters
from .services import BudgetService, month_range

T = TypeVar("T")


def ask(label: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 다시 묻는다."""
    while True:
        try:
            return parse(input(f"{label}: "))
        except AppError as error:
            print(f"[오류] {error}\n[힌트] {error.hint}")


def one_line(text: str) -> str:
    return " ".join(text.split())

"""
@ 기호는 '데코레이터(Decorator)'를 뜻하며,
기존 함수(cmd_add)를 수정하지 않고 앞뒤에 공통 기능(에러 처리, 실행 로그 기록 등)을 감싸서 추가하는 문법.
즉, 데코레이터가 실제로 하는 일은 아래와 같다.
cmd_add = handle_errors(log_execution(cmd_add))
"""
@handle_errors
@log_execution
def cmd_add(args: argparse.Namespace, service: BudgetService) -> int:
    tx = service.add(
        date=ask("날짜(YYYY-MM-DD)", models.parse_date),
        type=ask("타입(income/expense)", models.parse_type),
        category=ask(f"카테고리({', '.join(service.categories.all())})", service.require_category),
        amount=ask("금액(양수)", models.parse_amount),
        memo=ask("메모(선택)", one_line),
        tags=ask("태그(쉼표로 구분, 없으면 엔터)", models.parse_tags),
    )
    print(f"[저장 완료] id={tx.id}")
    return 0


def print_rows(rows: Any) -> int:
    empty = True
    for line in table(rows):
        print(line)
        empty = False
    if empty:
        print("데이터 없음")
    return 0


@handle_errors
@log_execution
def cmd_list(args: argparse.Namespace, service: BudgetService) -> int:
    return print_rows(islice(service.search(Filters()), args.limit))


def filters_from(args: argparse.Namespace) -> Filters:
    return Filters(args.date_from, args.date_to, args.category, args.type, args.q, args.tag)


@handle_errors
@log_execution
def cmd_search(args: argparse.Namespace, service: BudgetService) -> int:
    return print_rows(service.search(filters_from(args)))


@handle_errors
@log_execution
def cmd_summary(args: argparse.Namespace, service: BudgetService) -> int:
    for line in summary_lines(service.summary(args.month, args.top)):
        print(line)
    return 0


@handle_errors
@log_execution
def cmd_update(args: argparse.Namespace, service: BudgetService) -> int:
    names = ("date", "type", "category", "amount", "memo", "tags")
    changes = {name: getattr(args, name) for name in names if getattr(args, name) is not None}
    print(f"[수정 완료] id={service.update(args.id, changes).id}")
    return 0


@handle_errors
@log_execution
def cmd_delete(args: argparse.Namespace, service: BudgetService) -> int:
    service.delete(args.id)
    print(f"[삭제 완료] id={args.id}")
    return 0


@handle_errors
@log_execution
def cmd_budget(args: argparse.Namespace, service: BudgetService) -> int:
    if args.action == "set":
        service.budgets.set(args.month, args.amount)
        print(f"[저장 완료] {args.month} 예산 {args.amount:,}원")
        return 0
    budgets = service.budgets.all()
    for month in budgets:
        print(f"{month} {budgets[month]:,}원")
    if not budgets:
        print("데이터 없음")
    return 0


@handle_errors
@log_execution
def cmd_category(args: argparse.Namespace, service: BudgetService) -> int:
    if args.action == "list":
        for name in service.categories.all():
            print(f"- {name}")
        return 0
    name = models.parse_name(args.name) if args.name else ask("카테고리명", models.parse_name)
    if args.action == "add":
        service.add_category(name)
        print(f"[저장 완료] category={name}")
    else:
        service.remove_category(name)
        print(f"[삭제 완료] category={name}")
    return 0


@handle_errors
@log_execution
def cmd_export(args: argparse.Namespace, service: BudgetService) -> int:
    if args.month:
        if args.date_from or args.date_to:
            raise AppError("--month 와 --from/--to 는 함께 쓸 수 없습니다.", "둘 중 하나만 지정하세요.")
        args.date_from, args.date_to = month_range(args.month)
    elif not (args.date_from and args.date_to):
        raise AppError("내보낼 기간이 필요합니다.", "--month YYYY-MM 또는 --from YYYY-MM-DD --to YYYY-MM-DD 를 지정하세요.")
    count = service.export_csv(args.out, filters_from(args))
    print(f"[완료] {args.out} ({count} records)")
    return 0


@handle_errors
@log_execution
def cmd_import(args: argparse.Namespace, service: BudgetService) -> int:
    imported, skipped = service.import_csv(args.source)
    for reason in skipped:
        print(f"[건너뜀] {reason}")
    print(f"[완료] imported={imported}, skipped={len(skipped)}")
    return 0


@handle_errors
@log_execution
def cmd_backup(args: argparse.Namespace, service: BudgetService) -> int:
    print(f"[완료] {storage.backup(service.folder)}")
    return 0


@handle_errors
@log_execution
def cmd_recurring(args: argparse.Namespace, service: BudgetService) -> int:
    if args.action == "add":
        rule = service.add_recurring(args.day, args.type, args.category, args.amount, one_line(args.memo))
        print(f"[저장 완료] id={rule.id}")
    elif args.action == "remove":
        service.remove_recurring(args.id)
        print(f"[삭제 완료] id={args.id}")
    elif args.action == "apply":
        print(f"[완료] {args.month} 반복 내역 {len(service.apply_recurring(args.month))}건 생성")
    else:
        rules = service.recurring.all()
        for r in rules:
            print(f"{r.id} | 매월 {r.day}일 | {r.type} | {r.category} | {r.amount:,} | {r.memo}")
        if not rules:
            print("데이터 없음")
    return 0


class Parser(argparse.ArgumentParser):
    """옵션 오류도 다른 오류와 같은 모양으로 알린다."""

    def error(self, message: str) -> NoReturn:
        self.exit(2, f"[오류] 명령 형식이 올바르지 않습니다: {message}\n[힌트] {self.prog} --help 로 사용법을 확인하세요.\n")


def checked(parse: Callable[[str], T]) -> Callable[[str], T]:
    """값 검증 함수를 argparse의 type으로 쓸 수 있게 바꾼다."""

    def convert(text: str) -> T:
        try:
            return parse(text)
        except AppError as error:
            raise argparse.ArgumentTypeError(f"{error} {error.hint}") from None

    return convert


def day_number(text: str) -> int:
    if not text.isdecimal() or not 1 <= int(text) <= 31:
        raise AppError("날짜는 1~31 사이여야 합니다.", "예: 25")
    return int(text)


DATE, MONTH = checked(models.parse_date), checked(models.parse_month)
TYPE, POSITIVE, DAY = checked(models.parse_type), checked(models.parse_amount), checked(day_number)


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog="python -m budget_app", description="파일 기반 콘솔 가계부")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="저장 폴더 (기본: ./data)")
    # 명령 뒤에 써도 되도록 하위 명령에도 같은 옵션을 둔다
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-dir", type=Path, default=argparse.SUPPRESS, help="저장 폴더 (기본: ./data)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    def command(name: str, handler: Any, text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, parents=[common], help=text, description=text)
        sub.set_defaults(handler=handler)
        return sub

    def actions(sub: argparse.ArgumentParser) -> Callable[[str, str], argparse.ArgumentParser]:
        group = sub.add_subparsers(dest="action", required=True, metavar="<action>")
        return lambda name, text: group.add_parser(name, parents=[common], help=text, description=text)

    def add_filters(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--from", dest="date_from", type=DATE, metavar="YYYY-MM-DD", help="시작 날짜")
        sub.add_argument("--to", dest="date_to", type=DATE, metavar="YYYY-MM-DD", help="종료 날짜")
        sub.add_argument("--category", help="카테고리")
        sub.add_argument("--type", type=TYPE, metavar="income|expense", help="거래 타입")
        sub.add_argument("--q", help="메모에 포함된 글자")
        sub.add_argument("--tag", help="태그")

    command("add", cmd_add, "거래를 대화형으로 추가한다")
    sub = command("list", cmd_list, "최신순 목록")
    sub.add_argument("--limit", type=POSITIVE, default=10, metavar="N", help="최대 건수 (기본: 10)")
    add_filters(command("search", cmd_search, "조건 검색"))
    sub = command("summary", cmd_summary, "월별 요약")
    sub.add_argument("--month", type=MONTH, required=True, metavar="YYYY-MM")
    sub.add_argument("--top", type=POSITIVE, default=3, metavar="N", help="지출 상위 개수 (기본: 3)")

    sub = command("update", cmd_update, "지정한 항목만 수정한다(옵션 방식)")
    sub.add_argument("--id", required=True)
    sub.add_argument("--date", type=DATE, metavar="YYYY-MM-DD")
    sub.add_argument("--type", type=TYPE, metavar="income|expense")
    sub.add_argument("--category")
    sub.add_argument("--amount", type=POSITIVE)
    sub.add_argument("--memo", type=one_line)
    sub.add_argument("--tags", type=models.parse_tags, help="쉼표로 구분. 빈 문자열이면 모두 지운다")
    command("delete", cmd_delete, "거래 삭제").add_argument("--id", required=True)

    action = actions(command("budget", cmd_budget, "월 예산"))
    sub = action("set", "예산 저장")
    sub.add_argument("--month", type=MONTH, required=True, metavar="YYYY-MM")
    sub.add_argument("--amount", type=POSITIVE, required=True)
    action("list", "예산 목록")

    action = actions(command("category", cmd_category, "카테고리 관리"))
    action("add", "추가").add_argument("name", nargs="?", help="생략하면 물어본다")
    action("list", "목록")
    action("remove", "삭제(사용 중이면 막음)").add_argument("name", nargs="?", help="생략하면 물어본다")

    sub = command("export", cmd_export, "CSV로 내보내기")
    sub.add_argument("--out", type=Path, required=True)
    sub.add_argument("--month", type=MONTH, metavar="YYYY-MM")
    add_filters(sub)
    command("import", cmd_import, "CSV에서 가져오기").add_argument(
        "--from", dest="source", type=Path, required=True, metavar="CSV")
    command("backup", cmd_backup, "저장 파일 백업(보너스)")

    action = actions(command("recurring", cmd_recurring, "반복 내역(보너스)"))
    sub = action("add", "규칙 등록")
    sub.add_argument("--day", type=DAY, required=True, help="매월 며칠 (없는 날이면 말일)")
    sub.add_argument("--type", type=TYPE, required=True, metavar="income|expense")
    sub.add_argument("--category", required=True)
    sub.add_argument("--amount", type=POSITIVE, required=True)
    sub.add_argument("--memo", default="")
    action("list", "규칙 목록")
    action("remove", "규칙 삭제").add_argument("--id", required=True)
    action("apply", "해당 월의 거래 생성").add_argument("--month", type=MONTH, required=True, metavar="YYYY-MM")
    return parser

"""
파이썬에서 함수 위에 붙는 @이름 문법을 데코레이터(Decorator)라고 부릅니다.
핵심 역할: main 함수의 원래 코드를 직접 수정하지 않고, 앞뒤에 공통 기능(여기서는 에러 처리)을 자동으로 감싸주는 장치.
# @ 문법(데코레이터(Decorator))을 사용한 경우.
@handle_errors
def main(...):
    ...

# 실제 파이썬 내부에서 동작하는 원리.(C언어에서 함수포인트 개념).
main = handle_errors(main)
"""
@handle_errors
# -> int: 함수 실행이 끝나면 종료 상태 코드(0: 정상 종료, 1 이상: 오류 종료)를 정수로 반환한다는 타입 힌트.
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.data_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(args.data_dir / "budget.log", encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                        format="%(asctime)s %(levelname)s %(message)s")

    # 데이터 디렉터리 경로를 넘겨 BudgetService 객체를 생성하고,
    # 사용자가 입력한 서브 커맨드(예:등록, 조회, 삭제 등)에
    # 연결된 처리 함수(args.handler)를 실행한 뒤 그 결과 코드(int)를 반환합니다.
    return args.handler(args, BudgetService(args.data_dir))
