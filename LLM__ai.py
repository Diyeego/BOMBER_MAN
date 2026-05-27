"""
DeepSeek LLM agent for the Bomberman project.

Usage:
    set DEEPSEEK_API_KEY=your_key
    agent = DeepSeekAgent(player=PLAYER2)
    action = agent.manipulate(maps)

The public interface matches the other AI classes:
    - manipulate(maps) -> int in [1, 6]
    - get_stats() -> dict
"""

import json
import os
import random
import re
import time
from typing import List, Optional

from constants import *
from maps import Maps

try:
    import requests

    _HAS_REQUESTS = True
except ImportError:
    import urllib.error
    import urllib.request

    _HAS_REQUESTS = False


class DeepSeekAgent:
    """LLM opponent backed by the DeepSeek chat-completions API."""

    DEFAULT_ENDPOINT = "https://api.deepseek.com/chat/completions"

    def __init__(
        self,
        player: int,
        api_key: Optional[str] = None,
        model: str = "deepseek-chat",
        endpoint: Optional[str] = None,
        temperature: float = 0.0,
        view_radius: Optional[int] = 3,
        max_retries: int = 2,
        timeout: float = 15.0,
        fallback_policy: str = "baseline",
        verbose: bool = False,
    ):
        self.player = player
        self.opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        self.api_key = api_key or os.environ.get("DEEPSEEK_API_KEY") or self._read_local_key()
        self.model = model
        self.endpoint = endpoint or self.DEFAULT_ENDPOINT
        self.temperature = temperature
        self.view_radius = view_radius
        self.max_retries = max(0, max_retries)
        self.timeout = timeout
        self.fallback_policy = fallback_policy
        self.verbose = verbose
        self.name = f"DeepSeekAI-{model}"

        if not self.api_key:
            raise ValueError(
                "DeepSeek API key is required. Set DEEPSEEK_API_KEY, "
                "pass api_key, or put it in deepseek_key.txt."
            )

        self._action_regex = re.compile(r"\b([1-6])\b")
        self.reset_stats()

    @staticmethod
    def _read_local_key() -> Optional[str]:
        key_path = "deepseek_key.txt"
        if not os.path.exists(key_path):
            return None
        with open(key_path, "r", encoding="utf-8") as file:
            key = file.read().strip()
        return key or None

    def reset_stats(self):
        self.total_calls = 0
        self.api_successful_calls = 0
        self.api_failed_calls = 0
        self.parse_failed_calls = 0
        self.illegal_action_calls = 0
        self.fallback_calls = 0
        self.total_tokens = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_time = 0.0
        self.action_history = []
        self.raw_response_history = []

    def manipulate(self, maps: Maps) -> int:
        start = time.perf_counter()
        self.total_calls += 1

        prompt = self._build_prompt(maps)
        raw_action = self._call_deepseek(prompt)

        action = raw_action
        if action is None:
            self.parse_failed_calls += 1
            action = self._fallback_decision(maps)
            self.fallback_calls += 1
        elif not self._validate_action(maps, action):
            self.illegal_action_calls += 1
            action = self._fallback_decision(maps)
            self.fallback_calls += 1

        elapsed = time.perf_counter() - start
        self.total_time += elapsed
        self.action_history.append(
            {
                "action": action,
                "raw_action": raw_action,
                "elapsed": elapsed,
                "used_fallback": action != raw_action,
            }
        )

        if self.verbose:
            print(
                f"[{self.name}] raw={raw_action}, final={action}, "
                f"time={elapsed:.2f}s"
            )

        return action

    def _build_prompt(self, maps: Maps) -> str:
        player_pos = maps.find_fairy(self.player)
        opponent_pos = maps.find_fairy(self.opponent)
        legal_actions = self._get_legal_actions(maps)

        if self.view_radius is None or not player_pos:
            min_r, max_r = 0, maps.size - 1
            min_c, max_c = 0, maps.size - 1
        else:
            r, c = player_pos
            radius = self.view_radius
            min_r = max(0, r - radius)
            max_r = min(maps.size - 1, r + radius)
            min_c = max(0, c - radius)
            max_c = min(maps.size - 1, c + radius)

        grid_lines = []
        for i in range(min_r, max_r + 1):
            cells = []
            for j in range(min_c, max_c + 1):
                cells.append(self._cell_symbol(maps, i, j))
            grid_lines.append(" ".join(cells))

        bombs = [
            f"({x},{y}) timer={timer}"
            for (x, y), timer in sorted(maps.bomb_timers.items())
        ]
        monsters = []
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    monsters.append(f"({i},{j})")

        return f"""You are controlling a Bomberman agent. Return exactly one action number.

Rules:
- Board size: {maps.size}x{maps.size}
- Bomb blast range: {BOMB_RANGE}, cross-shaped, blocked by iron walls and wood boxes.
- Bomb timer: {BOMB_TIME} turns.
- Monsters are lethal on contact and should be avoided.
- Legal actions this turn: {legal_actions}

Action numbers:
1 = move up
2 = move down
3 = move left
4 = move right
5 = place bomb
6 = stay

Current state:
- You are player: {self.player}
- Your position: {player_pos}
- Opponent position: {opponent_pos}
- Turn: {maps.turns}
- Bombs: {', '.join(bombs) if bombs else 'none'}
- Monsters: {', '.join(monsters) if monsters else 'none'}

Local view rows {min_r}-{max_r}, cols {min_c}-{max_c}:
Legend: A=you, E=opponent, B=bomb, M=monster, W=wood, I=iron, .=empty
{chr(10).join(grid_lines)}

Choose one legal action. Output only a single digit from 1 to 6."""

    def _cell_symbol(self, maps: Maps, row: int, col: int) -> str:
        items = maps.cell_items(maps.maps[row][col])
        if self.player in items:
            return "A"
        if self.opponent in items:
            return "E"
        if BOMB in items:
            return "B"
        if MONSTER in items:
            return "M"
        if WOOD in items:
            return "W"
        if IRON in items:
            return "I"
        return "."

    def _call_deepseek(self, prompt: str) -> Optional[int]:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a deterministic game AI. "
                        "Return only one digit: 1, 2, 3, 4, 5, or 6."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": 8,
            "stream": False,
        }

        for attempt in range(self.max_retries + 1):
            try:
                result = self._post_json(headers, payload)
                content = (
                    result.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                self.raw_response_history.append(content)
                self.api_successful_calls += 1
                self._record_usage(result.get("usage", {}))
                action = self._parse_action(content)
                if action is not None:
                    return action
                return None
            except Exception as exc:
                if self.verbose:
                    print(
                        f"[{self.name}] API call failed "
                        f"({attempt + 1}/{self.max_retries + 1}): {exc}"
                    )
                if attempt < self.max_retries:
                    time.sleep(1)

        self.api_failed_calls += 1
        return None

    def _post_json(self, headers: dict, payload: dict) -> dict:
        if _HAS_REQUESTS:
            response = requests.post(
                self.endpoint,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()

        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=data,
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _record_usage(self, usage: dict):
        self.total_tokens += usage.get("total_tokens", 0) or 0
        self.prompt_tokens += usage.get("prompt_tokens", 0) or 0
        self.completion_tokens += usage.get("completion_tokens", 0) or 0

    def _parse_action(self, text: str) -> Optional[int]:
        if not text:
            return None
        match = self._action_regex.search(text)
        if match:
            return int(match.group(1))

        normalized = text.strip().lower()
        keyword_actions = {
            "up": 1,
            "down": 2,
            "left": 3,
            "right": 4,
            "bomb": 5,
            "place bomb": 5,
            "stay": 6,
            "wait": 6,
        }
        for keyword, action in keyword_actions.items():
            if keyword in normalized:
                return action
        return None

    def _validate_action(self, maps: Maps, action: int) -> bool:
        return action in self._get_legal_actions(maps)

    def _get_legal_actions(self, maps: Maps) -> List[int]:
        actions = []
        pos = maps.find_fairy(self.player)
        if not pos:
            return actions

        for action_id, direction in enumerate(DIRECTIONS, start=1):
            if maps.is_valid_move(pos, direction):
                actions.append(action_id)

        if pos not in maps.bomb_timers:
            actions.append(5)
        actions.append(6)
        return actions

    def _fallback_decision(self, maps: Maps) -> int:
        legal_actions = self._get_legal_actions(maps)
        if not legal_actions:
            return 6
        if self.fallback_policy == "random":
            return random.choice(legal_actions)

        my_pos = maps.find_fairy(self.player)
        if not my_pos:
            return 6

        danger = self._get_danger_zones(maps)
        if my_pos in danger:
            safe_moves = []
            for action in legal_actions:
                if action in [1, 2, 3, 4]:
                    dx, dy = DIRECTIONS[action - 1]
                    target = (my_pos[0] + dx, my_pos[1] + dy)
                    if target not in danger:
                        safe_moves.append(action)
            if safe_moves:
                return random.choice(safe_moves)

        opponent_pos = maps.find_fairy(self.opponent)
        if 5 in legal_actions and opponent_pos:
            same_row = my_pos[0] == opponent_pos[0]
            same_col = my_pos[1] == opponent_pos[1]
            in_range = (
                abs(my_pos[0] - opponent_pos[0])
                + abs(my_pos[1] - opponent_pos[1])
            ) <= BOMB_RANGE
            if (same_row or same_col) and in_range:
                return 5

        safe_actions = []
        for action in legal_actions:
            if action in [1, 2, 3, 4]:
                dx, dy = DIRECTIONS[action - 1]
                target = (my_pos[0] + dx, my_pos[1] + dy)
                if target not in danger:
                    safe_actions.append(action)
            elif action == 6 and my_pos not in danger:
                safe_actions.append(6)
        return random.choice(safe_actions or legal_actions)

    def _get_danger_zones(self, maps: Maps) -> set:
        danger = set()
        for (bx, by), _ in maps.bomb_timers.items():
            danger.add((bx, by))
            for dx, dy in DIRECTIONS:
                for step in range(1, BOMB_RANGE + 1):
                    nx, ny = bx + dx * step, by + dy * step
                    if not (0 <= nx < maps.size and 0 <= ny < maps.size):
                        break
                    danger.add((nx, ny))
                    cell = maps.cell_items(maps.maps[nx][ny])
                    if IRON in cell or WOOD in cell:
                        break

        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    danger.add((i, j))
                    for dx, dy in DIRECTIONS:
                        nx, ny = i + dx, j + dy
                        if 0 <= nx < maps.size and 0 <= ny < maps.size:
                            danger.add((nx, ny))
        return danger

    def get_stats(self) -> dict:
        return {
            "total_calls": self.total_calls,
            "api_successful_calls": self.api_successful_calls,
            "api_failed_calls": self.api_failed_calls,
            "parse_failed_calls": self.parse_failed_calls,
            "illegal_action_calls": self.illegal_action_calls,
            "fallback_calls": self.fallback_calls,
            "success_rate": self.api_successful_calls / max(1, self.total_calls),
            "illegal_action_rate": self.illegal_action_calls / max(1, self.total_calls),
            "fallback_rate": self.fallback_calls / max(1, self.total_calls),
            "total_tokens": self.total_tokens,
            "avg_tokens_per_call": self.total_tokens / max(1, self.api_successful_calls),
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_time": self.total_time,
            "avg_time": self.total_time / max(1, self.total_calls),
            "action_history": self.action_history[-10:],
            "raw_response_history": self.raw_response_history[-10:],
        }

    def print_stats(self):
        stats = self.get_stats()
        print("\n" + "=" * 50)
        print(f"[{self.name}] stats")
        print("=" * 50)
        for key, value in stats.items():
            if key.endswith("_history"):
                continue
            print(f"  {key}: {value}")


def create_deepseek_agent(
    player: int,
    api_key: Optional[str] = None,
    verbose: bool = True,
    **kwargs,
) -> DeepSeekAgent:
    return DeepSeekAgent(
        player=player,
        api_key=api_key,
        verbose=verbose,
        **kwargs,
    )
