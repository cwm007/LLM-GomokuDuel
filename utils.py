import time

from game import Board, GameState, GameStatus, PlayerColor, BLACK, WHITE
from players.llm_player import LLMPlayer, create_chat_model
from duel.orchestrator import DuelOrchestrator
import records

PROVIDERS = [
    "openai", "anthropic", "ollama", "deepseek", "zhipu",
    "moonshot", "qwen", "openrouter", "together",
    "fireworks", "siliconflow", "mimo",
]

STAR_POINTS = {(3, 3), (3, 7), (3, 11), (7, 3), (7, 7), (7, 11), (11, 3), (11, 7), (11, 11)}


def render_board_html(board: Board, last_move=None) -> str:
    size = board.size
    html = '<table class="gomoku-table">'

    html += '<tr><td class="gomoku-coord"></td>'
    for c in range(size):
        html += f'<td class="gomoku-coord">{c}</td>'
    html += '</tr>'

    for r in range(size):
        html += '<tr>'
        html += f'<td class="gomoku-coord">{r}</td>'
        for c in range(size):
            cell = board.grid[r][c]
            extra_class = ""
            if last_move and last_move.row == r and last_move.col == c:
                extra_class = " last-move"

            if cell == BLACK:
                stone = '<span class="stone-black"></span>'
            elif cell == WHITE:
                stone = '<span class="stone-white"></span>'
            elif (r, c) in STAR_POINTS:
                stone = '<span class="star-dot"></span>'
            else:
                stone = ""

            html += f'<td class="gomoku-cell{extra_class}">{stone}</td>'
        html += '</tr>'

    html += '</table>'
    return html


def test_model_connection(cfg: dict) -> tuple[bool, str]:
    try:
        model = create_chat_model(
            cfg["provider"], cfg["model"], cfg.get("api_key", ""),
        )
        model.invoke("hi")
        return True, ""
    except Exception as e:
        msg = str(e)
        if len(msg) > 300:
            msg = msg[:300] + "..."
        return False, msg


def compute_thinking_flags(session):
    orchestrator = session["orchestrator"]
    game_state = orchestrator.game_state
    if game_state.is_game_over or not session["auto_play"]:
        session["p1_thinking"] = False
        session["p2_thinking"] = False
        return

    current_player = orchestrator.black_player if game_state.current_turn == PlayerColor.BLACK else orchestrator.white_player
    is_black = current_player.color == PlayerColor.BLACK
    first = session["first_player"]
    if is_black:
        side_key = "p1" if first == "player1" else "p2"
    else:
        side_key = "p2" if first == "player1" else "p1"
    session["p1_thinking"] = (side_key == "p1")
    session["p2_thinking"] = (side_key == "p2")


def execute_llm_step(session):
    orchestrator = session["orchestrator"]
    game_state = orchestrator.game_state
    if game_state.is_game_over:
        return

    current_player = orchestrator.black_player if game_state.current_turn == PlayerColor.BLACK else orchestrator.white_player
    try:
        success = orchestrator.step()
    except Exception as exc:
        raw = current_player.get_raw_output() or str(exc)
        duration = current_player.get_last_duration()
        try:
            orchestrator.game_state.forfeit(f"模型调用异常: {exc}")
        except Exception:
            pass
        success = False
    else:
        raw = current_player.get_raw_output()
        duration = current_player.get_last_duration()

    is_black = current_player.color == PlayerColor.BLACK
    first = session["first_player"]
    if is_black:
        side_key = "p1" if first == "player1" else "p2"
    else:
        side_key = "p2" if first == "player1" else "p1"
    session[f"{side_key}_last_raw"] = raw
    session[f"{side_key}_thinking"] = False

    if success:
        last = game_state.move_history[-1]
        symbol = "⚫" if last.player_color == PlayerColor.BLACK else "⚪"
        session["game_log"].append({
            "move": last.move_number,
            "player": current_player.name,
            "symbol": symbol,
            "row": last.row,
            "col": last.col,
            "raw": raw,
            "think": current_player.get_think(),
            "duration": duration,
        })
    else:
        symbol = "⚫" if game_state.current_turn == PlayerColor.BLACK else "⚪"
        session["game_log"].append({
            "move": len(game_state.move_history) + 1,
            "player": current_player.name,
            "symbol": symbol,
            "row": "?",
            "col": "?",
            "raw": raw,
            "think": current_player.get_think() or "",
            "error": game_state.error_message or "",
            "duration": duration,
        })


def save_current_record(session):
    if session.get("_saved"):
        return
    cfg = session.get("game_config", {})
    orchestrator = session["orchestrator"]
    fname = records.save_record(
        orchestrator.game_state, session["game_log"],
        cfg.get("p1", {}), cfg.get("p2", {}),
        session.get("first_player", "player1"),
    )
    session["_saved"] = True
    return fname
