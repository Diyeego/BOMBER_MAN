# 炸弹人策略博弈游戏

本项目是 Python 实现的炸弹人（Bomberman）双人对抗游戏，包含第一阶段的规则引擎、命令行/图形界面、基础 AI，以及第二阶段的搜索 AI、Alpha-Beta 剪枝、benchmark 数据统计和 DeepSeek LLM 对战接口。

## 1. 环境依赖

建议使用 Python 3.8+，在 PyCharm 或 Conda 虚拟环境中运行。

常用依赖：

```bash
pip install pygame matplotlib numpy requests
```

其中：

- `pygame`：运行图形界面；
- `matplotlib` / `numpy`：生成 benchmark 图表；
- `requests`：调用 DeepSeek API。

## 2. 运行游戏

项目主入口为：

```bash
python game.py
```

启动后可以选择：

- 命令行模式：在终端中输入 `1-6` 执行动作；
- 图形界面模式：使用 Pygame 界面进行游戏和 AI 对战。

图形界面基本操作：

- `W / A / S / D`：移动；
- `Space`：放炸弹；
- `E`：原地等待；
- `R`：重新开始；
- `Esc`：返回菜单。

## 3. 运行实验数据

第二阶段的自动对战与数据表由 `benchmark.py` 生成：

```bash
python benchmark.py
```

运行后可选择快速综合测试、自定义 AI 对战或搜索深度测试。生成的图表和报告会保存到输出文件夹中。当前报告中使用的数据已整理在 `test_data/` 下：

- `round1_before_attack_tuning`：加强攻击性前的第一轮数据；
- `round2_after_attack_tuning`：加强搜索 AI 攻击性后的第二轮数据；
- `round3_llm_deepseek_chat`：接入 DeepSeek 后的 LLM 对战数据。

## 4. DeepSeek API 配置

项目不会内置真实 API Key。若要运行 DeepSeekAI，请任选一种方式提供 key：

1. 设置环境变量 `DEEPSEEK_API_KEY`；
2. 在项目根目录新建 `deepseek_key.txt`，文件中只写一行自己的 key。

提交版本中可以保留空的 `deepseek_key.txt` 作为提示文件。没有 key 时，传统 AI 和搜索 AI 仍可正常运行，LLM 对战会跳过或无法创建。

## 5. 项目结构

- `game.py`：游戏主入口，支持命令行和 GUI 模式。
- `ui.py`：Pygame 图形界面。
- `maps.py`：地图、炸弹、怪物、胜负判定等规则引擎。
- `ai.py`：`RandomAI` 与 `BaselineAI`。
- `search_AI.py`：基础 Minimax 搜索 AI。
- `search_opt_ai.py`：带 Alpha-Beta 剪枝、候选排序和启发式优化的搜索 AI。
- `LLM__ai.py`：DeepSeek LLM 对手接口。
- `benchmark.py`：自动对战、数据统计和图表生成脚本。
- `Reporter.md`：实验报告。
- `test_data/`：报告中引用的实验数据和图片。
- `assets/`、`fonts/`：图形资源和字体文件。
