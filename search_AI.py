# search_ai.py
# 单独的 SearchAI（Minimax + Alpha-Beta）实现文件
# 依赖：constants, maps

from constants import *
from maps import Maps
import random
import copy


class SearchAI:
    def __init__(self, player, depth=3):
        self.player = player
        self.opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        self.max_depth = depth
        self.name = f'MinimaxAI-d{depth}'

        # 权重设置
        self.weights = {
            'safety': 120,
            'mobility': 10,
            'offense': 28,
            'wood_bonus': 6,
            'wood_position': 7,
            'enemy_pressure': 18,
            'bomb_threat': 22,
            'trap_bonus': 35
        }

        # 统计
        self.nodes_searched = 0
        self.last_decision_time = 0

    def valid_actions(self, maps):
        """获取合法动作"""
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

    def manipulate(self, maps):
        """顶层搜索：返回最佳动作"""
        import time
        start = time.perf_counter()

        legal_actions = self.valid_actions(maps)
        if not legal_actions:
            return 6

        best_score = -float('inf')
        best_action = 6
        alpha = -float('inf')
        beta = float('inf')

        ordered_actions = self._order_root_actions(maps, legal_actions)

        self.nodes_searched = 0

        for action in ordered_actions:
            simulated_map = self._simulate_move(maps, self.player, action)
            score = self._minimax(simulated_map, self.max_depth - 1, alpha, beta, False, 1)
            score += self._action_bias(maps, action)
            if score > best_score:
                best_score = score
                best_action = action
            alpha = max(alpha, best_score)

        self.last_decision_time = time.perf_counter() - start
        return best_action

    def _minimax(self, maps, depth, alpha, beta, is_maximizing, cur_depth):
        """Minimax with Alpha-Beta剪枝"""
        self.nodes_searched += 1

        game_state = maps.check_win()

        # 终止条件
        if depth == 0 or game_state != PLAYING:
            return self._evaluate(maps)

        if is_maximizing:
            max_eval = -float('inf')
            actions = self._valid_actions_for_player(maps, self.player)
            actions = self._order_root_actions(maps, actions)

            for action in actions:
                sim = self._simulate_move(maps, self.player, action)
                eval_val = self._minimax(sim, depth - 1, alpha, beta, False, cur_depth + 1)
                max_eval = max(max_eval, eval_val)
                alpha = max(alpha, eval_val)
                if beta <= alpha:
                    break
            return max_eval
        else:
            min_eval = float('inf')
            actions = self._valid_actions_for_player(maps, self.opponent)
            actions = self._order_root_actions(maps, actions)

            for action in actions:
                sim = self._simulate_move(maps, self.opponent, action)
                eval_val = self._minimax(sim, depth - 1, alpha, beta, True, cur_depth + 1)
                min_eval = min(min_eval, eval_val)
                beta = min(beta, eval_val)
                if beta <= alpha:
                    break
            return min_eval

    def _valid_actions_for_player(self, maps, player):
        """为指定玩家获取合法动作"""
        actions = []
        pos = maps.find_fairy(player)
        if not pos:
            return actions

        for action_id, direction in enumerate(DIRECTIONS, start=1):
            if maps.is_valid_move(pos, direction):
                actions.append(action_id)

        if pos not in maps.bomb_timers:
            actions.append(5)
        actions.append(6)
        return actions

    def _evaluate(self, maps):
        """静态评估函数"""
        my_pos = maps.find_fairy(self.player)
        enemy_pos = maps.find_fairy(self.opponent)

        # 胜负判定
        state = maps.check_win()
        if state == self.player:
            return 10000
        if state == self.opponent:
            return -10000
        if not my_pos:
            return -10000

        score = 0.0

        # 1) 安全性
        danger_zones = self._get_danger_zones(maps)
        my_safe_moves = self._safe_move_count(maps, my_pos, danger_zones)
        if my_pos in danger_zones:
            danger_penalty = self.weights['safety']
            if my_pos in maps.bomb_timers:
                timer = maps.bomb_timers.get(my_pos, BOMB_TIME)
                if timer >= BOMB_TIME - 2 and self._escape_routes_after_bomb(maps, my_pos) > 0:
                    danger_penalty *= 0.35
                else:
                    danger_penalty += (BOMB_TIME - timer + 1) * (self.weights['safety'] // 4)
            score -= danger_penalty

        # 2) 机动性（安全移动数）
        score += my_safe_moves * self.weights['mobility']

        # 3) 进攻性（接近敌人）
        if enemy_pos:
            # 使用曼哈顿距离
            dist = abs(my_pos[0] - enemy_pos[0]) + abs(my_pos[1] - enemy_pos[1])
            max_dist = maps.size * 2
            proximity_score = (max_dist - dist) / max_dist
            score += proximity_score * self.weights['offense']

            enemy_safe_moves = self._safe_move_count(maps, enemy_pos, danger_zones)
            score += (4 - enemy_safe_moves) * self.weights['enemy_pressure']

            if enemy_pos in danger_zones:
                score += self.weights['bomb_threat']
                if enemy_safe_moves <= 1:
                    score += self.weights['trap_bonus']

            if self._in_blast_line(maps, my_pos, enemy_pos):
                score += self.weights['bomb_threat']

        # 4) 木箱收益
        wood_impact = self._count_reachable_wood(maps, my_pos)
        score += wood_impact * self.weights['wood_bonus']
        if wood_impact == 0:
            wood_dist = self._nearest_bomb_spot_distance(maps, my_pos)
            if wood_dist is not None:
                score += max(0, maps.size - wood_dist) * self.weights['wood_position']

        # 小随机数打破平局
        score += random.uniform(-0.1, 0.1)

        return score

    def _action_bias(self, maps, action):
        pos = maps.find_fairy(self.player)
        danger = self._get_danger_zones(maps)
        if pos in danger:
            if action == 6:
                return -90
            if action in [1, 2, 3, 4]:
                dx, dy = DIRECTIONS[action - 1]
                target = (pos[0] + dx, pos[1] + dy)
                return 55 if target not in danger else -12
        if action == 6:
            return -30
        if action == 5:
            return self._bomb_action_bonus(maps, pos)
        return 4

    def _order_root_actions(self, maps, actions):
        scored = []
        pos = maps.find_fairy(self.player)
        for action in actions:
            score = 0
            if action == 5:
                score += self._bomb_action_bonus(maps, pos)
            elif action == 6:
                score -= 8
            scored.append((action, score))
        scored.sort(key=lambda item: -item[1])
        return [action for action, _ in scored]

    def _bomb_action_bonus(self, maps, pos):
        if not pos:
            return -100
        enemy_pos = maps.find_fairy(self.opponent)
        escape_routes = self._escape_routes_after_bomb(maps, pos)
        if escape_routes <= 0:
            return -80
        wood_count = self._count_reachable_wood(maps, pos)
        hits_enemy = bool(enemy_pos and self._in_blast_line(maps, pos, enemy_pos))
        if wood_count == 0 and not hits_enemy:
            return -45

        bonus = escape_routes * 5
        if hits_enemy:
            bonus += 55
            enemy_safe = self._safe_move_count(maps, enemy_pos, self._get_danger_zones(maps))
            bonus += max(0, 3 - enemy_safe) * 18
        bonus += wood_count * 18
        return bonus

    def _safe_move_count(self, maps, pos, danger_zones):
        if not pos:
            return 0
        count = 0
        for dx, dy in DIRECTIONS:
            nx, ny = pos[0] + dx, pos[1] + dy
            if 0 <= nx < maps.size and 0 <= ny < maps.size:
                if maps.is_valid_move(pos, (dx, dy)) and (nx, ny) not in danger_zones:
                    count += 1
        return count

    def _escape_routes_after_bomb(self, maps, pos):
        future_danger = set()
        future_danger.add(pos)
        for dx, dy in DIRECTIONS:
            for step in range(1, BOMB_RANGE + 1):
                nx, ny = pos[0] + dx * step, pos[1] + dy * step
                if not (0 <= nx < maps.size and 0 <= ny < maps.size):
                    break
                future_danger.add((nx, ny))
                items = maps.cell_items(maps.maps[nx][ny])
                if IRON in items or WOOD in items:
                    break

        max_steps = max(1, BOMB_TIME - 1)
        queue = [(pos, 0)]
        visited = {pos}
        safe_targets = set()

        while queue:
            cur, steps = queue.pop(0)
            if steps > 0 and cur not in future_danger:
                safe_targets.add(cur)
                continue
            if steps >= max_steps:
                continue

            for dx, dy in DIRECTIONS:
                nx, ny = cur[0] + dx, cur[1] + dy
                nxt = (nx, ny)
                if nxt in visited or not (0 <= nx < maps.size and 0 <= ny < maps.size):
                    continue
                if nxt == pos:
                    continue
                items = maps.cell_items(maps.maps[nx][ny])
                if IRON in items or WOOD in items or BOMB in items:
                    continue
                visited.add(nxt)
                queue.append((nxt, steps + 1))

        return len(safe_targets)

    def _in_blast_line(self, maps, source, target):
        if not source or not target:
            return False
        sx, sy = source
        tx, ty = target
        if sx != tx and sy != ty:
            return False
        if abs(sx - tx) + abs(sy - ty) > BOMB_RANGE:
            return False

        dx = 0 if sx == tx else (1 if tx > sx else -1)
        dy = 0 if sy == ty else (1 if ty > sy else -1)
        for step in range(1, abs(sx - tx) + abs(sy - ty) + 1):
            nx, ny = sx + dx * step, sy + dy * step
            items = maps.cell_items(maps.maps[nx][ny])
            if IRON in items or (WOOD in items and (nx, ny) != target):
                return False
        return True

    def _nearest_bomb_spot_distance(self, maps, start):
        if not start:
            return None
        queue = [(start, 0)]
        visited = {start}
        while queue:
            pos, dist = queue.pop(0)
            if self._count_reachable_wood(maps, pos) > 0:
                return dist
            if dist >= maps.size:
                continue
            for dx, dy in DIRECTIONS:
                nx, ny = pos[0] + dx, pos[1] + dy
                nxt = (nx, ny)
                if nxt in visited or not (0 <= nx < maps.size and 0 <= ny < maps.size):
                    continue
                items = maps.cell_items(maps.maps[nx][ny])
                if IRON in items or WOOD in items or BOMB in items:
                    continue
                visited.add(nxt)
                queue.append((nxt, dist + 1))
        return None

    def _simulate_move(self, original_maps, player, action):
        """深拷贝并模拟执行动作"""
        new_map = copy.deepcopy(original_maps)
        new_map.current_player = player

        # 执行动作
        if action in [1, 2, 3, 4]:
            new_map.make_move(player, DIRECTIONS[action - 1])
        elif action == 5:
            new_map.set_bomb()
        # action == 6 什么都不做

        # 推进回合结算
        new_map.current_player = PLAYER1 if new_map.current_player == PLAYER2 else PLAYER2
        new_map.tick_bombs()
        new_map.check_crack_kill(PLAYER1)
        new_map.check_crack_kill(PLAYER2)
        new_map.turns += 1
        new_map.monster_move()
        new_map.check_crack_kill(PLAYER1)
        new_map.check_crack_kill(PLAYER2)
        new_map.game_state = new_map.check_win()

        return new_map

    def _get_danger_zones(self, maps):
        """计算危险区域"""
        danger = set()

        # 炸弹威胁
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

        # 怪物威胁
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    danger.add((i, j))
                    for dx, dy in DIRECTIONS:
                        nx, ny = i + dx, j + dy
                        if 0 <= nx < maps.size and 0 <= ny < maps.size:
                            danger.add((nx, ny))

        return danger

    def _count_reachable_wood(self, maps, pos):
        """计算放置炸弹能炸到的木箱数"""
        if not pos:
            return 0
        count = 0
        for dx, dy in DIRECTIONS:
            for step in range(1, BOMB_RANGE + 1):
                nx, ny = pos[0] + dx * step, pos[1] + dy * step
                if not (0 <= nx < maps.size and 0 <= ny < maps.size):
                    break
                items = maps.cell_items(maps.maps[nx][ny])
                if WOOD in items:
                    count += 1
                    break
                if IRON in items:
                    break
        return count

    def get_stats(self):
        """获取统计信息"""
        return {
            'nodes_searched': self.nodes_searched,
            'decision_time': self.last_decision_time,
            'max_depth': self.max_depth
        }
