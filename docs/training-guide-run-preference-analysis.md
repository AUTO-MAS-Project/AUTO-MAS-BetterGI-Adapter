# BetterGI「培养计划刷取设置 / 刷取偏好」原生核对与 MAS 专项适配方案

> 状态：源码核对、方案设计，并已按本方案落地适配（2026-12-19，见文末实施记录）。尚未做真实游戏实机验收。
>
> 核对对象：
> - 本机安装版 `D:\nhljz\Desktop\maa\BetterGI\BetterGI.exe`：文件版本 `0.68.0.0`（2026-12-12），安装目录 `User\config.json` 的 `autoDomainConfig` 中已经存在全部 `trainingGuide*` 字段。
> - 原生源码 `D:\nhljz\Documents\GitHub\better-genshin-impact`：以已打 tag `0.68.0`（`be5eb202`）为主要契约，并对照 `origin/main`（`0f112c31`）；两边关于「刷取偏好 → 预留率」的核心计算一致。本地 `main` 工作分支停在旧提交，不能拿它判断原生现状。
> - MAS BetterGI 专项：当前仓库 HEAD `ecf3294`（分支 `feat/bgi-serenitea-purchase-day`）。

## 0. 结论速览

1. **「刷取偏好」不是一个独立的布尔/文案选项，而是全局 `autoDomainConfig.trainingGuideRunPreference` 的 `int` 枚举**：`0` = 适量刷取（把未来可合成的天赋材料收益折算进预算）；`1` = 充分刷取（完全不依赖该未来收益）。默认 `0`，只允许 `0/1`。
2. 它必须和 `trainingGuideCraftingBonusReservePercent`（默认 `7`，范围 `0～20`）一起理解：**实际计算用预留率 = 偏好 0 时取配置百分比；偏好 1 时强制为 0%**。充分刷取不会把已保存的百分比改为 0，原生只是禁用该输入；切回适量刷取会恢复原值（如 7）。
3. 这组参数只在「`DomainName` 指向提升指南哨兵 `根据提升指南选择秘境` **且** `trainingGuideCalculateRunsEnabled=true`」的自动规划路径中生效；并且**只有培养计划总开关开启时，下面的偏好、预留率、动态奖励识别等计算项才参与**。总开关关闭但秘境仍选提升指南时，原生退化为「只刷提升指南第一个秘境」的简化路径，不是不跑。
4. 原生 `0.68.0` 已把整组 `TrainingGuide*` 属性公开到 JS 宿主类型 `AutoDomainParam`；`new AutoDomainParam(...)` 构造时会从全局配置拷贝它们。MAS 要做的不是重算培养计划，而是**把这组配置按已有 globalDomain 通道正确存储、隔离、回显，并在执行层显式传给原生 Param**。
5. 当前 MAS 只接管了旧的一组秘境刷取字段。它已经能在秘境选择器里选提升指南，但完全没有读写/校验 `trainingGuide*`。因此可能出现两种坏结果：**A. 用户在 MAS 选提升指南后，悄悄继承 BGI 全局原生配置里的一套培养计划设置**（本机当前 `trainingGuideCalculateRunsEnabled=true / preference=0 / reserve=7`）；**B. main.js 按树脂次数算出的有限 `roundNum` 把原生动态规划的轮数提前截断**。后者是适配时必须一起处理的交互，不是单独加一个下拉框就结束。
6. 推荐：**沿用 `globalDomain` + `Plan` 双写、`AutoDomainParam` 显式覆盖的现成架构，把需要适配的培养字段纳入白名单与执行层**；界面先落「总开关 + 刷取偏好 + 合成收益预留率」最小闭环，再补齐动态识别等其余控件。不在 Python/JS 重写预算算法。
7. **已确认不做原生「备选秘境 + 周日序号」的专项 UI/编排适配**：BGI 专项本身支持在 Plan/队列里放多个自动秘境实例，用后续手动秘境步骤承担备选即可。原生两个 `trainingGuideFallback*` 字段不暴露、不进 Plan，但在 MAS 管理的执行路径中要置空并纳入快照还原，防止继承 BGI 原生旧 fallback 而与 MAS 的备选步骤重复执行（见 §4.6）。

---

## 1. 原生配置契约（0.68.0）

### 1.1 存储位置与字段全集

培养计划刷取设置全部位于 **BGI 全局 `User/config.json` → `autoDomainConfig`**（camelCase），不属于某账号/某条一条龙 JSON。本机安装版实配中已存在这些键；其中 `domainName` 当前是手动秘境「逆悬的冰河」，所以这些培养设置目前只是已保存、未进入自动规划。

| 原生键（camelCase） | 类型 | 原生默认 | 含义 / 交互 |
| --- | --- | --- | --- |
| `trainingGuideCalculateRunsEnabled` | bool | **true** | 培养计划扫描、动态调整、备选秘境的总开关，也是下方所有计算项的启用条件。 |
| `trainingGuideRunPreference` | int | **0** | 本次新增的「刷取偏好」：`0` 适量刷取、依靠合成天赋收益补足；`1` 充分刷取、直到满足培养计划需求。非法值原生归一为 `0`。 |
| `trainingGuideCraftingBonusReservePercent` | int | **7** | 合成收益预留率 `0～20`；仅偏好 `0` 时参与计算，偏好 `1` 时实际按 `0%`。超范围原生会 clamp。 |
| `trainingGuideRewardRecognitionEnabled` | bool | **true** | 「按领奖结果更新养成库存」：用领奖识别结果动态修正剩余预算。**与常规 `rewardRecognitionEnabled` 是两个不同字段**；即使常规识别关闭，本项开启时培养路径仍要求识别。关闭后按初始预计体力刷取，实际库存可能有偏差。 |
| `trainingGuideRewardFailureBudgetEnabled` | bool | **false** | 仅在培养奖励识别启用时可编辑：识别失败时默认结束任务；开启后当前材料按原预规划预算继续、不再动态估算。 |
| `trainingGuideFallbackDomainName` | string | `""` | 培养计划完成或当天无目标时的备选秘境；必须是手动秘境名，不能是提升指南哨兵，空=关闭。 |
| `trainingGuideFallbackSundaySelectedValue` | string | `""` | 备选秘境在周日/限时的奖励选择序号，原生候选为 `""/ "1" / "2" / "3"`。 |
| `trainingGuideLowARAdaptationEnabled` | bool | **false** | 低冒险等阶适配：培养指南的入口选中、解锁检测、难度降级；不是偏好计算的一部分。 |
| `trainingGuideDiagnosticsEnabled` | bool | **false** | 培养计划详细诊断；仅记录自动计算过程，输出到 `User/Diagnostics`，属开发者工具。 |

> **专项范围决定**：上表列出原生 0.68.0 的完整契约，便于理解；本专项实际承诺适配的是其中 **7 项**（总开关、偏好、预留率、培养奖励识别、失败时固定预算、低等阶适配、诊断）。`trainingGuideFallbackDomainName` 与 `trainingGuideFallbackSundaySelectedValue` 两项不开放给右栏，由 MAS 自己的后续步骤实现备选秘境；它们只在执行时被置空，见 §4.6。
>
> 原生多个入口展示同一份数据：一条龙流程页（`OneDragonFlowPage.xaml`）显示总开关、刷取偏好、备选秘境；任务设置页（`TaskSettingsPage.xaml`）及独立任务设置（`SoloTaskSettings/AutoDomainSettingsView.xaml`）还展示预留率、动态识别、失败预算、低等阶适配、诊断等。字段与存储是同一套。
>
> 原生 `AutoDomainConfig.cs` 中默认值：`_trainingGuideCalculateRunsEnabled = true`、`_trainingGuideRunPreference` 未赋初值即 `0`、`_trainingGuideCraftingBonusReservePercent = 7`、`_trainingGuideRewardRecognitionEnabled = true`，其余 bool 默认 false、字符串默认空。

### 1.2 生效条件

原生 `AutoDomainTask.Start`：

```text
_guidePlanning = 自定义目标存在
                 OR (DomainName == "根据提升指南选择秘境"
                     AND TrainingGuideCalculateRunsEnabled)
```

- 自动规划开启且当天解析到的秘境是提升指南：走 `RunTrainingGuidePlan()`；偏好等设置影响预算。
- 选了提升指南但总开关关闭：仍会扫描并只刷提升指南第一个可用秘境，但**不是** `_guidePlanning`，下方缩进的偏好/预留率/动态识别等不参与规划。
- 选的是手动秘境：培养计划预算不接管，按普通自动秘境执行，偏好不生效。
- MAS 支持每日/每周秘境表：星期几的配置不同，某天解析到提升指南才在该天进入培养路径；不能因为「当前打开的某一周表行不是提升指南」就把整个设置永久隐藏/禁用。

### 1.3 「刷取偏好」到底改变了什么

原生 `TrainingGuideRunCalculator.ResolveCraftingBonusReservePercent(runPreference, configuredPercent)`：

```text
preference == 0 → 使用 configuredPercent（0～20）
preference == 1 → 无论 configuredPercent 保存多少，返回 0
其他 preference → 抛异常；Config/Param 的 setter 会把非法值归一为 0
```

`TrainingGuideRunCalculator.FindMinimumRuns` 模拟从低阶到高阶的库存、每轮期望掉落与 `3:1` 的普通合成：

```text
available(tier) = 库存 + 每轮期望掉落 × 刷取轮数 + 上一阶合成结转
surplus         = max(available - 需求, 0)
crafted         = surplus / 3
reservedBonus   = floor(crafted × 实际预留率 / (100 - 实际预留率))
carry到下一阶   = crafted + reservedBonus
```

- **偏好 0（适量刷取）**：把 `crafted` 再按配置的预留率外推一笔未来「合成天赋收益」。预留率越高，预算里可用的高阶结转越多，预计刷取次数越少；代价是更依赖后续实际合成回补，可能需要补刷。默认 `7%` 时每 100 个普通合成结转相当于按约 `107` 个来预估。
- **偏好 1（充分刷取）**：`实际预留率=0`，`reservedBonus=0`，只认当前库存、期望掉落和普通 `3:1` 合成。通常会规划更多轮，减少对尚未发生的合成天赋收益的依赖；它仍不是「保证一定刷满」，因为掉落期望和奖励识别本身仍是估算。原生界面用词是「充分刷取，直到满足培养计划需求」。
- 它**不改变**：选用浓缩/原粹/须臾/脆弱的规则、树脂支付顺序、掉落概率、游戏内天赋等级、奖励识别开关、任务调度；只影响培养预算估算中的预留率，进而影响规划体量、停止/切换时机以及日志里的「合成预留 N%」。
- **偏好 1 不覆盖存储的百分比**。原生 ViewModel：`IsTrainingGuideReservePercentEditable => TrainingGuideRunPreference == 0`，仅禁用输入框；偏好 1 时 `configuredPercent` 原值仍在。适配器切回偏好 0 时必须还能显示/使用之前的 7，不能把它悄悄写成 0。
- 日志可观察：原生报告「培养树脂规划 …；合成预留 {GuideReservePercent}%」。偏好 0/1 在同一库存下分别应显示配置百分比（默认 7%）/0%。

**简化算例（数字为便于理解的假设，不是游戏掉落表）**

假设某一材料链只考虑相邻两阶：

- 低阶库存扣除自身需求后还剩 `300` 个，3 个低阶可普通合成 1 个高阶，因此可结转高阶 `300 / 3 = 100` 个。
- 高阶当前库存 `0`、培养目标还需要 `130` 个，预计每刷一轮掉 `5` 个高阶（同样只是假设）。

| 情形 | 实际预留率 | 计入的高阶结转 | 还差多少 | 预计轮数 |
| --- | ---: | ---: | ---: | ---: |
| 充分刷取（偏好 1） | 0% | `100 + 0 = 100` | `30` | `ceil(30 / 5) = 6` 轮 |
| 适量刷取（偏好 0，预留率 7%） | 7% | `100 + floor(100×7/93) = 107` | `23` | `ceil(23 / 5) = 5` 轮 |
| 适量刷取（偏好 0，预留率 20%） | 20% | `100 + floor(100×20/80) = 125` | `5` | `ceil(5 / 5) = 1` 轮 |

含义是：**预留率越高，规划器越愿意「提前相信」未来的合成天赋额外产出**，所以现在预计要刷的轮数越少。上例 20% 时只规划 1 轮，是因为它预先记入了 25 个“未来天赋暴击合成出来”的高阶材料；如果实际没有触发这些额外产出，就需要后续补刷。充分刷取把实际预留率压为 0%，只按 100 个普通合成结转计算，因此规划 6 轮，较不依赖未来的合成运气。名字里的“预留”不是先扣掉一笔资源存起来，而是预算中对未来合成增益的乐观折算。

### 1.4 原生自身如何给培养模式传参

安装版 `0.68.0` 的 `OneDragonTaskItem` 在执行自动秘境时构造：

```csharp
new AutoDomainParam(0, path) { PartyName = ..., DomainName = ..., SundaySelectedValue = ... }
```

`AutoDomainParam(int domainRoundNum, ...)` 中 `0` 会转成 `DomainRoundNum = 9999`；随后 `SetDefault()`/`CopyTrainingGuideSettings` 把全局 `AutoDomainConfig.TrainingGuide*` 全部拷贝进参数。培养循环是 `while (_guideRounds < _taskParam.DomainRoundNum)`，正常由培养预算/树脂结束，而不是靠固定树脂次数截断。只有手动秘境路径才把 `DomainRoundNum` 当普通轮数上限。

**原生 `AutoDomainParam` 公开了全部九个 `TrainingGuide*` 属性（含 `TrainingGuideRunPreference` 的 int setter 归一、预留率 clamp），注释明确 JS 可按本次运行覆盖任意子集。** 本专项对其中的 7 个做透传，对不做适配的两个 fallback 属性显式传空；这是 MAS 执行层直传的正式入口，不需要反射/改原生。

---

## 2. 当前 MAS 专项的现状与差距

### 2.1 右栏与后端

| 环节 | 现状（源码位置） | 影响 |
| --- | --- | --- |
| 右栏 schema | `frontend/src/shared/groupSettingsSchema.ts:440-589`「自动秘境」只有 刷取设置 3 项、次数与树脂、每日/每周秘境；没有任何 `trainingGuide*` | 用户在 MAS 看不到也改不了总开关、偏好、预留率、动态识别等。 |
| 全局秘境白名单 | `src/bettergi_adapter/tools/one_dragon.py:2402-2424` `_GLOBAL_DOMAIN_SETTING_LEAVES["autoDomainConfig"]` 只含 `specifyResinUse`、4 个旧树脂计数、`autoArtifactSalvage`、`rewardRecognitionEnabled` | 原生九个培养字段不会被读取/规整/写入 owner 副本；`_GLOBAL_DOMAIN_LEAVES` 由其派生，所以运行时快照也不会还原它们。 |
| 默认值/读 | `one_dragon.py:2550-2579` `read_global_domain_settings` 的 `default_values` 无这些键；`_coerce_domain_leaf:2480-2498` 无对应类型分支 | 前端拿不到完整稳定回显。 |
| 写 | `one_dragon.py:2582-2625` `write_global_domain_settings` 的 else 一律 `bool(value)`；`write_user_global_domain_settings:2667-2685` 只保留白名单键 | 不能把新键直接塞进白名单了事：int/string 会被 `bool()` 写坏，`bool("false")` 还会变 True。 |
| Plan 映射 | `src/bettergi_adapter/tools/one_dragon_plan.py:304-317` `RIGHTBAR_TO_PLAN["自动秘境"]` 与 `:109-128` 的步骤白名单都只含旧字段 | 即使前端硬发新键，落 Plan 时 `validate_step_settings` 会丢弃；执行层读不到每实例覆盖值。 |
| 执行层 | `src/bettergi_adapter/resources/MASOneDragon/main.js:246-287` 只设 roundNum/队伍/秘境/奖励/分解/旧树脂字段；没有任何 `p.trainingGuide* = ...` | 看似「没支持」，实际 `new AutoDomainParam(...)` 仍会从全局配置继承默认值。 |
| 选择提升指南 | `GroupSettingsPane.vue:54-55, 762-861` 已有 `GUIDE = '根据提升指南选择秘境'`，周表/每日表选它会写 `DomainName`；main.js `domainNameOf` 原样传给 `p.domainName` | 用户现在就能从 MAS 选提升指南；一旦这么选，未适配的隐藏继承问题会真实发生。 |

### 2.2 两个实际风险

**风险 A：隐式继承 BGI 全局设置，破坏账号隔离**

`main.js` 的 `new AutoDomainParam(roundNum)` 会执行 `SetDefault()` 从 `User/config.json` 拷贝全部培养字段。适配器没把新字段纳入 owner 副本/快照，也没在 main.js 覆盖它们，于是：

- 独立账号 A 在 MAS 里没设过偏好，也可能吃 BGI 原生全局里的 `preference=1` / `reserve=15` / 低等阶开关，甚至继承一个本专项并不打算使用的原生备选秘境；B 账号同样受影响。
- shared 模式 `Default` owner 与独立 owner 的配置边界对这批字段失效。
- 运行结束 `restore_global_battle_config` 只还原由白名单派生的叶子；没纳入的字段本来就不会由 MAS 改写，看似"不残留"，实际是**原生全局值一直就是各账号生效值**。一旦后续只给部分字段加物化而不加完整快照，又会留下跨账号残留。

**风险 B：`roundNum` 有限上界会截断自动培养规划**

当前 `main.js:246-265`：`specifyResinUse=true` 时 `roundNum = 各树脂次数之和`，否则 `999`，再 `new AutoDomainParam(roundNum)`。本机原生 config 的 `originalResinUseCount=1` 且 `specifyResinUse=true`；用户若在 MAS 选提升指南，默认继承 `trainingGuideCalculateRunsEnabled=true`，原生培养循环只允许 `_guideRounds < DomainRoundNum`，可能刷 1 轮就被 `limitReached` 停掉；而原生一条龙自己传的是 `0 → 9999`，让培养预算决定何时停。也就是说：**只加配置透传、不调整轮数，偏好改了也可能看不到应有的预算效果。**

> 偏好/预留率不负责轮数上界。必须把「培养自动模式下的轮数」与「普通指定树脂轮数」分开处理。

### 2.3 容易漏掉的相关字段

- 原生动态识别：培养路径还区分 `trainingGuideRewardRecognitionEnabled`（是否用领奖结果修正预算）和普通 `rewardRecognitionEnabled`（掉落统计/常规识别）。`AutoProxy` 因 `IfSendDropStatistics` 强制打开普通识别（`AutoProxy.py:670-687, 856-860`）时，**不能顺带强行改变培养识别**，否则会改变原生预算行为/用户关闭动态识别的意图。两者可同时为真，但存储、回显、赋值必须分开。
- `TrainingTargetsJson` / `SetTrainingTargets` 是 JS 每次运行的临时自定义目标，不是 `AutoDomainConfig` 持久化 UI 项，本专项右栏无需适配。

---

## 3. 推荐架构：只搬运原生契约，不在适配层重算

### 3.1 数据流（沿用现有 globalDomain 机制）

```text
MAS 右栏（自动秘境实例 N）
   │  source = 'globalDomain'，camelCase 原生键
   ▼
POST /bettergi/global-domain/settings?groupName=自动秘境-N
   │ 后端规整类型/范围（共享同一个规范化函数）
   ├─► OneDragon.Plan（RIGHTBAR_TO_PLAN，camelCase → Plan settings）
   │      └─ 每个自动秘境实例独立；shared 写 script.Shared，否则账号 OneDragon
   └─► data/{script}/{owner}/GlobalDomain/settings.json（owner：Default 或账号 UUID）
          │ 运行时 AutoProxy 快照 BGI 全局叶子后 apply_user_global_domain_settings
          ▼
       BGI User/config.json → autoDomainConfig.trainingGuide*
          │ new AutoDomainParam(...) SetDefault 继承
          ▼
main.js dispatchCombat 自动秘境：用本步骤 Plan settings 逐项覆盖 p.trainingGuide*
          ▼
原生 AutoDomainTask：domain==GUIDE && calculate && 总开关 → 用偏好解析预留率 → 预算/停止
```

为什么仍要双写：

- **owner 副本 + `apply_user_global_domain_settings`** 服务原生回退路径、非执行层的物化一条龙、以及 `AutoDomainParam.SetDefault` 的全局默认值来源；shared/independent 隔离由现成 owner 解析负责。
- **Plan settings + main.js** 服务默认的直连执行层，使同一账号多个「自动秘境」实例可以各有偏好（与现有 `autoArtifactSalvage`、`rewardRecognitionEnabled`、树脂字段的设计一致）。全局 `autoDomainConfig` 仍只有一份，不能作为多实例的唯一真相源。
- 运行时快照：`_GLOBAL_DOMAIN_LEAVES` 从 `_GLOBAL_DOMAIN_SETTING_LEAVES` 自动派生并进入 `_ALL_RUNTIME_GLOBAL_LEAVES`；`snapshot_global_battle_config` 对叶子记录 `(原本是否存在, 原值)`，`restore_global_battle_config` 原本缺失则删、存在则回写。**把要管理的字段（包括只用于置空的两个 fallback 叶子）纳入快照集合后自动还原**，但必须加测试锁住；原生运行过程可能写回配置，不得用运行后值覆盖 owner/原生全局。

### 3.2 方案取舍

| 方案 | 结论 |
| --- | --- |
| **A. 全组字段纳入 globalDomain + Plan + JS 显式覆盖（推荐）** | 复用既有机制，多实例/共享/原生回退/快照全都有路径；工作量集中、风险可测。 |
| B. 只在 `main.js` 按全局 config 读值传给 Param | 不行：无法按账号/每实例隔离，且 Python/JS 自己读全局会越过 owner 语义。 |
| C. 把新字段存进 per-user OneDragon JSON | 不行：用户的一条龙副本和原生存档不是同一语义；`GlobalDomain/settings.json` 才是适配器现有秘境全局段副本。 |
| D. 在 Python/JS 重新实现预留率/轮数规划 | 不行：原生已有并会持续演进，适配层重算会漂移；只透传并修正原生调用参数。 |

---

## 4. 分模块实施清单

### 4.1 `tools/one_dragon.py`：注册、类型化读写、默认值

1. 在 `_GLOBAL_DOMAIN_SETTING_LEAVES["autoDomainConfig"]` / 等价的类型化 spec 中接纳 7 个适配键：`CalculateRunsEnabled`、`RunPreference`、`CraftingBonusReservePercent`、`RewardRecognitionEnabled`、`RewardFailureBudgetEnabled`、`LowARAdaptationEnabled`、`DiagnosticsEnabled`。不要只加「刷取偏好」两项：同一组共享总开关/动态预算；部分接管会让其余键继续从原生全局泄漏。若前端分期，可先只渲染总开关/偏好/预留率三项，但后端/执行层先接纳这 7 项。两个原生 fallback 键单独按 §4.6 中性化，不属于可编辑白名单。
2. 为每个键定义**类型与规范化**（单一 spec 表，读/写/Plan 前处理共用），至少：

   | 键 | 规范化建议 |
   | --- | --- |
   | 5 个 bool：`CalculateRunsEnabled` / `RewardRecognitionEnabled` / `RewardFailureBudgetEnabled` / `LowARAdaptationEnabled` / `DiagnosticsEnabled` | 只接受真 bool 或明确的 `"true"/"false"`/`0/1`；`bool("false")` 必须是 False。读取缺失/None 用原生默认。 |
   | `trainingGuideRunPreference` | 转 int（拒绝把 bool 当 int）；只留 `0/1`，非法按原生归一为 `0`；JSON 中必须是数字而非字符串/布尔。 |
   | `trainingGuideCraftingBonusReservePercent` | 整数；按原生 `0..20` clamp（默认 7）；不可解析输入不写坏配置。 |
   | `trainingGuideFallbackDomainName` / `trainingGuideFallbackSundaySelectedValue` | **不接收用户输入**。仅在 MAS 管理的运行时强制为空串 `""`；snapshot 需覆盖其原值，详见 §4.6。 |

3. `read_global_domain_settings.default_values` 补原生默认：calculate=`True`、preference=`0`、percent=`7`、guide reward recognition=`True`，其余 False/空串。`_coerce_domain_leaf` 显式处理新键，**返回真正的 bool/int/str**，别落到 `return value` 原样或 bool 强转。
4. `write_global_domain_settings` 按上述 spec 写，保留同段其他未知字段和现有 `resinUsage` 逻辑；只更新发生变化的叶子。`write_user_global_domain_settings` 通过白名单自动接受新键，无需改结构。
5. `_GLOBAL_DOMAIN_LEAVES` 包含 7 个适配键；两个 fallback 叶子即使不在普通编辑白名单内，也要加入运行时快照/置空集合。核对 `snapshot_global_battle_config`/`restore_global_battle_config` 对「原本缺失 → 运行写出 → 恢复删除」以及原生已在的旧值还原。`apply_user_global_domain_settings` 继续只读 owner 副本写全局，不反向读全局覆盖 owner；fallback 置空是只影响本次运行的临时值，结束必须恢复。

**旧 owner 副本迁移**：升级前已有的 `GlobalDomain/settings.json` 没有新键。现语义是读时用 BGI 全局补齐；用户下一次在右栏保存时 `useGroupSettings` 提交整份来源快照，新键会自然落入 owner 的 Plan 与副本。建议保留这个「首次保存前跟随 BGI 现状」的可解释语义，同时做**只补缺、不覆盖**的新键落盘（首次运行/首次保存时为旧副本补齐当前生效值），避免运行前 UI 显示一套而实际继承另一套。绝不能把已有 `preference=1` 静默改回 0 或把已存 percent 改 0。

### 4.2 `tools/one_dragon_plan.py`：进入 Plan 与校验

- `RIGHTBAR_TO_PLAN["自动秘境"]` 加入 7 个适配键的 camelCase 同名映射（Plan settings 沿用 camelCase，与原生键同名最不易错）。**不要映射两个 fallback 键**。
- `BUILTIN_STEP_SETTING_KEYS["自动秘境"]` 加入同样 7 键，否则 `merge_rightbar_into_plan` → `validate_step_settings` 会丢掉。
- 保持**假值也能落盘**：`False`、`0` 都是有效选择（关闭动态识别、偏好 0），映射/合并/回显不能用 truthiness 过滤 `0/false`。现有 `merge_rightbar_into_plan`/`extract_rightbar_from_plan` 用 `in`/key-presence，方向是对的，需要用测试锁住。
- 在 `_route_combat_to_plan` 写入前/`merge_rightbar_into_plan` 校验层确保 Plan 中也是规范类型（尤其前端 `<a-select>` 发出的是字符串 `"0"/"1"`，不能直接成为 Plan/原生 int 字段）。
- `plan_steps_to_native_settings` 供原生覆写时只收非空标量；bool false/整数 0 不应被过滤（现有逻辑只跳 None/空串，已正确保留 0/False）。fallback 的两项不在这里出现，置空由 globalDomain 物化层和 main.js 负责。

### 4.3 `api_service.py` / `AutoProxy.py`

- `api_service` 的读取链路不用新增接口：`read_global_domain_settings` → `_read_combat_from_plan` 会按新映射让 Plan 优先回显；保存链路 `_commit_combat_settings` 先更新 Plan，再 `write_user_global_domain_settings` 写同一个 owner 的剩余/全量字段。注意把**规整后的** settings 传给两边，避免 Plan 得字符串、副本得 int。
- `AutoProxy` 物化链已在 MAS 槽位路径（`AutoProxy.py:836-860`）与原生覆写路径（`:895-913`）都调用 `apply_user_global_domain_settings`；无需新增分支。确保 shared 时 owner=`Default`，但 Plan 写 `script.Shared`，两套语义不要混。
- `drop_statistics_enabled` 只强制一般奖励识别；不得强制 `trainingGuideRewardRecognitionEnabled` 或修改 `preference/reservePercent`。可选择只在日志/通知提示「培养动态识别由专项培养设置控制」。
- 无新增原生键要写进 `resources/OneDragon/默认配置.json`：这些是全局 `autoDomainConfig`，不是一条龙顶层字段。不要改模板来「补默认值」。

### 4.4 `resources/MASOneDragon/main.js`：这次的关键执行点

在 `case "自动秘境"` 构造 `AutoDomainParam` 后，用**存在性判断**按本步骤 settings 覆盖原生属性（7 个适配键）；另对原生 fallback 两项无条件传空串：

1. **类型显式**：
   - bool 字段用现有 `toBool(s.xxx)===true/false`；只有 `!== undefined && !== null && toBool(...)!==null` 才覆盖，避免字符串 `"false"` 被当真。
   - `trainingGuideRunPreference` 用 `Number(...)` 转 JS number，仅 `0/1`（后端已规范，前端/旧数据也要防御）；`trainingGuideCraftingBonusReservePercent` 用 `Number(...)` 后 `Math.trunc`+clamp 0..20（或信任后端规范）。
   - 数字 `0`、布尔 `false` 不能被 `if (s.xxx)` 跳过；用 `s.xxx != null` / `Object.prototype.hasOwnProperty` 或 `!== undefined`。
   - **两个 fallback 不读 Plan settings，直接强制清空**：`setProp(p, 'trainingGuideFallbackDomainName', '')`、`setProp(p, 'trainingGuideFallbackSundaySelectedValue', '')`。即使原生全局或 `SetDefault()` 继承了旧备选，也必须覆盖为空；不能因为 settings 没这两个键就不管它们。原生 `trainingGuideFallback*` 属于字符串字段，空串在此处是有意的「无原生备选」，不是用户编辑值。
2. **旧版 BGI 容错**：对九个原生属性（7 个透传 + 2 个强制空）都建议用现有 `setProp(p, 'trainingGuide...', value)`，老版本无此属性时只打 `MAS_PROP_UNSUPPORTED` 不抛异常中断整步；当前安装版 0.68.0 有公开属性，正常赋值。
3. **修正培养模式轮数**：
   - 先完成本步骤属性覆盖；若 `domainName === GUIDE` 且有效的 `p.trainingGuideCalculateRunsEnabled === true`（Plan 未写则可能由构造时的 owner 全局值继承），把本轮 `DomainRoundNum` 置为原生等效的 `9999`（或构造时用 `0`），**不要让 `resinRounds`/999 截断自动预算**。建议在构造后 `p.domainRoundNum = 9999`，旧版无该属性时 `setProp` 日志降级。
   - 仍照常把 `specifyResinUse` / 树脂次数 / `resinPriorityList` 传入：0.68.0 的培养路径仍用 `_taskParam.ResinUsage` 的候选和额度支付树脂；「不截断轮数」不等于忽略指定树脂额度。
   - 手动秘境，或提升指南但总开关关闭的简化首本模式：保留现有 roundNum 换算，避免改变存量普通秘境行为。
4. `trainingGuideRewardRecognitionEnabled`、`trainingGuideRewardFailureBudgetEnabled` 等是 `p` 的独立属性；不要用 `p.rewardRecognitionEnabled` 代替。`AutoProxy` 强制旧识别为 true 时，不要覆盖用户明确设为 false 的培养识别。
5. 不改普通 `domainNameOf`、星期 gate、队伍解析；培养路径下 `domainName` 仍解析为哨兵，原生内部自行切多个秘境。报告里出现 `MAS_STEP_DONE` 只表示原生调用正常返回；不能凭某天日志没有全部计划材料判失败。

### 4.5 前端回显与控件

- 在「自动秘境」新增独立 tab/section **培养计划**（放在刷取设置与次数与树脂附近即可），所有键 `source:'globalDomain'`。字段标签/帮助文案走现有 i18n 表并重建 `ui/user.js` 等产物，不直接写死中文。
- **第一阶段（本次新增配置的最小闭环）**：
  1. `trainingGuideCalculateRunsEnabled`：SwitchTile「自动计算今日刷取次数」，说明只在秘境选「根据提升指南选择秘境」时进入培养自动规划；默认 true。
  2. `trainingGuideRunPreference`：下拉/单选，值必须保存数字 `0/1`。标签照原生语义：
     - `0` 适量刷取，依靠合成天赋收益补足材料；
     - `1` 充分刷取，直到满足培养计划需求。
     帮助明确「只影响培养预算对合成天赋收益的预留，不是树脂种类/浓缩树脂偏好，也不直接改变掉落」。
  3. `trainingGuideCraftingBonusReservePercent`：整数输入 `0..20`，默认 7，单位 `%`；帮助说明「仅适量刷取时生效；越高预计刷取越少、越依赖后续合成，可能需补刷」。**偏好=1 时禁用但保留显示原值**，可显示「当前充分刷取实际按 0% 计算；切回适量刷取恢复此值」。实现时不要把它写成 0 或从 store 删除。
  4. 依赖关系：总开关 false 时偏好/预留率等禁用但保留存储值，不自动改写；切回 true 原值恢复。建议做专用 `TrainingGuideSettings.vue`（类似现有 `SereniteaPotPurchase.vue` 的专用分支）或在通用 schema 上扩展多条件 `enabledWhen`；现有单个 `masterKey` 不擅长「总开关 AND 偏好=0」的多条件。**不要**把偏好做成 bool；不要用 `invert` 冒充枚举。
  5. 是否禁用不应仅凭当前选中的秘境名：MAS 有每日/每周表，且原生这些配置在手动秘境时仍可编辑只是不生效。可以显示状态提示「仅当当天秘境为提升指南且总开关开启时生效」。
- **第二阶段补齐其余计算/诊断控件**（后端/执行层第一阶段已接纳，所以只是加 UI）：
  - `trainingGuideRewardRecognitionEnabled`（按领奖结果更新库存）及子项 `trainingGuideRewardFailureBudgetEnabled`（仅父项为 true 可编辑）；
  - `trainingGuideLowARAdaptationEnabled`；
  - `trainingGuideDiagnosticsEnabled` 放折叠的「开发者工具」，说明写 `User/Diagnostics`、默认关。
- 类型边界：前端组件若输出字符串数字（`<a-select>` 的 `value` 是 `"0"/"1"`），可以在前端转换后 emit number，但后端仍必须独立规范化——不能依赖 UI 保证磁盘类型。
- 只改本专项自有仓库的文件与构建产物；不要改原生安装目录的配置/程序。

### 4.6 已确认不适配：原生备选秘境 + 周日序号 → 用 MAS 多步骤承担

- **决定**：不把 `trainingGuideFallbackDomainName` / `trainingGuideFallbackSundaySelectedValue` 做成右栏控件，不写进 `RIGHTBAR_TO_PLAN` / `BUILTIN_STEP_SETTING_KEYS`，不在文档验收里承诺原生备选功能。
- **MAS 替代手段已经存在**：自动秘境支持同一基名的多个实例（`build_combat_steps` 按 Plan 顺序保留 `自动秘境` / `自动秘境-备选` 等独立步骤，`main.js` 每次 `runAutoDomainTask` 独立执行并读取各自 settings）。因此可以在 Plan/队列中先放一个「提升指南自动计算」实例，再放一个普通手动秘境实例；后者的 `domainName`、队伍、策略、周日/限时奖励等完全走普通自动秘境已有配置，不依赖原生 fallback 的两个字段。
- **仍必须中性化原生 fallback**：即使不开放 UI，`BGI 原生全局 config.json` 或旧 owner/Plan 中可能留有非空的 `trainingGuideFallbackDomainName`。`SetDefault()` 会继承它，导致 MAS 第一个培养步骤结束时原生又自动跑一次备选，与 MAS 自己的后续步骤重复。故在 MAS 管理的自动培养运行中：globalDomain 物化层把两个 fallback 叶子临时写为空串，`main.js` 也对 `p` 的两个属性强制空串；两者都必须在现有运行快照内，运行结束恢复 BGI 原值。该中性化只作用于 MAS 写配置/执行路径，**原生来源不覆写时仍由 BGI 自己管理**。
- **边界说明**：原生 fallback 原本可在「目标完成/无可刷目标」时用剩余轮数预算顺带刷备选；MAS 的第二步是编排层的独立步骤，按队列顺序在第一步正常返回后执行，不读取培养计划是否真正完成。若未来需要「仅当培养完成才运行备选」的条件分支，那是 MAS 执行层的条件编排能力，另行设计，不属于本次原生 fallback 适配。

---

## 5. 兼容、迁移与边界

| 场景 | 建议行为 |
| --- | --- |
| 新账号无 `GlobalDomain/settings.json` | 7 个适配字段读取按原生默认/当前 BGI 全局显示；运行时仍由现有机制继承/物化。保存后 owner 副本+Plan 固定这 7 键；两个原生 fallback 不保存为用户值，执行时临时置空并恢复。 |
| 旧 owner 副本缺新键 | 读取以 BGI 当前值补显；首次保存整份来源快照把 7 个适配键写入 owner/Plan（只补缺，不覆盖已有新值）。可选在首次运行物化前对旧副本做同样补缺，使运行与界面一致。旧副本/旧 Plan 里若残留 fallback 值也不生效于 MAS 运行（被中性化）。 |
| shared | owner=`Default` 所有 shared 账号共用培养偏好；Plan 写 `script.Shared`。符合共享语义，UI 已有共享提示。 |
| independent A/B | A、B 各自 owner 副本与 Plan，互不串值；运行结束 BGI 全局恢复为原快照，不把 A 的值留给 B 或原生 GUI。 |
| 原生来源（不覆写） | MAS 不写该账号任何配置，继续用 BGI 原生全局；预期不受专项控制。 |
| 原生来源 + 覆写常规配置 | 现有 `_write_native_one_dragon` 会物化 globalDomain owner 副本并在结束还原；新字段随白名单/快照生效，不要漏掉此路径。 |
| 旧版 BGI 无 `trainingGuide*` 属性 | `setProp` 记录 `MAS_PROP_UNSUPPORTED` 并继续；不把不支持当步骤失败。可在 UI 标注「需 BGI 0.68.0+（以实际版本为准）」。 |
| 未改动的既有设置 | 普通手动秘境、总开关关闭的简化提升指南、非自动秘境组、首领/地脉花/幽境不受影响；不要改默认模板或强制所有账号进入培养模式。 |
| 非法值 | `RunPreference` 非 0/1 归一 0；百分比越界 clamp；fallback 两项不接受用户输入，运行期固定空串。 |
| diagnostics | 默认 false；只控制原生诊断文件输出，不是运行必需项，不要自动开启。 |

**关于不静默迁移**：偏好/百分比是用户预算意图。绝不能因为 native 当前某些字段为默认值就在加载或物化时把 preference 1 改成 0，或把 percent 写成 0；也绝不能在 preference 1 时丢弃用户原来存的 7，否则切回适量刷取会意外变成 0% 更激进/或 7 丢失。

---

## 6. 测试与验收计划

### 6.1 后端单测（建议新增 `tests/test_training_guide_settings.py`）

1. **默认值/读取**：无 `config.json` 或 `autoDomainConfig` 缺段时返回原生默认：calculate=True、guideRewardRecognition=True、preference=0（int）、percent=7（int）、其余 bool False/str 空。读取真实形状 fixture（含 camelCase、字符串/数字混合脏值）规整类型正确。
2. **写入保真**：写一组非默认值（calculate=False、preference=1 同时 percent 保留 7、动态识别 False、失败预算 True、lowAR=True、diagnostics=True）；断言 `config.json` 中类型正确、同段未列字段和 `resinUsage` 原样保留，其他账户不受影响。
3. **规范化**：preference `"1"`→int1、`2`/`-1`→0；percent `"20"`→20、`25`→20、`-1`→0、脏字符串不写坏；bool `"false"`→False；invalid 输入不会半提交 Plan/副本。
4. **owner/共享**：A(independent) 写 pref1 不改 B 副本；B 读仍自己值；shared 写 `Default` 不写某账号目录，另 shared 账号读到同一值；读回显是 owner 值不是 BGI 全局旧值。
5. **物化—快照—还原**：BGI 全局原无 `trainingGuide*`/仅有部分；运行物化 owner 的 7 个适配键、并把两个 fallback 叶子置空后，`restore_global_battle_config` 精确删除/还原原值（含原本非空 fallback 的恢复和嵌套空段清理）；原生在运行中改写字段也不会被当 owner 新值写回。原生回退/覆写路径同样覆盖。
6. **Plan 往返**：`_commit_combat_settings`/`merge_rightbar_into_plan` 把 7 个适配键写入指定 autoDomain 实例，`validate_step_settings` 不丢；0/false 保留；fallback 两键不进入 Plan；`_read_combat_from_plan` 回显 Plan 优先于副本；两个自动秘境实例不同偏好互不覆盖；shared 写 `script.Shared`，counter/账号私有字段不被影响。
7. **隔离识别**：AutoProxy `IfSendDropStatistics=True` 只强制 `rewardRecognitionEnabled`，不改 guide 专属字段；`trainingGuideRewardRecognitionEnabled=False` 原样落盘/传入。
8. **兼容**：旧 owner 副本无新键读取/保存补全而不覆盖；手动秘境行为回归；默认模板未新增这些全局键。

### 6.2 JS 执行层测试（扩 `tests/one_dragon.test.mjs`，用可赋值的 `AutoDomainParam` stub）

- `settings.domainName = GUIDE`、`trainingGuideCalculateRunsEnabled=true`、`specifyResinUse=true` 且 counts 合计 1 → 调用一次 `runAutoDomainTask`；构造参数/最终 `DomainRoundNum=9999`，而普通手动秘境仍沿用现有有限 roundNum（防回归）。
- 总开关 `false` 的 GUIDE（简化首本）不被当作自动培养，保留普通轮数路径。
- 7 个适配字段分别覆盖 stub 的继承默认：preference=1、percent=7（若偏好1不改percent）、calculate=false、动态识别=false、失败预算=true、lowAR=true、diagnostics=true；数字 0 / 布尔 false 不要被 truthiness 跳过；`"false"`/`"true"` 字符串布尔被正确规范；偏好/百分比字符串数字转成 JS number。
- **fallback 中性化**：stub 构造时继承 `trainingGuideFallbackDomainName="旧备选"`、`trainingGuideFallbackSundaySelectedValue="2"`，Plan settings 不含这两键（或即便含也不采纳），dispatch 后最终两项必须都是 `""`，且不影响 `runAutoDomainTask` 被调用。
- stub 的 `trainingGuide*` setter 抛「无属性」（模拟旧版 BGI）时 `MAS_PROP_UNSUPPORTED` 记录且后续 `runAutoDomainTask` 仍被调用、无 `MAS_STEP_FAIL`。
- 旧字段行为回归：周表解析、奖励、队伍、分解、树脂仍保持原测试通过。

### 6.3 前端与构建

- `npm run typecheck`；更新 schema/组件/六语种 i18n 源表后 `npm run build` 并提交重建制品，`npm run check:artifacts` 或等价 CI 闸门通过。
- 预览 mock/手工：偏好 0 时百分比=7 可编辑；切偏好 1 时百分比禁用且仍显示 7（底层未变 0），再切回 0 恢复可编辑；总开关关时子项禁用但值保留；保存请求/回读值类型正确（int 0/1、int percent、bool、string）；不存在半提交或刷新闪烁。
- 若第一版只上三项，预览/测试也确认后端全组读回照常写入副本，不因未渲染而丢失原生已有值。

### 6.4 原生实机验收（0.68.0）

1. 选择提升指南并开启自动计算；保持同一库存/队伍，先适量 7% 再充分（偏好 1）。查看 BGI 日志「培养树脂规划 … 合成预留 X%」：前者 7%，后者 0%；同样材料前者规划轮数/预算通常不多于后者，直到需求满足/树脂限制。偏好 1 后查看磁盘/回读百分比仍为 7；切回 0 仍用 7。
2. 手动秘境：改偏好 0↔1，本身行为/轮数不变；总开关关掉后选提升指南：仅第一个可用秘境、不出现自动规划。确认 UI 帮助与实际一致。
3. MAS 直连执行层指定树脂次数=1 且选择提升指南：不应只刷 1 轮就因 MAS 传入的 `DomainRoundNum` 截断；应像原生物理上由培养预算消耗允许树脂并结束。
4. 动态识别：默认开时领奖后预算动态变化；关闭后按初始固定预算。失败预算只在培养识别开时可用；确认普通掉落统计强制识别不把培养动态识别改开/关。
5. 两独立账号 A(pref1)/B(pref0 7%) 先后运行：BGI 全局每次运行临时生效值正确，结束恢复；B 不继承 A；shared 两号读同一 Default。测试结束后 BGI 原生 `config.json` 不残留 MAS 临时值。
6. **备选替代与中性化**：在 BGI 原生全局里故意预置一个非空 fallback + 周日序号，再从 MAS 跑「提升指南自动计算 → 手动备选秘境」两个实例：第一个步骤内部不得触发原生 fallback；第二步按自己的手动 domain/奖励正常执行；运行后 BGI 原生 config.json 的原 fallback 值恢复。低等阶/诊断仅在对应开关时生效；诊断可写 `User/Diagnostics`，默认关闭不产额外文件。真实游戏验收受随机掉落、OCR、网络影响，结构/日志断言优先，不把单次具体轮数当固定契约。

---

## 7. 建议分阶段落地

| 阶段 | 范围 | 验收 |
| --- | --- | --- |
| **P0（本次最低可交付）** | 7 个适配键后端 spec/默认值/读写/白名单/快照测试 + 两个 fallback 叶子中性化/还原测试；Plan 映射+白名单（仅 7 键）；main.js `setProp` 透传 7 键、强制清空 2 个 fallback + 自动培养轮数修正；前端只加「自动计算开关 + 刷取偏好 + 合成收益预留率」专用区、i18n/构建、基础测试 | MAS 可保存/回显/按账号隔离偏好；偏好 1 显示有效 0% 但保留原百分比；真实提升指南模式不再被 roundNum 截断；原生 fallback 不重复跑且运行后恢复；普通秘境回归通过。 |
| **P1（其余控件对等）** | 前端补「按领奖结果更新库存」「失败时固定预算」「低等阶适配」「诊断（折叠）」；组件处理总开关、偏好、识别父子的复合依赖 | 右栏可完成除原生备选秘境外的主要计算/诊断配置；字段落盘类型/范围正确；预览/多语言/制品闸门通过。 |
| **P2（治理与加固）** | 旧 owner 副本只补缺迁移；更细的旧版 BGI 能力提示；文档/手工验收；观察原生后续字段变更 | 老账号升级无隐式偏好改变；不残留、不串号；可回归。 |

## 8. 待拍板（建议默认项）

| # | 决策 | 建议 |
| --- | --- | --- |
| D1 | 只做「刷取偏好」单字段，还是整组培养设置？ | 后端/执行层一次接纳 7 个适配键；UI 至少同批交付总开关+偏好+预留率（偏好离开它们不能独立工作），其余 4 个控件 P1 补；两个原生 fallback 不开放，仅置空。 |
| D2 | 偏好是否按自动秘境实例独立？ | 是，沿用 Plan 每步 settings；owner `GlobalDomain` 副本作为原生默认/回退来源，全局段只有一份的局限沿用现有其他 domain 字段。 |
| D3 | 偏好 1 时是否把百分比存 0？ | 否。只让原生实际按 0% 计算并禁用输入，保留原值。 |
| D4 | 培养自动规划时 `DomainRoundNum`？ | 用原生一条龙等效的 0→9999，不让固定树脂次数上限截断；手动/关闭自动规划保持现逻辑。 |
| D5 | 旧副本缺字段基线从哪来？ | 保持「首次保存前反映 BGI 当前配置」，首次保存只补缺写入当前生效值；不静默重置用户意图。 |
| D6 | 是否由掉落统计强制打开培养动态识别？ | 否，两个识别字段独立；强制只限普通 `rewardRecognitionEnabled`。 |
| D7 | 原生「备选秘境 + 周日序号」是否适配？ | **不适配**（已确认）：由 MAS 多自动秘境步骤承担备选；原生两项在运行时强制为空并快照恢复，避免重复执行。 |

## 9. 源码索引

**原生（tag `0.68.0`）**

- `BetterGenshinImpact/GameTask/AutoDomain/AutoDomainConfig.cs:124-185`：九个字段、默认值、偏好/预留率 setter 归一。
- `BetterGenshinImpact/GameTask/AutoDomain/AutoDomainParam.cs:53-133,203-325`：JS 公开属性、兼容树脂属性、`SetDefault`/`CopyTrainingGuideSettings`。
- `BetterGenshinImpact/GameTask/AutoDomain/TrainingGuide/Calculation/TrainingGuideRunCalculator.cs:11-124`：预留率解析、最小轮数模拟。
- `BetterGenshinImpact/GameTask/AutoDomain/TrainingGuide/Calculation/TrainingGuideResinEstimator.cs`：以实际预留率估预算。
- `BetterGenshinImpact/GameTask/AutoDomain/TrainingGuide/RewardTracking/TrainingGuideFamilyPlan.cs:38-80`：初始预算/奖励更新/动态剩余估算。
- `BetterGenshinImpact/GameTask/AutoDomain/AutoDomainTask.cs:285-300,426-440`：`_guidePlanning` 判定、简化首本路径。
- `BetterGenshinImpact/GameTask/AutoDomain/AutoDomainTask.TrainingGuide.cs:72-74,93-130,334-368,859-904`：有效预留率入口、循环上限、备选秘境扣轮数、预算结束判定。
- `BetterGenshinImpact/Model/OneDragonTaskItem.cs:186-222`：原生一条龙 `new AutoDomainParam(0,path)`。
- `BetterGenshinImpact/View/Pages/OneDragonFlowPage.xaml:639-683`：一条龙页总开关/偏好/备选秘境及依赖。
- `BetterGenshinImpact/View/Pages/TaskSettingsPage.xaml:1454-1660`、`BetterGenshinImpact/ViewModel/Pages/TaskSettingsPageViewModel.cs:89`：完整设置项及「偏好 1 禁用预留率输入」。
- `BetterGenshinImpact/GameTask/AutoDomain/TrainingGuide/Configuration/TrainingGuideDomainOptions.cs:48`：备选奖励序号候选。

**MAS 专项（当前 HEAD `ecf3294`）**

- 右栏：[`groupSettingsSchema.ts:440`](../frontend/src/shared/groupSettingsSchema.ts#L440)、[`GroupSettingsPane.vue:54`](../frontend/src/features/user/GroupSettingsPane.vue#L54)、[`GroupSettingsPane.vue:762`](../frontend/src/features/user/GroupSettingsPane.vue#L762)、[`useGroupSettings.ts:14`](../frontend/src/features/user/useGroupSettings.ts#L14)。
- 全局段读写：[`one_dragon.py:2385-2701`](../src/bettergi_adapter/tools/one_dragon.py#L2385)、快照还原 [`one_dragon.py:2326-2382`](../src/bettergi_adapter/tools/one_dragon.py#L2326)。
- Plan/执行参数：[`one_dragon_plan.py:108-177`](../src/bettergi_adapter/tools/one_dragon_plan.py#L108)、[`one_dragon_plan.py:292-346`](../src/bettergi_adapter/tools/one_dragon_plan.py#L292)、[`api_service.py:115-204`](../src/bettergi_adapter/api_service.py#L115)。
- 运行期：[`AutoProxy.py:670-687`](../src/bettergi_adapter/AutoProxy.py#L670)、[`AutoProxy.py:836-860`](../src/bettergi_adapter/AutoProxy.py#L836)、[`AutoProxy.py:895-913`](../src/bettergi_adapter/AutoProxy.py#L895)。
- 执行层：[`main.js:155-163`](../src/bettergi_adapter/resources/MASOneDragon/main.js#L155)、[`main.js:246-294`](../src/bettergi_adapter/resources/MASOneDragon/main.js#L246)。
- 可参考的专用控件先例：[`SereniteaPotPurchase.vue`](../frontend/src/features/user/SereniteaPotPurchase.vue)、[`serenitea_pot.py`](../src/bettergi_adapter/tools/serenitea_pot.py)、[`serenitea-pot-purchase-day-analysis.md`](./serenitea-pot-purchase-day-analysis.md)。

## 10. 实施记录（2026-12-19）

分支 `feat/bgi-training-guide-run-preference`（从 `ecf3294` 开出）已完成 P0 及 P1 的右栏控件，共适配 7 个培养字段；原生备选秘境 + 周日序号按 D7 不适配，仅中性化原生继承值。

- **后端（`tools/one_dragon.py`）**：`autoDomainConfig` 白名单新增 7 个适配键；补原生默认值（总开关/培养奖励识别 true、偏好 0、预留率 7、其余 false）；读写统一 int/bool 类型规整——偏好仅 `0/1` 非法归一 0，预留率整数 clamp `0..20`，字符串 `"false"` 不会变真；枚举/百分比在 Plan 与 owner 副本前共用 `normalize_global_domain_settings`。两个原生 fallback 键不入可编辑白名单、不进右栏回显，但列入 `_ALL_RUNTIME_GLOBAL_LEAVES`；`apply_user_global_domain_settings` 在 MAS 管理的运行中即使没有 owner 副本也强制清空全局里原本存在的 fallback 值，结束后由现有快照还原（原本非空恢复原值、原本缺失保持缺失）。
- **Plan / API / 执行层**：`RIGHTBAR_TO_PLAN["自动秘境"]` 与 `BUILTIN_STEP_SETTING_KEYS["自动秘境"]` 仅新增 7 键，`False`/`0` 保留、fallback 不映射；`save_global_domain_settings` 在任何持久化前规整。`main.js` 对 5 个 bool 用 `toBool`、偏好/百分比显式转 number 并用 `setProp` 兼容旧版 BGI；两个 fallback 无条件对 Param 传空串；当秘境为提升指南且生效的 `trainingGuideCalculateRunsEnabled === true`（含从构造继承）时把 `domainRoundNum` 置 9999，手动秘境与总开关关闭的首本模式保留原 roundNum。普通识别与培养识别仍为独立字段，掉落统计强制旧识别不改培养识别。
- **前端**：`自动秘境` 新增「培养计划」tab（初版名为「培养计划刷取设置」，后按要求缩短），实际渲染全部 7 个控件：总开关、刷取偏好（下拉存 `0/1`）、合成收益预留率（0～20）、按领奖结果更新养成库存、识别失败时按固定预算继续、低冒险等阶适配、诊断。`DragonSettingField` 新增多条件 `enabledWhen`，`GroupSettingsPane.vue` 的 `locked()` 兼容 int/字符串数字；总开关关闭时依赖项禁用但保留存储值，偏好 1 时预留率禁用但原值（如 7）不被改写；偏好控件 `ownDefault` 避免出现空值默认项。六语种 i18n 各补 17 条（共 523 条键），重建并归一提交 `ui/user.js`（未改样式语义，`user.css` 无残留 diff）。
- **自动化验证**：新增 `tests/test_training_guide_settings.py` 25 个用例（默认值/类型规整、7 键 owner 隔离与 shared Default、无副本/有副本的物化-快照-还原、原生 fallback 原本非空与缺失、Plan 映射/多实例/假值/native 映射）；`tests/one_dragon.test.mjs` 新增 4 个用例（共 9 个，覆盖培养自动 9999、继承值、手动/首本不放宽、fallback 清空、旧版 BGI setProp 容错）。全量 `pytest` **156 passed**；`ruff check`、`ruff format --check` 通过；`vue-tsc --noEmit` 通过；六语种键集校验通过；`artifacts.mjs --against disk` 源码与磁盘产物一致。因工作区尚未提交，`npm test` 默认对比 HEAD 产物的提交前闸门会按设计提示 `ui/user.js` 尚待提交，提交后应变为通过。
- **尚未做**：真实游戏客户端实机验收（同库存下偏好 0/7% 与偏好 1 的规划日志/轮数对比、提升指南直连执行层不再被固定次数截断、原生全局预置旧 fallback 时 MAS 两步备选不重复跑）；旧 owner 副本的首次补缺仍沿用现有「回读 BGI 当前值、首次保存整份快照落盘」语义，未做批量迁移脚本。
