# GoalCUA Growth Review Loop

本目录记录推广资产的自审与改进循环。规则：任何一轮不通过，都继续修改并重跑，直到所有硬性检查通过且人工复审满意。

## Round 0 — Completeness

- 必需文件是否存在。
- JSON 是否可解析。
- Demo HTML/CSS/JS 引用是否完整。
- JS 语法是否通过。

## Round 1 — Consistency

- 所有材料是否使用同一套定位与术语。
- Artifact Contract、Definition of Done、trace、replay 是否混用。
- MCP 示例是否与 RFC 一致。

## Round 2 — Honesty

- 是否把愿景写成已实现能力。
- 是否虚构性能、用户、合作方或实测数据。
- Demo 是否明确标注概念演示。
- Benchmark 是否明确是规范而不是结果。

## Round 3 — Persuasion

- 是否能在 30 秒内讲清问题与差异。
- 是否有具体例子、图示和失败案例。
- 是否避免空泛的“智能”“强大”“革命性”。
- 是否给读者明确 CTA。

## Round 4 — Delivery

- 本地 Demo 是否可运行。
- 移动端是否可读。
- 外部链接是否可用。
- 是否包含密钥、个人路径或未公开信息。
- `quality_gate.py` 是否零错误。

## 停止条件

只有同时满足以下条件才停止：

1. Quality gate 零错误。
2. 所有材料通过诚实性复审。
3. Demo 在真实浏览器中验证。
4. 核心定位在 README、RFC、内容稿和 Demo 中一致。
5. 没有明显可改进的重大缺口。
