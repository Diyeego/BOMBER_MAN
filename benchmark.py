#!/usr/bin/env python
# test_ai_benchmark.py
# 炸弹人AI性能测试与可视化脚本
# 运行后会生成测试报告和图表

import os
import sys
import json
import time
import random
import copy
from datetime import datetime
from collections import defaultdict

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 导入游戏模块
from constants import *
from maps import Maps
from ai import RandomAI, BaselineAI
from search_AI import SearchAI
from search_opt_ai import SearchOptimizedAI, HeuristicOptimizedAI

# 尝试导入LLM AI
try:
    from LLM__ai import DeepSeekAgent, create_deepseek_agent

    HAS_LLM = True
except ImportError:
    HAS_LLM = False
    print("警告: LLM__ai.py 未找到，LLM AI 不可用")


def has_deepseek_key():
    if os.environ.get('DEEPSEEK_API_KEY'):
        return True
    return os.path.exists('deepseek_key.txt')


class AIBattleTester:
    """
    AI对战测试器
    支持多轮对战、统计胜率、生成图表
    """

    def __init__(self, num_maps=10, output_dir="./test_results"):
        self.num_maps = num_maps
        self.output_dir = output_dir
        self.test_maps = []
        self.results = {}

        # 创建输出目录
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # 生成测试地图
        self._generate_test_maps()

    def _generate_test_maps(self):
        """生成多个固定种子的测试地图"""
        print(f"生成 {self.num_maps} 个测试地图...")

        for seed in range(self.num_maps):
            random.seed(seed)
            m = Maps()
            # 确保地图生成可重现
            m.generate_wood()
            m.generate_monster()
            self.test_maps.append(m)

        random.seed(None)
        print(f"地图生成完成\n")

    def _run_single_game(self, map_idx, ai1, ai2, max_turns=200, verbose=False):
        """
        运行单局AI对战

        参数:
            map_idx: 地图索引
            ai1: 玩家1的AI
            ai2: 玩家2的AI
            max_turns: 最大回合数
            verbose: 是否打印详细信息

        返回:
            dict: 对战结果
        """
        maps = copy.deepcopy(self.test_maps[map_idx])
        maps.current_player = random.choice([PLAYER1, PLAYER2])  # 随机先手

        turns = 0
        winner = None
        action_history = []

        # 重置AI统计
        if hasattr(ai1, 'reset_stats'):
            ai1.reset_stats()
        if hasattr(ai2, 'reset_stats'):
            ai2.reset_stats()

        while turns < max_turns:
            current = maps.current_player

            # 获取AI动作
            if current == PLAYER1:
                action = ai1.manipulate(maps)
                action_history.append(('P1', action, turns))
            else:
                action = ai2.manipulate(maps)
                action_history.append(('P2', action, turns))

            # 执行动作
            self._apply_action(maps, current, action)

            # 回合结束
            maps.current_player = PLAYER1 if current == PLAYER2 else PLAYER2
            maps.tick_bombs()
            maps.check_crack_kill(PLAYER1)
            maps.check_crack_kill(PLAYER2)
            maps.turns += 1
            maps.monster_move()
            maps.check_crack_kill(PLAYER1)
            maps.check_crack_kill(PLAYER2)

            # 检查胜负
            state = maps.check_win()
            if state == WIN1:
                winner = PLAYER1
                break
            elif state == WIN2:
                winner = PLAYER2
                break
            elif state == DRAW:
                winner = None
                break

            turns += 1

        if turns >= max_turns:
            maps.game_state = DRAW

        # 收集统计信息
        result = {
            'map_idx': map_idx,
            'winner': winner,
            'turns': turns,
            'action_history': action_history[-20:],  # 最后20步
            'ai1_stats': ai1.get_stats() if hasattr(ai1, 'get_stats') else {},
            'ai2_stats': ai2.get_stats() if hasattr(ai2, 'get_stats') else {},
            'final_state': maps.game_state
        }

        return result

    def _apply_action(self, maps, player, action):
        """执行动作"""
        if action in [1, 2, 3, 4]:
            maps.make_move(player, DIRECTIONS[action - 1])
        elif action == 5:
            maps.set_bomb()
        # action == 6 什么都不做

    def run_battle(self, ai1_config, ai2_config, num_games=None, verbose=False):
        """
        运行AI对战

        参数:
            ai1_config: AI1配置 {'name': 'BaselineAI', 'player': PLAYER1, 'params': {}}
            ai2_config: AI2配置
            num_games: 游戏局数（默认使用所有地图）
            verbose: 是否打印详细信息

        返回:
            dict: 对战统计结果
        """
        if num_games is None:
            num_games = self.num_maps

        print(f"\n开始对战: {ai1_config['name']} vs {ai2_config['name']}")
        print(f"   地图数: {num_games}\n")

        results = []
        wins = {PLAYER1: 0, PLAYER2: 0, None: 0}

        progress_step = max(1, num_games // 10)

        for i in range(num_games):
            # 创建AI实例
            ai1 = self._create_ai(ai1_config)
            ai2 = self._create_ai(ai2_config)

            # 运行游戏
            result = self._run_single_game(i % self.num_maps, ai1, ai2, verbose=verbose)
            results.append(result)

            # 统计胜场
            wins[result['winner']] += 1

            # 进度显示
            if (i + 1) % progress_step == 0 or i == num_games - 1:
                print(
                    f"   进度: {i + 1}/{num_games} | P1胜: {wins[PLAYER1]} | P2胜: {wins[PLAYER2]} | 平局: {wins[None]}")

        # 计算统计
        stats = self._calculate_stats(results, ai1_config, ai2_config)

        return stats

    def _create_ai(self, config):
        """根据配置创建AI实例"""
        name = config['name']
        player = config.get('player', PLAYER1)
        params = config.get('params', {})

        if name == 'RandomAI':
            return RandomAI(player)
        elif name == 'BaselineAI':
            return BaselineAI(player)
        elif name == 'SearchAI':
            depth = params.get('depth', 3)
            return SearchAI(player, depth=depth)
        elif name == 'OptimizedAI':
            depth = params.get('depth', 3)
            top_k = params.get('top_k', 3)
            return HeuristicOptimizedAI(player, depth=depth, top_k=top_k)
        elif name == 'DeepSeekAI' and HAS_LLM:
            api_key = params.get('api_key', os.environ.get('DEEPSEEK_API_KEY'))
            model = params.get('model', 'deepseek-chat')
            view_radius = params.get('view_radius', 3)
            return DeepSeekAgent(
                player=player,
                api_key=api_key,
                model=model,
                view_radius=view_radius,
                temperature=0.0,
                verbose=params.get('verbose', False)
            )
        else:
            raise ValueError(f"未知的AI类型: {name}")

    def _calculate_stats(self, results, ai1_config, ai2_config):
        """计算对战统计"""
        total = len(results)
        wins_p1 = sum(1 for r in results if r['winner'] == PLAYER1)
        wins_p2 = sum(1 for r in results if r['winner'] == PLAYER2)
        draws = sum(1 for r in results if r['winner'] is None)

        # 计算平均回合数
        avg_turns = sum(r['turns'] for r in results) / total

        # 收集AI统计信息
        ai1_nodes = []
        ai1_times = []
        ai1_depths = []
        ai1_tokens = []
        ai1_llm_success = []
        ai1_llm_illegal = []
        ai1_llm_fallback = []
        ai2_nodes = []
        ai2_times = []
        ai2_depths = []
        ai2_tokens = []
        ai2_llm_success = []
        ai2_llm_illegal = []
        ai2_llm_fallback = []

        for r in results:
            if 'total_nodes' in r['ai1_stats']:
                ai1_nodes.append(r['ai1_stats']['total_nodes'])
            if 'avg_decision_time' in r['ai1_stats']:
                ai1_times.append(r['ai1_stats']['avg_decision_time'])
            elif 'avg_time' in r['ai1_stats']:
                ai1_times.append(r['ai1_stats']['avg_time'])
            if 'last_depth_reached' in r['ai1_stats']:
                ai1_depths.append(r['ai1_stats']['last_depth_reached'])
            if 'avg_tokens_per_call' in r['ai1_stats']:
                ai1_tokens.append(r['ai1_stats']['avg_tokens_per_call'])
            if 'success_rate' in r['ai1_stats']:
                ai1_llm_success.append(r['ai1_stats']['success_rate'])
            if 'illegal_action_rate' in r['ai1_stats']:
                ai1_llm_illegal.append(r['ai1_stats']['illegal_action_rate'])
            if 'fallback_rate' in r['ai1_stats']:
                ai1_llm_fallback.append(r['ai1_stats']['fallback_rate'])
            if 'total_nodes' in r['ai2_stats']:
                ai2_nodes.append(r['ai2_stats']['total_nodes'])
            if 'avg_decision_time' in r['ai2_stats']:
                ai2_times.append(r['ai2_stats']['avg_decision_time'])
            elif 'avg_time' in r['ai2_stats']:
                ai2_times.append(r['ai2_stats']['avg_time'])
            if 'last_depth_reached' in r['ai2_stats']:
                ai2_depths.append(r['ai2_stats']['last_depth_reached'])
            if 'avg_tokens_per_call' in r['ai2_stats']:
                ai2_tokens.append(r['ai2_stats']['avg_tokens_per_call'])
            if 'success_rate' in r['ai2_stats']:
                ai2_llm_success.append(r['ai2_stats']['success_rate'])
            if 'illegal_action_rate' in r['ai2_stats']:
                ai2_llm_illegal.append(r['ai2_stats']['illegal_action_rate'])
            if 'fallback_rate' in r['ai2_stats']:
                ai2_llm_fallback.append(r['ai2_stats']['fallback_rate'])

        stats = {
            'ai1_name': ai1_config['name'],
            'ai2_name': ai2_config['name'],
            'total_games': total,
            'wins_p1': wins_p1,
            'wins_p2': wins_p2,
            'draws': draws,
            'win_rate_p1': wins_p1 / total * 100,
            'win_rate_p2': wins_p2 / total * 100,
            'draw_rate': draws / total * 100,
            'avg_turns': avg_turns,
            'ai1_avg_nodes': sum(ai1_nodes) / len(ai1_nodes) if ai1_nodes else 0,
            'ai2_avg_nodes': sum(ai2_nodes) / len(ai2_nodes) if ai2_nodes else 0,
            'ai1_avg_time_ms': (sum(ai1_times) / len(ai1_times) * 1000) if ai1_times else 0,
            'ai2_avg_time_ms': (sum(ai2_times) / len(ai2_times) * 1000) if ai2_times else 0,
            'ai1_avg_depth': sum(ai1_depths) / len(ai1_depths) if ai1_depths else 0,
            'ai2_avg_depth': sum(ai2_depths) / len(ai2_depths) if ai2_depths else 0,
            'ai1_avg_tokens': sum(ai1_tokens) / len(ai1_tokens) if ai1_tokens else 0,
            'ai2_avg_tokens': sum(ai2_tokens) / len(ai2_tokens) if ai2_tokens else 0,
            'ai1_llm_success_rate': sum(ai1_llm_success) / len(ai1_llm_success) * 100 if ai1_llm_success else 0,
            'ai2_llm_success_rate': sum(ai2_llm_success) / len(ai2_llm_success) * 100 if ai2_llm_success else 0,
            'ai1_llm_illegal_rate': sum(ai1_llm_illegal) / len(ai1_llm_illegal) * 100 if ai1_llm_illegal else 0,
            'ai2_llm_illegal_rate': sum(ai2_llm_illegal) / len(ai2_llm_illegal) * 100 if ai2_llm_illegal else 0,
            'ai1_llm_fallback_rate': sum(ai1_llm_fallback) / len(ai1_llm_fallback) * 100 if ai1_llm_fallback else 0,
            'ai2_llm_fallback_rate': sum(ai2_llm_fallback) / len(ai2_llm_fallback) * 100 if ai2_llm_fallback else 0,
            'results': results
        }

        return stats

    def run_comprehensive_test(self):
        """运行全面测试，比较所有AI组合"""
        print("=" * 70)
        print("  炸弹人AI全面对战测试")
        print("=" * 70)

        # 定义要测试的AI
        ai_configs = [
            {'name': 'RandomAI', 'params': {}},
            {'name': 'BaselineAI', 'params': {}},
            {'name': 'SearchAI', 'params': {'depth': 2}},
            {'name': 'SearchAI', 'params': {'depth': 3}},
            {'name': 'OptimizedAI', 'params': {'depth': 3, 'top_k': 3}},
        ]

        # 添加LLM AI（如果可用）
        if HAS_LLM and has_deepseek_key():
            ai_configs.append({'name': 'DeepSeekAI', 'params': {'verbose': False}})

        results = {}

        # 运行每对AI的对战
        for i, ai1 in enumerate(ai_configs):
            for j, ai2 in enumerate(ai_configs):
                if i >= j:  # 只运行一次每对组合
                    continue

                key = f"{ai1['name']}_vs_{ai2['name']}"
                print(f"\n{'=' * 50}")
                print(f"{ai1['name']} vs {ai2['name']}")
                print('=' * 50)

                stats = self.run_battle(ai1, ai2, num_games=self.num_maps)
                results[key] = stats

                # 打印结果
                print(f"\n结果:")
                print(f"   {ai1['name']} 胜率: {stats['win_rate_p1']:.1f}%")
                print(f"   {ai2['name']} 胜率: {stats['win_rate_p2']:.1f}%")
                print(f"   平局率: {stats['draw_rate']:.1f}%")
                print(f"   平均回合数: {stats['avg_turns']:.1f}")

        self.results = results
        return results

    def generate_report(self):
        """生成测试报告和图表"""
        if not self.results:
            print("没有测试结果，请先运行测试")
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 1. 生成胜率对比图
        self._plot_win_rates(timestamp)

        # 2. 生成性能对比图
        self._plot_performance_comparison(timestamp)

        # 3. 生成热力图
        self._plot_heatmap(timestamp)

        # 4. 生成详细报告
        self._generate_json_report(timestamp)

        # 5. 生成Markdown报告
        self._generate_markdown_report(timestamp)

        print(f"\n报告已生成到: {self.output_dir}/")
        print(f"   - 胜率图: win_rates_{timestamp}.png")
        print(f"   - 性能图: performance_{timestamp}.png")
        print(f"   - 热力图: heatmap_{timestamp}.png")
        print(f"   - JSON报告: report_{timestamp}.json")
        print(f"   - Markdown报告: report_{timestamp}.md")

    def _plot_win_rates(self, timestamp):
        """绘制胜率对比柱状图"""
        fig, ax = plt.subplots(figsize=(14, 8))

        battle_names = []
        win_rates_p1 = []
        win_rates_p2 = []

        for battle_name, stats in self.results.items():
            battle_names.append(battle_name.replace('_vs_', '\nvs\n'))
            win_rates_p1.append(stats['win_rate_p1'])
            win_rates_p2.append(stats['win_rate_p2'])

        x = np.arange(len(battle_names))
        width = 0.35

        bars1 = ax.bar(x - width / 2, win_rates_p1, width, label='Player 1 AI', color='#FF6B6B', alpha=0.8)
        bars2 = ax.bar(x + width / 2, win_rates_p2, width, label='Player 2 AI', color='#4ECDC4', alpha=0.8)

        # 添加数值标签
        for bar in bars1:
            height = bar.get_height()
            ax.annotate(f'{height:.1f}%', xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)
        for bar in bars2:
            height = bar.get_height()
            ax.annotate(f'{height:.1f}%', xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)

        ax.set_ylabel('胜率 (%)', fontsize=12)
        ax.set_title('AI对战胜率对比', fontsize=14, fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels(battle_names, fontsize=9)
        ax.legend(loc='upper right')
        ax.set_ylim(0, 100)
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/win_rates_{timestamp}.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _plot_performance_comparison(self, timestamp):
        """绘制性能对比图"""
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # 收集AI名称和性能数据
        ai_performance = defaultdict(lambda: {'nodes': [], 'times': [], 'games': 0})

        for battle_name, stats in self.results.items():
            ai1_name = stats['ai1_name']
            ai2_name = stats['ai2_name']

            ai_performance[ai1_name]['nodes'].append(stats['ai1_avg_nodes'])
            ai_performance[ai1_name]['times'].append(stats['ai1_avg_time_ms'])
            ai_performance[ai1_name]['games'] += stats['total_games']

            ai_performance[ai2_name]['nodes'].append(stats['ai2_avg_nodes'])
            ai_performance[ai2_name]['times'].append(stats['ai2_avg_time_ms'])
            ai_performance[ai2_name]['games'] += stats['total_games']

        # 计算平均值
        ai_names = []
        avg_nodes = []
        avg_times = []

        for name, perf in ai_performance.items():
            ai_names.append(name)
            avg_nodes.append(sum(perf['nodes']) / len(perf['nodes']))
            avg_times.append(sum(perf['times']) / len(perf['times']))

        # 节点数对比图
        colors = plt.cm.viridis(np.linspace(0, 1, len(ai_names)))
        bars = axes[0].bar(ai_names, avg_nodes, color=colors, alpha=0.8)
        axes[0].set_ylabel('平均搜索节点数', fontsize=12)
        axes[0].set_title('AI搜索节点数对比', fontsize=12, fontweight='bold')
        axes[0].tick_params(axis='x', rotation=45)

        for bar, val in zip(bars, avg_nodes):
            axes[0].annotate(f'{val:.0f}', xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                             xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9)

        # 决策时间对比图
        bars2 = axes[1].bar(ai_names, avg_times, color=colors, alpha=0.8)
        axes[1].set_ylabel('平均决策时间 (ms)', fontsize=12)
        axes[1].set_title('AI决策时间对比', fontsize=12, fontweight='bold')
        axes[1].tick_params(axis='x', rotation=45)

        for bar, val in zip(bars2, avg_times):
            axes[1].annotate(f'{val:.1f}ms', xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                             xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9)

        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/performance_{timestamp}.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _plot_heatmap(self, timestamp):
        """绘制胜率热力图"""
        # 获取所有AI名称
        ai_names = set()
        for battle_name, stats in self.results.items():
            ai_names.add(stats['ai1_name'])
            ai_names.add(stats['ai2_name'])
        ai_names = sorted(list(ai_names))

        # 构建胜率矩阵
        n = len(ai_names)
        win_matrix = np.zeros((n, n))
        name_to_idx = {name: i for i, name in enumerate(ai_names)}

        for battle_name, stats in self.results.items():
            i = name_to_idx[stats['ai1_name']]
            j = name_to_idx[stats['ai2_name']]
            win_matrix[i, j] = stats['win_rate_p1']  # 行AI胜率
            win_matrix[j, i] = stats['win_rate_p2']  # 列AI胜率

        fig, ax = plt.subplots(figsize=(12, 10))

        im = ax.imshow(win_matrix, cmap='RdYlGn', vmin=0, vmax=100)

        # 设置标签
        ax.set_xticks(np.arange(n))
        ax.set_yticks(np.arange(n))
        ax.set_xticklabels(ai_names, rotation=45, ha='right', fontsize=10)
        ax.set_yticklabels(ai_names, fontsize=10)

        # 添加数值
        for i in range(n):
            for j in range(n):
                if i != j and win_matrix[i, j] > 0:
                    text = ax.text(j, i, f'{win_matrix[i, j]:.0f}%',
                                   ha="center", va="center", color="black", fontsize=9, fontweight='bold')

        ax.set_xlabel('对手 AI', fontsize=12)
        ax.set_ylabel('本方 AI', fontsize=12)
        ax.set_title('AI对战胜率热力图 (行AI vs 列AI)', fontsize=14, fontweight='bold')

        # 添加颜色条
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label('胜率 (%)', fontsize=10)

        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/heatmap_{timestamp}.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _generate_json_report(self, timestamp):
        """生成JSON格式的详细报告"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'num_maps': self.num_maps,
                'map_seeds': list(range(self.num_maps))
            },
            'battles': []
        }

        for battle_name, stats in self.results.items():
            report['battles'].append({
                'battle': battle_name,
                'ai1': stats['ai1_name'],
                'ai2': stats['ai2_name'],
                'total_games': stats['total_games'],
                'wins_p1': stats['wins_p1'],
                'wins_p2': stats['wins_p2'],
                'draws': stats['draws'],
                'win_rate_p1': stats['win_rate_p1'],
                'win_rate_p2': stats['win_rate_p2'],
                'draw_rate': stats['draw_rate'],
                'avg_turns': stats['avg_turns'],
                'ai1_avg_nodes': stats['ai1_avg_nodes'],
                'ai2_avg_nodes': stats['ai2_avg_nodes'],
                'ai1_avg_time_ms': stats['ai1_avg_time_ms'],
                'ai2_avg_time_ms': stats['ai2_avg_time_ms'],
                'ai1_avg_depth': stats['ai1_avg_depth'],
                'ai2_avg_depth': stats['ai2_avg_depth'],
                'ai1_avg_tokens': stats['ai1_avg_tokens'],
                'ai2_avg_tokens': stats['ai2_avg_tokens'],
                'ai1_llm_success_rate': stats['ai1_llm_success_rate'],
                'ai2_llm_success_rate': stats['ai2_llm_success_rate'],
                'ai1_llm_illegal_rate': stats['ai1_llm_illegal_rate'],
                'ai2_llm_illegal_rate': stats['ai2_llm_illegal_rate'],
                'ai1_llm_fallback_rate': stats['ai1_llm_fallback_rate'],
                'ai2_llm_fallback_rate': stats['ai2_llm_fallback_rate']
            })

        with open(f"{self.output_dir}/report_{timestamp}.json", 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    def _generate_markdown_report(self, timestamp):
        """生成Markdown格式的报告"""
        content = f"""# 炸弹人AI对战测试报告

**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**测试地图数**: {self.num_maps}

## 测试结果汇总

| 对战组合 | AI1胜率 | AI2胜率 | 平局率 | 平均回合 | AI1搜索节点 | AI2搜索节点 |
|---------|---------|---------|--------|---------|------------|------------|
"""

        for battle_name, stats in self.results.items():
            content += f"| {battle_name} | {stats['win_rate_p1']:.1f}% | {stats['win_rate_p2']:.1f}% | {stats['draw_rate']:.1f}% | {stats['avg_turns']:.1f} | {stats['ai1_avg_nodes']:.0f} | {stats['ai2_avg_nodes']:.0f} |\n"

        content += """
## AI实力排名

"""

        # 计算综合胜率排名
        ai_total_wins = defaultdict(lambda: {'wins': 0, 'games': 0})

        for stats in self.results.values():
            ai_total_wins[stats['ai1_name']]['wins'] += stats['wins_p1']
            ai_total_wins[stats['ai1_name']]['games'] += stats['total_games']
            ai_total_wins[stats['ai2_name']]['wins'] += stats['wins_p2']
            ai_total_wins[stats['ai2_name']]['games'] += stats['total_games']

        rankings = []
        for name, data in ai_total_wins.items():
            win_rate = data['wins'] / data['games'] * 100 if data['games'] > 0 else 0
            rankings.append((name, win_rate, data['wins'], data['games']))

        rankings.sort(key=lambda x: -x[1])

        for i, (name, win_rate, wins, games) in enumerate(rankings, 1):
            content += f"{i}. **{name}**: 胜率 {win_rate:.1f}% ({wins}/{games}局)\n"

        content += """
## 性能分析

| AI类型 | 平均搜索节点 | 平均决策时间(ms) |
|--------|------------|-----------------|
"""

        ai_perf = defaultdict(lambda: {'nodes': [], 'times': []})
        for stats in self.results.values():
            ai_perf[stats['ai1_name']]['nodes'].append(stats['ai1_avg_nodes'])
            ai_perf[stats['ai1_name']]['times'].append(stats['ai1_avg_time_ms'])
            ai_perf[stats['ai2_name']]['nodes'].append(stats['ai2_avg_nodes'])
            ai_perf[stats['ai2_name']]['times'].append(stats['ai2_avg_time_ms'])

        for name, perf in ai_perf.items():
            avg_nodes = sum(perf['nodes']) / len(perf['nodes']) if perf['nodes'] else 0
            avg_times = sum(perf['times']) / len(perf['times']) if perf['times'] else 0
            content += f"| {name} | {avg_nodes:.0f} | {avg_times:.1f} |\n"

        content += "\n## LLM Metrics\n\n"
        content += "| Battle | AI1 token/step | AI2 token/step | AI1 API success | AI2 API success | AI1 illegal action | AI2 illegal action | AI1 fallback | AI2 fallback |\n"
        content += "|--------|----------------|----------------|-----------------|-----------------|--------------------|--------------------|--------------|--------------|\n"
        for battle_name, stats in self.results.items():
            content += f"| {battle_name} | {stats['ai1_avg_tokens']:.1f} | {stats['ai2_avg_tokens']:.1f} | {stats['ai1_llm_success_rate']:.1f}% | {stats['ai2_llm_success_rate']:.1f}% | {stats['ai1_llm_illegal_rate']:.1f}% | {stats['ai2_llm_illegal_rate']:.1f}% | {stats['ai1_llm_fallback_rate']:.1f}% | {stats['ai2_llm_fallback_rate']:.1f}% |\n"

        content += """
## 详细对战记录

"""

        for battle_name, stats in self.results.items():
            content += f"""
### {battle_name}

- 总对局数: {stats['total_games']}
- {stats['ai1_name']} 胜: {stats['wins_p1']} 局 ({stats['win_rate_p1']:.1f}%)
- {stats['ai2_name']} 胜: {stats['wins_p2']} 局 ({stats['win_rate_p2']:.1f}%)
- 平局: {stats['draws']} 局 ({stats['draw_rate']:.1f}%)
- 平均回合数: {stats['avg_turns']:.1f}

"""

        with open(f"{self.output_dir}/report_{timestamp}.md", 'w', encoding='utf-8') as f:
            f.write(content)


def main():
    """主函数"""
    print("=" * 70)
    print("  炸弹人AI对战测试系统")
    print("=" * 70)
    print()

    # 测试配置
    num_maps = int(input("请输入测试地图数量 (默认10): ") or "10")
    num_maps = max(1, min(20, num_maps))

    print("\n选择测试模式:")
    print("  1. 快速测试 (所有AI对战一次)")
    print("  2. 自定义对战")
    print("  3. 深度性能测试 (不同深度对比)")

    mode = input("\n请选择 (1-3): ").strip() or "1"

    tester = AIBattleTester(num_maps=num_maps)

    if mode == "1":
        # 快速测试
        results = tester.run_comprehensive_test()
        tester.generate_report()

        # 打印最终排名
        print("\n" + "=" * 70)
        print("  🏆 AI实力排名")
        print("=" * 70)

        ai_stats = {}
        for battle_name, stats in results.items():
            for name in [stats['ai1_name'], stats['ai2_name']]:
                if name not in ai_stats:
                    ai_stats[name] = {'wins': 0, 'games': 0}

        for stats in results.values():
            ai_stats[stats['ai1_name']]['wins'] += stats['wins_p1']
            ai_stats[stats['ai1_name']]['games'] += stats['total_games']
            ai_stats[stats['ai2_name']]['wins'] += stats['wins_p2']
            ai_stats[stats['ai2_name']]['games'] += stats['total_games']

        rankings = []
        for name, data in ai_stats.items():
            win_rate = data['wins'] / data['games'] * 100 if data['games'] > 0 else 0
            rankings.append((name, win_rate, data['wins'], data['games']))

        rankings.sort(key=lambda x: -x[1])

        for i, (name, win_rate, wins, games) in enumerate(rankings, 1):
            medal = "第一名" if i == 1 else "第二名" if i == 2 else "第三名" if i == 3 else "无"
            print(f"{medal} {i}. {name}: {win_rate:.1f}% ({wins}/{games}局)")

    elif mode == "2":
        # 自定义对战
        print("\n可用AI:")
        print("  1. RandomAI")
        print("  2. BaselineAI")
        print("  3. SearchAI (深度2)")
        print("  4. SearchAI (深度3)")
        print("  5. OptimizedAI (深度3, K=3)")
        if HAS_LLM:
            print("  6. DeepSeekAI")

        ai1_choice = input("\n选择玩家1的AI (1-6): ").strip()
        ai2_choice = input("选择玩家2的AI (1-6): ").strip()

        ai_map = {
            '1': {'name': 'RandomAI', 'params': {}},
            '2': {'name': 'BaselineAI', 'params': {}},
            '3': {'name': 'SearchAI', 'params': {'depth': 2}},
            '4': {'name': 'SearchAI', 'params': {'depth': 3}},
            '5': {'name': 'OptimizedAI', 'params': {'depth': 3, 'top_k': 3}},
        }

        if HAS_LLM:
            ai_map['6'] = {'name': 'DeepSeekAI', 'params': {'verbose': False}}

        if ai1_choice not in ai_map or ai2_choice not in ai_map:
            print("无效选择")
            return

        ai1 = ai_map[ai1_choice]
        ai2 = ai_map[ai2_choice]

        stats = tester.run_battle(ai1, ai2, num_games=num_maps)

        print(f"\n最终结果:")
        print(f"   {ai1['name']} 胜率: {stats['win_rate_p1']:.1f}%")
        print(f"   {ai2['name']} 胜率: {stats['win_rate_p2']:.1f}%")
        print(f"   平局率: {stats['draw_rate']:.1f}%")

        # 生成简单报告
        tester.results = {'custom_battle': stats}
        tester.generate_report()

    elif mode == "3":
        # 深度性能测试
        print("\n深度性能测试...")

        depths = [1, 2, 3, 4]
        depth_results = {}

        for depth in depths:
            print(f"\n测试深度 {depth}...")
            ai = {'name': 'OptimizedAI', 'params': {'depth': depth, 'top_k': 3}}
            random_ai = {'name': 'RandomAI', 'params': {}}

            stats = tester.run_battle(ai, random_ai, num_games=num_maps // 2)
            depth_results[depth] = stats

            print(f"   胜率: {stats['win_rate_p1']:.1f}%")
            print(f"   平均节点: {stats['ai1_avg_nodes']:.0f}")
            print(f"   平均时间: {stats['ai1_avg_time_ms']:.1f}ms")

        # 绘制深度性能图
        fig, ax1 = plt.subplots(figsize=(10, 6))

        depths_list = list(depth_results.keys())
        win_rates = [depth_results[d]['win_rate_p1'] for d in depths_list]
        nodes = [depth_results[d]['ai1_avg_nodes'] for d in depths_list]
        times = [depth_results[d]['ai1_avg_time_ms'] for d in depths_list]

        ax1.plot(depths_list, win_rates, 'b-o', label='胜率', linewidth=2, markersize=8)
        ax1.set_xlabel('搜索深度', fontsize=12)
        ax1.set_ylabel('胜率 (%)', fontsize=12, color='b')
        ax1.tick_params(axis='y', labelcolor='b')

        ax2 = ax1.twinx()
        ax2.plot(depths_list, times, 'r-s', label='决策时间', linewidth=2, markersize=8)
        ax2.set_ylabel('决策时间 (ms)', fontsize=12, color='r')
        ax2.tick_params(axis='y', labelcolor='r')

        # 添加节点数标注
        for i, (d, n) in enumerate(zip(depths_list, nodes)):
            ax1.annotate(f'{n:.0f}节点', xy=(d, win_rates[i]), xytext=(5, 5),
                         textcoords='offset points', fontsize=9)

        ax1.set_title('搜索深度对AI性能的影响', fontsize=14, fontweight='bold')
        ax1.grid(True, alpha=0.3)

        # 合并图例
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc='lower right')

        plt.tight_layout()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        plt.savefig(f"{tester.output_dir}/depth_analysis_{timestamp}.png", dpi=150, bbox_inches='tight')
        plt.close()

        print(f"\n深度分析图已保存: depth_analysis_{timestamp}.png")


if __name__ == "__main__":
    main()
