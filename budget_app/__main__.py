"""python -m budget_app 으로 실행되는 진입점."""
import sys

"""
점(.)은 "현재 파일(__main__.py)이 속한 같은 budget_app 폴더(패키지) 내부" 를 뜻하므로
cli.py 파일에서 main 이라는 함수를 가져옵니다.
"""
from .cli import main

"""
main() 함수가 끝나면서 반환하는 값(보통 정상 종료면 0, 오류면 1 등 숫자)을
sys.exit(...)에 넘겨, 터미널에 "이 프로그램이 정상적으로 끝났는지, 에러로 끝났는지"
알려주며 프로세스를 종료합니다.
"""
sys.exit(main())
