import pygame
from constants import *
import os


class GameUI:
    def __init__(self, game):
        pygame.init()

        self.game = game
        self.maps = game.maps

        self.TILE_SIZE = 50
        self.SIDEBAR_WIDTH = 200
        self.WIDTH = self.maps.size * self.TILE_SIZE + self.SIDEBAR_WIDTH
        self.HEIGHT = self.maps.size * self.TILE_SIZE

        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("Bomberman")
        self.clock = pygame.time.Clock()
        self.running = True

        # 尝试加载中文字体，如果失败则用系统默认
        try:
            self.font = pygame.font.Font("fonts/msyh.ttc", 22)
        except:
            self.font = pygame.font.SysFont("SimHei", 22)

        self.state = "menu"
        self.temp_message = ""
        self.message_timer = 0
        self.ai_player = PLAYER1

        self.action_message = ""
        self.action_timer = 0
        self.ai_delay = 0
        self.active_explosions = []  # 存储视觉爆炸特效: [(r, c, timer)]
        self.last_bomb_snapshot = set()  # 记录上一帧炸弹位置，用来检测谁炸了

        self.load_assets()

        self.action_names = {
            1: "上移", 2: "下移", 3: "左移", 4: "右移", 5: "放炸弹", 6: "原地不动"
        }

    def reset_ui_game_state(self):
        # 清理上一局遗留的 UI 状态，并重置底层地图
        self.maps.reset_map()
        self.active_explosions = []
        self.last_bomb_snapshot = set()
        self.action_message = ""
        self.action_timer = 0
        self.ai_delay = 0
        self.temp_message = ""
        self.message_timer = 0

    def load_assets(self):
        import os
        base = os.path.dirname(__file__)

        def load(name):
            path = os.path.join(base, "assets", name)
            if os.path.exists(path):
                # 使用 convert_alpha 保证透明度叠加正常
                img = pygame.image.load(path).convert_alpha()
                return pygame.transform.scale(img, (self.TILE_SIZE, self.TILE_SIZE))
            else:
                # 缺失文件时创建一个粉色方块，防止崩溃
                surf = pygame.Surface((self.TILE_SIZE, self.TILE_SIZE))
                surf.fill((255, 0, 255))
                return surf

        self.images = {
            EMPTY: load("GROUND.png"),
            IRON: load("IRON.png"),
            WOOD: load("WOOD.png"),
            PLAYER1: load("player1.png"),
            PLAYER2: load("player2.png"),
            MONSTER: load("monster.png"),
            BOMB: load("bomb.png"),
            'EXPLOSION': load("EXPLOSION.png")
        }

    def draw_cell(self, cell, x, y):
        # 先画地面（最底层）
        self.screen.blit(self.images[EMPTY], (x, y))

        items = self.maps.cell_items(cell)

        # 如果格子里既有木箱又有怪物，控制顺序
        if MONSTER in items and WOOD in items:
            self.screen.blit(self.images[MONSTER], (x, y))
            self.screen.blit(self.images[WOOD], (x, y))  # 木箱后画，在最上面
        else:
            for item in items:
                if item != EMPTY:
                    self.screen.blit(self.images[item], (x, y))

    def draw_map(self):
        for i in range(self.maps.size):
            for j in range(self.maps.size):
                x = j * self.TILE_SIZE
                y = i * self.TILE_SIZE
                self.draw_cell(self.maps.maps[i][j], x, y)

        # 绘制视觉爆炸层（覆盖在物体之上）
        new_explosions = []
        for r, c, t in self.active_explosions:
            self.screen.blit(self.images['EXPLOSION'], (c * self.TILE_SIZE, r * self.TILE_SIZE))
            if t - 1 > 0:
                new_explosions.append((r, c, t - 1))
        self.active_explosions = new_explosions

    def trigger_visual_explosion(self, r, c):
        """当 Maps 里的炸弹爆炸时，在 UI 层产生十字火光特效"""
        # 十字方向：中心、上下左右
        dirs = [(0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)]
        for dr, dc in dirs:
            for step in range(BOMB_RANGE + 1):
                if dr == 0 and dc == 0 and step > 0: break
                nr, nc = r + dr * step, c + dc * step
                if 0 <= nr < self.maps.size and 0 <= nc < self.maps.size:
                    self.active_explosions.append((nr, nc, 10))  # 持续10帧
                    # 碰到墙体阻挡
                    cell_items = self.maps.cell_items(self.maps.maps[nr][nc])
                    if IRON in cell_items or WOOD in cell_items:
                        break

    def draw_ui(self):
        """将 UI 绘制到侧边栏区域"""
        sidebar_x = self.maps.size * self.TILE_SIZE
        # 侧边栏背景
        pygame.draw.rect(self.screen, (40, 40, 50), (sidebar_x, 0, self.SIDEBAR_WIDTH, self.HEIGHT))
        pygame.draw.line(self.screen, (100, 100, 100), (sidebar_x, 0), (sidebar_x, self.HEIGHT), 2)

        text_lines = [
            f"回合数: {self.maps.turns}",
            f"当前玩家: P{'1:奶龙' if self.maps.current_player==PLAYER1 else '2:噜噜'}",
            f"游戏状态: {"进行中" if self.maps.game_state==PLAYING else "已结束"}"
        ]

        y = 25
        for line in text_lines:
            text = self.font.render(line, True, (255, 255, 255))
            self.screen.blit(text, (sidebar_x + 15, y))
            y += 35

        y += 40
        bomb_title = self.font.render("--- 炸弹清单 ---", True, (200, 200, 200))
        self.screen.blit(bomb_title, (sidebar_x + 15, y))

        y += 30
        # 遍历当前地图上的所有炸弹及其倒计时
        if not self.maps.bomb_timers:
            none_text = self.font.render("暂无炸弹", True, (150, 150, 150))
            self.screen.blit(none_text, (sidebar_x + 15, y))
        else:
            for pos, timer in self.maps.bomb_timers.items():
                bomb_info = f"位置{pos}: 剩 {timer} 回合"
                info_surf = self.font.render(bomb_info, True, (255, 100, 100))
                self.screen.blit(info_surf, (sidebar_x + 15, y))
                y += 25

        # 显示实时动作消息
        if self.action_timer > 0:
            act_text = self.font.render(self.action_message, True, (255, 255, 0))
            self.screen.blit(act_text, (sidebar_x + 15, self.HEIGHT - 40))
            self.action_timer -= 1

    def draw_game_over(self):
        if self.maps.game_state == PLAYING:
            return
        if self.maps.game_state == WIN1:
            result = "玩家 1 获胜！"
        elif self.maps.game_state == WIN2:
            result = "玩家 2 获胜！"
        else:
            result = "平局 (DRAW)"

        text = self.font.render(result, True, (255, 50, 50))
        # 居中显示在地图区域
        rect = text.get_rect(center=((self.maps.size * self.TILE_SIZE) // 2, self.HEIGHT // 2))
        pygame.draw.rect(self.screen, (0, 0, 0), rect.inflate(20, 10))
        self.screen.blit(text, rect)

    def draw_menu(self):
        self.screen.fill((20, 20, 20))
        mouse_pos = pygame.mouse.get_pos()
        self.menu_buttons = []
        options = ["人人对战", "人机对战", "机人对战", "退出"]
        for i, option in enumerate(options):
            rect = self.draw_button(option, 150 + i * 70, mouse_pos)
            self.menu_buttons.append(rect)

    def handle_menu_click(self, pos):
        for i, rect in enumerate(self.menu_buttons):
            if rect.collidepoint(pos):
                if i == 0:
                    self.game.game_mode = "human_vs_human"
                    self.game.player_controller[PLAYER1] = None
                    self.game.player_controller[PLAYER2] = None
                    self.reset_ui_game_state()
                    self.state = "game"
                elif i == 1:
                    self.game.player_controller[PLAYER1] = None
                    self.game.player_controller[PLAYER2] = None
                    self.state = "select_ai"
                    self.ai_player = PLAYER2
                elif i == 2:
                    self.game.player_controller[PLAYER1] = None
                    self.game.player_controller[PLAYER2] = None
                    self.ai_player = PLAYER1
                    self.state = "select_ai"
                elif i == 3:
                    self.running = False

    def draw_ai_menu(self):
        self.screen.fill((20, 20, 20))
        mouse_pos = pygame.mouse.get_pos()
        self.ai_buttons = []
        options = ["RandomAI", "BaselineAI", "Back"]
        for i, option in enumerate(options):
            rect = self.draw_button(option, 150 + i * 70, mouse_pos)
            self.ai_buttons.append(rect)

    def handle_ai_click(self, pos):
        #处理ai难度选择
        for i, rect in enumerate(self.ai_buttons):
            if rect.collidepoint(pos):
                import ai
                if i == 0:
                    self.game.player_controller[self.ai_player] = ai.RandomAI(self.ai_player)
                    self.reset_ui_game_state()
                    self.state = "game"
                elif i == 1:
                    self.game.player_controller[self.ai_player] = ai.BaselineAI(self.ai_player)
                    self.reset_ui_game_state()
                    self.state = "game"
                elif i == 2:
                    self.state = "menu"

    def show_message(self, text):
        self.temp_message = text
        self.message_timer = 60

    def draw_message(self):
        if self.message_timer > 0:
            label = self.font.render(self.temp_message, True, (255, 0, 0))
            rect = label.get_rect(center=(self.WIDTH // 2, self.HEIGHT - 50))
            self.screen.blit(label, rect)
            self.message_timer -= 1

    def draw_button(self, text, center_y, mouse_pos):
        #画出按钮
        rect = pygame.Rect(self.WIDTH // 2 - 120, center_y - 25, 240, 50)
        hovered = rect.collidepoint(mouse_pos)
        color = (100, 100, 255) if hovered else (60, 60, 60)
        pygame.draw.rect(self.screen, color, rect, border_radius=8)
        label = self.font.render(text, True, (255, 255, 255))
        label_rect = label.get_rect(center=rect.center)
        self.screen.blit(label, label_rect)
        return rect

    def show_action(self, text):
        #展示当前行动信息
        self.action_message = text
        self.action_timer = 45

    def check_explosions_logic(self):
        """比对炸弹快照，触发 UI 特效"""
        current_bombs = set(self.maps.bomb_timers.keys())
        exploded = self.last_bomb_snapshot - current_bombs
        for pos in exploded:
            self.trigger_visual_explosion(pos[0], pos[1])
        self.last_bomb_snapshot = current_bombs

    def handle_ai_turn(self):
        # 只有在游戏状态且当前轮到 AI 时才执行
        if self.state != "game" or self.maps.game_state != PLAYING:
            return

        current_player = self.maps.current_player
        controller = self.game.player_controller.get(current_player)

        # 如果当前玩家由 AI 控制
        if controller:
            if self.ai_delay <= 0:
                action = controller.manipulate(self.maps)

                if self.game.apply_action(action):
                    # 在侧边栏显示 AI 做了什么
                    action_name = self.action_names.get(action, "思考中")
                    self.show_action(f"{controller.name} 执行: {action_name}")

                    self.game.end_turn()
                    self.check_explosions_logic()
                    self.maps.game_state = self.maps.check_win()

                self.ai_delay = 30
            else:
                self.ai_delay -= 1

    def run(self):
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

                if event.type == pygame.MOUSEBUTTONDOWN:
                    if self.state == "menu":
                        self.handle_menu_click(event.pos)
                    elif self.state == "select_ai":
                        self.handle_ai_click(event.pos)

                if event.type == pygame.KEYDOWN and self.state == "game":
                    if event.key == pygame.K_ESCAPE:
                        self.state = "menu"

                    if self.maps.game_state != PLAYING:
                        if event.key == pygame.K_r:
                            self.reset_ui_game_state()
                        continue

                    # 处理人类输入
                    if self.game.player_controller.get(self.maps.current_player) is None:
                        action = None
                        if event.key == pygame.K_w:
                            action = 1
                        elif event.key == pygame.K_s:
                            action = 2
                        elif event.key == pygame.K_a:
                            action = 3
                        elif event.key == pygame.K_d:
                            action = 4
                        elif event.key == pygame.K_SPACE:
                            action = 5
                        elif event.key == pygame.K_e:
                            action = 6

                        if action:
                            if self.game.apply_action(action):
                                self.show_action(f"P{self.maps.current_player}: {self.action_names.get(action)}")
                                self.game.end_turn()
                                self.check_explosions_logic()  # 检测爆炸
                                self.maps.game_state = self.maps.check_win()

            self.screen.fill((0, 0, 0))
            if self.state == "game":
                self.handle_ai_turn()
                self.draw_map()
                self.draw_ui()
                self.draw_game_over()
            elif self.state == "select_ai":
                self.draw_ai_menu()
            elif self.state == "menu":
                self.draw_menu()

            self.draw_message()
            pygame.display.flip()
            self.clock.tick(30)
        pygame.quit()
