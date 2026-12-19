"""Echo Refer の同期確認。#189 の ask に渡す任意のアダプター。

    trace = ref.interpret(text, worlds, ask=confirm(respond, mode="repair"))

respond(turn) は ref.answer(bool)、撤回 WITHDRAW、または無回答 None を返す。
初回は完全な質問。以後は同じ質問を指す ka + 検査音節を送る。
質問・回答の方向、終端、順序、同じ対話を共有することが前提。
撤回は確定前の当該導入に限る。既に確定した列の履歴は変更しない。
"""

from dataclasses import dataclass

from . import echo_refer as ref

REPEAT = ref._frame("ka")
WITHDRAW = ref._frame("ki")
YES = ref.answer(True)
NO = ref.answer(False)


@dataclass(frozen=True)
class Turn:
    question: ref.Question
    number: int

    @property
    def text(self):
        return self.question.text if self.number == 1 else REPEAT

    @property
    def prompt(self):
        if self.number == 1:
            return self.question.prompt
        prefix = "確認です。" if self.number == 2 else "回答が異なりました。もう一度お答えください。"
        return prefix + self.question.prompt


def confirm(respond, *, mode):
    """single は1回、hold は不一致で保留、repair は不一致時のみ決選。

    意図が一定で有効な回答のうち誤りが高々1回なら repair は訂正可能。
    最初の2回答が同じ誤答なら検出できない。不正な応答は票にしない。
    """
    if mode not in ("single", "hold", "repair"):
        raise ValueError("unknown confirmation mode")

    def ask(question):
        def receive(number):
            reply = respond(Turn(question, number))
            if reply is None:
                raise ref.BindingError("unanswered", question.sentence)
            if type(reply) is not str:
                raise ref.BindingError("invalid reply", question.sentence)
            if reply == WITHDRAW:
                raise ref.BindingError("withdrawn", question.sentence)
            if reply not in (YES, NO):
                raise ref.BindingError("invalid reply", question.sentence)
            return reply

        first = receive(1)
        if mode == "single":
            return first
        second = receive(2)
        if first == second:
            return first
        if mode == "hold":
            raise ref.BindingError("disagreement", question.sentence)
        # A binary tie leaves the third valid answer decisive.
        return receive(3)

    return ask
