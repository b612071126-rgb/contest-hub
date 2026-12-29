# AI4E-2026 竞赛研究总览

> 这是公开研究目录与项目说明，不是原始题库，也不是完整实验数据库。它记录研究路线、公开实验入口和阶段性认识；所有结论必须标明证据与局限。

## 前言：项目在做什么

本项目围绕第二届国际工程智能大赛的两条工程智能赛道展开：

- **PNG2SVG**：从工程图纸图像重建可编辑 SVG。
- **CAD2BIM**：从 CAD 图纸重建 BIM 模型。

项目采用“私有资料底座 + 公开实验成果 + 公开总索引”的组织方式。原始竞赛资料、完整试题集和受限数据不放在本公开目录；公开内容只包含经过筛选的代码、实验报告、可公开样例结果和研究总结。

## 项目边界

| 内容 | 位置 | 可见性 |
|---|---|---|
| 官方赛事资料、原始数据、完整题库、题目说明 | [ai4e-2026-datasets](https://github.com/b612071126-rgb/ai4e-2026-datasets) | 私有 |
| 算法代码、实验输出、失败分析与技术报告 | [实验成果仓库](https://github.com/b612071126-rgb/workbuddy-hunyuan-4.1-flash001-sample-report-experiment) | 当前仍为私有；完成审计后再公开 |
| 研究总览、章节导航、公开摘要 | 本目录及 [contest-hub](https://github.com/b612071126-rgb/contest-hub) | 公开 |
| 涉及凭据、个人隐私、未公开策略或受限数据的材料 | 私有存档 | 私有 |

**注意：** 仓库链接可见不代表内容公开。实验成果仓库在完成全量文件审计和公开边界确认前，不应被当作公众可访问资源。

## 目录：按章节阅读

### 第一章｜竞赛背景与任务定义
说明两条赛道的任务目标、输入输出形式、官方约束、提交要求和已确认/未确认事项。

- 完整官方资料与逐题说明保存在私有资料库。
- 本公开目录只保留经过核对、允许公开的规则摘要。
- 不把个人推断写成官方规则。

### 第二章｜数据与实验基准
说明公开样例、实验样本编号、数据版本、哈希与使用边界。

- 完整题库和初赛测试集不在公开仓库。
- 公开实验必须注明使用的是公开样例还是其他经授权数据。
- 不上传私有题目文件、参考答案或其可逆副本。

### 第三章｜算法路线与技术实现
记录传统图像处理、几何重建、结构识别、语义理解等路线的代码入口、设计假设和适用条件。

- 每个实验应能关联代码版本、样本、参数、运行记录和输出。
- 未验证的想法标记为假设，不提前写成结论。

### 第四章｜实验结果与失败分析
保留实验对照、错误案例、指标定义、失败原因和下一步。

- 所有自定义指标必须标记为非官方指标。
- 不把代理指标、单样本结果或合成数据测试描述成比赛成绩。
- 公开前检查是否包含受限数据、内部链接或个人信息。

### 第五章｜研究思想与决策记录
记录研究方向变化、关键假设、方法选择、反思与被证伪的路线。

- 保留原始思考与后续修订之间的关系。
- 观点可以公开，隐私、凭据和不适合公开的个人材料除外。

### 第六章｜阶段总结与后续计划
汇总当前有效结论、未解决问题、待验证假设和下一阶段优先级。

## 阅读顺序

1. 先读本前言，理解项目边界。
2. 再读竞赛任务与规则摘要。
3. 按实验编号查看算法实现和实验结果。
4. 最后读思想记录与阶段总结，理解路线为什么发生变化。

## 公开原则

1. **数据分级**：完整题库和初赛测试数据默认私有；公开样例也只在确认允许再分发后才复制到公开仓库。
2. **实验可复核**：公开代码和结果应尽量保留版本、参数、指标定义与局限。
3. **不混淆指标**：自定义诊断指标不是官方排行榜分数。
4. **不泄露重要信息**：密钥、令牌、个人隐私、内部访问链接和暂不公开的策略留在私有仓库。
5. **不制造重复工作流**：Actions 只由相关代码、配置或明确手动触发；数据目录的无关变动不应启动算法扫描。

## 公开前审计结论（2026-12-29）

实验成果仓库当前仍为私有。已检查其默认分支文件树：161 个文件、约 9.79 MB；以源码、实验报告、机读指标和 SVG 为主；当前分支没有 Actions workflow。当前树未发现明显凭据文件或常见令牌格式命中，但尚未完成专用秘密扫描器的全历史扫描和全部文件逐项人工复核。

**暂不直接公开整个实验仓库。** 原因不是实验内容不能公开，而是仓库中含参考结构勘察、逐线预测、语义错误样本等参考答案派生材料；赛事公开边界尚待核实，且仓库没有 LICENSE。优先公开经筛选的源码、方法说明、阶段总结和少量代表性输出；逐线明细及参考结构派生数据暂留私有。

## 当前状态

- 资料与完整题库：私有主仓库。
- 实验成果：已有独立仓库，正在进行公开前审计。
- 总索引：本文件作为公开目录的起点。
- Actions：先收窄触发路径、减少无关运行，再逐步整理仓库边界。

最后更新：2026-12-29

## Public Actions execution (2026-12-29)

The first public compute pipeline is now hosted in this repository:

- Runner workflow: [AI4E public sample 001 structural detector](../.github/workflows/ai4e-public-sample001-structural.yml)
- Lifecycle monitor: [AI4E public experiment lifecycle](../.github/workflows/ai4e-public-experiment-lifecycle.yml)
- Detector source: [opencv_double_door_structural.py](experiments/opencv_double_door_structural.py)

The runner uses only the already-present public sample 001 PNG and reference SVG under `png2svg-preview/assets/`. It does not fetch or expose the private dataset repository. It is manually runnable and also responds only to changes in the detector source or its own workflow file on `main`; changes to reports, dashboards, uploads, and run records do not trigger algorithm execution.

The lifecycle monitor retains all three states: `requested` (queued), `in_progress`, and `completed`. Completed-run artifacts are packaged, uploaded to a GitHub Release, downloaded again, and SHA-256 verified. Live run records are written to the dedicated [`ai4e-run-ledger` branch](https://github.com/b612071126-rgb/contest-hub/tree/ai4e-run-ledger/ai4e-research/live-runs), so lifecycle updates do not trigger repeated GitHub Pages deployments. See the [Artifact Policy](ARTIFACT_POLICY.md) for retention tiers.

**Boundary:** this is a staged migration, not a wholesale publication of the private dataset. Private source files remain in the private repository. To reduce accidental private-runner usage, experiment workflows on the active private branches are now `workflow_dispatch`-only; manual reruns remain available. No private dataset or credential was copied into this public repository.

### Public-runner smoke-test results

The migrated workflow has completed repeated end-to-end runs on this public repository:

| Public Actions run | Result | Archive |
|---|---|---|
| [Run #2](https://github.com/b612071126-rgb/contest-hub/actions/runs/52340094524) | Success | [Verified Release](https://github.com/b612071126-rgb/contest-hub/releases/tag/public-experiment-run-52340094524) |
| [Run #3](https://github.com/b612071126-rgb/contest-hub/actions/runs/52340370329) | Success | [Verified Release](https://github.com/b612071126-rgb/contest-hub/releases/tag/public-experiment-run-52340370329) |
| [Run #4](https://github.com/b612071126-rgb/contest-hub/actions/runs/52340403896) | Success | [Verified Release](https://github.com/b612071126-rgb/contest-hub/releases/tag/public-experiment-run-52340403896) |

Run #4 reproduced the sample-001 diagnostic result: 13/15 instances matched, 0 false positives, 2 false negatives, precision 1.0, recall 0.8667, F1 0.9286. This is a custom single-sample instance-center metric, **not** an official competition score or evidence of cross-sample generalization.

The latest verified historical smoke-test state is [run-52340403896.json](https://github.com/b612071126-rgb/contest-hub/blob/ai4e-run-ledger/ai4e-research/live-runs/run-52340403896.json). New live event snapshots are added to the [ledger branch](https://github.com/b612071126-rgb/contest-hub/tree/ai4e-run-ledger/ai4e-research/live-runs).

## Public runner migration — 2026-12-29

The following sample-only experiments now execute in this public repository, using the existing public sample-001 assets or synthetic geometry fixtures. Their private counterparts are retained for manual historical reruns; automatic push-triggered private execution has been removed where a public replacement is active.

| Experiment | Public implementation | Workflow |
|---|---|---|
| Geometry-first structural detector | [opencv_double_door_structural.py](experiments/opencv_double_door_structural.py) | [Public structural workflow](../../.github/workflows/ai4e-public-sample001-structural.yml) |
| Template detector threshold sweep | [opencv_double_door_template_detector.py](experiments/opencv_double_door_template_detector.py) | [Public template sweep](../../.github/workflows/ai4e-public-opencv-template-sweep.yml) |
| Five-anchor geometry model and unit tests | [double_door_five_anchor.py](experiments/double_door_five_anchor.py) and [tests](experiments/test_double_door_five_anchor.py) | [Public geometry tests](../../.github/workflows/ai4e-public-five-anchor-geometry.yml) |

All listed workflows run on GitHub-hosted runners attached to this public repository. The lifecycle monitor records `requested`, `in_progress`, and `completed` events and archives completed workflow artifacts with SHA-256 verification.

Private-only workflows remain in `ai4e-2026-datasets` when they depend on the multi-sample benchmark set, complete dataset records, or internal repository-manager data. They are retained for manual dispatch rather than automatic push execution. No private dataset or credential was copied into this public repository as part of this migration.

The five-anchor fixture is synthetic test geometry, not an extracted competition answer. The OpenCV template sweep uses only the sample-001 PNG and reference SVG already present in the public preview.

| Ordered OpenCV detection + five-anchor fitting | [five-point pipeline](experiments/opencv_double_door_five_point.py) and [EXP-005 detector](experiments/opencv_double_door_structural_exp005.py) | [Public EXP-007 workflow](../../.github/workflows/ai4e-public-opencv-five-point.yml) |

Lifecycle event snapshots are written separately under `ai4e-research/live-runs/events/` on the `ai4e-run-ledger` branch to prevent simultaneous `requested`, `in_progress`, and `completed` handlers from overwriting one another. The final `live-runs/run-<id>.json` summary is written on completion.
