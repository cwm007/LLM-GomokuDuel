import argparse
import os
import time

from game import Board, GameState, GameStatus, PlayerColor
from players.llm_player import LLMPlayer
from duel.orchestrator import DuelOrchestrator


def parse_args():
    parser = argparse.ArgumentParser(description="LLM 五子棋对战 - 命令行模式")

    parser.add_argument("--p1-provider", default=os.getenv("P1_PROVIDER", "openai"), help="玩家1供应商")
    parser.add_argument("--p1-model", default=os.getenv("P1_MODEL", "gpt-4o"), help="玩家1模型名")
    parser.add_argument("--p1-name", default=os.getenv("P1_NAME", "黑棋"), help="玩家1名称")
    parser.add_argument("--p1-key", default=os.getenv("P1_API_KEY", ""), help="玩家1 API Key")
    parser.add_argument("--p1-base", default=os.getenv("P1_API_BASE", ""), help="玩家1 API Base")

    parser.add_argument("--p2-provider", default=os.getenv("P2_PROVIDER", "anthropic"), help="玩家2供应商")
    parser.add_argument("--p2-model", default=os.getenv("P2_MODEL", "claude-3-5-sonnet-latest"), help="玩家2模型名")
    parser.add_argument("--p2-name", default=os.getenv("P2_NAME", "白棋"), help="玩家2名称")
    parser.add_argument("--p2-key", default=os.getenv("P2_API_KEY", ""), help="玩家2 API Key")
    parser.add_argument("--p2-base", default=os.getenv("P2_API_BASE", ""), help="玩家2 API Base")

    parser.add_argument("--step-delay", type=float, default=1.0, help="每步间隔秒数 (0=无延迟)")
    parser.add_argument("--board-size", type=int, default=15, help="棋盘大小")

    return parser.parse_args()


def main():
    args = parse_args()

    black = LLMPlayer(
        name=args.p1_name,
        color=PlayerColor.BLACK,
        provider=args.p1_provider,
        model_name=args.p1_model,
        api_key=args.p1_key,
        api_base=args.p1_base,
    )
    white = LLMPlayer(
        name=args.p2_name,
        color=PlayerColor.WHITE,
        provider=args.p2_provider,
        model_name=args.p2_model,
        api_key=args.p2_key,
        api_base=args.p2_base,
    )

    print(f"⚫ 黑棋 (先手): {black.name} ({args.p1_provider}:{args.p1_model})")
    print(f"⚪ 白棋 (后手): {white.name} ({args.p2_provider}:{args.p2_model})")
    print(f"棋盘: {args.board_size}×{args.board_size}")
    print("-" * 60)

    orchestrator = DuelOrchestrator(black, white, board_size=args.board_size)

    for game_state, current_player in orchestrator.run_step_by_step():
        if game_state.is_game_over:
            break

        print(f"\n第 {game_state.move_number} 手: {current_player.name}")
        print(game_state.board.to_text_grid())

    print("\n" + "=" * 60)
    final = orchestrator.game_state
    print(final.board.to_text_grid())
    print()

    if final.status == GameStatus.DRAW:
        print("🤝 平局！")
    else:
        winner = final.get_winner_name()
        loser = final.white_player_name if winner == final.black_player_name else final.black_player_name
        if "illegal" in final.status.value:
            print(f"🏆 {winner} 获胜！({loser} 非法走子)")
            print(f"原因: {final.error_message}")
        else:
            print(f"🏆 {winner} 获胜！")

    print(f"\n总手数: {len(final.move_history)}")
    print("走子记录:")
    for move in final.move_history:
        symbol = "⚫" if move.player_color == PlayerColor.BLACK else "⚪"
        name = final.black_player_name if move.player_color == PlayerColor.BLACK else final.white_player_name
        print(f"  {move.move_number:3d}. {symbol} {name}: ({move.row},{move.col})")
        if move.llm_think:
            print(f"       💭 {move.llm_think[:100]}{'...' if len(move.llm_think) > 100 else ''}")


if __name__ == "__main__":
    main()
