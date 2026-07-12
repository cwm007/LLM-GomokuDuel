from enum import Enum
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

from .board import Board, BLACK, WHITE, EMPTY


class PlayerColor(Enum):
    BLACK = "black"
    WHITE = "white"


class GameStatus(Enum):
    ONGOING = "ongoing"
    BLACK_WIN = "black_win"
    WHITE_WIN = "white_win"
    DRAW = "draw"
    BLACK_ILLEGAL = "black_illegal"
    WHITE_ILLEGAL = "white_illegal"


@dataclass
class MoveRecord:
    move_number: int
    player_color: PlayerColor
    row: int
    col: int
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    llm_raw_output: Optional[str] = None
    llm_think: Optional[str] = None


@dataclass
class GameState:
    board: Board
    black_player_name: str
    white_player_name: str
    status: GameStatus = GameStatus.ONGOING
    current_turn: PlayerColor = PlayerColor.BLACK
    move_history: list = field(default_factory=list)
    error_message: Optional[str] = None

    @property
    def current_player_color_int(self) -> int:
        return BLACK if self.current_turn == PlayerColor.BLACK else WHITE

    @property
    def current_player_name(self) -> str:
        return self.black_player_name if self.current_turn == PlayerColor.BLACK else self.white_player_name

    @property
    def move_number(self) -> int:
        return len(self.move_history) + 1

    def record_move(self, row: int, col: int, llm_raw: str = None, llm_think: str = None):
        record = MoveRecord(
            move_number=len(self.move_history) + 1,
            player_color=self.current_turn,
            row=row,
            col=col,
            llm_raw_output=llm_raw,
            llm_think=llm_think,
        )
        self.move_history.append(record)

    def switch_turn(self):
        self.current_turn = (
            PlayerColor.WHITE if self.current_turn == PlayerColor.BLACK else PlayerColor.BLACK
        )

    def apply_move(self, row: int, col: int, llm_raw: str = None, llm_think: str = None) -> bool:
        player = self.current_player_color_int
        if not self.board.place(row, col, player):
            return False

        self.record_move(row, col, llm_raw, llm_think)

        if self.board.check_win(row, col, player):
            self.status = GameStatus.BLACK_WIN if player == BLACK else GameStatus.WHITE_WIN
            return True

        if self.board.is_full():
            self.status = GameStatus.DRAW
            return True

        self.switch_turn()
        return True

    def forfeit(self, reason: str = ""):
        if self.current_turn == PlayerColor.BLACK:
            self.status = GameStatus.BLACK_ILLEGAL
        else:
            self.status = GameStatus.WHITE_ILLEGAL
        self.error_message = reason

    @property
    def is_game_over(self) -> bool:
        return self.status != GameStatus.ONGOING

    def get_winner_name(self) -> Optional[str]:
        if self.status == GameStatus.BLACK_WIN:
            return self.black_player_name
        if self.status == GameStatus.WHITE_WIN:
            return self.white_player_name
        if self.status == GameStatus.BLACK_ILLEGAL:
            return self.white_player_name
        if self.status == GameStatus.WHITE_ILLEGAL:
            return self.black_player_name
        return None
