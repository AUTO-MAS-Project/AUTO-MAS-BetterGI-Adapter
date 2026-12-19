# BetterGI AutoFight 共享默认配置：字段对应草案

> 状态：字段设计基线；首版实现已落在 `feat/autofight-advanced-settings`。
>
> 基线：BetterGI 0.68.0。字段事实、原生硬覆盖和自定义组行为见[《BetterGI AutoFight 字段说明与适用任务》](./bettergi-autofight-fields-guide.md)，本文不重复全部背景。
>
> **首版实现口径**：四个内置战斗组与自定义配置组的「战斗策略高级」标签页已加入；共享页采用一个总开关，启用时按当前记录的全部适用字段投影，关闭时全部不写。逐字段三态“未设置/显式值”保留为后续细化方向，不属于首版已实现行为。C 档仍不进入共享面板。

## 1. 要解决的问题

为适配层的四个内置战斗专项增加**一份可继承的 AutoFight 共享默认值**：

- 一份逻辑配置记录，管理员/用户可以在一个地方设置；
- 默认供自动首领讨伐、自动秘境、自动幽境危战、自动地脉花四个战斗专项继承；
- 真正执行时由适配层按任务和策略类型投影到各自的原生位置；
- 只处理原生 AutoFight 中适合作为默认值、且能确认落到有效位置的部分。

这里的“共享”首先指**四个专项之间共享默认值**。账号间是否共用同一份记录，应服从适配层最终选择的 owner 作用域；它不改变原生 `autoFightConfig` 是安装级单例这一限制。

### 1.1 本草案不做的事

- 不把 36 个原生字段全部搬到共享面板。
- 不把共享默认层变成任务专用设置：首领超时、地花 `fightConfig` 全部字段、奖励识别、树脂、队伍选择等仍归各专项。
- 不试图推翻原生强制规则，例如首领恒开结束检测、秘境/幽境/地花统一入口关闭 AutoFight 拾取。
- 不自动作用于自定义 `ScriptGroup`。它们已有自己的 `pathingConfig.autoFightConfig`；是否继承共享默认以后单独立项，默认不继承、不改写适配层现有合成模板。
- 不把原生当前值复制成一份静态快照，也不靠模板默认值推定用户原生配置。

## 2. 建议的核心语义

### 2.1 共享默认层是“覆盖式默认”，不是原生配置镜像

建议每个字段支持三态：

| 状态 | 存储/显示 | 运行含义 |
| --- | --- | --- |
| 未配置 / 继承 | 共享值中不存在该字段 | **不写原生对应位置**，保留该任务原本会读到的值：原生全局当前值、原生地花配置的当前值，或任务专用设置 |
| 显式设值 | 共享值中存在该字段 | 适配层在任务运行窗口内临时写入该任务的对应位置，结束后还原 |
| 清除共享值 | 删除该键 | 回到“未配置”，下次运行不再覆盖；不把空串当作通用“继承”标记 |

布尔 `false`、数值 `0`、空串都可能是合法显式值，不能与“未配置”混用。是否允许某些字段显式空串由各字段校验决定。

这相当于：

```text
原生/任务现值 = 基线
共享默认显式值 = 可选覆盖层
```

它**不是**“把原生值整份抄进共享配置”；也不要求把每个未设置字段补成类默认值。

### 2.2 建议的覆盖优先级

从高到低：

1. **原生不可违背的任务规则**：例如首领结束检测恒开、首领/秘境/幽境拾取恒关、秘境/幽境固定超时。任何共享值都不能改变这些规则。
2. **任务专用字段或现有的显式策略路由**：例如首领 `AutoBossTimeout`、地花自己的拾取配置、现有 Plan 中各组策略。
3. **共享默认显式值**：仅对本文列入“可共享”的字段，按任务投影写入。
4. **未设置共享默认时**：不写，留给原生当前值或任务自身行为。

本草案不新增步骤级 AutoFight 覆盖；若以后需要，可把“步骤显式值”放在任务专用字段之下、共享默认之上，而不是塞进共享记录。

### 2.3 为什么需要“字段分档 + 适用标记”

四个专项没有一套完全相同的生效规则。共享默认层可以有一份字段定义，但必须标注：

- 对哪个任务生效；
- 对哪种策略生效；
- 写到原生哪个位置；
- 被原生规则忽略时，UI 是隐藏、禁用还是仅作提示。

因此不能把共享值直接序列化为一份全局 `autoFightConfig` 后宣称四组都使用。推荐分成：

- **A 档：通用引擎候选**，优先考虑放入共享默认；
- **B 档：TXT 条件增强**，可选折叠区，只对真正支持的 TXT 路径生效；
- **C 档：不进入共享默认**，继续归任务专用、原生保留或根本不对四组开放。

## 3. A 档：建议优先纳入共享默认的字段

A 档共 6 个。它们主要对应统一战斗引擎的通用战斗辅助/识别开关，不是任务结算或奖励规则。

| 共享字段（建议沿用原生键名） | 建议类型/取值 | 自动首领讨伐 | 自动秘境 | 自动幽境危战 | 自动地脉花 |
| --- | --- | --- | --- | --- | --- |
| `enableCombatTargeting` | bool，原生默认 `false` | 全局底稿；TXT/JSON 统一引擎可用，首领不覆盖 | 全局底稿；统一入口 JSON 可用；旧 TXT 自循环不保证全部走入此引擎 | 全局底稿；统一入口可用 | **不支持映射**：地花 `fightConfig` 模型没有此字段，转换后的全局默认也不会带入它 |
| `lockLostWaitTime` | 小数秒，原生默认 `0.5`；仅持续索敌启用时有意义 | 全局底稿；同左 | 全局底稿；统一入口 JSON | 全局底稿；统一入口 | 不支持映射 |
| `targetingDetectionInterval` | 整数毫秒，原生默认 `50`；建议按原生范围 1–200 归一 | 全局底稿；同左 | 全局底稿；统一入口 JSON | 全局底稿；统一入口 | 不支持映射 |
| `damageNumberRecognitionMode` | `Disabled` / `Ocr` / `Color`，默认 `Color`；写入全局时转原生枚举值 `0/1/2` | 全局底稿；战斗识别引擎可用 | 全局底稿；统一入口 JSON | 全局底稿；统一入口 | 不支持映射 |
| `drawRecognitionResults` | bool，默认 `true` | 全局底稿；仅识别结果绘制，不改变策略决策 | 全局底稿；统一入口 JSON | 全局底稿；统一入口 | 不支持映射 |
| `swimmingEnabled` | bool，原生默认 `true` | 全局底稿；战斗参数的静态游泳检测开关 | 全局底稿；统一入口构造参数时生效，旧 TXT 自循环不保证 | 全局底稿；同秘境 | **支持**：写入该次地花 `fightConfig.swimmingEnabled`，原生会转入 AutoFight 参数；同样需实际运行统一引擎 |

### 3.1 对 A 档的结论

- `enableCombatTargeting`、`lockLostWaitTime`、`targetingDetectionInterval`、`damageNumberRecognitionMode`、`drawRecognitionResults` 实际主要覆盖 **首领 + 秘境/幽境统一入口**；不能因为列在共享默认里就向用户承诺地花也生效。
- `swimmingEnabled` 是 A 档中唯一能为四组分别指定有效载体的字段：前三组写全局 `autoFightConfig.swimmingEnabled`，地花写自己的 `fightConfig.swimmingEnabled`。
- 如果产品要求“共享项必须对四组都实际生效”，则 A 档只有 `swimmingEnabled` 符合；其余 5 项更适合叫“统一引擎通用默认”。若要求“只共享真正有复用价值的默认值”，这 6 项可先保留，界面必须显示适用范围。
- `drawRecognitionResults` 是调试显示偏好，可单列为“显示默认”；若希望共享层尽量小，可先不纳入它，不影响其他字段。

## 4. B 档：TXT 条件增强，建议折叠可选

B 档共 5 个。它们只在 TXT/自动选择最终使用文本引擎时才是有效行为；JSON 引擎不消费。是否放进共享面板可单独决定，但不建议和 A 档混在同一个“所有策略通用”分组。

| 共享字段 | 建议类型/原生默认 | 自动首领讨伐 | 自动秘境 | 自动幽境危战 | 自动地脉花 |
| --- | --- | --- | --- | --- | --- |
| `actionSchedulerByCd` | 字符串，默认 `""` | 写全局底稿；`AutoFightTask` 的 TXT 路径消费，JSON 忽略 | 写全局底稿；旧 TXT 路径经 `CombatScenes` 做队伍 CD 调度；JSON 不走此调度 | 写全局底稿；旧 TXT 路径经 `CombatScenes`；JSON 忽略 | 写该次 `fightConfig.actionSchedulerByCd`；TXT 可用，JSON 忽略 |
| `guardianAvatar` | 队伍位置索引字符串，默认 `""`，空为关闭 | 写全局底稿；仅 TXT 盾奶接管逻辑消费，JSON 忽略 | **不消费**：秘境旧 TXT 自循环不是 `AutoFightTask`，没有这套盾奶接管；JSON 也没有 | **不消费** | 写该次 `fightConfig.guardianAvatar`；仅 TXT 消费 |
| `guardianCombatSkip` | bool，默认 `false` | 写全局底稿；仅 TXT，且 `guardianAvatar` 有效时才有意义 | 不消费 | 不消费 | 写该次 `fightConfig.guardianCombatSkip`；仅 TXT |
| `guardianAvatarHold` | bool，默认 `false` | 写全局底稿；仅 TXT 长按 E | 不消费 | 不消费 | 写该次 `fightConfig.guardianAvatarHold`；仅 TXT |
| `burstEnabled` | bool，默认 `false` | 写全局底稿；仅 TXT 盾奶位自动 Q 接管 | 不消费 | 不消费 | 写该次 `fightConfig.burstEnabled`；仅 TXT |

### 4.1 B 档的使用规则

- 如果某步骤选择 JSON，以上 5 项对该步骤一律应显示为“不适用/不保证生效”，不能仅写入后就当作已配置。
- 如果产品只需要四个任务都稳定的最小默认，B 档可以暂不提供；它属于“TXT 高级增强”，不是共享默认层的必需组成。
- 地花对应的是 `autoLeyLineOutcropConfig.fightConfig` / 本次 `AutoLeyLineOutcropParam.fightConfig`，**不是**全局 `autoFightConfig` 的同名字段。地花正常非空策略下不会从全局复制这些值。
- `actionSchedulerByCd` 的跨组覆盖相对广，但仍是 TXT 条件能力；若 UI 只能接受“对所有策略生效”的字段，也应把它降到 B 档或暂不纳入。
- 其中首领 TXT、地花 TXT 有明确的 `AutoFightTask` 消费路径；秘境、幽境的旧 TXT 自循环是原生兼容路径，`CombatScenes` 初始化的覆盖不等于统一引擎级别保证，UI 不应把它标成与首领同等确定。
- 写到地花 `fightConfig` 的 `guardian*`/`burstEnabled` 是原样支持转换的；但地花是否最终进入 `AutoFightTask` TXT 引擎受其自身策略解析和外部 OCR 流程约束，不能推广到其余三组。

## 5. C 档：不进入共享默认的字段

C 档共 25 个。此处列出原因和应归属的位置，避免以后误把“原生存在”当作“应该共享”。

### 5.1 已有独立配置路由或语义冲突的字段

| 字段 | 原生默认 | 不放进共享默认的原因 | 继续由谁负责 |
| --- | --- | --- | --- |
| `strategyName` | `"根据队伍自动选择"` | 四组策略真实来源不同；适配层已有通用策略、单组策略、周表/队伍覆盖和 Plan 直传。再放一个同名共享默认会形成第三套优先级。 | 现有策略路由；若要“共享默认策略”，应另立策略层设计，不混入 AutoFight 默认。 |
| `teamNames` | `""` | 是全局读取的强制角色识别兜底，不是队伍选择；不进入 `AutoFightParam`，组级/任务级传入无效，写全局又会波及所有读取方。 | 原生全局兜底或未来专门的队伍识别配置；不要和适配层已有的选队混用。 |
| `timeout` | `120` 秒 | 四组超时来源不同，三组不直接采用全局 AutoFight 超时。 | 首领 `AutoBossTimeout`/任务 timeout；地花 `fightConfig.timeout`；秘境/幽境原生固定或自身任务语义。 |

### 5.2 只有首领真正继承的结束检测组（14 个）

`fightFinishDetectEnabled`、`finishDetectConfig.fastCheckEnabled`、`finishDetectConfig.fastCheckParams`、`finishDetectConfig.checkAfterSwitchAvatar`、`finishDetectConfig.checkEndDelay`、`finishDetectConfig.beforeDetectDelay`、`finishDetectConfig.rotateFindEnemyEnabled`、`finishDetectConfig.rotaryFactor`、`finishDetectConfig.isFirstCheck`、`finishDetectConfig.checkBeforeBurst`、`finishDetectConfig.skipFightEndCheckWhenEnemyVisible`、`finishDetectConfig.blockCheckBeforeBattleSeconds`、`finishDetectConfig.paimonEndCheckEnabled`、`finishDetectConfig.paimonEndCheckDelay`。

不共享的原因：

- 首领强制开启结束检测并继承调优值；
- 秘境、幽境、地花关闭或以自己的状态机/OCR 判结束，且统一入口还会强制把总开关置假；
- 这组参数很有价值，但只是**首领专用调优**，不属于跨四个战斗组的默认。建议以后放“首领战斗高级设置”，映射到首领运行期间的全局 `autoFightConfig` 对应叶子并快照还原。
- 其中 TXT/JSON 的支持范围本来就不同，即使做成首领专用 UI 也必须标注。

### 5.3 内置战斗专项不会按全局同名项消费的拾取组（8 个）

`onlyPickEliteDropsMode`、`pickDropsAfterFightEnabled`、`pickDropsAfterFightSeconds`、`battleThresholdForLoot`、`kazuhaPickupEnabled`、`qinDoublePickUp`、`kazuhaPartyName`、`expBasedPickupEnabled`。

不共享的原因及归属：

| 字段或子组 | 原生事实 | 建议归属 |
| --- | --- | --- |
| `onlyPickEliteDropsMode` | 只被自定义路径追踪 AutoFight 处理器用于按怪物标签协调 AutoPick；四内置核心不读。 | 自定义 ScriptGroup 的原生组级配置；不进入四组共享。 |
| `pickDropsAfterFightEnabled`、`pickDropsAfterFightSeconds` | 首领、秘境、幽境强制关闭；地花转换为关闭，领奖后扫描另有自己的字段。 | 不开放为四组共享；地花专项继续管理自己的扫描设置。 |
| `battleThresholdForLoot` | 仅 TXT 引擎读取；首领强制 `-1`；地花转换丢弃；秘境/幽境不走此逻辑。 | 四组都不纳入；原生独立 AutoFight 才保留。 |
| `kazuhaPickupEnabled`、`qinDoublePickUp` | 首领/秘境/幽境强制关闭角色拾取；地花外层用自己的 `fightConfig` 字段执行拾取，不是全局透传。 | 地花专用字段继续归地花；其余三组不显示。 |
| `kazuhaPartyName` | 首领清空并关闭拾取；其他专项不开启相应拾取；地花转换时清空。 | 不纳入四组共享默认。 |
| `expBasedPickupEnabled` | 首领/秘境/幽境强制关闭；地花转换关闭。 | 不纳入四组共享默认。 |

特别注意：不要因为地花也有 `fightConfig.kazuhaPickupEnabled`、`qinDoublePickUp` 同名键，就把全局 AutoFight 的拾取八项包装成“四组共享”再偷偷映射到地花。二者语义和归属不同；地花这两项应继续放在地花专项设置。

## 6. 36 个字段处置总表

| 档位 | 字段 | 四组处置摘要 |
| --- | --- | --- |
| A | `enableCombatTargeting` | 前 3 组统一引擎写全局底稿；地花无字段。 |
| A | `lockLostWaitTime` | 前 3 组统一引擎写全局底稿；地花无字段。 |
| A | `targetingDetectionInterval` | 前 3 组统一引擎写全局底稿；地花无字段。 |
| A | `damageNumberRecognitionMode` | 前 3 组统一引擎写全局底稿；地花无字段。 |
| A | `drawRecognitionResults` | 前 3 组统一引擎写全局底稿；地花无字段。 |
| A | `swimmingEnabled` | 前 3 组写全局；地花写自己 `fightConfig`；静态开关须顺序隔离。 |
| B，可选 | `actionSchedulerByCd` | 前 3 组写全局；地花写自己 `fightConfig`；均仅 TXT 有效。 |
| B，可选 | `guardianAvatar` | 首领 TXT、地花 TXT 写各自载体；秘境/幽境不消费，JSON 忽略。 |
| B，可选 | `guardianCombatSkip` | 同上。 |
| B，可选 | `guardianAvatarHold` | 同上。 |
| B，可选 | `burstEnabled` | 同上。 |
| C | `strategyName` | 沿用现有策略路由，不纳入。 |
| C | `teamNames` | 全局识别兜底；语义冲突且任务/组级传递无效，不纳入。 |
| C | `timeout` | 首领、地花有专用；秘境/幽境统一入口固定覆盖，不纳入。 |
| C | `fightFinishDetectEnabled` | 仅首领强制启用或继承；其他组关闭/外部判定，不纳入。 |
| C | `finishDetectConfig.fastCheckEnabled` | 首领专用调优；其他组不靠此结束。 |
| C | `finishDetectConfig.fastCheckParams` | 同上。 |
| C | `finishDetectConfig.checkAfterSwitchAvatar` | 首领 JSON 等可继承；不跨四组，不纳入。 |
| C | `finishDetectConfig.checkEndDelay` | 首领专用结束调优，不纳入。 |
| C | `finishDetectConfig.beforeDetectDelay` | 同上。 |
| C | `finishDetectConfig.rotateFindEnemyEnabled` | 首领 TXT 等可继承；JSON 不支持且其他组外部判定，不纳入。 |
| C | `finishDetectConfig.rotaryFactor` | 同上。 |
| C | `finishDetectConfig.isFirstCheck` | 首领 TXT 等可继承；不纳入通用默认。 |
| C | `finishDetectConfig.checkBeforeBurst` | 首领 TXT 等可继承；不纳入通用默认。 |
| C | `finishDetectConfig.skipFightEndCheckWhenEnemyVisible` | 首领专用结束调优，不纳入。 |
| C | `finishDetectConfig.blockCheckBeforeBattleSeconds` | 同上。 |
| C | `finishDetectConfig.paimonEndCheckEnabled` | 同上。 |
| C | `finishDetectConfig.paimonEndCheckDelay` | 同上，且依赖派蒙检测开关。 |
| C | `onlyPickEliteDropsMode` | 仅自定义路径战斗；四内置无效。 |
| C | `pickDropsAfterFightEnabled` | 三组强制关；地花用外层独立扫描。 |
| C | `pickDropsAfterFightSeconds` | 同上。 |
| C | `battleThresholdForLoot` | 仅 TXT；四内置覆盖/丢弃/不使用。 |
| C | `kazuhaPickupEnabled` | 三组强制关；地花有自己的专用字段。 |
| C | `qinDoublePickUp` | 同上。 |
| C | `kazuhaPartyName` | 四组均不会按全局同名项生效。 |
| C | `expBasedPickupEnabled` | 四组均强制关闭或丢失。 |

## 7. 建议的共享配置草图

下面是数据形状示意，不是已定接口或已落盘字段。实际模型可以只包含最终选中的 A 档或 A+B 档；核心规则是**只存显式覆盖的值**。

```json
{
  "enabled": true,
  "schemaVersion": 1,
  "values": {
    "enableCombatTargeting": true,
    "lockLostWaitTime": 0.8,
    "targetingDetectionInterval": 50,
    "damageNumberRecognitionMode": "Color",
    "swimmingEnabled": true,
    "actionSchedulerByCd": "钟离;白术",
    "guardianAvatar": "4",
    "guardianAvatarHold": true
  }
}
```

解释：

- `enabled` 是适配层这层默认的总开关；关闭时全部不物化，退回原生/任务现值。它不是原生 `fightFinishDetectEnabled`，也不是任何原生 `enabled` 字段。
- `values` 中**没有出现的字段就是继承**；示例未设置 `drawRecognitionResults`、`guardianCombatSkip`、`burstEnabled`，运行时不写这些叶子。
- `false`、`0` 可以出现在 `values`，表示明确设为假/零，不是未配置。
- `damageNumberRecognitionMode` 建议在适配层用有名字的枚举字符串，落盘全局时再转原生整数枚举，避免 UI 暴露 `2` 这种魔法值。
- `guardianAvatar` 的取值应校验为原生位置索引；示例只表达它有值，不承诺该位置一定存在。
- 如果第一阶段只接受 A 档，`values` 就只允许 A 档 6 键；B 档单独开关，不因某字段存在就自动启用。

## 8. 运行时映射范围与边界

### 8.1 四组的目标载体

| 任务 | 共享默认的落点 | 必须注意 |
| --- | --- | --- |
| 自动首领讨伐 | 临时写全局 `config.json → autoFightConfig.<A/B字段>`，由首领战斗参数构造读取。 | 只对首领未被硬覆盖的字段有效；不要用共享层写首领自己的 `timeout`/拾取。 |
| 自动秘境 | 同上，写全局 `autoFightConfig.<对应字段>`。 | 只在统一入口实际继承的字段上有意义；旧 TXT 自循环不能按同一矩阵承诺。 |
| 自动幽境危战 | 同上，写全局 `autoFightConfig.<对应字段>`。 | 策略仍走幽境自己；共享层不修改 `autoStygianOnslaughtConfig.strategyName`。 |
| 自动地脉花 | 对该次 `AutoLeyLineOutcropParam.fightConfig` 注入对应字段（或临时物化其原生 `autoLeyLineOutcropConfig.fightConfig` 并恢复）。 | 不能只写全局 `autoFightConfig`；地花优先级仍是自身 `fightConfig`，只映射 A/B 中其模型支持的字段。 |

### 8.2 必须遵守的运行约束

1. **按最小集合物化。** 只写共享记录里显式出现的 A/B 字段，不写入 C 档、不写入旧模板残留、不把整个 `AutoFightConfig` 覆盖到原生。
2. **写前快照、结束恢复。** 记录叶子是否存在及原值；原来不存在则删除，原来存在则还原。恢复范围只包括共享层实际可能写的叶子，不触碰原生其他设置。
3. **不要依赖适配层当前的两份模板当基线。** `MAS一条龙.json` 与 `_default_script_group_config()` 都是旧/静态值；共享层未设置的字段应保留原生实际值，不由模板回填。
4. **全局单例串行。** 前三个内置组的共享字段写在安装级全局对象上。适配层必须保证同一安装下这些写入不被另一个账号/另一项任务并发读取；若做不到独占，共享默认就不能安全用于并发多账号。
5. **静态字段也要顺序化。** `swimmingEnabled` 最终落在 `AutoFightParam` 的静态状态；即使地花写在自身配置，也可能影响同进程后续构造者。任务顺序执行并在窗口外还原是前提。
6. **每步策略决定有效性。** UI 依据该任务/该实例策略类型显示：JSON 不展示或禁用 TXT 档；旧 TXT 自循环只展示确认支持的字段。不能把“写入了原生叶子”当作“该路径一定消费”。
7. **不因共享默认改变任务专用配置。** 地花自己的角色拾取、扫描、超时；首领自己的超时/奖励识别/次数；各专项队伍与策略路由继续按现有规则。共享默认只作为它们的补充默认，不抢占其专用键。

## 9. 待确认决策

在实现前需要明确以下产品选择：

1. **共享范围**：共享默认是四个内置组在所有账号之间共用一份，还是按现有 `shared/independent` 的 owner 作用域拥有不同默认？本文的字段对应不依赖此选择，但存储与并发隔离依赖它。
2. **A 档是否要求“四组全生效”**：若要求严格全部生效，只保留 `swimmingEnabled`；若接受“对支持的任务生效并明确标注”，可保留 6 项。第二个更实用，能覆盖首领/秘境/幽境统一引擎的通用调优。
3. **是否提供 B 档**：建议先只做 A 档验证模型；B 档作为折叠的 TXT 增强，不参与“所有策略通用”的承诺。
4. **`drawRecognitionResults` 是否属于共享默认**：它只影响识别框显示，若共享层想保持最小，可把它降为诊断选项。
5. **后续扩展**：首领专属结束检测调优很可能值得做，但应进入首领专用设置而非共享默认；自定义 ScriptGroup 是否继承共享层需单独设计，不能顺带启用。

## 10. 最小可讨论范围摘要

- **建议首版共享字段：6 个 A 档字段。**
- **可选 TXT 增强：5 个 B 档字段。**
- **明确不共享：25 个 C 档字段。**
- **一份记录，四份投影；未设置不覆盖，设置才临时覆盖，结束还原。**
- **共享的是默认值和配置入口，不是四组原生生效规则。**
