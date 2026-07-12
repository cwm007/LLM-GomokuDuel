from abc import ABC, abstractmethod
from typing import Optional

from game.game_state import GameState, PlayerColor


class Player(ABC):
    def __init__(self, name: str, color: PlayerColor):
        self.name = name
        self.color = color

    @abstractmethod
    def get_move(self, game_state: GameState) -> Optional[tuple[int, int]]:
        pass

    @abstractmethod
    def get_raw_output(self) -> Optional[str]:
        pass

    @abstractmethod
    def get_think(self) -> Optional[str]:
        pass

    @property
    @abstractmethod
    def is_human(self) -> bool:
        pass

    def __repr__(self) -> str:
        return f"{self.name}({self.color.value})"
