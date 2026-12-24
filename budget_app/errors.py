"""사용자에게 원인과 해결 힌트를 함께 보여 주는 오류."""


class AppError(Exception):
    def __init__(self, cause: str, hint: str) -> None:
        super().__init__(cause)
        self.hint = hint
