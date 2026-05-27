import pygame
from constants import *
import os


class GameUI:
    def __init__(self, game):
        pygame.init()

        self.game = game
        self.maps = game.maps

        self.TILE_SIZE = 50
        self.SIDEBAR_WIDTH = 250  # 加宽侧边栏以显示更多信息
        self.WIDTH = self.maps.size * self.TILE_SIZE + self.SIDEBAR_WIDTH
        self.HEIGHT = self.maps.size * self.TILE_SIZE

        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("炸弹人 - 奶龙 vs 噜噜")
        self.clock = pygame.time.Clock()
        self.running = True

        # 尝试加载中文字体
        try:
            self.font = pygame.font.Font("fonts/msyh.ttc", 20)
            self.small_font = pygame.font.Font("fonts/msyh.ttc", 16)
        except:
            self.font = pygame.font.SysFont("SimHei", 20)
            self.small_font = pygame.font.SysFont("SimHei", 16)

        self.state = "menu"  # menu, select_ai, select_ai_for_p1, select_ai_for_p2, game
        self.temp_message = ""
        self.message_timer = 0
        self.selected_player_for_ai = None  # 当前为哪个玩家选择AI

        # AI选择相关
        self.available_ais = ["RandomAI", "BaselineAI", "MinimaxAI", "OptimizedAI"]
        if self._check_llm_available():
            self.available_ais.append("DeepSeekAI")
        self.selected_ai_index = 0

        # AI配置参数
        self.ai_depth = 3
        self.ai_top_k = 3
        self.ai_radius = 3
        self.ai_model = "deepseek-chat"

        # 配置输入状态
        self.config_mode = None  # None, "depth", "top_k", "radius", "api_key"
        self.config_input = ""

        self.action_message = ""
        self.action_timer = 0
        self.ai_delay = 0
        self.active_explosions = []
        self.last_bomb_snapshot = set()

        self.load_assets()

        self.action_names = {
            1: "上移", 2: "下移", 3: "左移", 4: "右移", 5: "放炸弹", 6: "原地不动"
        }

    def _check_llm_available(self):
        """检查LLM AI是否可用"""
        try:
            from LLM__ai import DeepSeekAgent
            return True
        except ImportError:
            return False

    def _create_ai(self, player, ai_type):
        """根据类型创建AI"""
        if ai_type == "RandomAI":
            from ai import RandomAI
            return RandomAI(player)
        elif ai_type == "BaselineAI":
            from ai import BaselineAI
            return BaselineAI(player)
        elif ai_type == "MinimaxAI":
            try:
                from search_AI import SearchAI
                return SearchAI(player, depth=self.ai_depth)
            except ImportError:
                from ai import BaselineAI
                return BaselineAI(player)
        elif ai_type == "OptimizedAI":
            try:
                from search_opt_ai import HeuristicOptimizedAI
                return HeuristicOptimizedAI(player, depth=self.ai_depth, top_k=self.ai_top_k)
            except ImportError:
                from ai import BaselineAI
                return BaselineAI(player)
        elif ai_type == "DeepSeekAI":
            try:
                from LLM__ai import DeepSeekAgent
                import os
                api_key = os.environ.get("DEEPSEEK_API_KEY")
                if not api_key:
                    # 尝试从配置文件读取
                    try:
                        with open("deepseek_key.txt", "r") as f:
                            api_key = f.read().strip()
                    except:
                        pass

                return DeepSeekAgent(
                    player=player,
                    api_key=api_key,
                    model=self.ai_model,
                    view_radius=self.ai_radius,
                    temperature=0.0,
                    fallback_policy="baseline",
                    verbose=False
                )
            except Exception as e:
                print(f"DeepSeek AI创建失败: {e}")
                from ai import BaselineAI
                return BaselineAI(player)
        return None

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
        base = os.path.dirname(__file__)

        def load(name):
            path = os.path.join(base, "assets", name)
            if os.path.exists(path):
                img = pygame.image.load(path).convert_alpha()
                return pygame.transform.scale(img, (self.TILE_SIZE, self.TILE_SIZE))
            else:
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
        self.screen.blit(self.images[EMPTY], (x, y))
        items = self.maps.cell_items(cell)

        if MONSTER in items and WOOD in items:
            self.screen.blit(self.images[MONSTER], (x, y))
            self.screen.blit(self.images[WOOD], (x, y))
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

        new_explosions = []
        for r, c, t in self.active_explosions:
            self.screen.blit(self.images['EXPLOSION'], (c * self.TILE_SIZE, r * self.TILE_SIZE))
            if t - 1 > 0:
                new_explosions.append((r, c, t - 1))
        self.active_explosions = new_explosions

    def trigger_visual_explosion(self, r, c):
        dirs = [(0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)]
        for dr, dc in dirs:
            for step in range(BOMB_RANGE + 1):
                if dr == 0 and dc == 0 and step > 0:
                    break
                nr, nc = r + dr * step, c + dc * step
                if 0 <= nr < self.maps.size and 0 <= nc < self.maps.size:
                    self.active_explosions.append((nr, nc, 10))
                    cell_items = self.maps.cell_items(self.maps.maps[nr][nc])
                    if IRON in cell_items or WOOD in cell_items:
                        break

    def draw_ui(self):
        sidebar_x = self.maps.size * self.TILE_SIZE
        pygame.draw.rect(self.screen, (40, 40, 50), (sidebar_x, 0, self.SIDEBAR_WIDTH, self.HEIGHT))
        pygame.draw.line(self.screen, (100, 100, 100), (sidebar_x, 0), (sidebar_x, self.HEIGHT), 2)

        # 游戏状态
        text_lines = [
            f"回合: {self.maps.turns}",
            f"当前玩家: P{self.maps.current_player}",
            f"状态: {'进行中' if self.maps.game_state == PLAYING else '已结束'}"
        ]

        y = 15
        for line in text_lines:
            text = self.font.render(line, True, (255, 255, 255))
            self.screen.blit(text, (sidebar_x + 10, y))
            y += 28

        # 玩家控制器信息
        y += 10
        p1_controller = self.game.player_controller.get(PLAYER1)
        p2_controller = self.game.player_controller.get(PLAYER2)

        p1_text = f"P1: {'人类' if p1_controller is None else p1_controller.name[:10]}"
        p2_text = f"P2: {'人类' if p2_controller is None else p2_controller.name[:10]}"

        text = self.small_font.render(p1_text, True, (200, 200, 100))
        self.screen.blit(text, (sidebar_x + 10, y))
        y += 20
        text = self.small_font.render(p2_text, True, (100, 200, 200))
        self.screen.blit(text, (sidebar_x + 10, y))
        y += 25

        # 炸弹信息
        y += 5
        bomb_title = self.small_font.render("--- 炸弹 ---", True, (200, 200, 200))
        self.screen.blit(bomb_title, (sidebar_x + 10, y))
        y += 20

        if not self.maps.bomb_timers:
            none_text = self.small_font.render("无炸弹", True, (150, 150, 150))
            self.screen.blit(none_text, (sidebar_x + 10, y))
        else:
            for pos, timer in list(self.maps.bomb_timers.items())[:5]:
                bomb_info = f"({pos[0]},{pos[1]}):{timer}"
                info_surf = self.small_font.render(bomb_info, True, (255, 150, 150))
                self.screen.blit(info_surf, (sidebar_x + 10, y))
                y += 18

        # 动作消息
        if self.action_timer > 0:
            act_text = self.small_font.render(self.action_message, True, (255, 255, 0))
            self.screen.blit(act_text, (sidebar_x + 10, self.HEIGHT - 35))
            self.action_timer -= 1

    def draw_game_over(self):
        if self.maps.game_state == PLAYING:
            return

        if self.maps.game_state == WIN1:
            result = "玩家1 获胜！ "
        elif self.maps.game_state == WIN2:
            result = "玩家2 获胜！ "
        else:
            result = "平局！"

        text = self.font.render(result, True, (255, 50, 50))
        rect = text.get_rect(center=((self.maps.size * self.TILE_SIZE) // 2, self.HEIGHT // 2))
        pygame.draw.rect(self.screen, (0, 0, 0), rect.inflate(20, 10))
        self.screen.blit(text, rect)

        # 提示重置
        hint = self.small_font.render("按 R 键重新开始 | ESC 返回菜单", True, (200, 200, 200))
        hint_rect = hint.get_rect(center=((self.maps.size * self.TILE_SIZE) // 2, self.HEIGHT // 2 + 40))
        self.screen.blit(hint, hint_rect)

    def draw_menu(self):
        self.screen.fill((20, 20, 30))
        mouse_pos = pygame.mouse.get_pos()

        # 标题
        title = self.font.render("炸弹人策略博弈游戏", True, (255, 200, 100))
        title_rect = title.get_rect(center=(self.WIDTH // 2, 60))
        self.screen.blit(title, title_rect)

        self.menu_buttons = []
        options = [
            ("人人对战", "human_vs_human"),
            ("人机对战", "human_vs_ai"),
            ("机人对战", "ai_vs_human"),
            ("AI对战", "ai_vs_ai"),
            ("退出", "exit")
        ]

        start_y = 150
        for i, (label, mode) in enumerate(options):
            rect = self.draw_button(label, start_y + i * 65, mouse_pos, width=250)
            self.menu_buttons.append((rect, mode))

    def draw_ai_select_menu(self, player_num):
        """AI选择菜单"""
        self.screen.fill((20, 20, 30))
        mouse_pos = pygame.mouse.get_pos()

        title = self.font.render(f"为玩家{player_num}选择AI", True, (255, 200, 100))
        title_rect = title.get_rect(center=(self.WIDTH // 2, 50))
        self.screen.blit(title, title_rect)

        self.ai_buttons = []
        start_y = 120
        for i, ai_name in enumerate(self.available_ais):
            rect = self.draw_button(ai_name, start_y + i * 55, mouse_pos, width=280)
            self.ai_buttons.append((rect, ai_name))

        # 配置信息显示
        y = start_y + len(self.available_ais) * 55 + 20
        config_text = f"当前配置: 深度={self.ai_depth} | K={self.ai_top_k} | 视野={self.ai_radius}"
        if self.ai_model == "deepseek-v4-pro":
            config_text += " | Pro"

        cfg_surf = self.small_font.render(config_text, True, (150, 150, 150))
        cfg_rect = cfg_surf.get_rect(center=(self.WIDTH // 2, y))
        self.screen.blit(cfg_surf, cfg_rect)

        # 配置按钮
        y += 35
        config_rect = self.draw_button("⚙高级配置", y, mouse_pos, width=200, height=35)
        self.ai_buttons.append((config_rect, "config"))

        y += 50
        back_rect = self.draw_button("◀ 返回", y, mouse_pos, width=150, height=35)
        self.ai_buttons.append((back_rect, "back"))

    def draw_config_menu(self):
        """高级配置菜单"""
        self.screen.fill((20, 20, 30))
        mouse_pos = pygame.mouse.get_pos()

        title = self.font.render("AI 高级配置", True, (255, 200, 100))
        title_rect = title.get_rect(center=(self.WIDTH // 2, 50))
        self.screen.blit(title, title_rect)

        # 配置选项
        options = [
            (f"搜索深度: {self.ai_depth}", "depth", "1-5，越大越智能但越慢"),
            (f"候选动作数 K: {self.ai_top_k}", "top_k", "1-5，越小越快"),
            (f"视野半径: {self.ai_radius}", "radius", "2-5，越大看得越远"),
            (f"DeepSeek模型: {self.ai_model}", "model", "flash/pro/chat"),
        ]

        self.config_buttons = []
        start_y = 120
        for i, (label, key, hint) in enumerate(options):
            rect = self.draw_button(label, start_y + i * 55, mouse_pos, width=350)
            self.config_buttons.append((rect, key, hint))

        # 输入提示
        if self.config_mode:
            hint_text = f"输入新的{self.config_mode}值 (当前: {self._get_config_value()}): {self.config_input}_"
            hint_surf = self.small_font.render(hint_text, True, (255, 255, 100))
            hint_rect = hint_surf.get_rect(center=(self.WIDTH // 2, start_y + 250))
            self.screen.blit(hint_surf, hint_rect)

        y = start_y + 220
        back_rect = self.draw_button("◀ 返回", y, mouse_pos, width=150, height=35)
        self.config_buttons.append((back_rect, "back", None))

    def _get_config_value(self):
        if self.config_mode == "depth":
            return self.ai_depth
        elif self.config_mode == "top_k":
            return self.ai_top_k
        elif self.config_mode == "radius":
            return self.ai_radius
        elif self.config_mode == "model":
            return self.ai_model
        return ""

    def handle_config_click(self, pos):
        for rect, key, hint in self.config_buttons:
            if rect.collidepoint(pos):
                if key == "back":
                    self.config_mode = None
                    self.config_input = ""
                    self.state = "select_ai"
                else:
                    self.config_mode = key
                    self.config_input = ""
                return True
        return False

    def handle_config_input(self, event):
        if event.key == pygame.K_RETURN:
            try:
                if self.config_mode == "depth":
                    val = int(self.config_input)
                    self.ai_depth = max(1, min(5, val))
                elif self.config_mode == "top_k":
                    val = int(self.config_input)
                    self.ai_top_k = max(1, min(5, val))
                elif self.config_mode == "radius":
                    val = int(self.config_input)
                    self.ai_radius = max(2, min(5, val))
                elif self.config_mode == "model":
                    model_input = self.config_input.lower()
                    if model_input in ["flash", "deepseek-v4-flash", "v4-flash"]:
                        self.ai_model = "deepseek-v4-flash"
                    elif model_input in ["pro", "deepseek-v4-pro", "v4-pro"]:
                        self.ai_model = "deepseek-v4-pro"
                    elif model_input in ["chat", "deepseek-chat"]:
                        self.ai_model = "deepseek-chat"
            except:
                pass
            self.config_mode = None
            self.config_input = ""
        elif event.key == pygame.K_BACKSPACE:
            self.config_input = self.config_input[:-1]
        else:
            if event.unicode.isprintable():
                self.config_input += event.unicode

    def handle_menu_click(self, pos):
        for rect, mode in self.menu_buttons:
            if rect.collidepoint(pos):
                if mode == "exit":
                    self.running = False
                elif mode == "human_vs_human":
                    self.game.game_mode = mode
                    self.game.player_controller[PLAYER1] = None
                    self.game.player_controller[PLAYER2] = None
                    self.reset_ui_game_state()
                    self.state = "game"
                elif mode == "human_vs_ai":
                    self.game.player_controller[PLAYER1] = None
                    self.selected_player_for_ai = PLAYER2
                    self.state = "select_ai"
                elif mode == "ai_vs_human":
                    self.game.player_controller[PLAYER2] = None
                    self.selected_player_for_ai = PLAYER1
                    self.state = "select_ai"
                elif mode == "ai_vs_ai":
                    self.selected_player_for_ai = PLAYER1
                    self.state = "select_ai_for_p1"
                return True
        return False

    def handle_ai_select_click(self, pos):
        for rect, ai_name in self.ai_buttons:
            if rect.collidepoint(pos):
                if ai_name == "back":
                    self.state = "menu"
                elif ai_name == "config":
                    self.state = "config_menu"
                else:
                    # 创建AI并分配
                    ai = self._create_ai(self.selected_player_for_ai, ai_name)
                    if ai:
                        self.game.player_controller[self.selected_player_for_ai] = ai

                        # 如果是AI对战，需要继续选择第二个AI
                        if self.state == "select_ai_for_p1":
                            self.selected_player_for_ai = PLAYER2
                            self.state = "select_ai_for_p2"
                        else:
                            self.reset_ui_game_state()
                            self.state = "game"
                return True
        return False

    def draw_message(self):
        if self.message_timer > 0:
            label = self.font.render(self.temp_message, True, (255, 0, 0))
            rect = label.get_rect(center=(self.WIDTH // 2, self.HEIGHT - 50))
            self.screen.blit(label, rect)
            self.message_timer -= 1

    def draw_button(self, text, y, mouse_pos, width=200, height=45):
        rect = pygame.Rect(self.WIDTH // 2 - width // 2, y, width, height)
        hovered = rect.collidepoint(mouse_pos)
        color = (80, 80, 200) if hovered else (50, 50, 80)
        pygame.draw.rect(self.screen, color, rect, border_radius=10)
        pygame.draw.rect(self.screen, (150, 150, 200), rect, 2, border_radius=10)
        label = self.font.render(text, True, (255, 255, 255))
        label_rect = label.get_rect(center=rect.center)
        self.screen.blit(label, label_rect)
        return rect

    def show_action(self, text):
        self.action_message = text
        self.action_timer = 60

    def check_explosions_logic(self):
        current_bombs = set(self.maps.bomb_timers.keys())
        exploded = self.last_bomb_snapshot - current_bombs
        for pos in exploded:
            self.trigger_visual_explosion(pos[0], pos[1])
        self.last_bomb_snapshot = current_bombs

    def handle_ai_turn(self):
        if self.state != "game" or self.maps.game_state != PLAYING:
            return

        current_player = self.maps.current_player
        controller = self.game.player_controller.get(current_player)

        if controller:
            if self.ai_delay <= 0:
                try:
                    action = controller.manipulate(self.maps)

                    if self.game.apply_action(action):
                        action_name = self.action_names.get(action, "思考中")
                        self.show_action(f"{controller.name}: {action_name}")

                        self.game.end_turn()
                        self.check_explosions_logic()
                        self.maps.game_state = self.maps.check_win()
                except Exception as e:
                    print(f"AI执行错误: {e}")
                    # 出错时跳过回合
                    self.game.end_turn()

                self.ai_delay = 15  # 减少延迟，提升流畅度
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
                    elif self.state == "select_ai" or self.state == "select_ai_for_p1" or self.state == "select_ai_for_p2":
                        self.handle_ai_select_click(event.pos)
                    elif self.state == "config_menu":
                        self.handle_config_click(event.pos)

                if event.type == pygame.KEYDOWN:
                    if self.state == "game":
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
                                    self.check_explosions_logic()
                                    self.maps.game_state = self.maps.check_win()

                    elif self.state == "config_menu" and self.config_mode:
                        self.handle_config_input(event)

            self.screen.fill((0, 0, 0))

            if self.state == "game":
                self.handle_ai_turn()
                self.draw_map()
                self.draw_ui()
                self.draw_game_over()
            elif self.state == "select_ai":
                self.draw_ai_select_menu(self.selected_player_for_ai)
            elif self.state == "select_ai_for_p1":
                self.draw_ai_select_menu(1)
            elif self.state == "select_ai_for_p2":
                self.draw_ai_select_menu(2)
            elif self.state == "config_menu":
                self.draw_config_menu()
            elif self.state == "menu":
                self.draw_menu()

            self.draw_message()
            pygame.display.flip()
            self.clock.tick(30)

        pygame.quit()
