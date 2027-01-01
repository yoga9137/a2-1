"""파일 기반 콘솔 가계부."""

"""
python3 -m budget_app은 budget_app 폴더(패키지)를 하나의 모듈처럼 실행하라는 명령어.

[터미널 입력]
python3 -m budget_app
       │
       ▼  1. 패키지 인식 & 진입점 탐색
[budget_app/__init__.py] (패키지 초기화, 존재할 경우 먼저 로드됨)
       │
       ▼  2. -m 옵션으로 자동 실행되는 시작 파일
[budget_app/__main__.py]
  └─ from .cli import main
  └─ sys.exit(main())
       │
       ▼  3. 사용자 명령어(CLI) 해석 및 분기
[budget_app/cli.py]
  ├─ argparse 등으로 입력 인자(add, list 등) 분석
  ├─ @handle_errors, @log_execution 데코레이터 적용
  └─ Service 계층 호출
       │
       ▼  4. 핵심 비즈니스 로직 처리 (CRUD, 요약, 필터링 등)
[budget_app/service.py] (또는 budget_service.py)
  ├─ 데이터 검증 및 가공
  └─ 저장소(Storage)와 데이터 모델(Models) 연결
       │
       ├───────────────────────────┐
       ▼  5-A. 데이터 구조 정의     ▼  5-B. 실제 파일 읽기/쓰기
[budget_app/models.py]      [budget_app/storage.py]
  ├─ Transaction, Summary     ├─ JSONL / CSV 파일 열기
  ├─ Filters, Recurring       ├─ 제너레이터(yield)로 데이터 스트리밍
  └─ 날짜/금액/태그 파싱       └─ 변경 내역 파일에 저장
"""