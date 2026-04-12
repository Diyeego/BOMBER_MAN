import ai
from maps import Maps
import os
from constants import *
import time

class Game:
    def __init__(self):
        self.maps = Maps()
        self.running=True
        self.game_mode='human_vs_human'
        self.player_controller={PLAYER1:None,PLAYER2:None}
        self.ai_think_time=2.0

    def clear_screen(self):
        # Windows
        if os.name == 'nt':
            os.system('cls')
        # Linux, macOS, Unix
        else:
            os.system('clear')

    def set_up_mode(self):
        #设置游戏模式
        self.clear_screen()
        print("输入1：人人对战；输入2：人机对战；输入3：机人对战；输入4：返回上一级")
        while True:
            choice=input("请输入1，2，3，4")
            if choice=="1":
                self.game_mode = "human_vs_human"
                print("人人对决！")
                break
            elif choice=="2":
                self.game_mode = "human_vs_ai"
                self.player_controller[PLAYER2]=self.choose_difficulty(PLAYER2)
                print("人机对战！")
                break
            elif choice=="3":
                self.game_mode = "ai_vs_human"
                self.player_controller[PLAYER1]=self.choose_difficulty(PLAYER1)
                print("机人对战！")
                break
            elif choice=="4":
                return False
            else:
                print("无效输入，请重新进行")

        input("按下回车，开始游戏")
        return True

    def choose_difficulty(self,player):
        print(f'为AI{player}选择控制方式：')
        print("1. random")
        print("2. baseline")

        while True:
            choice=input("请输入1-2").strip()
            if choice=="1":
                return ai.RandomAI(player)
            elif choice=="2":
                return ai.BaselineAI(player)
            else:
                print("输入无效！")

    def handle_game_over(self):
        #处理游戏结束
        print('\n'+'='*60)
        if self.maps.game_state==WIN1:
            print("恭喜！是玩家1的胜利")
        elif self.maps.game_state==WIN2:
            print("恭喜！是玩家2的胜利")
        else:
            print("平局！")

        while True:
            print("\n输入1：重新开始；输入2：退出")
            choice=int(input())
            if choice==1:
                self.maps.reset_map()
                self.clear_screen()
                self.maps.print_map()
                self.maps.print_game_status()
                break
            elif choice==2:
                print("感谢游玩，再见！")
                self.running=False
                break

    def apply_action(self,choice):
        acted=False
        if choice in [1,2,3,4]:
            acted=self.maps.make_move(self.maps.current_player,DIRECTIONS[choice-1])
        elif choice==5:
            acted=self.maps.set_bomb()
        elif choice==6:
            acted=True

        return acted

    def run(self):
        #游戏运行本体
        if not self.set_up_mode():
            return

        self.clear_screen()
        self.maps.print_map()
        while self.running:
            self.maps.game_state=self.maps.check_win()
            self.maps.print_game_status()
            if self.maps.game_state!=PLAYING:
                self.handle_game_over()
                continue
            current=self.maps.current_player
            controller=self.player_controller[current]

            while True:
                if controller is None:
                    choice=self.get_human_choice()
                else:
                    choice=self.get_ai_choice(controller)

                acted=self.apply_action(choice)
                if acted:
                    break
                if controller is None:
                    print("该操作无效，请重新输入")
                else:
                    print("AI产生了非法行为")
                    choice=6
                    acted=self.apply_action(choice)
                    if acted:
                        break
            self.end_turn()
            self.clear_screen()
            self.maps.print_map()

    def get_human_choice(self):
        print("输入1上 2下 3左 4右 5放炸弹 6不动")
        while True:
            try:
                choice=int(input().strip())
                if choice in [1,2,3,4,5,6]:
                    return choice
            except ValueError:
                pass
            print("输入无效，请重新输入")

    def get_ai_choice(self,controller):
        #获取ai的选择，使run函数更加工整
        action_names = {
            1: "上移",
            2: "下移",
            3: "左移",
            4: "右移",
            5: "放炸弹",
            6: "原地不动"
        }

        print(f"{controller.name} 正在思考...")
        time.sleep(self.ai_think_time)

        choice = controller.manipulate(self.maps)
        print(f"{controller.name} 选择了：{action_names.get(choice, '未知动作')}")
        return choice

    def end_turn(self):
        #简化run函数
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
    game=Game()
    print("选择模式：")
    print("  1. 经典模式")
    print("  2. 技能模式")
    print("  3. 退出")

    try:
        choice = int(input("请输入1-3").strip())
        if choice == 1:
            game.run()
        elif choice == 2:
            print("开发中！")
        elif choice==3:
            print("再见！")
        else:
            print("无效选择，程序退出")

    except (EOFError, KeyboardInterrupt):
        print("\n\n程序被用户中断")

if __name__ == "__main__":
    main()