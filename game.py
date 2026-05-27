import ai
from maps import Maps
import os
from constants import *
import time

# 尝试导入LLM AI和搜索AI
try:
    from LLM__ai import DeepSeekAgent, create_deepseek_agent

    _HAS_LLM_AI = True
except ImportError:
    _HAS_LLM_AI = False
    print("警告: LLM__ai.py 未找到，DeepSeek AI 不可用")

try:
    from search_AI import SearchAI

    _HAS_SEARCH_AI = True
except ImportError:
    _HAS_SEARCH_AI = False
    print("警告: search_AI.py 未找到，搜索AI不可用")

try:
    from search_opt_ai import SearchOptimizedAI, HeuristicOptimizedAI

    _HAS_OPT_AI = True
except ImportError:
    _HAS_OPT_AI = False
    print("警告: search_opt_ai.py 未找到，优化搜索AI不可用")


class Game:
    def __init__(self):
        self.maps = Maps()
        self.running = True
        self.game_mode = 'human_vs_human'
        self.player_controller = {PLAYER1: None, PLAYER2: None}
        self.ai_think_time = 1.0  # 减少思考时间，提升体验

        # AI配置（用于GUI设置）
        self.ai_config = {
            PLAYER1: {'type': None, 'params': {}},
            PLAYER2: {'type': None, 'params': {}}
        }

    def clear_screen(self):
        # Windows
        if os.name == 'nt':
            os.system('cls')
        # Linux, macOS, Unix
        else:
            os.system('clear')

    def set_up_mode(self):
        # 设置游戏模式
        self.clear_screen()
        print("=" * 50)
        print("          炸弹人游戏 - 模式选择")
        print("=" * 50)
        print("1. 人人对战")
        print("2. 人机对战 (玩家1 vs AI)")
        print("3. 机人对战 (AI vs 玩家2)")
        print("4. AI对战 (AI vs AI)")
        print("5. 返回上一级")
        print("=" * 50)

        while True:
            choice = input("请输入1-5: ").strip()
            if choice == "1":
                self.game_mode = "human_vs_human"
                self.player_controller[PLAYER1] = None
                self.player_controller[PLAYER2] = None
                print("\n人人对战模式已启动！")
                break
            elif choice == "2":
                self.game_mode = "human_vs_ai"
                self.player_controller[PLAYER1] = None
                self.player_controller[PLAYER2] = self.choose_ai(PLAYER2)
                print("\n人机对战模式已启动！")
                break
            elif choice == "3":
                self.game_mode = "ai_vs_human"
                self.player_controller[PLAYER1] = self.choose_ai(PLAYER1)
                self.player_controller[PLAYER2] = None
                print("\n机人对战模式已启动！")
                break
            elif choice == "4":
                self.game_mode = "ai_vs_ai"
                print("\n请为玩家1选择AI:")
                self.player_controller[PLAYER1] = self.choose_ai(PLAYER1)
                print("\n请为玩家2选择AI:")
                self.player_controller[PLAYER2] = self.choose_ai(PLAYER2)
                print("\nAI对战模式已启动！")
                break
            elif choice == "5":
                return False
            else:
                print("无效输入，请重新输入")

        input("\n按下回车，开始游戏...")
        return True

    def choose_ai(self, player):
        """为指定玩家选择AI类型"""
        print(f"\n--- 为玩家{player}选择AI ---")
        print("1. RandomAI (随机行动)")
        print("2. BaselineAI (基础避险AI)")
        print("3. MinimaxAI (搜索AI - 深度3)")
        print("4. OptimizedAI (优化搜索AI - 深度3)")

        # 检查DeepSeek是否可用
        if _HAS_LLM_AI:
            print("5. DeepSeekAI (大语言模型AI)")

        while True:
            choice = input("请输入1-5: ").strip()

            if choice == "1":
                return ai.RandomAI(player)
            elif choice == "2":
                return ai.BaselineAI(player)
            elif choice == "3" and _HAS_SEARCH_AI:
                depth = self._get_search_depth()
                return SearchAI(player, depth=depth)
            elif choice == "4" and _HAS_OPT_AI:
                depth = self._get_search_depth()
                top_k = self._get_top_k()
                return HeuristicOptimizedAI(player, depth=depth, top_k=top_k)
            elif choice == "5" and _HAS_LLM_AI:
                return self._create_deepseek_ai(player)
            else:
                print("无效输入或AI不可用，请重新选择")

    def _get_search_depth(self):
        """获取搜索深度"""
        print("  搜索深度 (推荐2-4，越大越慢): ", end="")
        try:
            depth = int(input().strip())
            return max(1, min(5, depth))
        except:
            print("  使用默认深度3")
            return 3

    def _get_top_k(self):
        """获取候选动作数"""
        print("  候选动作数 (推荐2-4，越小越快): ", end="")
        try:
            top_k = int(input().strip())
            return max(1, min(5, top_k))
        except:
            print("  使用默认值3")
            return 3

    def _create_deepseek_ai(self, player):
        """创建DeepSeek AI"""
        print("\n  DeepSeek AI 配置:")
        print("  1. 使用环境变量 DEEPSEEK_API_KEY")
        print("  2. 手动输入API Key")

        choice = input("  请选择 (1/2): ").strip()

        api_key = None
        if choice == "2":
            api_key = input("  请输入DeepSeek API Key: ").strip()
            if not api_key:
                print("  API Key不能为空，使用BaselineAI作为回退")
                return ai.BaselineAI(player)

        print("  模型选择:")
        print("  1. deepseek-chat (推荐)")
        print("  2. deepseek-v4-flash (推理模型，通常更慢)")
        print("  3. deepseek-v4-pro (更强，通常更慢)")
        model_choice = input("  请选择 (1/2/3): ").strip()
        if model_choice == "2":
            model = "deepseek-v4-flash"
        elif model_choice == "3":
            model = "deepseek-v4-pro"
        else:
            model = "deepseek-chat"

        print("  视野半径 (3-5，越大越慢): ", end="")
        try:
            radius = int(input().strip())
            radius = max(2, min(5, radius))
        except:
            radius = 3

        verbose = input("  是否显示详细日志? (y/n): ").strip().lower() == 'y'

        try:
            agent = DeepSeekAgent(
                player=player,
                api_key=api_key,
                model=model,
                view_radius=radius,
                temperature=0.0,
                fallback_policy="baseline",
                verbose=verbose
            )
            print(f"  DeepSeek AI 创建成功！模型: {model}")
            return agent
        except Exception as e:
            print(f"  DeepSeek AI 创建失败: {e}")
            print("  使用BaselineAI作为回退")
            return ai.BaselineAI(player)

    def handle_game_over(self):
        # 处理游戏结束
        print('\n' + '=' * 60)
        if self.maps.game_state == WIN1:
            print("🎉 恭喜！玩家1获得胜利！ 🎉")
        elif self.maps.game_state == WIN2:
            print("🎉 恭喜！玩家2获得胜利！ 🎉")
        else:
            print("🤝 平局！ 🤝")

        # 打印AI统计信息（如果有）
        self._print_ai_stats()

        while True:
            print("\n1. 重新开始")
            print("2. 返回主菜单")
            print("3. 退出游戏")
            try:
                choice = int(input().strip())
                if choice == 1:
                    self.maps.reset_map()
                    self.clear_screen()
                    self.maps.print_map()
                    self.maps.print_game_status()
                    break
                elif choice == 2:
                    self.running = False
                    return
                elif choice == 3:
                    print("感谢游玩，再见！")
                    self.running = False
                    return
                else:
                    print("无效输入")
            except ValueError:
                print("请输入数字")

    def _print_ai_stats(self):
        """打印AI统计信息"""
        for player, controller in self.player_controller.items():
            if controller and hasattr(controller, 'get_stats'):
                stats = controller.get_stats()
                print(f"\n--- AI{player} 统计 ---")
                for key, value in stats.items():
                    print(f"  {key}: {value}")

    def apply_action(self, choice):
        acted = False
        if choice in [1, 2, 3, 4]:
            acted = self.maps.make_move(self.maps.current_player, DIRECTIONS[choice - 1])
        elif choice == 5:
            acted = self.maps.set_bomb()
        elif choice == 6:
            acted = True
        return acted

    def run(self):
        # 游戏运行本体
        if not self.set_up_mode():
            return

        self.clear_screen()
        self.maps.print_map()

        while self.running:
            self.maps.game_state = self.maps.check_win()
            self.maps.print_game_status()

            if self.maps.game_state != PLAYING:
                self.handle_game_over()
                continue

            current = self.maps.current_player
            controller = self.player_controller[current]

            while True:
                if controller is None:
                    choice = self.get_human_choice()
                else:
                    choice = self.get_ai_choice(controller)

                acted = self.apply_action(choice)
                if acted:
                    break
                if controller is None:
                    print("该操作无效，请重新输入")
                else:
                    print("AI产生了非法行为，强制跳过")
                    choice = 6
                    acted = self.apply_action(choice)
                    if acted:
                        break

            self.end_turn()
            self.clear_screen()
            self.maps.print_map()

    def get_human_choice(self):
        print("\n" + "=" * 40)
        print("  操作说明:")
        print("    1: 上移    2: 下移")
        print("    3: 左移    4: 右移")
        print("    5: 放炸弹  6: 不动")
        print("=" * 40)

        while True:
            try:
                choice = int(input("请输入操作: ").strip())
                if choice in [1, 2, 3, 4, 5, 6]:
                    return choice
            except ValueError:
                pass
            print("输入无效，请重新输入 (1-6)")

    def get_ai_choice(self, controller):
        # 获取ai的选择
        action_names = {
            1: "上移",
            2: "下移",
            3: "左移",
            4: "右移",
            5: "放炸弹",
            6: "原地不动"
        }

        print(f"\n{controller.name} 正在思考...")

        # 如果是DeepSeek AI，不需要额外等待（API调用本身有延迟）
        if not hasattr(controller, 'model'):  # 不是LLM AI
            time.sleep(self.ai_think_time)

        choice = controller.manipulate(self.maps)
        print(f"{controller.name} 选择了：{action_names.get(choice, '未知动作')}")
        return choice

    def end_turn(self):
        # 简化run函数
        self.maps.current_player = PLAYER1 if self.maps.current_player == PLAYER2 else PLAYER2
        self.maps.tick_bombs()
        self.maps.check_crack_kill(PLAYER1)
        self.maps.check_crack_kill(PLAYER2)
        self.maps.turns += 1
        self.maps.monster_move()
        self.maps.check_crack_kill(PLAYER1)
        self.maps.check_crack_kill(PLAYER2)
        self.maps.game_state = self.maps.check_win()


def main():
    game = Game()
    print("=" * 50)
    print("       炸弹人策略博弈游戏")
    print("=" * 50)
    print("  1. 经典模式（命令行）")
    print("  2. 图形界面模式")
    print("  3. 退出")
    print("=" * 50)

    try:
        choice = input("请选择模式 (1-3): ").strip()
        if choice == "1":
            game.run()
        elif choice == "2":
            # 导入并运行GUI
            try:
                from ui import GameUI
                ui = GameUI(game)
                ui.run()
            except ImportError:
                print("UI模块未找到，请确保ui.py存在")
                print("pygame是否已安装？运行: pip install pygame")
        elif choice == "3":
            print("再见！")
        else:
            print("无效选择，程序退出")

    except (EOFError, KeyboardInterrupt):
        print("\n\n程序被用户中断")


if __name__ == "__main__":
    main()
