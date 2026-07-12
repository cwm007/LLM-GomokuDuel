import streamlit as st
import time

from game import Board, GameState, GameStatus, PlayerColor, BLACK, WHITE
from players.llm_player import LLMPlayer
from duel.orchestrator import DuelOrchestrator
import records

st.set_page_config(
    page_title="LLM 五子棋对战",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
.stApp { background-color: #f5f5f5; }
.main .block-container { padding: 0.5rem 2rem; max-width: 1400px; }
h1 { text-align: center; color: #333 !important; font-size: 1.8rem !important; margin-bottom: 0 !important; }
.stExpander { border: 1px solid #e0e0e0 !important; border-radius: 14px !important; background: #fff !important; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
.stExpander > div:first-child { background: #fafafa !important; border-radius: 14px 14px 0 0 !important; padding: 10px 16px !important; }
.stExpander > div:first-child p { font-size: 15px !important; font-weight: 600 !important; color: #444 !important; }
.stExpander > div:first-child svg { color: #999 !important; }
.stTextInput > div > div > input {
    background: #f5f5f5 !important; border: 1px solid #ddd !important;
    border-radius: 8px !important; color: #333 !important; padding: 6px 10px !important; font-size: 13px !important;
}
.stSelectbox > div > div { background: #f5f5f5 !important; border: 1px solid #ddd !important; border-radius: 8px !important; }
.stSelectbox > div > div > div { color: #333 !important; font-size: 13px !important; }
.stSelectbox label, .stTextInput label { color: #666 !important; font-size: 12px !important; font-weight: 500 !important; margin-bottom: 2px !important; }
.stButton button {
    background: linear-gradient(135deg, #e2e8f0 0%, #cbd5e1 100%) !important; color: #333 !important;
    border: none !important; border-radius: 10px !important; padding: 10px 28px !important;
    font-weight: 600 !important; font-size: 14px !important; transition: all 0.2s !important;
}
.stButton button:hover { transform: translateY(-1px); box-shadow: 0 4px 15px rgba(0,0,0,0.1) !important; }

.board-container { display: flex; justify-content: center; align-items: center; padding: 8px 0; }
.gomoku-table { border-collapse: collapse; background-color: #dcb468; box-shadow: 0 4px 20px rgba(0,0,0,0.12); border: 3px solid #8b6914; border-radius: 4px; }
.gomoku-cell {
    width: 40px; height: 40px; text-align: center; vertical-align: middle;
    border: 1px solid #a08040; padding: 0; position: relative;
}
.gomoku-coord {
    width: 40px; height: 40px; text-align: center; vertical-align: middle;
    border: none; padding: 0; font-size: 10px; color: #7a6840; font-weight: 500;
}
.stone-black {
    display: inline-block; width: 34px; height: 34px; border-radius: 50%;
    background: radial-gradient(circle at 35% 35%, #555, #111);
    box-shadow: 2px 2px 4px rgba(0,0,0,0.5), inset -1px -1px 2px rgba(0,0,0,0.4);
    position: relative; z-index: 2;
}
.stone-white {
    display: inline-block; width: 34px; height: 34px; border-radius: 50%;
    background: radial-gradient(circle at 35% 35%, #fff, #ccc);
    box-shadow: 2px 2px 4px rgba(0,0,0,0.25), inset -1px -1px 2px rgba(0,0,0,0.1);
    position: relative; z-index: 2;
}
.last-move { outline: 2px solid #ff4757; outline-offset: -2px; border-radius: 4px; }
.star-dot {
    display: inline-block; width: 9px; height: 9px;
    background-color: #6b5520; border-radius: 50%;
    position: relative; z-index: 1; opacity: 0.7;
}
.status-bar {
    text-align: center; padding: 12px; font-size: 17px; font-weight: 600;
    border-radius: 10px; margin: 8px 0;
    background: #fff; color: #444;
    border: 1px solid #e0e0e0; box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.win-bar {
    text-align: center; padding: 18px; font-size: 22px; font-weight: 700;
    border-radius: 12px; margin: 8px 0;
    background: linear-gradient(135deg, rgba(233,69,96,0.08), rgba(194,49,82,0.05));
    color: #e94560; border: 1px solid rgba(233,69,96,0.2);
}
p, li, span { color: #555; }
.stSpinner > div { color: #e94560 !important; }
</style>
""", unsafe_allow_html=True)

PROVIDERS = [
    "openai", "anthropic", "ollama", "deepseek", "zhipu",
    "moonshot", "qwen", "openrouter", "together",
    "fireworks", "siliconflow", "mimo",
]

STAR_POINTS = {(3, 3), (3, 7), (3, 11), (7, 3), (7, 7), (7, 11), (11, 3), (11, 7), (11, 11)}


def init_session_state():
    defaults = {
        "orchestrator": None,
        "game_config": None,
        "auto_play": False,
        "game_started": False,
        "game_log": [],
        "first_player": "player1",
        "p1_role": "先手",
        "p2_role": "后手",
        "_p1_role_prev": "先手",
        "_saved": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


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


def _render_player_form(prefix: str, default_name: str, default_provider: str,
                        default_model: str) -> dict:
    name = st.text_input("名称", default_name, key=f"{prefix}_name")
    provider = st.selectbox("供应商", PROVIDERS, key=f"{prefix}_provider",
                            index=PROVIDERS.index(default_provider) if default_provider in PROVIDERS else 0)
    model = st.text_input("模型名称", default_model, key=f"{prefix}_model")
    api_key = st.text_input("API Key", type="password", key=f"{prefix}_api_key")
    return {"type": "LLM", "name": name, "provider": provider, "model": model, "api_key": api_key}


def render_status_bar(game_state: GameState):
    if game_state.is_game_over:
        if st.session_state.get("_result_dialog_shown", False):
            reset_game()
            st.rerun()
        st.session_state._result_dialog_shown = True
        _show_result_dialog(
            game_state.get_winner_name(),
            game_state.status.value,
            len(game_state.move_history),
            game_state.current_player_name if "illegal" in game_state.status.value else "",
        )


def start_game(p1_config: dict, p2_config: dict, first_player: str):
    def create_player(cfg: dict, color: PlayerColor):
        return LLMPlayer(
            name=cfg["name"], color=color,
            provider=cfg["provider"], model_name=cfg["model"],
            api_key=cfg["api_key"],
        )

    if first_player == "player1":
        black_player = create_player(p1_config, PlayerColor.BLACK)
        white_player = create_player(p2_config, PlayerColor.WHITE)
    else:
        black_player = create_player(p2_config, PlayerColor.BLACK)
        white_player = create_player(p1_config, PlayerColor.WHITE)

    orchestrator = DuelOrchestrator(black_player, white_player)
    st.session_state.orchestrator = orchestrator
    st.session_state.game_config = {"p1": p1_config, "p2": p2_config}
    st.session_state.first_player = first_player
    st.session_state.game_started = True
    st.session_state.auto_play = True
    st.session_state.game_log = []


def reset_game():
    st.session_state.orchestrator = None
    st.session_state.game_config = None
    st.session_state.game_started = False
    st.session_state.auto_play = False
    st.session_state.game_log = []
    st.session_state._saved = False
    st.session_state._result_dialog_shown = False
    st.session_state.p1_last_raw = ""
    st.session_state.p2_last_raw = ""
    st.session_state.p1_thinking = False
    st.session_state.p2_thinking = False


def execute_llm_step():
    orchestrator = st.session_state.orchestrator
    game_state = orchestrator.game_state
    if game_state.is_game_over:
        return

    current_player = orchestrator.black_player if game_state.current_turn == PlayerColor.BLACK else orchestrator.white_player
    try:
        success = orchestrator.step()
    except Exception as exc:
        raw = current_player.get_raw_output() or str(exc)
        try:
            orchestrator.game_state.forfeit(f"模型调用异常: {exc}")
        except Exception:
            pass
        success = False
    else:
        raw = current_player.get_raw_output()

    is_black = current_player.color == PlayerColor.BLACK
    first = st.session_state.get("first_player", "player1")
    if is_black:
        side_key = "p1" if first == "player1" else "p2"
    else:
        side_key = "p2" if first == "player1" else "p1"
    st.session_state[f"{side_key}_last_raw"] = raw

    if success:
        last = game_state.move_history[-1]
        symbol = "⚫" if last.player_color == PlayerColor.BLACK else "⚪"
        st.session_state.game_log.append({
            "move": last.move_number,
            "player": current_player.name,
            "symbol": symbol,
            "row": last.row,
            "col": last.col,
            "raw": raw,
            "think": current_player.get_think(),
        })
    else:
        symbol = "⚫" if game_state.current_turn == PlayerColor.BLACK else "⚪"
        st.session_state.game_log.append({
            "move": len(game_state.move_history) + 1,
            "player": current_player.name,
            "symbol": symbol,
            "row": "?",
            "col": "?",
            "raw": raw,
            "think": current_player.get_think() or "",
            "error": game_state.error_message or "",
        })


def render_game_info(game_state: GameState):
    c1, c2 = st.columns(2)
    c1.metric("总手数", len(game_state.move_history))
    c2.metric("棋盘状态", game_state.status.value)

    st.markdown("---")
    st.markdown("**走子历史**")

    if st.session_state.game_log:
        log_data = []
        for entry in reversed(st.session_state.game_log[-20:]):
            pos = f"({entry['row']},{entry['col']})" if entry['row'] != "?" else "?"
            status = "❌" if entry.get("error") else "✅"
            log_data.append({"#": entry["move"], "玩家": f"{entry['symbol']} {entry['player']}", "位置": pos, "": status})
        st.dataframe(log_data, use_container_width=True, hide_index=True)
    else:
        st.caption("暂无走子记录")


def main():
    init_session_state()

    st.title("LLM 五子棋对战")

    tab1, tab2 = st.tabs(["对战", "历史记录"])

    with tab1:
        _render_battle_tab()

    with tab2:
        _render_history_tab()


def _render_battle_tab():
    game_started = st.session_state.game_started

    # ── Step 1: Compute thinking flags ──
    if game_started:
        orchestrator = st.session_state.orchestrator
        game_state = orchestrator.game_state
        if not game_state.is_game_over and st.session_state.auto_play:
            current_player = orchestrator.black_player if game_state.current_turn == PlayerColor.BLACK else orchestrator.white_player
            is_black = current_player.color == PlayerColor.BLACK
            first = st.session_state.first_player
            if is_black:
                side_key = "p1" if first == "player1" else "p2"
            else:
                side_key = "p2" if first == "player1" else "p1"
            st.session_state.p1_thinking = (side_key == "p1")
            st.session_state.p2_thinking = (side_key == "p2")
    else:
        orchestrator = None
        game_state = None
        st.session_state.p1_thinking = False
        st.session_state.p2_thinking = False

    # ── Step 2: Prepare board data (current state, before LLM step) ──
    if game_started:
        board = game_state.board
        last_move = game_state.move_history[-1] if game_state.move_history else None
    else:
        board = Board(15)
        last_move = None

    # ── Step 3: Render columns, side panels, and board ──
    col_left, col_center, col_right = st.columns([1, 3.5, 1])

    with col_left:
        _render_side_panel("p1", game_started, game_state)
        if game_started and game_state and not game_state.is_game_over:
            if st.button("终止", key="btn_stop"):
                st.session_state.auto_play = False
                st.rerun()
            if not st.session_state.auto_play:
                if st.button("继续对战", key="btn_continue"):
                    st.session_state.auto_play = True
                    st.rerun()

    p1_role = st.session_state.p1_role
    if p1_role != st.session_state._p1_role_prev:
        st.session_state.p2_role = "后手" if p1_role == "先手" else "先手"
        st.session_state._p1_role_prev = p1_role

    with col_center:
        if not game_started:
            _, c_b1, c_b2, _ = st.columns([1.5, 1, 1, 1.5])
            with c_b1:
                if st.button("开始对战", use_container_width=True, key="btn_start"):
                    p1cfg = _build_config_from_session("p1")
                    p2cfg = _build_config_from_session("p2")
                    if not p1cfg.get("api_key"):
                        st.toast("玩家1: 请填写 API Key")
                    elif not p2cfg.get("api_key"):
                        st.toast("玩家2: 请填写 API Key")
                    else:
                        with st.spinner("正在测试模型连接..."):
                            p1_ok, p1_err = test_model_connection(p1cfg)
                            if not p1_ok:
                                st.toast(f"玩家1 连接失败 — {p1_err}")
                            p2_ok, p2_err = test_model_connection(p2cfg)
                            if not p2_ok:
                                st.toast(f"玩家2 连接失败 — {p2_err}")
                        if p1_ok and p2_ok:
                            start_game(p1cfg, p2cfg, st.session_state.first_player)
                            st.rerun()
            with c_b2:
                if st.button("重置", use_container_width=True, key="btn_reset"):
                    reset_game()
                    st.rerun()
        st.markdown(
            '<div class="board-container">' + render_board_html(board, last_move) + '</div>',
            unsafe_allow_html=True,
        )

    with col_right:
        _render_side_panel("p2", game_started, game_state)

    _sync_roles()

    if not game_started:
        return

    render_status_bar(game_state)

    if game_state.is_game_over:
        return

    if st.session_state.auto_play:
        execute_llm_step()

        if orchestrator.game_state.is_game_over:
            _fire_result_toast(orchestrator.game_state)
            _save_current_record(orchestrator.game_state)
            render_status_bar(orchestrator.game_state)
            return

        st.rerun()


def _fire_result_toast(game_state: GameState):
    winner = game_state.get_winner_name()
    if game_state.status == GameStatus.DRAW:
        st.toast("平局！棋盘已满", icon="🤝")
    elif "illegal" in game_state.status.value:
        loser = game_state.current_player_name
        st.toast(f"{winner} 获胜！\n{loser} 非法走子", icon="🏆")
    else:
        st.toast(f"{winner} 获胜！", icon="🏆")


@st.dialog("对局结束", on_dismiss="rerun")
def _show_result_dialog(winner: str, status: str, total_moves: int, illegal_loser: str):
    if status == "draw":
        st.markdown("### 🤝 平局！")
        st.caption("棋盘已满，不分胜负")
    elif "illegal" in status:
        st.caption(f"{illegal_loser} 非法走子，对局终止")
        st.markdown(f"### 🏆 {winner} 获胜！")
    else:
        st.markdown(f"### 🏆 {winner} 获胜！")
        st.caption("五子连珠，对局结束")
    st.metric("总手数", total_moves)


def _save_current_record(game_state: GameState):
    if st.session_state.get("_saved"):
        return
    cfg = st.session_state.get("game_config", {})
    fname = records.save_record(
        game_state, st.session_state.game_log,
        cfg.get("p1", {}), cfg.get("p2", {}),
        st.session_state.get("first_player", "player1"),
    )
    st.session_state._saved = True


def _render_history_tab():
    files = records.list_records()
    if not files:
        st.info("暂无历史对局记录")
        return

    st.caption(f"共 {len(files)} 条记录")

    for fname in files:
        with st.expander(fname):
            content = records.load_record(fname)
            st.code(content, language="text")
            if st.button("删除此记录", key=f"del_{fname}"):
                records.delete_record(fname)
                st.rerun()


def _render_side_panel(prefix: str, game_started: bool, game_state: GameState = None):
    """Render a side panel with role selector and player config."""
    is_p1 = (prefix == "p1")
    role_key = "p1_role" if is_p1 else "p2_role"

    role = st.radio(
        "角色", ["先手", "后手"], key=role_key,
        horizontal=True, label_visibility="collapsed",
        disabled=game_started or not is_p1,
    )

    icon = "⚫" if role == "先手" else "⚪"

    if game_started and st.session_state.get("game_config"):
        cfg = st.session_state.game_config[prefix if is_p1 else "p2"]
        name = cfg.get("name", f"玩家{'1' if is_p1 else '2'}")
    else:
        name = st.session_state.get(f"{prefix}_name", f"玩家{'1' if is_p1 else '2'}")

    label = f"{icon} {name}（{role}）"
    with st.expander(label, expanded=True):
        default_provider = "deepseek" if is_p1 else "mimo"
        default_model = "deepseek-v4-pro" if is_p1 else "mimo-v2.5-pro"
        default_name = "黑棋" if is_p1 else "白棋"
        config = _render_player_form(prefix, default_name, default_provider, default_model)

    if game_started and game_state and not game_state.is_game_over:
        if not st.session_state.auto_play:
            if prefix == "p1":
                st.caption("⏸ 已暂停")
        elif st.session_state.get(f"{prefix}_thinking", False):
            st.info(f"⟳ {name} 思考中…")
        else:
            st.caption(f"⏳ 等待 {game_state.current_player_name}…")

    if game_started:
        raw_key = f"{prefix}_last_raw"
        raw_text = st.session_state.get(raw_key, "")
        if raw_text:
            with st.expander(f"📝 {name} 最近输出", expanded=False):
                st.code(raw_text, language="text", wrap_lines=True)

    return config


def _sync_roles():
    st.session_state.first_player = "player1" if st.session_state.p1_role == "先手" else "player2"


def test_model_connection(cfg: dict) -> tuple[bool, str]:
    from players.llm_player import create_chat_model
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


def _build_config_from_session(prefix: str) -> dict:
    name = st.session_state.get(f"{prefix}_name", "")
    provider = st.session_state.get(f"{prefix}_provider", "openai")
    model = st.session_state.get(f"{prefix}_model", "")
    api_key = st.session_state.get(f"{prefix}_api_key", "")
    return {"type": "LLM", "name": name, "provider": provider, "model": model, "api_key": api_key}


if __name__ == "__main__":
    main()
