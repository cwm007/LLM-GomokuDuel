from typing import Optional

from game import Board, GameState, GameStatus, PlayerColor
from players.base import Player


class DuelOrchestrator:
    def __init__(self, black_player: Player, white_player: Player, board_size: int = 15):
        self.board = Board(size=board_size)
        self.game_state = GameState(
            board=self.board,
            black_player_name=black_player.name,
            white_player_name=white_player.name,
        )
        self.black_player = black_player
        self.white_player = white_player

    def _current_player(self) -> Player:
        return self.black_player if self.game_state.current_turn == PlayerColor.BLACK else self.white_player

    def step(self) -> bool:
        if self.game_state.is_game_over:
            return False

        player = self._current_player()
        move = player.get_move(self.game_state)
        raw_output = player.get_raw_output()
        think = player.get_think()

        if move is None:
            reason = f"无法解析走子位置: {raw_output}"
            self.game_state.forfeit(reason)
            return False

        row, col = move

        if not self.board.is_valid_move(row, col):
            reason = f"非法走子: ({row},{col}), 超出棋盘范围" if not (
                0 <= row < self.board.size and 0 <= col < self.board.size
            ) else f"非法走子: ({row},{col}), 该位置已有棋子"
            self.game_state.forfeit(reason)
            return False

        self.game_state.apply_move(row, col, llm_raw=raw_output, llm_think=think)
        return True

    def run(self) -> GameState:
        while not self.game_state.is_game_over:
            self.step()
        return self.game_state

    def run_step_by_step(self):
        while not self.game_state.is_game_over:
            yield self.game_state, self._current_player()
            self.step()
        yield self.game_state, None
