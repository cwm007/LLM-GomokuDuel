import re
from typing import Optional


class MoveParser:
    ALPHA_TO_NUM = {chr(ord("a") + i): i for i in range(15)}
    ALPHA_TO_NUM.update({chr(ord("A") + i): i for i in range(15)})

    ROW_COL_RE = re.compile(r"row\s*[=:：]\s*(\d{1,2})", re.IGNORECASE)
    COL_ROW_RE = re.compile(r"col\s*[=:：]\s*(\d{1,2})", re.IGNORECASE)

    COORD_PATTERNS = [
        re.compile(r"(\d{1,2})\s*[,，\s]\s*(\d{1,2})"),
        re.compile(r"\((\d{1,2})\s*[,，\s]\s*(\d{1,2})\)"),
        re.compile(r"\[(\d{1,2})\s*[,，\s]\s*(\d{1,2})\]"),
    ]

    ALPHA_PATTERNS = [
        re.compile(r"([a-oA-O])\s*-?\s*(\d{1,2})"),
        re.compile(r"(\d{1,2})\s*-?\s*([a-oA-O])"),
    ]

    @classmethod
    def parse(cls, text: str, board_size: int = 15) -> Optional[tuple[int, int]]:
        if not text or not isinstance(text, str):
            return None

        text = text.strip()

        row_match = cls.ROW_COL_RE.search(text)
        col_match = cls.COL_ROW_RE.search(text)
        if row_match and col_match:
            row = int(row_match.group(1))
            col = int(col_match.group(1))
            if 0 <= row < board_size and 0 <= col < board_size:
                return row, col

        if row_match:
            row = int(row_match.group(1))
            best_col = None
            best_end = -1
            for pattern in cls.COORD_PATTERNS:
                for m in pattern.finditer(text):
                    a, b = int(m.group(1)), int(m.group(2))
                    col = b if a == row else (a if b == row else None)
                    if col is not None and 0 <= col < board_size and m.end() > best_end:
                        best_end = m.end()
                        best_col = col
            if best_col is not None:
                return row, best_col
            numbers = re.findall(r"\d{1,2}", text)
            for n_str in reversed(numbers):
                n = int(n_str)
                if n != row and 0 <= n < board_size:
                    return row, n

        if col_match:
            col = int(col_match.group(1))
            best_row = None
            best_end = -1
            for pattern in cls.COORD_PATTERNS:
                for m in pattern.finditer(text):
                    a, b = int(m.group(1)), int(m.group(2))
                    row = b if a == col else (a if b == col else None)
                    if row is not None and 0 <= row < board_size and m.end() > best_end:
                        best_end = m.end()
                        best_row = row
            if best_row is not None:
                return best_row, col
            numbers = re.findall(r"\d{1,2}", text)
            for n_str in reversed(numbers):
                n = int(n_str)
                if n != col and 0 <= n < board_size:
                    return n, col

        best_match = None
        best_end = -1
        for pattern in cls.COORD_PATTERNS:
            for m in pattern.finditer(text):
                a, b = int(m.group(1)), int(m.group(2))
                if 0 <= a < board_size and 0 <= b < board_size and m.end() > best_end:
                    best_end = m.end()
                    best_match = (a, b)
        if best_match:
            return best_match

        best_match = None
        best_end = -1
        for pattern in cls.ALPHA_PATTERNS:
            for m in pattern.finditer(text):
                row, col = cls._resolve_alpha(m.group(1), m.group(2))
                if row is not None and col is not None:
                    if 0 <= row < board_size and 0 <= col < board_size and m.end() > best_end:
                        best_end = m.end()
                        best_match = (row, col)
        if best_match:
            return best_match

        return None

    @classmethod
    def _resolve_alpha(cls, g1: str, g2: str) -> tuple:
        if g1.upper() in cls.ALPHA_TO_NUM:
            col = cls.ALPHA_TO_NUM[g1.upper()]
            try:
                return int(g2), col
            except ValueError:
                pass
        if g2.upper() in cls.ALPHA_TO_NUM:
            col = cls.ALPHA_TO_NUM[g2.upper()]
            try:
                return int(g1), col
            except ValueError:
                pass
        return None, None
