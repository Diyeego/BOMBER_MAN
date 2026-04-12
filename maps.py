from constants import *
import random


class Maps:
    def __init__(self,size=MAPS_SIZE,first_player=PLAYER1):
        self.size = size
        self.maps = [[EMPTY for _ in range(self.size)] for _ in range(self.size)]

        for i in range(self.size):
            for j in range(self.size):
                if i%2==1 and j%2==1:
                    self.maps[i][j] = IRON

        self.game_state = PLAYING
        self.maps[0][0] = PLAYER1
        self.maps[self.size - 1][self.size - 1] = PLAYER2
        self.current_player = first_player
        self.turns = 0

        self.generate_wood()
        self.generate_monster()
        self.bomb_timers = {}

    def generate_wood(self):
        #在地图上随机放置木箱
        valid_pos = []
        for i in range(self.size):
            for j in range(self.size):
                if self.maps[i][j] == EMPTY and (i, j) != (0, 1) \
                        and (i, j) != (1, 0) and (i, j) != (self.size - 1, self.size - 2) \
                        and (i, j) != (self.size - 2, self.size - 1):
                    valid_pos.append((i, j))

        if not valid_pos:
            return

        selected_pos = random.sample(valid_pos, int(len(valid_pos) * RATIO))
        for i, j in selected_pos:
            self.maps[i][j] = WOOD

    def generate_monster(self):
        #在适合的位置随机生成怪物
        monster_pos = []
        for i in range(self.size):
            for j in range(self.size):
                if self.manhattan((i, j), (0, 0)) >= PVE_DISTANCE and \
                        self.manhattan((i, j), (self.size - 1, self.size - 1)) >= PVE_DISTANCE and \
                        (self.maps[i][j] == EMPTY or self.maps[i][j] == WOOD):
                    monster_pos.append((i, j))

        if not monster_pos:
            return

        selected_pos = random.sample(monster_pos, int(len(monster_pos) * RATIO))
        for i, j in selected_pos:
            self.maps[i][j] = self.add_item(self.maps[i][j], MONSTER)

    def reset_map(self):
        #重置地图
        self.maps = [[EMPTY for _ in range(self.size)] for _ in range(self.size)]

        for i in range(self.size):
            for j in range(self.size):
                if i % 2 == 1 and j % 2 == 1:
                    self.maps[i][j] = IRON

        self.game_state = PLAYING
        self.maps[0][0] = PLAYER1
        self.maps[self.size - 1][self.size - 1] = PLAYER2
        self.current_player = PLAYER1
        self.turns = 0

        self.generate_wood()
        self.generate_monster()
        self.bomb_timers = {}
        print('地图已重置')

    def get_map(self):
        return [row[:] for row in self.maps]

    def cell_items(self, cell):
        if isinstance(cell, tuple):
            return list(cell)
        return [cell]

    def has_item(self, cell, item):
        #判断格子中是否有指定元素
        return item in self.cell_items(cell)

    def add_item(self, cell, item):
        #添加元素（用于移动，放置炸弹
        items = self.cell_items(cell)
        if EMPTY in items:
            items.remove(EMPTY)
        if item not in items:
            items.append(item)
        if not items:
            return EMPTY
        if len(items) == 1:
            return items[0]
        return tuple(items)

    def remove_item(self, cell, item):
        #移除元素（用于标记死亡，移动
        items = [x for x in self.cell_items(cell) if x != item]
        if not items:
            return EMPTY
        if len(items) == 1:
            return items[0]
        return tuple(items)

    def is_valid_move(self, pos, direction):
        ni = pos[0] + direction[0]
        nj = pos[1] + direction[1]

        if not (0 <= ni < self.size and 0 <= nj < self.size):
            return False

        aim_items = self.cell_items(self.maps[ni][nj])
        if IRON in aim_items or WOOD in aim_items or BOMB in aim_items:
            return False
        return True

    def set_bomb(self):
        #放置炸弹
        fairy = self.current_player
        pos = self.find_fairy(fairy)
        if not pos:
            return False

        i, j = pos
        if (i, j) in self.bomb_timers:
            return False

        self.maps[i][j] = self.add_item(self.maps[i][j], BOMB)
        self.bomb_timers[(i, j)] = BOMB_TIME
        return True

    def find_fairy(self, fairy):
        for i in range(self.size):
            for j in range(self.size):
                if self.has_item(self.maps[i][j], fairy):
                    return i, j
        return False

    def check_win(self):
        #检查胜利状态
        if not self.find_fairy(PLAYER1) and not self.find_fairy(PLAYER2):
            return DRAW
        if not self.find_fairy(PLAYER2):
            return WIN1
        if not self.find_fairy(PLAYER1):
            return WIN2
        return PLAYING

    def check_crack_kill(self, fairy):
        #处理碰撞死
        pos = self.find_fairy(fairy)
        if not pos:
            return
        now = self.cell_items(self.maps[pos[0]][pos[1]])
        if PLAYER1 in now and MONSTER in now:
            self.maps[pos[0]][pos[1]] = self.remove_item(self.maps[pos[0]][pos[1]], PLAYER1)
        if PLAYER2 in now and MONSTER in now:
            self.maps[pos[0]][pos[1]] = self.remove_item(self.maps[pos[0]][pos[1]], PLAYER2)

    def make_move(self, fairy, direction):
        #移动
        pos = self.find_fairy(fairy)
        if not pos:
            return False
        if not self.is_valid_move(pos, direction):
            return False

        ni = pos[0] + direction[0]
        nj = pos[1] + direction[1]
        self.maps[ni][nj] = self.add_item(self.maps[ni][nj], fairy)
        self.maps[pos[0]][pos[1]] = self.remove_item(self.maps[pos[0]][pos[1]], fairy)
        return True

    def tick_bombs(self):
        #炸弹倒计时
        to_explode = []
        for pos in list(self.bomb_timers.keys()):
            self.bomb_timers[pos] -= 1
            if self.bomb_timers[pos] <= 0:
                to_explode.append(pos)

        for pos in to_explode:
            self.explode_bomb(pos)

    def explode_bomb(self, pos):
        #处理炸弹爆炸
        if pos in self.bomb_timers:
            del self.bomb_timers[pos]

        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)]
        for dx, dy in dirs:
            for step in range(0, BOMB_RANGE + 1):
                if dx == 0 and dy == 0 and step > 0:
                    break
                ni, nj = pos[0] + dx * step, pos[1] + dy * step
                if not (0 <= ni < self.size and 0 <= nj < self.size):
                    break

                items = self.cell_items(self.maps[ni][nj])
                if IRON in items:
                    break

                for x in [PLAYER1, PLAYER2, MONSTER, BOMB]:
                    if x in items:
                        items = [k for k in items if k != x]

                hit_wood = WOOD in self.cell_items(self.maps[ni][nj])
                if hit_wood:
                    items = [k for k in items if k != WOOD]

                self.maps[ni][nj] = EMPTY if not items else items[0]
                if hit_wood:
                    break

    def manhattan(self, p1, p2):
        #计算曼哈顿距离
        return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])

    def print_map(self):
        #打印当前地图
        symbol_map = {
            EMPTY: ".",
            PLAYER1: "P1",
            PLAYER2: "P2",
            BOMB: "B",
            WOOD: "W",
            IRON: "I",
            MONSTER: "M",
        }

        print("=" * (self.size * 7))
        print("MAP")
        print("=" * (self.size * 7))
        for row in self.maps:
            row_text = []
            for cell in row:
                items = self.cell_items(cell)
                text = "+".join(symbol_map.get(x, str(x)) for x in items)
                row_text.append(f"{text:>6}")
            print("".join(row_text))
        print("=" * (self.size * 7))

    def print_game_status(self):
        #打印当前游戏状态
        print("GAME STATUS")
        print(f"回合数: {self.turns}")
        print(f"当前玩家: {self.current_player}")
        print(f"玩家1位置: {self.find_fairy(PLAYER1)}")
        print(f"玩家2位置: {self.find_fairy(PLAYER2)}")

        monster_positions = []
        for i in range(self.size):
            for j in range(self.size):
                if self.has_item(self.maps[i][j], MONSTER):
                    monster_positions.append((i, j))
        print(f"怪物和位置: {monster_positions}")

        if self.bomb_timers:
            print("现有炸弹及倒计时:")
            for pos, t in sorted(self.bomb_timers.items()):
                print(f"  {pos} -> {t}")
        else:
            print("暂无炸弹")

    def monster_move(self):
        # 怪物每 2 回合动一次
        if self.turns != 0 and self.turns % 2 == 0:
            monsters = []
            for i in range(self.size):
                for j in range(self.size):
                    if self.has_item(self.maps[i][j], MONSTER):
                        monsters.append((i, j))

            if not monsters: return
            random.shuffle(monsters)
            reserved_targets = set()

            for i, j in monsters:
                # 核心修改：如果怪物和木箱在一起，怪物不动
                if self.has_item(self.maps[i][j], WOOD):
                    reserved_targets.add((i, j))
                    continue

                dirs = DIRECTIONS[:]
                random.shuffle(dirs)
                moved = False
                for dx, dy in dirs:
                    ni, nj = i + dx, j + dy
                    if not (0 <= ni < self.size and 0 <= nj < self.size): continue
                    if (ni, nj) in reserved_targets: continue

                    target_items = self.cell_items(self.maps[ni][nj])
                    # 不能进入：铁、木、炸弹、怪物
                    if IRON in target_items or WOOD in target_items or BOMB in target_items or MONSTER in target_items:
                        continue

                    self.maps[ni][nj] = self.add_item(self.maps[ni][nj], MONSTER)
                    self.maps[i][j] = self.remove_item(self.maps[i][j], MONSTER)
                    reserved_targets.add((ni, nj))
                    moved = True
                    break
                if not moved: reserved_targets.add((i, j))