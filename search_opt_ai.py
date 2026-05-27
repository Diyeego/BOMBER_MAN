# search_opt_ai.py
# 搜索优化版AI：使用启发式剪枝和节点排序
# 实现：Minimax + Alpha-Beta + 启发式评估 + 候选剪枝 + 节点排序

from constants import *
from maps import Maps
import random
import copy
import time


class SearchOptimizedAI:
    """
    优化版搜索AI：
    - 启发式剪枝（只搜索top_k个候选动作）
    - 节点排序（优先搜索高价值动作）
    - 评估缓存
    - 完整的统计分析

    参数:
        player: PLAYER1 或 PLAYER2
        depth: 搜索深度 (推荐2-4)
        top_k: 每层保留的候选动作数 (推荐2-4)
        verbose: 是否打印调试信息
    """

    def __init__(self, player, depth=3, top_k=3, verbose=False):
        self.player = player
        self.opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        self.max_depth = depth
        self.top_k = max(1, top_k)
        self.verbose = verbose
        self.name = f'OptAI-d{depth}-k{top_k}'

        # 评估权重（可根据实验调整）
        self.weights = {
            'safety': 120,  # 生存权重
            'mobility': 10,  # 机动性权重
            'offense': 30,  # 进攻性权重
            'wood_bonus': 6,  # 炸木箱收益
            'wood_position': 8,  # 靠近可炸木箱位置
            'bomb_threat': 24,  # 炸弹威胁权重
            'enemy_pressure': 20,  # 压缩敌方活动空间
            'trap_bonus': 40  # 敌人被困时的额外奖励
        }

        # 统计信息
        self.reset_stats()

        # 评估缓存（避免重复评估相同局面）
        self._eval_cache = {}
        self._cache_maxsize = 10000

    def reset_stats(self):
        """重置所有统计信息"""
        self.total_calls = 0  # 总决策次数
        self.nodes_searched = 0  # 总搜索节点数
        self.cache_hits = 0  # 缓存命中次数
        self.pruned_branches = 0  # 剪枝分支数
        self.last_decision_time = 0.0  # 上次决策耗时
        self.last_nodes = 0  # 上次决策节点数
        self.last_depth_reached = 0  # 上次实际达到的深度
        self.decision_times = []  # 所有决策耗时记录
        self.nodes_per_depth = {}  # 各深度节点数统计
        self.action_history = []  # 动作历史

        # 清空缓存
        self._eval_cache = {}

    def get_stats(self):
        """获取详细统计信息"""
        avg_time = sum(self.decision_times) / max(1, len(self.decision_times))
        avg_depth = self._avg_depth_reached()
        return {
            # 基础统计
            'total_decisions': self.total_calls,
            'total_nodes': self.nodes_searched,
            'avg_nodes_per_decision': self.nodes_searched / max(1, self.total_calls),
            'cache_hits': self.cache_hits,
            'cache_hit_rate': self.cache_hits / max(1, self.nodes_searched),
            'pruned_branches': self.pruned_branches,
            'prune_rate': self.pruned_branches / max(1, self.nodes_searched + self.pruned_branches),

            # 时间统计
            'avg_decision_time': avg_time,
            'last_decision_time': self.last_decision_time,
            'min_decision_time': min(self.decision_times) if self.decision_times else 0,
            'max_decision_time': max(self.decision_times) if self.decision_times else 0,

            # 深度统计
            'max_depth': self.max_depth,
            'last_depth_reached': self.last_depth_reached,
            'avg_depth_reached': avg_depth,
            'nodes_per_depth': self.nodes_per_depth,

            # 配置
            'top_k': self.top_k,
            'weights': self.weights,

            # 最近动作
            'last_action': self.action_history[-1] if self.action_history else None,
            'action_history': self.action_history[-10:],
        }

    def _avg_depth_reached(self):
        """Return the weighted average of recorded reached-depth buckets."""
        total_depth = 0
        total_count = 0
        for depth_key, count in self.nodes_per_depth.items():
            try:
                depth = int(str(depth_key).lstrip('d'))
            except ValueError:
                continue
            total_depth += depth * count
            total_count += count
        return total_depth / total_count if total_count else 0

    def print_stats(self):
        """打印统计信息"""
        stats = self.get_stats()
        print("\n" + "=" * 60)
        print(f"  {self.name} 统计信息")
        print("=" * 60)
        print(f"  总决策次数: {stats['total_decisions']}")
        print(f"  总搜索节点: {stats['total_nodes']}")
        print(f"  平均节点/决策: {stats['avg_nodes_per_decision']:.0f}")
        print(f"  缓存命中率: {stats['cache_hit_rate']:.2%}")
        print(f"  剪枝率: {stats['prune_rate']:.2%}")
        print(f"  平均决策时间: {stats['avg_decision_time'] * 1000:.2f}ms")
        print(f"  决策时间范围: {stats['min_decision_time'] * 1000:.2f}ms - {stats['max_decision_time'] * 1000:.2f}ms")
        print(f"  实际搜索深度: {stats['last_depth_reached']}/{stats['max_depth']}")
        print("=" * 60)

    def manipulate(self, maps):
        """顶层决策：返回最佳动作"""
        start = time.perf_counter()
        self.total_calls += 1

        # 获取合法动作
        legal_actions = self._valid_actions_for_player(maps, self.player)
        if not legal_actions:
            self.last_decision_time = time.perf_counter() - start
            self.decision_times.append(self.last_decision_time)
            return 6

        # 重置本次决策的统计
        self.last_nodes = 0
        self.last_depth_reached = 0

        # 步骤1: 对每个候选动作进行轻量级评估，筛选top_k
        candidates = self._filter_candidates(maps, legal_actions)

        if self.verbose:
            print(f"[{self.name}] 候选动作: {candidates}")

        # 步骤2: 对候选动作进行完整Minimax搜索
        best_score = -float('inf')
        best_action = candidates[0] if candidates else 6
        alpha = -float('inf')
        beta = float('inf')

        for action in candidates:
            sim = self._simulate_move(maps, self.player, action)
            score = self._minimax(
                sim, self.max_depth - 1, alpha, beta, False, 1
            )
            score += self._action_bias(maps, action)
            if score > best_score:
                best_score = score
                best_action = action
            alpha = max(alpha, best_score)

        # 记录统计
        self.last_decision_time = time.perf_counter() - start
        self.decision_times.append(self.last_decision_time)
        self.action_history.append((best_action, best_score, self.last_nodes))

        # 记录深度统计
        depth_key = f"d{self.last_depth_reached}"
        self.nodes_per_depth[depth_key] = self.nodes_per_depth.get(depth_key, 0) + 1

        if self.verbose:
            action_names = {1: "↑", 2: "↓", 3: "←", 4: "→", 5: "💣", 6: "·"}
            print(
                f"[{self.name}] 选择: {action_names.get(best_action)} (分数: {best_score:.1f}, 节点: {self.last_nodes}, 耗时: {self.last_decision_time * 1000:.1f}ms)")

        return best_action

    def _action_bias(self, maps, action):
        pos = maps.find_fairy(self.player)
        danger = self._get_danger_zones(maps)
        if pos in danger:
            if action == 6:
                return -100
            if action in [1, 2, 3, 4]:
                dx, dy = DIRECTIONS[action - 1]
                target = (pos[0] + dx, pos[1] + dy)
                return 65 if target not in danger else -15
        if action == 6:
            return -35
        if action == 5:
            return self._bomb_action_bonus(maps, self.player)
        return 5

    def _filter_candidates(self, maps, actions):
        """使用轻量级评估筛选候选动作"""
        scored = []
        for action in actions:
            sim = self._simulate_move(maps, self.player, action)
            score = self._fast_evaluate(sim)
            # 放炸弹动作给予轻微偏置（鼓励进攻）
            if action == 5:
                score += self._bomb_action_bonus(maps, self.player)
            # 不动动作给予轻微惩罚（鼓励主动）
            if action == 6:
                score -= 35
            scored.append((action, score))

        # 按分数降序排序，取top_k
        scored.sort(key=lambda x: -x[1])

        # 确保至少返回一个动作
        top_k = min(self.top_k, len(scored))
        candidates = [a for a, _ in scored[:top_k]]

        return candidates

    def _fast_evaluate(self, maps, player=None):
        """轻量级快速评估（用于候选筛选）"""
        player = self.player if player is None else player
        opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        my_pos = maps.find_fairy(player)
        if not my_pos:
            return -9999

        score = 0.0

        # 危险惩罚（快速检查）
        danger = self._get_danger_zones(maps)
        safe_moves = self._safe_move_count(maps, my_pos, danger)
        if my_pos in danger:
            score -= 45 if safe_moves > 0 and my_pos in maps.bomb_timers else 100

        # 木箱收益
        wood = self._count_reachable_wood(maps, my_pos)
        score += wood * 10
        if wood == 0:
            wood_dist = self._nearest_bomb_spot_distance(maps, my_pos)
            if wood_dist is not None:
                score += max(0, maps.size - wood_dist) * 6

        # 接近敌人
        enemy_pos = maps.find_fairy(opponent)
        if enemy_pos:
            dist = abs(my_pos[0] - enemy_pos[0]) + abs(my_pos[1] - enemy_pos[1])
            if dist <= BOMB_RANGE:
                score += 45  # 在炸弹范围内可以炸到敌人
            score += (20 - min(dist, 20)) * 3
            enemy_safe = self._safe_move_count(maps, enemy_pos, danger)
            score += (4 - enemy_safe) * 16
            if enemy_pos in danger:
                score += 35
                if enemy_safe <= 1:
                    score += 45
            if self._in_blast_line(maps, my_pos, enemy_pos):
                score += 35

        return score

    def _minimax(self, maps, depth, alpha, beta, is_maximizing, cur_depth):
        """
        Minimax with Alpha-Beta剪枝
        返回评估分数
        """
        # 节点计数
        self.nodes_searched += 1
        self.last_nodes += 1

        # 记录实际达到的深度
        if cur_depth > self.last_depth_reached:
            self.last_depth_reached = cur_depth

        # 检查缓存
        cache_key = self._get_cache_key(maps, depth, is_maximizing)
        if cache_key in self._eval_cache:
            self.cache_hits += 1
            return self._eval_cache[cache_key]

        # 检查游戏是否结束
        game_state = maps.check_win()

        # 终止条件：达到深度限制或游戏结束
        if depth == 0 or game_state != PLAYING:
            result = self._evaluate(maps, game_state)
            # 缓存结果（限制缓存大小）
            if len(self._eval_cache) < self._cache_maxsize:
                self._eval_cache[cache_key] = result
            return result

        if is_maximizing:
            # MAX节点（当前玩家）
            max_eval = -float('inf')
            actions = self._valid_actions_for_player(maps, self.player)

            # 启发式节点排序
            actions = self._order_actions(maps, actions, is_maximizing)

            for action in actions:
                sim = self._simulate_move(maps, self.player, action)
                eval_val = self._minimax(sim, depth - 1, alpha, beta, False, cur_depth + 1)

                max_eval = max(max_eval, eval_val)
                alpha = max(alpha, eval_val)

                # Alpha-Beta剪枝
                if beta <= alpha:
                    self.pruned_branches += 1
                    break

            return max_eval

        else:
            # MIN节点（对手）
            min_eval = float('inf')
            actions = self._valid_actions_for_player(maps, self.opponent)

            # 启发式节点排序
            actions = self._order_actions(maps, actions, is_maximizing)

            for action in actions:
                sim = self._simulate_move(maps, self.opponent, action)
                eval_val = self._minimax(sim, depth - 1, alpha, beta, True, cur_depth + 1)

                min_eval = min(min_eval, eval_val)
                beta = min(beta, eval_val)

                # Alpha-Beta剪枝
                if beta <= alpha:
                    self.pruned_branches += 1
                    break

            return min_eval

    def _order_actions(self, maps, actions, is_maximizing):
        """
        启发式节点排序
        优先搜索高价值的动作，提高Alpha-Beta剪枝效率
        """
        if not actions:
            return actions

        scored = []
        player = self.player if is_maximizing else self.opponent

        for action in actions:
            # 基础优先级：放炸弹 > 移动 > 不动
            if action == 5:
                base_priority = 0  # 最高优先级
            elif action == 6:
                base_priority = 2  # 最低优先级
            else:
                base_priority = 1

            # 快速模拟评估
            sim = self._simulate_move(maps, player, action)

            if is_maximizing:
                # MAX节点：评估对自己有利的动作
                eval_score = self._fast_evaluate(sim)
            else:
                # MIN节点：评估对对手有利的动作（对手得分高=对自己不利）
                # 临时切换视角评估
                eval_score = self._fast_evaluate(sim, player=player)

            scored.append((action, base_priority, eval_score))

        # 排序：优先级高的在前，同优先级按评估分数降序
        scored.sort(key=lambda x: (x[1], -x[2]))

        return [a for a, _, _ in scored]

    def _get_cache_key(self, maps, depth, is_maximizing):
        """
        生成缓存键
        使用关键状态信息作为键
        """
        my_pos = maps.find_fairy(self.player)
        enemy_pos = maps.find_fairy(self.opponent)

        # 收集炸弹信息（简化）
        bomb_info = tuple(sorted([(p[0], p[1], t) for p, t in maps.bomb_timers.items()]))

        # 收集怪物信息（简化）
        monsters = []
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    monsters.append((i, j))
        monster_info = tuple(sorted(monsters))

        # 收集木箱信息（简化）
        woods = []
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], WOOD):
                    woods.append((i, j))
        wood_info = tuple(sorted(woods))[:20]  # 限制数量

        return (my_pos, enemy_pos, bomb_info, monster_info, wood_info, depth, is_maximizing)

    def _evaluate(self, maps, game_state=None):
        """
        完整静态评估函数

        评估特征：
        1. 安全性：是否在危险区域，炸弹倒计时
        2. 机动性：周围安全空地数量
        3. 进攻性：与敌人的距离
        4. 木箱收益：放置炸弹能炸到的木箱
        5. 炸弹威胁：敌人附近的炸弹数量
        """
        if game_state is None:
            game_state = maps.check_win()

        # 胜负判定
        if game_state == self.player:
            return 10000.0
        if game_state == self.opponent:
            return -10000.0

        my_pos = maps.find_fairy(self.player)
        if not my_pos:
            return -10000.0

        score = 0.0

        # 1) 安全性评估
        danger = self._get_danger_zones(maps)
        my_safe_moves = self._safe_move_count(maps, my_pos, danger)
        if my_pos in danger:
            danger_penalty = self.weights['safety']
            # 如果站在炸弹上，根据倒计时增加惩罚
            if my_pos in maps.bomb_timers:
                timer = maps.bomb_timers.get(my_pos, BOMB_TIME)
                if timer >= BOMB_TIME - 2 and self._escape_routes_after_bomb(maps, my_pos) > 0:
                    danger_penalty *= 0.35
                else:
                    # 倒计时越短惩罚越大
                    danger_penalty += (BOMB_TIME - timer + 1) * (self.weights['safety'] // 4)
            score -= danger_penalty

        # 2) 机动性评估（安全移动数）
        score += my_safe_moves * self.weights['mobility']

        # 3) 进攻性评估（接近敌人）
        enemy_pos = maps.find_fairy(self.opponent)
        if enemy_pos:
            dist = abs(my_pos[0] - enemy_pos[0]) + abs(my_pos[1] - enemy_pos[1])
            max_dist = maps.size * 2

            # 距离越近分数越高
            proximity_score = (max_dist - min(dist, max_dist)) / max_dist
            score += proximity_score * self.weights['offense']

            # 额外奖励：和敌人在同一直线且距离在炸弹范围内
            if self._in_blast_line(maps, my_pos, enemy_pos):
                score += self.weights['bomb_threat']

            enemy_safe_moves = self._safe_move_count(maps, enemy_pos, danger)
            score += (4 - enemy_safe_moves) * self.weights['enemy_pressure']

            if enemy_pos in danger:
                score += self.weights['bomb_threat']
                if enemy_safe_moves <= 1:
                    score += self.weights['trap_bonus']

        # 4) 木箱收益评估
        wood_count = self._count_reachable_wood(maps, my_pos)
        score += wood_count * self.weights['wood_bonus']
        if wood_count == 0:
            wood_dist = self._nearest_bomb_spot_distance(maps, my_pos)
            if wood_dist is not None:
                score += max(0, maps.size - wood_dist) * self.weights['wood_position']

        # 5) 炸弹威胁评估（敌人附近的炸弹）
        for (bx, by), _ in maps.bomb_timers.items():
            if enemy_pos:
                bomb_to_enemy = abs(bx - enemy_pos[0]) + abs(by - enemy_pos[1])
                if bomb_to_enemy <= BOMB_RANGE:
                    score += self.weights['bomb_threat']

        # 轻微随机打破平局
        score += random.uniform(-0.5, 0.5)

        return score

    def _bomb_action_bonus(self, maps, player):
        pos = maps.find_fairy(player)
        if not pos:
            return -120
        opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        enemy_pos = maps.find_fairy(opponent)
        escape_routes = self._escape_routes_after_bomb(maps, pos)
        if escape_routes <= 0:
            return -120

        wood_count = self._count_reachable_wood(maps, pos)
        hits_enemy = bool(enemy_pos and self._in_blast_line(maps, pos, enemy_pos))
        if wood_count == 0 and not hits_enemy:
            return -60

        bonus = escape_routes * 6
        if hits_enemy:
            bonus += 70
            danger = self._get_danger_zones(maps)
            enemy_safe = self._safe_move_count(maps, enemy_pos, danger)
            bonus += max(0, 3 - enemy_safe) * 22
        bonus += wood_count * 22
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
        future_danger = {pos}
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
        distance = abs(sx - tx) + abs(sy - ty)
        if distance > BOMB_RANGE:
            return False

        dx = 0 if sx == tx else (1 if tx > sx else -1)
        dy = 0 if sy == ty else (1 if ty > sy else -1)
        for step in range(1, distance + 1):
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

    def _valid_actions_for_player(self, maps, player):
        """获取指定玩家的合法动作"""
        actions = []
        pos = maps.find_fairy(player)
        if not pos:
            return actions

        # 移动动作
        for action_id, direction in enumerate(DIRECTIONS, start=1):
            if maps.is_valid_move(pos, direction):
                actions.append(action_id)

        # 放炸弹
        if pos not in maps.bomb_timers:
            actions.append(5)

        # 不动
        actions.append(6)

        return actions

    def _simulate_move(self, original_maps, player, action):
        """
        深拷贝并模拟执行动作
        返回新的 Maps 实例
        """
        new_map = copy.deepcopy(original_maps)
        new_map.current_player = player

        # 执行动作
        if action in [1, 2, 3, 4]:
            new_map.make_move(player, DIRECTIONS[action - 1])
        elif action == 5:
            new_map.set_bomb()
        # action == 6 什么都不做

        # 推进回合结算（与 Game.end_turn 保持一致）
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
        """
        计算危险区域
        包括：炸弹爆炸范围、怪物及其邻格
        """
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

        # 怪物威胁（怪物及其相邻格）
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
        """
        计算从 pos 放置炸弹能炸到的木箱数
        遇到铁墙阻挡则停止该方向
        """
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
                    break  # 木箱被炸后会阻挡火焰
                if IRON in items:
                    break  # 铁墙阻挡火焰

        return count

    def analyze_depth_performance(self, maps, max_depth=5, repeat=3):
        """
        分析不同搜索深度对性能的影响

        参数:
            maps: 当前地图状态
            max_depth: 最大测试深度
            repeat: 每个深度重复次数

        返回:
            dict: 包含各深度的性能数据
        """
        results = {}

        print("\n" + "=" * 70)
        print("  搜索深度性能分析")
        print("=" * 70)
        print(f"{'深度':<6} {'平均节点':<12} {'平均时间(ms)':<15} {'剪枝率':<12} {'缓存命中率':<12}")
        print("-" * 70)

        for depth in range(1, max_depth + 1):
            depth_results = []

            for i in range(repeat):
                # 重置统计
                self.reset_stats()
                self.max_depth = depth

                # 执行决策
                start = time.perf_counter()
                action = self.manipulate(copy.deepcopy(maps))
                elapsed = time.perf_counter() - start

                depth_results.append({
                    'nodes': self.last_nodes,
                    'time': elapsed,
                    'pruned': self.pruned_branches,
                    'cache_hits': self.cache_hits,
                    'total_nodes': self.nodes_searched
                })

            # 计算平均值
            avg_nodes = sum(r['nodes'] for r in depth_results) / repeat
            avg_time = sum(r['time'] for r in depth_results) / repeat
            avg_pruned = sum(r['pruned'] for r in depth_results) / repeat
            avg_cache = sum(r['cache_hits'] for r in depth_results) / repeat

            # 计算剪枝率
            total_searched = sum(r['total_nodes'] for r in depth_results) / repeat
            prune_rate = avg_pruned / (avg_nodes + avg_pruned + 0.001)

            results[depth] = {
                'avg_nodes': avg_nodes,
                'avg_time_ms': avg_time * 1000,
                'prune_rate': prune_rate,
                'cache_hit_rate': avg_cache / max(1, avg_nodes),
                'branching_factor': (avg_nodes ** (1 / depth)) if depth > 0 else 0
            }

            print(
                f"{depth:<6} {avg_nodes:<12.0f} {avg_time * 1000:<15.2f} {prune_rate:<12.2%} {avg_cache / avg_nodes:<12.2%}")

        print("=" * 70)

        # 计算增长率
        if len(results) >= 2:
            print("\n📈 增长率分析:")
            for depth in range(2, max_depth + 1):
                growth = results[depth]['avg_nodes'] / results[depth - 1]['avg_nodes']
                time_growth = results[depth]['avg_time_ms'] / results[depth - 1]['avg_time_ms']
                print(f"  Depth {depth - 1} → {depth}: 节点增长 {growth:.2f}x, 时间增长 {time_growth:.2f}x")

        return results

    def analyze_topk_performance(self, maps, depth=3, topk_values=[1, 2, 3, 4, 5, 10], repeat=3):
        """
        分析不同top_k值对性能的影响

        参数:
            maps: 当前地图状态
            depth: 固定搜索深度
            topk_values: 要测试的top_k值列表
            repeat: 每个配置重复次数
        """
        results = {}
        original_topk = self.top_k

        print("\n" + "=" * 70)
        print(f"  Top-K 性能分析 (深度={depth})")
        print("=" * 70)
        print(f"{'Top-K':<8} {'平均节点':<12} {'平均时间(ms)':<15} {'剪枝率':<12} {'分数损失':<12}")
        print("-" * 70)

        # 先获取基准分数（使用最大top_k）
        self.top_k = max(topk_values)
        self.reset_stats()
        base_action = self.manipulate(copy.deepcopy(maps))
        base_score = None  # 需要从评估函数获取

        for topk in topk_values:
            topk_results = []

            for i in range(repeat):
                self.reset_stats()
                self.top_k = topk
                self.max_depth = depth

                start = time.perf_counter()
                action = self.manipulate(copy.deepcopy(maps))
                elapsed = time.perf_counter() - start

                topk_results.append({
                    'nodes': self.last_nodes,
                    'time': elapsed,
                    'pruned': self.pruned_branches,
                    'action': action,
                    'score': self.last_score if hasattr(self, 'last_score') else 0
                })

            avg_nodes = sum(r['nodes'] for r in topk_results) / repeat
            avg_time = sum(r['time'] for r in topk_results) / repeat
            avg_pruned = sum(r['pruned'] for r in topk_results) / repeat
            prune_rate = avg_pruned / (avg_nodes + avg_pruned + 0.001)

            results[topk] = {
                'avg_nodes': avg_nodes,
                'avg_time_ms': avg_time * 1000,
                'prune_rate': prune_rate,
                'speedup': results[topk_values[0]]['avg_time_ms'] / (avg_time * 1000 + 0.001) if topk != topk_values[
                    0] else 1.0
            }

            print(
                f"{topk:<8} {avg_nodes:<12.0f} {avg_time * 1000:<15.2f} {prune_rate:<12.2%} {results[topk]['speedup']:<12.2f}x")

        print("=" * 70)

        # 恢复原配置
        self.top_k = original_topk

        return results

    def benchmark_depths(self, maps_list, depths=[1, 2, 3, 4], repeat=2):
        """
        在多个地图上测试不同深度的性能

        参数:
            maps_list: 地图状态列表（不同种子生成）
            depths: 要测试的深度列表
            repeat: 每个配置重复次数

        返回:
            dict: 综合性能统计
        """
        results = {depth: {'nodes': [], 'times': [], 'scores': []} for depth in depths}

        print("\n" + "=" * 80)
        print("  多地图深度性能基准测试")
        print("=" * 80)

        for map_idx, maps in enumerate(maps_list):
            print(f"\n📌 地图 {map_idx + 1}/{len(maps_list)}")

            for depth in depths:
                self.reset_stats()
                self.max_depth = depth

                depth_times = []
                depth_nodes = []

                for i in range(repeat):
                    maps_copy = copy.deepcopy(maps)
                    start = time.perf_counter()
                    action = self.manipulate(maps_copy)
                    elapsed = time.perf_counter() - start

                    depth_times.append(elapsed)
                    depth_nodes.append(self.last_nodes)

                avg_time = sum(depth_times) / repeat
                avg_nodes = sum(depth_nodes) / repeat

                results[depth]['nodes'].append(avg_nodes)
                results[depth]['times'].append(avg_time)

                print(f"  深度 {depth}: 平均节点={avg_nodes:.0f}, 平均时间={avg_time * 1000:.1f}ms")

        # 计算汇总统计
        print("\n" + "=" * 80)
        print("  📊 汇总统计")
        print("=" * 80)
        print(f"{'深度':<6} {'平均节点':<12} {'节点标准差':<12} {'平均时间(ms)':<15} {'时间标准差':<15}")
        print("-" * 80)

        summary = {}
        for depth in depths:
            avg_nodes = sum(results[depth]['nodes']) / len(results[depth]['nodes'])
            std_nodes = (sum((n - avg_nodes) ** 2 for n in results[depth]['nodes']) / len(
                results[depth]['nodes'])) ** 0.5
            avg_time = sum(results[depth]['times']) / len(results[depth]['times']) * 1000
            std_time = (sum((t * 1000 - avg_time) ** 2 for t in results[depth]['times']) / len(
                results[depth]['times'])) ** 0.5

            summary[depth] = {
                'avg_nodes': avg_nodes,
                'std_nodes': std_nodes,
                'avg_time_ms': avg_time,
                'std_time_ms': std_time
            }

            print(f"{depth:<6} {avg_nodes:<12.0f} {std_nodes:<12.0f} {avg_time:<15.1f} {std_time:<15.1f}")

        print("=" * 80)

        return summary

    def compare_algorithms(self, maps, algorithms_config, repeat=5):
        """
        比较不同算法配置的性能

        参数:
            maps: 测试地图
            algorithms_config: 算法配置列表，如 [('depth1', {'max_depth':1}), ('depth3', {'max_depth':3})]
            repeat: 重复次数
        """
        results = {}

        print("\n" + "=" * 80)
        print("  算法性能对比")
        print("=" * 80)

        for name, config in algorithms_config:
            print(f"\n🔬 测试: {name}")

            # 保存原配置
            original_depth = self.max_depth
            original_topk = self.top_k

            # 应用新配置
            self.max_depth = config.get('max_depth', 3)
            self.top_k = config.get('top_k', 3)

            algo_results = []
            for i in range(repeat):
                self.reset_stats()
                maps_copy = copy.deepcopy(maps)

                start = time.perf_counter()
                action = self.manipulate(maps_copy)
                elapsed = time.perf_counter() - start

                algo_results.append({
                    'time': elapsed,
                    'nodes': self.last_nodes,
                    'action': action
                })

            avg_time = sum(r['time'] for r in algo_results) / repeat
            avg_nodes = sum(r['nodes'] for r in algo_results) / repeat
            min_time = min(r['time'] for r in algo_results)
            max_time = max(r['time'] for r in algo_results)

            results[name] = {
                'avg_time_ms': avg_time * 1000,
                'min_time_ms': min_time * 1000,
                'max_time_ms': max_time * 1000,
                'avg_nodes': avg_nodes,
                'std_nodes': (sum((r['nodes'] - avg_nodes) ** 2 for r in algo_results) / repeat) ** 0.5
            }

            print(f"  平均节点: {avg_nodes:.0f} (±{results[name]['std_nodes']:.0f})")
            print(f"  平均时间: {avg_time * 1000:.2f}ms (范围: {min_time * 1000:.2f} - {max_time * 1000:.2f}ms)")

            # 恢复配置
            self.max_depth = original_depth
            self.top_k = original_topk

        return results


# 兼容旧接口
class MinimaxProfilerAI(SearchOptimizedAI):
    """兼容旧代码的类名 - 全搜索版本"""

    def __init__(self, player, depth=3):
        super().__init__(player, depth, top_k=100, verbose=False)


class HeuristicOptimizedAI(SearchOptimizedAI):
    """兼容旧代码的类名 - 启发式优化版本"""

    def __init__(self, player, depth=3, top_k=3, verbose=False):
        super().__init__(player, depth, top_k, verbose)
        self.name = f'HeuOpt-d{depth}-k{top_k}'
