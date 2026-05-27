from constants import *
from maps import Maps
import random
import copy

class BomberAI:
    def __init__(self,player,difficulty='baseline'):
        self.player = player
        self.difficulty = difficulty
        self.opponent = PLAYER1 if player == PLAYER2 else PLAYER2
        self.name=f'AI-{self.difficulty}'

    def manipulate(self,maps):
        """
        实现AI的操作
        每个子类都必须完成这个方法
        :param maps:
        :return:
        """
        raise NotImplementedError("子类未实现行动函数")

    def valid_actions(self,maps):
        actions = []
        pos=maps.find_fairy(self.player)
        if not pos:
            return actions

        #移动
        for action_id,direction in enumerate(DIRECTIONS,start=1):
            if maps.is_valid_move(pos,direction):
                actions.append(action_id)
        #放炸弹
        if pos not in maps.bomb_timers:
            actions.append(5)
        actions.append(6)
        return actions

class RandomAI(BomberAI):
    def __init__(self,player):
        super().__init__(player,'random')
        self.name = 'RandomAI'

    def manipulate(self,maps):
        legal_actions = self.valid_actions(maps)
        if not legal_actions:
            return None
        return random.choice(legal_actions)


class BaselineAI(BomberAI):
    def __init__(self, player):
        super().__init__(player, 'baseline')
        self.name = 'BaselineAI'

    def get_danger_positions(self, maps):
        """辅助函数：计算当前地图上所有炸弹和怪物的威胁区域"""
        danger = set()
        # 1. 炸弹威胁区
        for (bx, by), t in maps.bomb_timers.items():
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)]:
                for step in range(BOMB_RANGE + 1):
                    if dx == 0 and dy == 0 and step > 0: break
                    nx, ny = bx + dx * step, by + dy * step
                    if 0 <= nx < maps.size and 0 <= ny < maps.size:
                        danger.add((nx, ny))
                        # 如果扫到铁墙或木箱，该方向后续不再延伸（根据 maps.py 的爆炸逻辑）
                        cell = maps.cell_items(maps.maps[nx][ny])
                        if IRON in cell or WOOD in cell:
                            break

        # 2. 怪物威胁区（怪物及其邻近格）
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    danger.add((i, j))
                    for dx, dy in DIRECTIONS:
                        nx, ny = i + dx, j + dy
                        if 0 <= nx < maps.size and 0 <= ny < maps.size:
                            danger.add((nx, ny))
        return danger

    def manipulate(self, maps):
        legal_actions = self.valid_actions(maps)
        if not legal_actions:
            return 6

        my_pos = maps.find_fairy(self.player)
        enemy_pos = maps.find_fairy(self.opponent)
        if not my_pos: return 6

        # 获取所有危险位置
        danger_positions = self.get_danger_positions(maps)

        # --- 策略 1：生存第一 (避险) ---
        if my_pos in danger_positions:
            # 寻找能逃离危险区的动作
            safe_moves = []
            for action_id in legal_actions:
                if action_id in [1, 2, 3, 4]:  # 移动指令
                    direction = DIRECTIONS[action_id - 1]
                    nx, ny = my_pos[0] + direction[0], my_pos[1] + direction[1]
                    if (nx, ny) not in danger_positions:
                        safe_moves.append(action_id)

            if safe_moves:
                return random.choice(safe_moves)

        # --- 策略 2：进攻预判 (放炸弹) ---
        # 只有在自己当前不在危险区，且有炸弹可放时才考虑
        if 5 in legal_actions and my_pos not in danger_positions:
            can_hit = False
            # 检查敌人是否在十字范围内
            if enemy_pos:
                dist_x = abs(my_pos[0] - enemy_pos[0])
                dist_y = abs(my_pos[1] - enemy_pos[1])
                if (my_pos[0] == enemy_pos[0] and dist_y <= BOMB_RANGE) or \
                        (my_pos[1] == enemy_pos[1] and dist_x <= BOMB_RANGE):
                    can_hit = True

            if can_hit:
                # 【关键点】安全校验：如果放了炸弹，我能跑掉吗？
                # 模拟放弹后的新危险区（假设炸弹已放下）
                future_danger = danger_positions.copy()
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)]:
                    for step in range(BOMB_RANGE + 1):
                        nx, ny = my_pos[0] + dx * step, my_pos[1] + dy * step
                        if 0 <= nx < maps.size and 0 <= ny < maps.size:
                            future_danger.add((nx, ny))

                # 检查是否有逃生路径
                can_escape = False
                for action_id in legal_actions:
                    if action_id in [1, 2, 3, 4]:
                        direction = DIRECTIONS[action_id - 1]
                        nx, ny = my_pos[0] + direction[0], my_pos[1] + direction[1]
                        if (nx, ny) not in future_danger:
                            can_escape = True
                            break

                if can_escape:
                    return 5

        # --- 策略 3：谨慎移动 ---
        # 即使是随机移动，也要尽量避开危险区
        truly_safe_actions = []
        for action_id in legal_actions:
            if action_id in [1, 2, 3, 4]:
                direction = DIRECTIONS[action_id - 1]
                nx, ny = my_pos[0] + direction[0], my_pos[1] + direction[1]
                if (nx, ny) not in danger_positions:
                    truly_safe_actions.append(action_id)
            elif action_id == 6 and my_pos not in danger_positions:
                truly_safe_actions.append(6)

        if truly_safe_actions:
            return random.choice(truly_safe_actions)

        # 实在没地方去，原地待命或听天由命
        return random.choice(legal_actions)