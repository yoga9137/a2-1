"""명령행 해석과 대화형 입력. 계산과 저장은 서비스에 맡긴다."""
from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from itertools import islice
from pathlib import Path
from typing import Any, NoReturn, TypeVar

# 점(.)은 "현재 파일(cli.py)이 속한 같은 budget_app 폴더(패키지) 내부" 를 뜻함.
from . import models, storage
from .decorators import handle_errors, log_execution
from .errors import AppError
from .formatter import summary_lines, table
from .models import Filters
from .services import BudgetService, month_range

T = TypeVar("T")



"""
* 한눈에 보는 ask 함수의 장점

• 중복 코드 제거: cmd_add에서 6개의 항목을 입력받을 때마다 매번 while문과 try-except를
  6번씩 적지 않고 ask(...) 한 줄씩만 호출하면 됩니다.
  
• 관심사 분리: ask는 "반복 질문과 에러 출력"만 담당하고,
  실제 데이터 규칙 검증은 각 parse_* 함수가 담당하도록 역할을 깔끔하게 나누었습니다.
"""

"""
ask 함수는 사용자에게 값을 입력받아 지정된 검증 함수(parse)로 검사하고, 
형식이 틀려 AppError가 발생하면 오류 메시지와 힌트를 출력한 뒤, 
올바른 값이 들어올 때까지 무한 반복해서 다시 질문하는 범용 입력 도우미(헬퍼) 함수입니다.

• label: str: 터미널 화면에 띄울 질문 안내 문구입니다. (예: "날짜(YYYY-MM-DD)", "금액(양수)")

• parse: Callable[[str], T]: "문자열(str) 1개를 입력받아 T 타입의 결과물을 돌려주는 함수"를 인자로 받겠다는 뜻입니다.
	• Callable: 호출 가능한 객체(함수)를 의미하는 typing 모듈의 타입 힌트입니다.
	• [[str], T]: 대괄호 안의 [str]은 매개변수 타입, 뒤의 T는 반환값 타입을 뜻합니다.
 
• -> T (제네릭 타입 TypeVar): parse 함수가 돌려주는 결과 타입 그대로 ask 함수의 최종 반환 타입이 된다는 의미입니다.
	• models.parse_amount를 넘기면 T가 int가 되어 숫자를 반환합니다.
	• models.parse_tags를 넘기면 T가 list[str]이 되어 문자열 리스트를 반환합니다.
	• 이처럼 한 가지 타입에 고정되지 않고 전달받는 함수에 맞춰 유연하게 타입을 추론해 줍니다.
"""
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
cmd_add 함수는 터미널에서 사용자에게 가계부 내역(날짜, 타입, 카테고리, 금액, 메모, 태그)을 하나씩 질문해 검증받은 뒤,
BudgetService를 통해 실제 데이터로 저장하고 완료 메시지와 정상 종료 코드(0)를 반환하는 CLI 실행 함수입니다.
"""

"""
@ 기호는 '데코레이터(Decorator)'를 뜻하며,
기존 함수(cmd_add)를 수정하지 않고 앞뒤에 공통 기능(에러 처리, 실행 로그 기록 등)을 감싸서 추가하는 문법.
즉, 데코레이터가 실제로 하는 일은 아래와 같다.
cmd_add = handle_errors(log_execution(cmd_add))

• @handle_errors (바깥쪽 포장지)
  cmd_add 실행 도중 잘못된 입력이나 파일 오류 등 예외(Exception)가 발생했을 때
  프로그램이 비정상 종료(Traceback 출력)되지 않도록 가로채서 깔끔한 에러 메시지를 출력하고
  종료 코드 1 등을 반환해 줍니다.
  
• @log_execution (안쪽 포장지)
  함수가 실행되고 끝날 때 budget.log 파일에 실행 기록(로그)을 자동으로 남기는 역할을 합니다.
"""
@handle_errors
@log_execution
def cmd_add(args: argparse.Namespace, service: BudgetService) -> int:
    """
    • args: argparse.Namespace: 앞서 main()에서 해석한 터미널 옵션들이 담긴 객체입니다.
      (이 함수 본문에서는 args를 직접 쓰지 않지만, args.handler(args, service) 형태로 모든 cmd_* 함수를
      똑같은 규격으로 호출하기 위해 자리를 맞춰 둔 것입니다.)
    • service: BudgetService: 실제 데이터 저장 및 조회 로직을 담당하는 핵심 서비스 객체입니다.
    • -> int: 함수 실행이 끝나면 종료 상태 코드(정수)를 반환한다는 의미입니다.
    """
    
    """
    ask(...)의 동작 원리: 터미널에 안내 문구를 띄워 사용자 입력을 받은 뒤,
        두 번째 인자로 넘겨준 검증(파싱) 함수에 그 입력값을 넣어 실행합니다.
        형식이 틀리면 에러를 잡아서 다시 입력하라고 재질문하고, 올바르면 변환된 값을 돌려줍니다.
    """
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


"""
print_rows 함수는 전달받은 데이터(rows)를 표 형식의 줄(table(rows))로 하나씩 받아 화면에 출력하고, 
만약 출력할 데이터가 하나도 없었다면 "데이터 없음"을 대신 출력한 뒤, 
정상 종료 코드(0)를 반환하는 출력 전용 함수입니다.
"""
def print_rows(rows: Any) -> int:
    """
    * 왜 if not rows: 대신 empty = True 변수를 썼을까요?
      이 코드에서 rows나 table(rows)가 일반 리스트(list)가 아니라 **제너레이터(Generator)**일 가능성이 높기 때문입니다.
      • 제너레이터의 특징: 파일을 한 줄씩 읽어 스트리밍으로 넘겨주는 제너레이터는 len(rows)로
        개수를 미리 셀 수 없고, if not rows:로 비어 있는지 확인해도 무조건 참(객체 자체는 존재함)으로 판별됩니다.
      • 해결책 (empty 플래그 패턴): 일단 for문을 돌려보면서 실제로 루프 안으로 한 번이라도 들어갔는지를
        empty = False로 체크하는 방식이 가장 안전하고 메모리를 아끼는 정석 패턴입니다.
    """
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

"""
이 main 함수는 터미널에서 들어온 명령어를 해석하고, 로그 기록 환경을 준비한 뒤,
실제 가계부 기능을 실행해 종료 코드(숫자)를 반환하는 프로그램의 총괄 지휘자(진입점)입니다.
"""
"""
-> int: 함수 실행이 끝나면 종료 상태 코드(0: 정상 종료, 1 이상: 오류 종료)를
        정수로 반환한다는 타입 힌트.
"""
@handle_errors
def main(argv: list[str] | None = None) -> int:
    """    
    1단계: build_parser() (규칙판 만들기)
    • 역할: 개발자가 cli.py 내부에 직접 정의한 함수입니다.
    • 동작: 파이썬 표준 라이브러리인 argparse.ArgumentParser 객체를 생성하고,
            프로그램이 알아들을 수 있는 명령어와 옵션 규칙을 모두 등록한 뒤 그 객체를 반환합니다.
        • 예: "사용자가 add를 입력하면 amount(숫자)와 category(문자)를 받아야 해",
        "--data-dir 옵션을 안 적으면 기본 경로(./data)를 써야 해" 등의 규칙이 세팅됩니다.

    2단계: .parse_args(argv) (규칙대로 분석하고 검증하기)
    • 역할: 1단계에서 만들어진 ArgumentParser 객체가 가진 기본 메서드입니다.
    • 입력값(argv) 처리:
        • argv가 None이면 (일반 실행 시): 파이썬이 자동으로 터미널 입력값(sys.argv[1:])을 가져옵니다.
        • argv에 리스트가 들어오면 (테스트 실행 시): 예컨대 ["add", "5000", "식비"] 같은 리스트를 직접 분석합니다.
    
    3단계: 결과물
    parse_args()가 모든 검증을 무사히 통과하면 argparse.Namespace라는
    일종의 데이터 보관함(객체)을 반환해 args 변수에 저장합니다.
    """
    args = build_parser().parse_args(argv)
    
    """
    args.data_dir는 단순한 문자열(str)이 아니라 pathlib.Path 객체이고,
    .mkdir(...) [표준 라이브러리 메서드]: pathlib.Path 객체의 폴더 생성 기능입니다.
    """
    args.data_dir.mkdir(parents=True, exist_ok=True)
    
    """
    pathlib.Path 객체는 슬래시(/) 연산자로 경로를 이어 붙일 수 있습니다.
    지정된 데이터 폴더 안에 budget.log 파일 경로를 만듭니다.
    """
    handler = logging.FileHandler(args.data_dir / "budget.log", encoding="utf-8")
    
    """
    logging.basicConfig(...) [표준 라이브러리 함수]: 전체 로깅 시스템의 기본 설정을 확정합니다.
    - level=logging.INFO: 일반 정보(INFO) 이상의 중요도를 가진 로그만 기록합니다.
    - force=True: 기존에 다른 로깅 설정이 이미 잡혀 있더라도 무시하고 이 설정으로 강제 덮어씁니다.
    - format=...: 로그가 기록될 때 시간 로그등급 메시지 형태로 줄을 맞추도록 지정합니다.
    """
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                        format="%(asctime)s %(levelname)s %(message)s")

    """
    1) BudgetService(args.data_dir) [사용자 정의 클래스]: 가계부의 핵심 비즈니스 로직(추가, 조회, 요약 등)을
       담당하는 서비스 객체를 생성하면서 데이터 폴더 위치를 넘겨줍니다.
    
    2) args.handler(...) [사용자 정의 함수]: build_parser()에서 각 명령어(add, list 등)마다 
       미리 연결해 둔 처리 함수(예: cmd_add, cmd_list)를 꺼내 실행합니다.
    
    3) return: 실행된 명령어 처리 함수가 돌려준 종료 코드(정수 int)를
       그대로 main 함수의 최종 결과로 반환합니다.
       (이 값이 __main__.py의 sys.exit(main())으로 전달되어 터미널에 프로그램 종료 상태를 알립니다.)
    """
    return args.handler(args, BudgetService(args.data_dir))
