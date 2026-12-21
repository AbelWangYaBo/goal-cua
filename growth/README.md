# GoalCUA Growth Kit

这是 GoalCUA 的本地推广与社区建设资产包。所有内容只保存在本地，不代表已发布，也不代表项目已经实现相应能力。

## 核心定位

> GoalCUA 不是另一个会点鼠标的 CUA，而是目标驱动、产出可验证的计算机使用执行层。

传播主线：

1. 点击成功不等于任务成功。
2. CUA 应该从动作中心转向产出中心。
3. 目标、策略、执行、验证、审计形成闭环。
4. 安全边界由系统执行，不依赖提示词。
5. 有边界 RSI 只能改进工作流，不能修改安全内核。
6. MCP 应暴露目标级任务，而不是只暴露 click/type。

## 资产索引

| 路径 | 用途 |
| --- | --- |
| `positioning.md` | 定位、价值主张、受众与信息矩阵 |
| `rfc/001-artifact-contract.md` | Artifact Contract 与 Definition of Done |
| `rfc/002-strict-closed-loop.md` | 严格闭环执行模型 |
| `rfc/003-bounded-rsi.md` | 有边界 RSI |
| `benchmark/v0.1.md` | Benchmark 规范与任务方向 |
| `benchmark/task.schema.json` | Benchmark 任务 JSON Schema |
| `benchmark/sample-task.json` | 示例任务 |
| `benchmark/sample-trace.jsonl` | 示例审计轨迹 |
| `benchmark/verify_sample.py` | 独立最小验证器 |
| `benchmark/fixtures/` | 可复现合成数据与期望结果 |
| `demo/` | 可本地运行的互动概念 Demo |
| `assets/goalcua-demo.mp4` | 本地录屏：验证失败与恢复 |
| `assets/goalcua-demo-poster.png` | 录屏封面 |
| `mcp/` | 目标级 MCP 请求/响应示例 |
| `content/hacker-news.md` | Show HN 发布稿 |
| `content/x-thread.md` | X thread 与中文释义 |
| `content/zhihu.md` | 知乎文章草稿 |
| `content/juejin.md` | 掘金技术文章草稿 |
| `content/faq.md` | 常见质疑与回答 |
| `content/messaging-matrix.md` | 不同受众的信息矩阵 |
| `content/one-pager.md` | 对外一页纸介绍 |
| `content/narrative.md` | Build in public 内容弧线 |
| `content/release-notes-vision.md` | 愿景发布短中长三版文案 |
| `talk/outline.md` | 20 分钟技术分享提纲 |
| `outreach/design-partners.md` | 设计伙伴与外联清单 |
| `outreach/design-partner-issue.md` | 失败案例提交模板 |
| `outreach/communities.md` | 社区地图与参与原则 |
| `plan/90-days.md` | 90 天执行计划 |
| `plan/first-14-days.md` | 单渠道设计反馈首发 |
| `plan/metrics.md` | 指标与停止条件 |
| `plan/experiments.md` | 低成本推广实验 |
| `launch-checklist.md` | 发布前检查清单 |
| `review/quality_gate.py` | 本地质量门禁 |
| `review/README.md` | 自审循环与停止条件 |

## 公开入口

- 项目首页：https://abelwangyabo.github.io/goal-cua/
- 互动 Demo：https://abelwangyabo.github.io/goal-cua/growth/demo/
- 唯一设计反馈讨论：https://github.com/AbelWangYaBo/goal-cua/discussions/1

## 当前状态

- 项目阶段：Vision / RFC / Concept demo。
- 尚未实现生产可用 CUA。
- Demo 中的人物、任务、指标与 trace 均为概念示意。
- 对外传播必须保留“尚未实现”的诚实边界。

## 推荐使用顺序

1. 先读 `positioning.md` 统一口径。
2. 用 `demo/` 做第一次价值演示。
3. 用 RFC 承接高质量技术讨论。
4. 用 Benchmark 规范吸引研究与基础设施伙伴。
5. 有真实 MVP 后再发布 HN / Reddit / 中文长文。
