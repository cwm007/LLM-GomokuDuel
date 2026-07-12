EMPTY = 0
BLACK = 1
WHITE = 2

SYMBOLS = {EMPTY: ".", BLACK: "X", WHITE: "O"}

DIRECTIONS = [(0, 1), (1, 0), (1, 1), (1, -1)]


class Board:
    def __init__(self, size: int = 15):
        self.size = size
        self.grid = [[EMPTY for _ in range(size)] for _ in range(size)]
        self.move_count = 0

    def is_valid_move(self, row: int, col: int) -> bool:
        if not (0 <= row < self.size and 0 <= col < self.size):
            return False
        return self.grid[row][col] == EMPTY

    def place(self, row: int, col: int, player: int) -> bool:
        if not self.is_valid_move(row, col):
            return False
        self.grid[row][col] = player
        self.move_count += 1
        return True

    def check_win(self, row: int, col: int, player: int) -> bool:
        for dr, dc in DIRECTIONS:
            count = 1
            for i in range(1, 5):
                r, c = row + dr * i, col + dc * i
                if 0 <= r < self.size and 0 <= c < self.size and self.grid[r][c] == player:
                    count += 1
                else:
                    break
            for i in range(1, 5):
                r, c = row - dr * i, col - dc * i
                if 0 <= r < self.size and 0 <= c < self.size and self.grid[r][c] == player:
                    count += 1
                else:
                    break
            if count >= 5:
                return True
        return False

    def is_full(self) -> bool:
        return self.move_count >= self.size * self.size

    def get_matrix(self) -> list:
        return self.grid

    def get_flat(self) -> list:
        return [cell for row in self.grid for cell in row]

    def to_text_grid(self) -> str:
        lines = []
        header = "   " + "".join(f"{c:02d}"[0] for c in range(self.size))
        lines.append(header)
        header2 = "   " + "".join(f"{c:02d}"[1] for c in range(self.size))
        lines.append(header2)
        for r in range(self.size):
            row_str = f"{r:2d} " + " ".join(SYMBOLS[self.grid[r][c]] for c in range(self.size))
            lines.append(row_str)
        return "\n".join(lines)

    def to_display_matrix(self) -> list:
        return [[SYMBOLS[cell] for cell in row] for row in self.grid]

    def __repr__(self) -> str:
        return self.to_text_grid()
