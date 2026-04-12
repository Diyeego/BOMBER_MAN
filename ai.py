from constants import *
from maps import Maps
import random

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
    def __init__(self,player):
        super().__init__(player,'baseline')
        self.name = 'BaselineAI'

    def manipulate(self, maps):
        legal_actions = self.valid_actions(maps)
        if not legal_actions:
            return 6  # 不动

        my_pos = maps.find_fairy(self.player)
        enemy_pos = maps.find_fairy(self.opponent)

        #如果敌人在一条直线上（可炸）→ 放炸弹
        if enemy_pos and my_pos:
            if my_pos[0] == enemy_pos[0]:  # 同一行
                if abs(my_pos[1] - enemy_pos[1]) <= BOMB_RANGE:
                    if 5 in legal_actions:
                        return 5
            if my_pos[1] == enemy_pos[1]:  # 同一列
                if abs(my_pos[0] - enemy_pos[0]) <= BOMB_RANGE:
                    if 5 in legal_actions:
                        return 5

        #躲怪物
        monster_positions = []
        for i in range(maps.size):
            for j in range(maps.size):
                if maps.has_item(maps.maps[i][j], MONSTER):
                    monster_positions.append((i, j))

        # 如果怪物离得太近（1步以内），避开怪物
        danger_positions = set()
        for monster_pos in monster_positions:
            for dx, dy in DIRECTIONS:
                nx, ny = monster_pos[0] + dx, monster_pos[1] + dy
                if 0 <= nx < maps.size and 0 <= ny < maps.size:
                    danger_positions.add((nx, ny))

        # 如果玩家在怪物的攻击范围内，选择躲避
        if my_pos in danger_positions:
            for action_id, direction in enumerate(DIRECTIONS, start=1):
                if action_id in legal_actions:
                    nx = my_pos[0] + direction[0]
                    ny = my_pos[1] + direction[1]
                    if (nx, ny) not in danger_positions:
                        return action_id
        #躲炸弹（如果附近有炸弹）
        danger_positions = set()
        for (bx, by), t in maps.bomb_timers.items():
            # 爆炸范围（十字）
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)]:
                for step in range(BOMB_RANGE + 1):
                    nx, ny = bx + dx * step, by + dy * step
                    if 0 <= nx < maps.size and 0 <= ny < maps.size:
                        danger_positions.add((nx, ny))

        if my_pos in danger_positions:
            # 找一个安全方向
            for action_id, direction in enumerate(DIRECTIONS, start=1):
                if action_id in legal_actions:
                    nx = my_pos[0] + direction[0]
                    ny = my_pos[1] + direction[1]
                    if (nx, ny) not in danger_positions:
                        return action_id

        #fallback：随机
        return random.choice(legal_actions)
