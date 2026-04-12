# 炸弹人策略博弈游戏 (课程设计 - 第一阶段)

本项目是基于 Python 实现的炸弹人（Bomberman）策略博弈游戏。项目采用面向对象建模，完整实现了游戏规则引擎、两种交互模式（命令行与 GUI）具备基础避险能力的 Baseline AI和随机行动的Random AI。

---

## 1. 环境依赖

* **Python 版本**: 3.8+
* **核心依赖**: `pygame` (用于图形化展示)

**快速安装依赖**:
```bash
pip install pygame
```

## 2. 运行指南

本项目提供两种游玩/演示模式。根据课程要求，建议优先通过 GUI 模式进行功能验收。

### 🎨 模式 A：图形界面模式 (GUI) 

该模式提供包含贴图，炸弹爆炸的完整的视觉动画、菜单交互及 AI 决策可视化。

**启动命令：**

```bash
python run_gameui.py
```

**操作方式：**

- `W / A / S / D`：移动控制
- `Space`（空格）：放置炸弹
- `E`：原地待命（跳过当前回合）

### 💻 模式 B：命令行模式 (CLI) —— 基础要求

该模式在终端以 ASCII 字符展示地图，适合逻辑验证。

**启动命令：**

```bash
python game.py
```

**操作方式：**

根据控制台提示输入数字（`1-6`）选择动作方向。

## 3.项目环境依赖

项目使用pycharm结合conda开发，建议使用 Conda 创建虚拟环境运行：
1. 创建环境：
```bash 
conda create -n bomberman python=3.9
```
2. 激活环境：
```bash
conda activate bomberman
```
3. 安装依赖：
```bash
pip install -r requirements.txt
```

## 4. 项目架构说明

项目代码遵循模块化设计，方便后续第二阶段 AI 算法的接入：

- `run_gameui.py`：项目 GUI 启动入口。
- `game.py`：游戏主逻辑控制类（Controller）及 CLI 启动入口。
- `maps.py`：核心规则引擎（Model）。负责地图生成、炸弹链式爆炸逻辑、怪物移动算法。
- `ai.py`：策略调度器。实现了 `RandomAI` 和具备危险感知能力的 `BaselineAI`。
- `ui.py`：界面渲染引擎（View）。基于 Pygame 实现，包含爆炸特效渲染。
- `constants.py`：存储全局常量（地图尺寸、爆炸威力、物体编号等）。
- `fonts/`：存放中文字体文件。
- `assets/`：存放游戏贴图文件。（含有大笑奶龙，如有不适致歉）
