import os
from datetime import datetime

RECORDS_DIR = os.path.join(os.path.dirname(__file__), "records")


def _ensure_dir():
    os.makedirs(RECORDS_DIR, exist_ok=True)


def save_record(game_state, game_log: list, p1_config: dict, p2_config: dict, first_player: str):
    _ensure_dir()

    p1_name = p1_config.get("name", "黑棋")
    p2_name = p2_config.get("name", "白棋")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{p1_name}-{p2_name}-{ts}.txt"
    filepath = os.path.join(RECORDS_DIR, filename)

    winner = game_state.get_winner_name()
    status = game_state.status.value

    lines = []
    lines.append("=" * 50)
    lines.append("LLM 五子棋对战记录")
    lines.append("=" * 50)
    lines.append(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    p1_model = f"{p1_config.get('provider','')}/{p1_config.get('model','')}".strip("/")
    p2_model = f"{p2_config.get('provider','')}/{p2_config.get('model','')}".strip("/")
    p1_info = f"（{p1_model}）" if p1_model else ""
    p2_info = f"（{p2_model}）" if p2_model else ""

    if first_player == "player1":
        black_label = f"⚫ 黑棋(先): {p1_name}{p1_info}"
        white_label = f"⚪ 白棋(后): {p2_name}{p2_info}"
    else:
        black_label = f"⚫ 黑棋(先): {p2_name}{p2_info}"
        white_label = f"⚪ 白棋(后): {p1_name}{p1_info}"
    lines.append(black_label)
    lines.append(white_label)
    lines.append("")

    if "illegal" in status:
        lines.append(f"结果: {winner} 获胜（对手非法走子）")
    elif status == "draw":
        lines.append("结果: 平局")
    else:
        lines.append(f"结果: {winner} 获胜")
    lines.append(f"总手数: {len(game_state.move_history)}")
    lines.append("")

    lines.append("-" * 50)
    lines.append("走子记录")
    lines.append("-" * 50)
    for entry in game_log:
        sym = entry.get("symbol", "?")
        player = entry.get("player", "?")
        row = entry.get("row", "?")
        col = entry.get("col", "?")
        raw = entry.get("raw", "") or ""
        raw_short = raw.replace("\n", " ").strip()
        lines.append(f"第{entry['move']:3d}手 {sym} {player}: ({row},{col})")
        if raw_short:
            lines.append(f"         LLM输出: {raw_short}")
        if entry.get("duration") is not None:
            lines.append(f"         耗时: {entry['duration']:.2f}s")
        if entry.get("error"):
            lines.append(f"         错误: {entry['error']}")
    lines.append("")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return filename


def list_records() -> list:
    _ensure_dir()
    files = [f for f in os.listdir(RECORDS_DIR) if f.endswith(".txt")]
    files.sort(reverse=True)
    return files


def load_record(filename: str) -> str:
    filepath = os.path.join(RECORDS_DIR, filename)
    if not os.path.exists(filepath):
        return ""
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def delete_record(filename: str) -> bool:
    filepath = os.path.join(RECORDS_DIR, filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        return True
    return False
