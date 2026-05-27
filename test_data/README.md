# 测试数据说明

本文件夹保存第二阶段报告中引用的 benchmark 输出，主要包括胜率图、性能图、热力图、JSON 数据和 Markdown 自动报告。

## round1_before_attack_tuning

第一轮数据，来自早期 smoke test。此时搜索 AI 的策略偏保守，评估函数更重视当前位置安全，进攻奖励较弱，因此搜索 AI 与 BaselineAI 的对局容易打成平局。

主要文件：

- `win_rates_*.png`：对战胜率柱状图
- `performance_*.png`：节点数与决策耗时对比图
- `heatmap_*.png`：AI 胜率热力图
- `report_*.json`：结构化原始数据
- `report_*.md`：自动生成的文字报告

## round2_after_attack_tuning

第二轮数据，来自加强搜索 AI 攻击性之后的 benchmark。

本轮之前的主要调整：

- 提高攻击性和敌方压力相关权重；
- 增加放炸弹后的逃生路线检查；
- 鼓励靠近可炸木箱的位置，先开路再进攻；
- 降低原地等待倾向，提高安全移动和有效放炸弹动作的优先级。

主要文件同第一轮。

## round3_llm_deepseek_chat

第三轮数据，来自已配置 DeepSeek API 后的 LLM 对战测试。该轮使用 `deepseek-chat`，对比对象为 `OptimizedAI` 和 `BaselineAI`。

报告中引用的正式 LLM 数据来自本文件夹。`round3_llm_deepseek` 是先前使用推理模型尝试时生成的中间数据，正式报告不引用。

注意：DeepSeek 对战必须由运行者自行提供 API Key。提交压缩包中可以放置一个空的 `deepseek_key.txt`，运行者把自己的 key 写入该文件，或设置环境变量 `DEEPSEEK_API_KEY` 后，再运行 `benchmark.py`。
