import uuid
import json
from dataclasses import dataclass, field
from typing import Optional

from fastapi import FastAPI, Request, Form, Response, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from game import Board, GameState, GameStatus, PlayerColor, BLACK, WHITE
from players.llm_player import LLMPlayer
from duel.orchestrator import DuelOrchestrator
from utils import (
    PROVIDERS, render_board_html, test_model_connection,
    compute_thinking_flags, execute_llm_step, save_current_record,
)
import records

app = FastAPI(title="LLM Gomoku Duel")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

sessions: dict[str, dict] = {}


def _get_session(session_id: Optional[str]) -> Optional[dict]:
    if session_id and session_id in sessions:
        return sessions[session_id]
    return None


def _get_or_create_session_id(request: Request, response: Response) -> str:
    session_id = request.cookies.get("gomoku_session")
    if not session_id or session_id not in sessions:
        session_id = str(uuid.uuid4())
        response.set_cookie(key="gomoku_session", value=session_id, max_age=86400)
    return session_id


def _default_context(request: Request) -> dict:
    return {
        "request": request,
        "game_started": False,
        "game_over": False,
        "auto_play": False,
        "providers": PROVIDERS,
        # P1 defaults
        "p1_role": "先手",
        "p2_role": "后手",
        "p1_role_display": "先手",
        "p2_role_display": "后手",
        "p1_name": "黑棋",
        "p2_name": "白棋",
        "p1_icon": "⚫",
        "p2_icon": "⚪",
        "p1_provider": "deepseek",
        "p2_provider": "mimo",
        "p1_model": "deepseek-v4-pro",
        "p2_model": "mimo-v2.5-pro",
        "p1_api_key": "",
        "p2_api_key": "",
        "p1_status_html": "",
        "p2_status_html": "",
        "p1_last_raw": "",
        "p2_last_raw": "",
        "board_html": render_board_html(Board(15)),
        "records": [],
    }


def _build_context(request: Request, session: dict) -> dict:
    ctx = _default_context(request)
    ctx["game_started"] = True

    orchestrator = session["orchestrator"]
    game_state = orchestrator.game_state
    game_over = game_state.is_game_over

    ctx["auto_play"] = session["auto_play"]
    ctx["game_over"] = game_over

    board = game_state.board
    last_move = game_state.move_history[-1] if game_state.move_history else None
    ctx["board_html"] = render_board_html(board, last_move)

    cfg = session.get("game_config", {})
    p1_cfg = cfg.get("p1", {})
    p2_cfg = cfg.get("p2", {})

    first = session.get("first_player", "player1")
    p1_role_display = {"player1": "先手", "player2": "后手"}.get(first, "先手")
    p2_role_display = "后手" if p1_role_display == "先手" else "先手"

    ctx["p1_role"] = p1_role_display
    ctx["p2_role"] = p2_role_display
    ctx["p1_role_display"] = p1_role_display
    ctx["p2_role_display"] = p2_role_display
    ctx["p1_icon"] = "⚫" if p1_role_display == "先手" else "⚪"
    ctx["p2_icon"] = "⚪" if p1_role_display == "先手" else "⚫"
    ctx["p1_name"] = p1_cfg.get("name", "黑棋")
    ctx["p2_name"] = p2_cfg.get("name", "白棋")
    ctx["p1_provider"] = p1_cfg.get("provider", "deepseek")
    ctx["p2_provider"] = p2_cfg.get("provider", "mimo")
    ctx["p1_model"] = p1_cfg.get("model", "")
    ctx["p2_model"] = p2_cfg.get("model", "")
    ctx["p1_api_key"] = ""
    ctx["p2_api_key"] = ""
    ctx["p1_last_raw"] = session.get("p1_last_raw", "")
    ctx["p2_last_raw"] = session.get("p2_last_raw", "")

    # Side panel status HTML
    p1_thinking = session.get("p1_thinking", False)
    p2_thinking = session.get("p2_thinking", False)

    p1_name = ctx["p1_name"]
    p2_name = ctx["p2_name"]

    if game_over:
        ctx["p1_status_html"] = ""
        ctx["p2_status_html"] = ""
    elif not session["auto_play"]:
        ctx["p1_status_html"] = '<div class="status-paused">⏸ 已暂停</div>'
        ctx["p2_status_html"] = ""
    elif p1_thinking:
        ctx["p1_status_html"] = f'<div class="status-thinking">⟳ {p1_name} 思考中…</div>'
        ctx["p2_status_html"] = f'<div class="status-waiting">⏳ 等待 {p1_name}…</div>'
    elif p2_thinking:
        ctx["p2_status_html"] = f'<div class="status-waiting">⏳ 等待 {p2_name}…</div>'
        ctx["p2_status_html"] = f'<div class="status-thinking">⟳ {p2_name} 思考中…</div>'
    else:
        current_name = game_state.current_player_name
        ctx["p1_status_html"] = f'<div class="status-waiting">⏳ 等待 {current_name}…</div>'
        ctx["p2_status_html"] = f'<div class="status-waiting">⏳ 等待 {current_name}…</div>'

    ctx["records"] = _records_with_content()
    return ctx


def _status_html_for_polling(session: dict, prefix: str) -> str:
    orchestrator = session["orchestrator"]
    game_state = orchestrator.game_state
    cfg = session.get("game_config", {})
    key = "p1" if prefix == "p1" else "p2"
    p_name = cfg.get(key, {}).get("name", f"玩家{'1' if prefix == 'p1' else '2'}")

    if game_state.is_game_over:
        return ""
    if not session["auto_play"]:
        if prefix == "p1":
            return '<div class="status-paused">⏸ 已暂停</div>'
        return ""
    if session.get(f"{prefix}_thinking", False):
        return f'<div class="status-thinking">⟳ {p_name} 思考中…</div>'
    current_name = game_state.current_player_name
    return f'<div class="status-waiting">⏳ 等待 {current_name}…</div>'


def _raw_html_for_polling(session: dict, prefix: str) -> str:
    cfg = session.get("game_config", {})
    key = "p1" if prefix == "p1" else "p2"
    p_name = cfg.get(key, {}).get("name", f"玩家{'1' if prefix == 'p1' else '2'}")
    raw = session.get(f"{prefix}_last_raw", "")
    if raw:
        return f'<details class="panel"><summary>📝 {p_name} 最近输出</summary><div class="panel-body"><div class="raw-code">{raw}</div></div></details>'
    return ""


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, toast: str = ""):
    session_id = request.cookies.get("gomoku_session")
    session = _get_session(session_id)

    if session and session.get("orchestrator"):
        ctx = _build_context(request, session)
    else:
        ctx = _default_context(request)
        if session:
            reload_cfg = session.get("reload_config", {})
            ctx["p1_name"] = reload_cfg.get("p1_name", ctx["p1_name"])
            ctx["p1_provider"] = reload_cfg.get("p1_provider", ctx["p1_provider"])
            ctx["p1_model"] = reload_cfg.get("p1_model", ctx["p1_model"])
            ctx["p2_name"] = reload_cfg.get("p2_name", ctx["p2_name"])
            ctx["p2_provider"] = reload_cfg.get("p2_provider", ctx["p2_provider"])
            ctx["p2_model"] = reload_cfg.get("p2_model", ctx["p2_model"])
            p1_role = reload_cfg.get("p1_role", "先手")
            ctx["p1_role"] = p1_role
            ctx["p2_role"] = "后手" if p1_role == "先手" else "先手"
            ctx["p1_role_display"] = p1_role
            ctx["p2_role_display"] = "后手" if p1_role == "先手" else "先手"
            ctx["p1_icon"] = "⚫" if p1_role == "先手" else "⚪"
            ctx["p2_icon"] = "⚪" if p1_role == "先手" else "⚫"

    ctx["records"] = _records_with_content()
    ctx["toast"] = toast

    response = templates.TemplateResponse(request, "base.html", ctx)
    session_id = _get_or_create_session_id(request, response)
    return response


@app.post("/api/game/start")
async def start_game(request: Request):
    body = await request.json()
    p1_role = body.get("p1_role", "先手")
    p1_name = body.get("p1_name", "黑棋")
    p1_provider = body.get("p1_provider", "")
    p1_model = body.get("p1_model", "")
    p1_api_key = body.get("p1_api_key", "")
    p2_name = body.get("p2_name", "白棋")
    p2_provider = body.get("p2_provider", "")
    p2_model = body.get("p2_model", "")
    p2_api_key = body.get("p2_api_key", "")

    if not p1_api_key:
        return {"success": False, "error": "玩家1: 请填写 API Key"}
    if not p2_api_key:
        return {"success": False, "error": "玩家2: 请填写 API Key"}

    p1_cfg = {"type": "LLM", "name": p1_name, "provider": p1_provider, "model": p1_model, "api_key": p1_api_key}
    p2_cfg = {"type": "LLM", "name": p2_name, "provider": p2_provider, "model": p2_model, "api_key": p2_api_key}

    p1_ok, p1_err = test_model_connection(p1_cfg)
    if not p1_ok:
        return {"success": False, "error": f"玩家1 连接失败 — {p1_err}"}
    p2_ok, p2_err = test_model_connection(p2_cfg)
    if not p2_ok:
        return {"success": False, "error": f"玩家2 连接失败 — {p2_err}"}

    first_player = "player1" if p1_role == "先手" else "player2"

    def create_player(cfg, color):
        return LLMPlayer(
            name=cfg["name"], color=color,
            provider=cfg["provider"], model_name=cfg["model"],
            api_key=cfg["api_key"],
        )

    if first_player == "player1":
        black_player = create_player(p1_cfg, PlayerColor.BLACK)
        white_player = create_player(p2_cfg, PlayerColor.WHITE)
    else:
        black_player = create_player(p2_cfg, PlayerColor.BLACK)
        white_player = create_player(p1_cfg, PlayerColor.WHITE)

    orchestrator = DuelOrchestrator(black_player, white_player)
    session_id = request.cookies.get("gomoku_session")
    if not session_id:
        session_id = str(uuid.uuid4())

    sessions[session_id] = {
        "orchestrator": orchestrator,
        "game_config": {"p1": p1_cfg, "p2": p2_cfg},
        "auto_play": True,
        "game_log": [],
        "first_player": first_player,
        "p1_last_raw": "",
        "p2_last_raw": "",
        "p1_thinking": False,
        "p2_thinking": False,
        "_saved": False,
        "_result_dialog_shown": False,
        "_step_in_progress": False,
        "reload_config": {
            "p1_name": p1_name, "p1_provider": p1_provider, "p1_model": p1_model,
            "p1_role": p1_role,
            "p2_name": p2_name, "p2_provider": p2_provider, "p2_model": p2_model,
        },
    }

    response = JSONResponse({"success": True})
    response.set_cookie(key="gomoku_session", value=session_id, max_age=86400)
    return response


@app.get("/api/game/state")
async def game_state(request: Request):
    session_id = request.cookies.get("gomoku_session")
    session = _get_session(session_id)
    if not session or not session.get("orchestrator"):
        return JSONResponse({"game_started": False})

    orchestrator = session["orchestrator"]
    gs = orchestrator.game_state

    if session["auto_play"] and not gs.is_game_over and not session.get("_step_in_progress"):
        session["_step_in_progress"] = True
        try:
            compute_thinking_flags(session)
            execute_llm_step(session)
            if orchestrator.game_state.is_game_over:
                save_current_record(session)
        finally:
            session["_step_in_progress"] = False

    board = orchestrator.game_state.board
    last_move = orchestrator.game_state.move_history[-1] if orchestrator.game_state.move_history else None
    board_html = render_board_html(board, last_move)

    result = {
        "game_started": True,
        "board_html": board_html,
        "game_over": orchestrator.game_state.is_game_over,
        "auto_play": session["auto_play"],
        "p1_status_html": _status_html_for_polling(session, "p1"),
        "p2_status_html": _status_html_for_polling(session, "p2"),
        "p1_raw_html": _raw_html_for_polling(session, "p1"),
        "p2_raw_html": _raw_html_for_polling(session, "p2"),
    }

    if orchestrator.game_state.is_game_over:
        winner = orchestrator.game_state.get_winner_name()
        status = orchestrator.game_state.status.value
        total_moves = len(orchestrator.game_state.move_history)
        if status == "draw":
            result["result_title"] = "🤝 平局！"
            result["result_body"] = "棋盘已满，不分胜负"
            result["result_meta"] = ""
        elif "illegal" in status:
            loser = orchestrator.game_state.current_player_name
            result["result_title"] = f"🏆 {winner} 获胜！"
            result["result_body"] = f"{loser} 非法走子，对局终止"
            result["result_meta"] = ""
        else:
            result["result_title"] = f"🏆 {winner} 获胜！"
            result["result_body"] = "五子连珠，对局结束"
            result["result_meta"] = ""
        result["result_meta"] = f"总手数: {total_moves}"

    return JSONResponse(result)


@app.post("/api/game/stop")
async def stop_game(request: Request):
    session = _get_session(request.cookies.get("gomoku_session"))
    if session and session.get("orchestrator"):
        session["auto_play"] = False
    return JSONResponse({"success": True})


@app.post("/api/game/continue")
async def continue_game(request: Request):
    session = _get_session(request.cookies.get("gomoku_session"))
    if session and session.get("orchestrator"):
        session["auto_play"] = True
    return JSONResponse({"success": True})


@app.post("/api/game/reset")
async def reset_game(request: Request):
    session_id = request.cookies.get("gomoku_session")
    if session_id and session_id in sessions:
        sessions[session_id] = sessions[session_id].get("reload_config", {}) and {
            "orchestrator": None,
            "reload_config": sessions[session_id].get("reload_config", {}),
        } or {}
    return JSONResponse({"success": True})


@app.post("/api/history/delete")
async def delete_record(request: Request):
    body = await request.json()
    fname = body.get("filename", "")
    if fname:
        records.delete_record(fname)
    return JSONResponse({"success": True})


def _records_with_content():
    result = []
    for fname in records.list_records():
        result.append((fname, records.load_record(fname)))
    return result
