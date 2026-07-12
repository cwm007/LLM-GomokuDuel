import time
from typing import Optional

from game.game_state import GameState, PlayerColor, BLACK, WHITE
from game.board import SYMBOLS
from parser.move_parser import MoveParser
from prompts.templates import GOMOKU_SYSTEM_PROMPT, GOMOKU_FIRST_MOVE, GOMOKU_FOLLOWUP
from .base import Player

NETWORK_EXCEPTIONS = (
    ConnectionError, TimeoutError, OSError,
)

MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]


def _is_network_error(exc: Exception) -> bool:
    name = type(exc).__name__
    chain = [name]
    cause = exc
    while cause := getattr(cause, "__cause__", None):
        chain.append(type(cause).__name__)
    for err_name in chain:
        for kw in ("Connect", "Timeout", "Connection", "Network", "RemoteDisconnected"):
            if kw.lower() in err_name.lower():
                return True
    return isinstance(exc, NETWORK_EXCEPTIONS)


def create_chat_model(provider: str, model_name: str, api_key: str,
                      api_base: str = "", temperature: float = 0.0):
    provider_lower = provider.lower().strip()

    if provider_lower == "openai":
        from langchain_openai import ChatOpenAI
        kwargs = dict(model=model_name, api_key=api_key, temperature=temperature)
        if api_base:
            kwargs["base_url"] = api_base
        return ChatOpenAI(**kwargs)

    if provider_lower == "anthropic":
        from langchain_anthropic import ChatAnthropic
        kwargs = dict(model=model_name, api_key=api_key, temperature=temperature)
        if api_base:
            kwargs["base_url"] = api_base
        return ChatAnthropic(**kwargs)

    if provider_lower == "ollama":
        from langchain_ollama import ChatOllama
        kwargs = dict(model=model_name, temperature=temperature)
        if api_base:
            kwargs["base_url"] = api_base
        return ChatOllama(**kwargs)

    if provider_lower in ("deepseek", "zhipu", "moonshot", "qwen",
                          "openrouter", "together", "fireworks", "siliconflow", "mimo"):
        from langchain_openai import ChatOpenAI
        base_url_map = {
            "deepseek": "https://api.deepseek.com/v1",
            "zhipu": "https://open.bigmodel.cn/api/paas/v4",
            "moonshot": "https://api.moonshot.cn/v1",
            "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "openrouter": "https://openrouter.ai/api/v1",
            "together": "https://api.together.xyz/v1",
            "fireworks": "https://api.fireworks.ai/inference/v1",
            "siliconflow": "https://api.siliconflow.cn/v1",
            "mimo": "https://api.xiaomimimo.com/v1",
        }
        actual_base = api_base or base_url_map.get(provider_lower, "")
        kwargs = dict(model=model_name, api_key=api_key, temperature=temperature)
        if actual_base:
            kwargs["base_url"] = actual_base
        return ChatOpenAI(**kwargs)

    raise ValueError(f"Unsupported provider: {provider}. "
                     f"Supported: openai, anthropic, ollama, deepseek, zhipu, moonshot, "
                     f"qwen, openrouter, together, fireworks, siliconflow, mimo")


class LLMPlayer(Player):
    def __init__(self, name: str, color: PlayerColor, provider: str,
                 model_name: str, api_key: str, api_base: str = "",
                 temperature: float = 0.0):
        super().__init__(name, color)
        self._model = create_chat_model(provider, model_name, api_key, api_base, temperature)
        self._raw_output: Optional[str] = None
        self._think: Optional[str] = None
        self._last_duration: Optional[float] = None
        self._messages: list = []

    @property
    def is_human(self) -> bool:
        return False

    def get_move(self, game_state: GameState) -> Optional[tuple[int, int]]:
        my_symbol = SYMBOLS[BLACK if self.color == PlayerColor.BLACK else WHITE]
        opponent_symbol = "O" if my_symbol == "X" else "X"
        my_color = "Black" if self.color == PlayerColor.BLACK else "White"

        self._raw_output = None
        self._think = None

        if not self._messages:
            board_text = game_state.board.to_text_grid()
            first_prompt = GOMOKU_FIRST_MOVE.format(
                board_grid=board_text,
                symbol=my_symbol,
                color=my_color,
            )
            self._messages = [
                {"role": "system", "content": GOMOKU_SYSTEM_PROMPT},
                {"role": "user", "content": first_prompt},
            ]
        else:
            last_move = game_state.move_history[-1]
            followup = GOMOKU_FOLLOWUP.format(
                opponent_symbol=opponent_symbol,
                row=last_move.row,
                col=last_move.col,
                symbol=my_symbol,
            )
            self._messages.append({"role": "user", "content": followup})

        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                start = time.perf_counter()
                response = self._model.invoke(self._messages)
                self._last_duration = time.perf_counter() - start
                self._raw_output = response.content
                break
            except Exception as e:
                last_error = e
                is_net = _is_network_error(e)
                if not is_net:
                    self._raw_output = f"[模型调用异常] {e}"
                    return None
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAYS[attempt])
                else:
                    self._raw_output = f"[网络连接失败] 当前模型无法成功连接: {e}"
                    return None

        self._messages.append({"role": "assistant", "content": self._raw_output})

        self._think = None
        result = MoveParser.parse(self._raw_output)
        return result

    def get_raw_output(self) -> Optional[str]:
        return self._raw_output

    def get_last_duration(self) -> Optional[float]:
        return self._last_duration

    def get_think(self) -> Optional[str]:
        return self._think

    @staticmethod
    def _extract_tag(text: str, tag: str) -> Optional[str]:
        import re
        pattern = rf"<{tag}>(.*?)</{tag}>"
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        return match.group(1).strip() if match else None

    @staticmethod
    def _format_move_history(game_state: GameState) -> str:
        if not game_state.move_history:
            return "none"

        lines = []
        for move in game_state.move_history:
            symbol = SYMBOLS[BLACK if move.player_color == PlayerColor.BLACK else WHITE]
            lines.append(f"{move.move_number}. {symbol} → ({move.row},{move.col})")

        return "\n".join(lines)
