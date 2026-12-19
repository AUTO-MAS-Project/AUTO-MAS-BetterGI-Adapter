# BetterGI AutoFight 字段说明与适用任务

> 核对基线：BetterGI **0.68.0**（安装目录二进制版本与原生源码 `0.68.0` 标签一致）；适配层为本次调查时的仓库工作区。
>
> 本文是只读分析文档，描述现状，不包含实现方案或代码改动。
>
> 文中的“独立 AutoFight”指 BetterGI 原生独立任务页里的自动战斗，不是适配层的 `independent` 配置来源。
>
> 后续设计草案见[《BetterGI AutoFight 共享默认配置：字段对应草案》](./bettergi-autofight-shared-defaults-draft.md)。

## 结论速览

- 8 个内置配置组中，只有 **自动秘境、自动地脉花、自动幽境危战、自动首领讨伐**会战斗；其余 4 个日常组不消费 AutoFight。
- 全局 `config.json → autoFightConfig` 有 **36 个有效叶子字段**：23 个顶层标量 + `finishDetectConfig` 下 13 个。
- 原生 4 个战斗组对全局配置的继承并不一致：首领继承最多；秘境、幽境有不少通用战斗参数可继承，但结束判定、拾取和超时被任务接管；地脉花优先使用自己的 `fightConfig`，且转换是有损的。
- 0.68.0 的 AutoFight 有两套主要引擎：**TXT/自动选择**和 **JSON**。部分字段只在 TXT 引擎生效，部分是 JSON 专属。不能把 36 项都当成“任意策略都有效”。
- **自定义配置组另有一套组级 `pathingConfig.autoFightConfig`**，只在组级追踪配置和组级战斗配置都开启时使用。它更接近独立 AutoFight，而不是首领/秘境的任务特化。
- 适配层对四个内置战斗组的全局 `autoFightConfig` **实际只读写 `strategyName`**。但自定义配置组不能简单套用这句话：适配层模板还静态携带了 `pathingConfig.autoFightConfig`，其中一部分路径项会真实使用它，详见第 5 节。

---

## 1. 四类相关的 AutoFight 配置载体

| 载体 | 位置 | 谁使用 |
| --- | --- | --- |
| 全局 AutoFight 配置 | `User/config.json → autoFightConfig` | 原生独立 AutoFight；首领战斗的参数底稿；秘境/幽境统一入口的参数底稿；地图追踪回退；适配层只临时改写其 `strategyName` |
| 首领自己的生存/战斗配置 | 一条龙顶层 `AutoBoss*`，或全局 `autoBossConfig`、`autoFightConfig` | 策略、队伍、次数、奖励识别等归首领任务；真正战斗参数仍从全局 `autoFightConfig` 取底稿后覆盖 |
| 地脉花专用战斗配置 | `autoLeyLineOutcropConfig.fightConfig` | 自动地脉花的独立任务与一条龙路径；与全局 AutoFight 不是同一个对象 |
| 自定义配置组战斗配置 | `User/ScriptGroup/{组名}.json → config.pathingConfig.autoFightConfig` | 地图追踪 `fight` 动作、以及把组级 `PathingPartyConfig` 交给默认 AutoFight 处理器的 JavaScript 项目 |

另外有两个容易混淆的不是字段：

- `pathingConfig.autoFightEnabled` 和 `pathingConfig.enabled` 是组级开关，不在下面 36 个字段里。
- 适配层模板里的 `autoFightConfig.battleEndProgressBarColor`、`battleEndProgressBarColorTolerance`、`skipModel` 是旧模板残留，不是 0.68.0 `AutoFightConfig` 的有效属性，运行时不会作为当前设置消费。

---

## 2. 字段目录：中文含义、作用、适用任务

### 2.1 适用对象代码

| 代码 | 含义 |
| --- | --- |
| 独立 | 原生独立 AutoFight 任务；全局 `autoFightConfig` 的完整使用场景 |
| 首领 | 自动首领讨伐；从全局或任务显式 `FightConfig` 取得底稿后强制覆盖若干项 |
| 秘境 | 自动秘境；TXT/自动选择走旧自循环，JSON/键鼠走统一入口并继承全局底稿 |
| 幽境 | 自动幽境危战；策略独立，战斗参数从全局底稿继承并覆盖 |
| 地花 | 自动地脉花；优先使用自己的 `fightConfig`；全局值只在策略名为空时的复制回退中起作用 |
| 组 | 自定义配置组的 `pathingConfig.autoFightConfig`，且 `pathingConfig.enabled=true`、`autoFightEnabled=true`、战斗确由组级路径的 AutoFight 处理器执行 |

“TXT”包括扩展名 `.txt` 的策略和“根据队伍自动选择”最终命中文本策略的情形；“JSON”指行为策略。脚本名含“自动连招（实验）”的 Combo 走另一套引擎，不在本文的逐字段结论内。原生 KeyMouse 是战斗策略类型，也不同于自定义配置组里的 `type=KeyMouse` 项目。

### 2.2 策略、队伍识别与超时

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `strategyName` | `"根据队伍自动选择"` | 选择使用哪份自动战斗策略；可以是内置自动选择、文本/JSON 策略名或规范路径。 | 独立、秘境（原生一条龙策略入口）、组。首领用自己的 `AutoBossStrategyName`/任务参数；幽境用 `autoStygianOnslaughtConfig.strategyName`；地花用自己的 `fightConfig.strategyName`，为空时才从全局复制。适配层已专门管理此字段。 |
| `teamNames` | `""` | 强制指定当前队伍有哪些角色，逗号分隔，用于头像识别失败时兜底。不是切换队伍的名称。 | 独立、首领、秘境、幽境可从**全局** `autoFightConfig` 读取；地花可用自身配置，或在策略为空回退时复制。**组级同名值在 0.68.0 不进入 `AutoFightParam`，不是组内有效设置。** |
| `timeout` | `120` 秒 | 自动战斗达到时限后停止。 | 独立、组（组级值有效）。首领被自己的 `AutoBossTimeout`/任务 `Timeout` 覆盖；秘境、幽境统一入口使用固定 600 秒；地花用 `autoLeyLineOutcropConfig.fightConfig.timeout`。**全局值对四个内置战斗组都不直接生效。** |

### 2.3 战斗结束检测

总开关：

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `fightFinishDetectEnabled` | `true` | 允许 AutoFight 检测战斗已经结束并正常退出战斗循环。 | 独立；首领恒被强制为 `true`，全局关不掉；组（按引擎支持）。秘境、幽境、地花关闭此机制或改用外部判定，全局开关对它们无预期效果。 |

`finishDetectConfig` 下的 13 项：

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `fastCheckEnabled` | `false` | 更快触发结束检查：完成一轮动作后满足条件就检查一次。 | 独立 TXT/JSON、首领 TXT/JSON、组 TXT/JSON。其余 3 个战斗组不靠它结束。 |
| `fastCheckParams` | `""` | 快速检查的触发条件；分号分隔，可混合“经过多少秒”和“某角色动作后”。 | 同上，随快速检查实际启用。 |
| `checkAfterSwitchAvatar` | `false` | 切人后再检查战斗结束，避免等待上一动作后摇。原生备注当前仅 JSON 生效。 | 独立 JSON、首领 JSON、组 JSON。TXT 不走该时机。 |
| `checkEndDelay` | `"0.4;钟离,1.4;"` | 触发检查前等动作后摇结束；可用一个全局秒数，或按角色单独覆盖。 | 独立、首领、组中真正启用结束检测的 TXT/JSON。 |
| `beforeDetectDelay` | `"0.4"` 秒 | 触发按键后到检测画面的延时，过小可能误判，过大可能真打开队伍界面。 | 独立、首领、组中启用结束检测的引擎；也可被键鼠策略的共同检测使用。 |
| `rotateFindEnemyEnabled` | `false` | 打开队伍界面检查前先旋转/靠近寻找敌人，避免误判结束。 | 独立 TXT、首领 TXT、地花自身 `fightConfig` 的 TXT、组 TXT。JSON 引擎未实现；键鼠强制关闭旋转。 |
| `rotaryFactor` | `12` | 旋转寻敌速度，原生范围 1–13，越大越快。 | 仅旋转寻敌启用且引擎为 TXT 时实际有意义。 |
| `isFirstCheck` | `false` | 本轮第一次出招前做一次面敌/寻敌检查。 | TXT 旋转寻敌相关路径（独立、首领 TXT、组 TXT，以及地花自身配置的相应字段但外层会覆盖主要寻敌开关）。 |
| `checkBeforeBurst` | `false` | 释放 Q 前检查是否已结束，依赖旋转寻敌。 | 独立 TXT、首领 TXT、组 TXT。地花 TXT 强制关闭；JSON 引擎不消费。 |
| `skipFightEndCheckWhenEnemyVisible` | `false` | 仍看到敌人血条时暂不宣布结束。与 `rotateFindEnemyEnabled` 互斥，赋值时会自动关闭另一个。 | 独立、首领、组中启用结束检测的 TXT/JSON/键鼠共同检测路径。 |
| `blockCheckBeforeBattleSeconds` | `0` 秒 | 开战后一段时间内结束检查直接按“未结束”处理；原生钳制 0–10。 | 同上；适合开场动画、敌人晚出现等场景。 |
| `paimonEndCheckEnabled` | `false` | 派蒙辅助检测：按 L 后若派蒙头像可见，提前判定结束。 | 同上，独立、首领、组。 |
| `paimonEndCheckDelay` | `0.2` 秒 | 按 L 后等待多久再看派蒙头像；原生钳制 0.05–0.4 秒。 | 仅派蒙辅助检测启用时生效。 |

> 对首领的结论是“继承调优值，不是继承总开关”：`fightFinishDetectEnabled` 恒为真，`finishDetectConfig` 的可调项可继续从全局底稿继承，但具体是否被 JSON 实现消费仍受上表限制。秘境、幽境、地花不靠这套结束检测。

### 2.4 出招与盾奶辅助

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `actionSchedulerByCd` | `""` | 按角色技能 CD 调整出招：当某角色 E 战技尚未结束时跳过其本次出招；可填角色名用内置 CD，或“角色+秒数”自定义。 | 仅 TXT 路径：独立 TXT、首领 TXT、组 TXT；秘境/幽境旧 TXT 自循环通过 `CombatScenes` 队伍初始化读取；地花自身 `fightConfig` 的 TXT 路径。JSON 不消费此调度；键鼠为录制回放。 |
| `guardianAvatar` | `""` | 指定队伍中哪一位置是盾奶位，空串关闭整套盾奶辅助。值是队伍位置索引，不是角色名。 | 仅 TXT 的 `AutoFightTask`：独立 TXT、首领 TXT、地花自身 `fightConfig` 的 TXT、组 TXT。JSON、键鼠、秘境/幽境旧自循环不实现这套盾奶协作。 |
| `guardianAvatarHold` | `false` | 盾奶位自动放 E 时是否长按；关闭为短按。 | 同上，并且 `guardianAvatar` 非空。 |
| `guardianCombatSkip` | `false` | 是则跳过该盾奶角色原本的脚本指令，由盾奶专用逻辑接管。 | 同上。 |
| `burstEnabled` | `false` | 盾奶位 E 不可用时尝试自动释放 Q；TXT 循环也会跳过该角色自己的普通脚本指令，避免打断接管逻辑。 | 同上，TXT 专用。 |
| `swimmingEnabled` | `true` | 战斗中识别到游泳状态时先尝试回战斗点，失败再去七天神像。 | 独立、首领、秘境/幽境统一入口、地花自身配置、组，只要实际构造了 `AutoFightParam` 并运行支持该检测的引擎。底层是静态字段，生效受最近一次参数构造影响。 |

### 2.5 战后拾取与怪物筛选

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `onlyPickEliteDropsMode` | `"Closed"` | 按路线怪物标签控制拾取：`Closed` 不干预；`AllowAutoPickupForNonElite` 非精英点关闭角色/光柱拾取但保留 AutoPick；`DisableAutoPickupForNonElite` 非精英点连 AutoPick 也暂停。 | **只对自定义组的地图追踪 `fight` 动作有意义**，且路线需开启 `EnableMonsterLootSplit`、点位的 `MonsterTag` 不是 `elite`/`legendary`。全局和四个内置组的核心 AutoFight 不消费；JS 调用默认 AutoFight 且无路径点时也不触发此分支。 |
| `pickDropsAfterFightEnabled` | `true` | 战后扫描掉落物光柱并靠近，主要作为没有万叶/琴时的光柱兜底。 | 独立、组（各自完整 AutoFight）。首领、秘境、幽境强制关闭；地花把该字段转换为关闭，改用自己外层的 `scanDropsAfterRewardEnabled` 等。 |
| `pickDropsAfterFightSeconds` | `15` 秒 | 扫描光柱的最长持续时间。 | 同上，仅在对应光柱扫描启用时生效。 |
| `battleThresholdForLoot` | `null` | 拾取战斗人次阈值；值不小于 2 才检查，若本场实际战斗人次低于阈值则跳过战后拾取。 | 仅 TXT 引擎：独立 TXT、组 TXT。首领强制 `-1`；地花转换丢弃；JSON、键鼠不消费。 |
| `kazuhaPickupEnabled` | `true` | 开启战后万叶/琴的长 E 聚材料拾取总开关，也是经验图标拾取、二次拾取的前置。 | 独立、组（TXT/JSON/键鼠的共用拾取辅助）。首领强制关闭；秘境、幽境统一入口强制关闭；地花**自己的** `fightConfig.kazuhaPickupEnabled` 由外层任务在领奖阶段使用，不是全局同名项透传。 |
| `qinDoublePickUp` | `false` | 琴第一次聚材料为空时再拾取一次；对万叶则表现为强制再次拾取。还要求 `kazuhaPickupEnabled=true`。 | 独立、组。首领强制关闭；秘境、幽境关闭角色拾取后不生效；地花外层任务使用自己的 `fightConfig.qinDoublePickUp`，AutoFight 参数转换时固定关掉该副本。 |
| `kazuhaPartyName` | `""` | 拾取队名：战后当前队没有合适拾取角色时切到指定队伍完成拾取，之后可恢复。 | 独立、组中启用角色拾取的路径。首领强制空串并关闭拾取；秘境、幽境关闭拾取；地花转换时清空，不继承全局值。 |
| `expBasedPickupEnabled` | `false` | 战斗中异步检测精英经验值图标，战后没检测到图标则跳过角色聚材料，即使光柱扫描另行开启仍可能执行扫描。还要求 `kazuhaPickupEnabled=true`。 | 独立、组中支持该逻辑的 TXT/JSON/键鼠路径。首领、秘境、幽境、地花转换后的 AutoFight 参数均关闭或丢弃它。 |

### 2.6 持续索敌与视觉识别

| 字段 | 默认值 | 中文含义与作用 | 适用任务与条件 |
| --- | --- | --- | --- |
| `enableCombatTargeting` | `false` | 战斗中持续尝试面向敌人，是下面脱锁等待/检测间隔的总开关。 | 独立、首领、组的 TXT/JSON；秘境、幽境走统一入口时从全局底稿继承。地花 `fightConfig` 模型没有这项，全局值不直接传入。键鼠回放不启动持续索敌。 |
| `lockLostWaitTime` | `0.5` 秒 | 已索敌后敌人不可见时，等待多久才开始旋转找回目标。 | 与持续索敌一起，仅统一引擎实际运行索敌循环时生效。 |
| `targetingDetectionInterval` | `50` 毫秒 | 每次索敌视觉识别的间隔，底层钳制 1–200 毫秒。 | 同上；越小越灵敏也更吃性能。 |
| `damageNumberRecognitionMode` | `Color`（枚举 2） | 血条不可见、传奇怪固定血条等场景用伤害数字辅助定位敌人：`Disabled`/`Ocr`/`Color`。 | 独立、首领、秘境/幽境统一入口 JSON、组中把参数交给 `AvatarRecognition` 的引擎。地花全局值不直接应用。 |
| `drawRecognitionResults` | `true` | 在遮罩上画出识别的血条、伤害数字框，主要用于观察/调试，不改变出招策略。 | 同上，随视觉识别引擎使用。 |

---

## 3. 引擎适配差异：同一个字段为什么在四组里表现不同

| 能力 | TXT / 自动选择文本 | JSON 行为策略 | KeyMouse 键鼠录制（原生补充） |
| --- | --- | --- | --- |
| 策略执行 | 解析文本指令、循环出招 | 条件优先级树逐动作求值 | 回放录制宏 |
| `actionSchedulerByCd` | 使用 | 不使用 TXT 的调度 | 不使用 |
| 盾奶四项、Q 前检查、旋转寻敌序列 | 有对应实现 | 不消费；JSON 的结束检查主要是快速检查、切人后检查、共同检测等子集 | 强制关闭旋转；回放需保持录制视角，不跑持续索敌 |
| 结束检测 | 支持较完整的文本循环检测 | 使用普通结束检测，但不是所有 TXT 选项都有对应逻辑 | 用共同结束检测；自动战斗参数提供开关 |
| 拾取 | 共用角色拾取辅助；还会检查 `battleThresholdForLoot` | 共用拾取辅助；不检查 TXT 的人次阈值 | 共用拾取辅助；无角色拾取需求时不创建战斗场景 |
| 强制精英筛选 | 核心引擎不读取，只有路径追踪 AutoFight 处理器按路径点标签处理 | 同左 | 同左：该逻辑在进入引擎之前处理 |

TXT 与 JSON 的边界会直接影响 UI：例如把 `guardianAvatar`、`actionSchedulerByCd`、`rotateFindEnemyEnabled` 展示给一个只选 JSON 的步骤，并不会获得与独立 TXT 自动战斗相同的效果。

---

## 4. 8 个内置配置组逐项说明

### 4.1 总览

| 配置组 | 是否消费 AutoFight | 策略来源 | 主要特殊性 |
| --- | --- | --- | --- |
| 领取邮件 | 否 | — | 领邮件任务。 |
| 合成树脂 | 否 | — | 合成台操作。 |
| 领取每日奖励 | 否 | — | 冒险家协会与纪行奖励；`DailyRewardPartyName` 不是 AutoFight 设置。 |
| 领取尘歌壶奖励 | 否 | — | 壶内领奖/购买，无战斗。 |
| 自动秘境 | 是 | 全局 `autoFightConfig.strategyName`（原生一条龙）；适配层 Plan 通常直传策略 | 全局参数底稿；TXT 旧自循环与 JSON 统一入口不同；秘境自己判结束、自己领奖；统一入口关闭 AutoFight 拾取。 |
| 自动地脉花 | 是，独立模型 | `autoLeyLineOutcropConfig.fightConfig.strategyName` | 不是全局 AutoFight 的简单消费者；有损复制、临时替换全局、OCR 判胜负、自己的拾取和寻敌字段。 |
| 自动幽境危战 | 是 | `autoStygianOnslaughtConfig.strategyName` | 策略独立；实际战斗从全局底稿继承后强制关结束检测、拾取并固定超时；外部状态机判结束。 |
| 自动首领讨伐 | 是，继承最多 | `AutoBossStrategyName` 或任务参数 / `autoBossConfig.strategyName` | 从全局底稿继承，结束检测恒开，全部拾取关闭，超时用首领任务值；TXT 才支持盾奶/CD 调度。 |

### 4.2 自动秘境

- 原生一条龙的策略选择从全局 `autoFightConfig.strategyName` 读取；适配层走自编排执行层时通常在 `AutoDomainParam` 上给实际路径，不依赖这条全局策略入口。
- **TXT/自动选择**：走秘境自己的文本脚本循环。队伍初始化会读全局 `teamNames`、`actionSchedulerByCd`；结束由 `DomainEndDetectionTask` 判断，不走普通 AutoFight 结束检测或拾取。
- **JSON**：统一入口先由全局底稿构造参数，再强制覆盖 `fightFinishDetectEnabled=false`、`expBasedPickupEnabled=false`、`kazuhaPickupEnabled=false`、`pickDropsAfterFightEnabled=false`、`timeout=600`。持续索敌、视觉识别模式的全局值可以随底稿进入统一引擎。
- `autoDomainConfig.fightEndDelay`、复活次数、奖励识别、树脂配置等属于秘境自己的模型，不是 AutoFight 字段。

### 4.3 自动地脉花

地脉花使用 `autoLeyLineOutcropConfig.fightConfig`，其模型字段为：

`strategyName`、`teamNames`、`fightFinishDetectEnabled`、`actionSchedulerByCd`、`finishDetectConfig`（13 项）、`guardianAvatar`、`guardianCombatSkip`、`guardianAvatarHold`、`burstEnabled`、`swimmingEnabled`、`kazuhaPickupEnabled`、`qinDoublePickUp`、`timeout`，另加三个专属字段：

| 地脉花专属字段 | 默认值 | 含义 |
| --- | ---: | --- |
| `seekEnemyEnabled` | `false` | 外层 OCR 判胜负期间，允许按间隔补做靠近/旋转寻敌；键鼠策略强制不启用。 |
| `seekEnemyIntervalSeconds` | `3` | 寻敌辅助间隔，钳制 1–60 秒。 |
| `seekEnemyRotaryFactor` | `6` | 寻敌旋转速度，钳制 1–13。 |

消费规则：

1. 只有自身 `fightConfig.strategyName` 为空白时，原生才从全局 `AutoFightConfig` 复制一份到 `fightConfig`。当前安装的原生配置已有非空策略，适配层也会写非空策略，通常不走复制分支。
2. `ToAutoFightConfig()` 会清空 AutoFight 引擎的战后拾取字段：`pickDropsAfterFightEnabled=false`、`pickDropsAfterFightSeconds=0`、`kazuhaPickupEnabled=false`、`qinDoublePickUp=false`、`kazuhaPartyName=""`、`battleThresholdForLoot=null`、`onlyPickEliteDropsMode="DisableAutoPickupForNonElite"`。全局索敌/视觉识别字段不在地花模型里，转换后回到参数默认。
3. 地脉花战斗时临时把全局 `autoFightConfig` 替换为这份转换结果，结束恢复。
4. 外层用 OCR 文本判断胜负。TXT 再强制 `fightFinishDetectEnabled=false`、`checkBeforeBurst=false`、`fastCheckEnabled=false`、`rotateFindEnemyEnabled=false` 并关闭引擎拾取；JSON/键鼠也强制 `fightFinishDetectEnabled=false` 等。
5. 地脉花自己的 `kazuhaPickupEnabled`、`qinDoublePickUp` 由外层领奖流程使用；领奖后的光柱扫描由其 `scanDropsAfterRewardEnabled=false`、`scanDropsAfterRewardSeconds=12` 和任务扫描逻辑管理，不是此处 AutoFight 的 `pickDropsAfterFight*`。原生独立地脉花页只直接绑定策略、`actionSchedulerByCd`、超时、两个角色拾取开关、三个 `seekEnemy*`，不代表模型里其他兼容字段都会被使用。

### 4.4 自动幽境危战

- 策略来自 `autoStygianOnslaughtConfig.strategyName`，禁用自动连招；适配层已有单独的策略路由。
- **TXT/自动选择**走幽境自己的循环；**JSON/键鼠**走统一入口。统一入口从全局 `autoFightConfig` 构造参数，再强制覆盖结束检测关闭、经验值拾取关闭、万叶拾取关闭、光柱扫描关闭、超时 600 秒。
- 幽境用自己的 `DomainEndDetectionTask` 判定战斗结束并自行处理后续，因此结束检测调优、全局超时、`finishDetectConfig`、全局拾取字段都不应被当作幽境的可调行为。持续索敌/识别模式等通用辅助可随底稿继承。

### 4.5 自动首领讨伐

- 一条龙策略来自任务自己的 `AutoBossStrategyName`，队伍来自 `AutoBossTeamName`；任务另有 `AutoBossTimeout`、奖励识别、复活次数、回神像等专用设置。适配层独立构造 `AutoBossParam` 时也会直接传 Plan 策略、超时等。
- 实际战斗由 `_taskParam.FightConfig ?? 全局 autoFightConfig` 构造底稿。原生一条龙与当前适配层没有传显式 `FightConfig`，所以通常就是全局配置。
- TXT 和 JSON 两条路径都强制：

  - `fightFinishDetectEnabled=true`
  - `pickDropsAfterFightEnabled=false`
  - `kazuhaPickupEnabled=false`、`qinDoublePickUp=false`、`expBasedPickupEnabled=false`、`kazuhaPartyName=""`
  - `battleThresholdForLoot=-1`、`onlyPickEliteDropsMode="DisableAutoPickupForNonElite"`
  - `timeout=_taskParam.Timeout`，即首领自己的超时

- 因此首领是四组中最接近原生 AutoFight 调优的：可以继承结束检测细项（受引擎限制）、TXT 的 CD 调度/盾奶、持续索敌与视觉设置；但全局超时、拾取、结束检测总开关都不能原样生效。

---

## 5. 自定义配置组

### 5.1 原生配置组结构与开关

原生 `User/ScriptGroup/{组名}.json` 顶层大致为 `{ index, name, config, projects }`。其中 `config` 是 `ScriptGroupConfig`：

```text
config
├─ pathingConfig                  ← PathingPartyConfig
│  ├─ enabled                     ← 是否采用整套组级追踪配置
│  ├─ autoFightEnabled            ← 是否采用组级 AutoFightConfig
│  ├─ autoFightConfig             ← 一个完整的 AutoFightConfig（36 个有效叶子）
│  ├─ autoPickEnabled / partyName / 赶路 / 回复等
│  └─ ...
├─ shellConfig
└─ enableShellConfig
```

`pathingConfig` 里的其他字段（例如 `partyName`、`guardianAvatarIndex`、`mainAvatarIndex`）是追踪赶路/队伍/即时回复配置，不是 `autoFightConfig` 的子字段，不能和 `guardianAvatar` 等混用。

### 5.2 什么情况下组级 AutoFight 真的生效

| 条件 | 实际使用哪份 AutoFight 配置 | 说明 |
| --- | --- | --- |
| `pathingConfig.enabled=true` 且 `autoFightEnabled=true` | **组自己的 `pathingConfig.autoFightConfig`** | `AutoFightHandler` 在收到组级 `PathingPartyConfig` 时用组级配置构造 `AutoFightParam`。 |
| `enabled=true` 且 `autoFightEnabled=false` | **全局 `config.json.autoFightConfig`** | 原生 UI 说明：关闭组级战斗配置后使用独立任务里的配置。不是“不战斗”；遇到 `fight` 仍会打，只是换回全局配置。 |
| `enabled=false` | **全局 `config.json.autoFightConfig`** | `PathExecutor` 改用地图追踪条件生成的队伍配置，该回退对象的 `Enabled=false`、`AutoFightEnabled=false`，所以处理器走全局分支。原生 UI 勾选组级自动战斗时会顺带把 `pathingConfig.enabled` 设为 true。 |

哪些项目会走到这个处理器：

- **Pathing 项目的 `fight` 动作**：`ScriptGroupProject` 把所属组 `PathingConfig` 交给 `PathExecutor`；路线移动后执行 `fight` 的 after-handler，处理器收到点位和 `PathingConfig`。路线中没有 `fight` 动作，就没有 AutoFight 可消费。
- **JavaScript 项目的默认 AutoFight 动作**：组级 `PathingConfig` 会作为脚本上下文传给 `Dispatcher`。脚本通过 `dispatcher` 请求原生 `AutoFight` 任务时，处理器才收到这个 `PathingConfig` 并应用上表。若脚本显式构造并调用 `dispatcher.runAutoFightTask(param)`，不会自动套用组级 `autoFightConfig`，以显式 `AutoFightParam` 为准。
- **KeyMouse 项目**：只是回放录制的键鼠宏，不读取 `pathingConfig.autoFightConfig`。这与“把 KeyMouse 当作战斗策略”是两个概念。
- **Shell 项目**：外部命令，不消费 AutoFight。

### 5.3 组级配置的适用字段

两开关都打开时，自定义组走的是**普通 AutoFight 引擎**，不像首领/秘境/幽境那样有任务级硬覆盖，也不像地脉花强制 OCR 判结束。因而应以第 2 节“独立”列的语义为主，但保留以下差异：

- `strategyName`：组自己的策略有效；没有选择时才由回退条件决定是否使用全局。
- `timeout`：组级值有效，会直接进入该次 `AutoFightParam`；不会用全局 `timeout` 覆盖。
- 结束检测总开关和 13 项细项：组级值有效，按 TXT/JSON/键鼠引擎支持范围生效，不会像首领那样强制开启或像其他三组强制关闭。
- `actionSchedulerByCd`、盾奶四项：组级值对 TXT 生效，JSON 不消费；不能误认为组界面显示了就全策略生效。
- 全部拾取项：组级配置是少数能完整表达原生 AutoFight 拾取能力的地方。`battleThresholdForLoot` 仍仅 TXT 消费；`kazuhaPartyName`、`qinDoublePickUp`、`expBasedPickupEnabled` 依赖角色拾取链路实际启用。
- `onlyPickEliteDropsMode`：**仅在组内路径追踪的 `fight` 路径点真正生效**，还需路线开启 `EnableMonsterLootSplit`。原生组设置页直接展示它，是因为这个模式本来就是给地图追踪用。非精英/传奇点位的处理分两档：`Allow...` 只关闭 AutoFight 角色聚材料和光柱拾取、保留普通 AutoPick；`Disable...` 还会临时停掉 AutoPick 完成本次战斗。全局独立页和四个内置组没有这个消费分支。
- 持续索敌、识别模式、绘制调试框、`swimmingEnabled`：组级值随参数生效，按对应引擎能力而定。
- **`teamNames` 是例外**：0.68.0 的 `AutoFightParam` 不携带 `TeamNames`，TXT/JSON 引擎初始化队伍时从全局 `AllConfig.AutoFightConfig.TeamNames` 读取。组级 `pathingConfig.autoFightConfig.teamNames` 虽可写进 JSON，但 0.68.0 的组设置界面没有绑定它，运行期也不会因为存放在组里就成为该次自定义战斗的有效兜底；组级配置其他大多数参数则会通过 `AutoFightParam` 传入。不要把它当作已验证的组级有效功能。

### 5.4 适配层处理自定义配置组的现状

适配层在 `data/{script}/{owner}/ScriptGroup/` 保存 owner 副本：`owner=Default` 是共享配置，`owner=账号 UUID` 是账号独立配置。原生 `User/ScriptGroup` 文件默认不直接改写，运行时按 owner 副本、单项目合成或原生实配解析后，写成带 `MAS-{短id}-...` 前缀的临时组，执行后清理。

| 队列项 / 来源 | 适配层行为 | 对组级 `autoFightConfig` 的影响 |
| --- | --- | --- |
| 原生已有的完整配置组（通常是 `scriptgroup`） | 优先读 owner 副本；没有则回退基名副本或读取 BGI 实配，保留其 `config`、`projects`，物化时整份代入。 | 组级配置随 JSON 原样保留。若用户原来在原生 BGI 配了组级 AutoFight，继续用那份值；它不是全局 `autoFightConfig`。尚无 owner 副本时，原生文件就是种子。 |
| 在适配层右栏编辑已有配置组 | 前端主要编辑项目顺序、项目启停、追加/移除 JS、路径、录制项目和 JS 的 `jsScriptSettingsObject`；保存会保留组级 `config`。 | 适配层目前没有组级 `pathingConfig.autoFightConfig` 的专用编辑界面或字段映射；现有值靠透传保留。 |
| 直接加入的单条 `pathing` 队列项 | 若没有自定义副本，会合成只含一个 `type=Pathing` 项目的配置组，并在副本中放入默认 `pathingConfig`。 | 会实际带一套**适配层硬编码模板**，不是实时读取原生全局 AutoFight。 |
| 直接加入的单个 `js` 队列项 | 合成只含一个 `type=Javascript` 项目的配置组，也带同样默认 `pathingConfig`。 | 只有该脚本走默认 AutoFight 动作并读取组级上下文时才可能有影响；普通业务脚本、显式任务、适配层内置 `MASOneDragon` 的显式分发不因此套用组级 AutoFight。 |
| 直接加入的 `keymouse` 录制项 | 合成只含 `type=KeyMouse` 项目的配置组，JSON 里也会带模板 `config`。 | KeyMouse 项目本身忽略 `autoFightConfig`；不要把它和作为战斗策略的键鼠录制混淆。 |
| 适配层内部 `MASOneDragon` 内置战斗执行层 | 模板同样带 `pathingConfig.autoFightConfig`，但脚本对首/秘/幽/地调用的是显式 dispatcher 方法并自行构造参数。 | 该模板对四个内置战斗专项不生效；它们仍主要依赖全局原生字段与 Plan 显式传参。模板的 `pathingConfig` 只在它被复用作其他合成段的组级配置时才可能影响其中的 Pathing/JS 项目。 |

#### 执行层下两套模板的差别

1. **`src/bettergi_adapter/resources/MAS一条龙.json`**：执行层合成段的组级配置模板。普通 `js/pathing/keymouse` 自定义项被接入合成段时，项目来自 owner 副本/合成，但段级 `config` 使用此模板；`scriptgroup` 类型则独立成段并保留自己的 `config`。
2. **`one_dragon._default_script_group_config()`**：生成 owner 单项目副本、以及不走上述执行层分段时使用的另一份内置模板。

它们都没有跟原生 BGI 的当前设置同步，且两者本身也不完全相同：

| 设置 | 原生 `new AutoFightConfig()` 默认 | `MAS一条龙.json` 模板 | `_default_script_group_config()` 模板 |
| --- | --- | --- | --- |
| `checkEndDelay` | `"0.4;钟离,1.4;"` | 同左 | `"0.4"`，没有钟离单独延时 |
| `paimonEndCheckEnabled` | `false` | `true` | `false` |
| `paimonEndCheckDelay` | `0.2` | `0.075` | `0.2` |
| `pickDropsAfterFightEnabled` | `true` | `false` | `true` |

两份适配层模板还带有 `battleEndProgressBarColor`、`battleEndProgressBarColorTolerance`、`skipModel` 三个旧键，0.68.0 会忽略。安装目录里用户当前的全局配置又是第三组实际值，例如其 `lockLostWaitTime=10`、`fastCheckEnabled=true`、`drawRecognitionResults=false`，不能用任一模板推定。

因此，自定义路径项确实可能走一套适配层固定模板；而包含复杂 `fight` 路线的原生完整配置组，应以其原生/owner 副本里的组级配置为准。两者不能被“适配层只改了全局 `strategyName`”这一结论笼统覆盖。

---

## 6. 适配层对四个内置战斗组的接管边界

- Plan 的步骤设置白名单与 `RIGHTBAR_TO_PLAN` 只包含各任务自己的业务设置，没有 `finishDetectConfig`、盾奶、视觉识别、拾取等 AutoFight 字段。
- 全局 `_GLOBAL_STRATEGY_LEAVES` 中与 AutoFight 有关的只有 `autoFightConfig.strategyName`；另外三个是 `autoLeyLineOutcropConfig.fightConfig.strategyName`、`autoStygianOnslaughtConfig.strategyName`、`autoBossConfig.strategyName`。
- `apply_global_battle_team()` 写地花/幽境的队伍字段，不写 `autoFightConfig.teamNames`。
- 运行时快照还原覆盖适配层会写的策略、队伍、秘境/幽境设置，但不覆盖其余 AutoFight 字段。因此四个内置战斗组里，账号独立来源仍会读到 BGI 当前全局值，而不是账号独立的一份 AutoFight 参数。
- 地花的 Plan 策略会写到该次 `AutoLeyLineOutcropParam.fightConfig.strategyName`；其他地花 `fightConfig` 字段沿原生参数默认值。适配层的 `timeout` 等任务字段也不能自动等同于地花的 `fightConfig.timeout`。
- 自定义配置组走另一条路径：原生完整组透传组级配置；裸 JS/路径项可能使用适配层固定模板。后续若要实现“每账号/每步骤 AutoFight”，必须同时考虑这两条路径，不能只改全局 `strategyName` 的物化逻辑。

## 7. “组级”的准确含义与统一战斗设置的可行性

### 7.1 “组级”是相对哪一层而言

“组级”不是 AutoFight 的内部概念，而是原生 **调度器配置组 `ScriptGroup`** 的层级概念。它有明确的承载文件：`User/ScriptGroup/{组名}.json`。同一个 ScriptGroup 的顶层 `config` 被组内多个项目共同继承；`projects[]` 里每个项目自己的配置则是项目级。

| 层级 | 承载位置 | 作用范围 | 是否属于“组级” |
| --- | --- | --- | --- |
| BetterGI 全局级 | `User/config.json` 的 `autoFightConfig`、`autoBossConfig`、`autoLeyLineOutcropConfig` 等 | 当前 BGI 安装；所有读这些段的调用方共用 | 否，是应用全局 |
| 原生 ScriptGroup 组级 | `User/ScriptGroup/{组名}.json → config.pathingConfig`（以及 `shellConfig`） | 该配置组及其中的项目。`pathingConfig.autoFightConfig` 被该组走普通 AutoFight 的成员共同使用 | **是** |
| 原生项目级 | ScriptGroup 的 `projects[]`，如 JS 的 `jsScriptSettingsObject`、项目启停/顺序 | 仅该项目或该实例 | 否，是项目级 |
| 一条龙行/任务级 | `OneDragon` 的 `AutoBossTimeout`、`AutoBossRewardRecognitionEnabled`；地花的 `fightConfig`；适配层 Plan 的 step settings | 该任务或该实例 | 否，不是 ScriptGroup 的组级配置 |
| 适配层 owner 级 | `data/{script}/{owner}/ScriptGroup/*.json` 等副本 | `Default` 为共享，账号 UUID 为独立配置；是适配层保存作用域 | 这是“owner 副本级”，不等于原生 ScriptGroup 组级 |
| 适配层步骤级 | `OneDragon.Plan.steps[].settings` | 某个战斗步骤实例 | 否，是步骤级 |

#### 每个“战斗配置组”都具备组级 AutoFight 吗

答案取决于“配置组”指什么：

1. **适配层常说的 8 个内置“配置组”不是原生 ScriptGroup。** 它们是一条龙里的内置任务类型，记录在 `Groups`、`TaskDefinitions`、`TaskOrder` 等字段中，最终由同一个一条龙配置/Plan 驱动。它们没有各自独立的 `config.pathingConfig.autoFightConfig`：
   - 自动首领讨伐有自己的一组任务字段和全局 `autoBossConfig`，但没有完整的组级 AutoFight 对象；
   - 自动地脉花有任务自己的 `autoLeyLineOutcropConfig.fightConfig`，这是**任务专用配置**，不是 ScriptGroup 组级配置；
   - 自动秘境、自动幽境危战各有部分专用字段，并共用/继承全局 AutoFight，也不是各自有组级对象。
2. **原生 ScriptGroup 在结构上都有 `config.pathingConfig`。** 因为 `ScriptGroupConfig` 默认就创建 `PathingPartyConfig`，缺省 JSON 也会补出默认对象。但这不等于每个组都会战斗，更不等于组级值一定生效：
   - 只有包含 Pathing 项目且路线有 `fight` 动作，或 JavaScript 明确走默认 AutoFight 任务拿到组级 `PathingConfig` 时，组级 AutoFight 才可能被消费；
   - 纯 KeyMouse、纯 Shell、没有 `fight` 的采集路线不会因结构里有该对象就触发自动战斗；
   - 组级 `enabled` 或 `autoFightEnabled` 为假时，即使有 `fight` 也回退全局，不使用组级值。
3. **同一 ScriptGroup 内多个走普通 AutoFight 的路径项目共用一份组级 `pathingConfig`。** 组级是“这个 ScriptGroup 共用”，不是“每个项目各有一份”。需要不同 AutoFight 参数时，原生模型要求拆成不同 ScriptGroup，或让逻辑不读组级配置而走回退/显式参数。

因此，准确说法是：

> 原生 ScriptGroup 才有组级 `pathingConfig.autoFightConfig`；四个内置战斗专项不是原生 ScriptGroup，它们没有“每个专项各自一份原生组级 AutoFight”这回事。

### 7.2 若在适配层做一个“专项级/组级设置”统一覆盖四组，是否可行

先把三种目标分开，结论不同：

| 目标 | 理论判断 |
| --- | --- |
| 直接把四个内置战斗组改成读取原生 `ScriptGroup.pathingConfig.autoFightConfig` | **不可行。** 原生 OneDragon 的内置任务不读取这个组级对象；适配层的 `MASOneDragon` 显式分发也不会把该对象自动套到四个内置任务上。仅写组级 JSON 不会生效。 |
| 在适配层新增一个“一份逻辑设置、四个战斗组共同继承”的基线，再由适配层分别映射给原生 | **数据模型和 UI 上可行；原生行为覆盖上只能部分可行。** 必须按任务和策略类型投影，不能假设一份值原样对四组都有效。 |
| 一个扁平的 36 项 AutoFight 面板放到专项级，宣称填一次四组通用 | **不可行，且会产生大量伪选项。** 原生对四组有不同来源、硬编码覆盖和引擎限制，很多字段即使适配层写入也不会改变该组行为。 |

如果把这里的“组级”定义为适配层自己新增的“专项共享基线”，它不是 BGI 已有能力的直用；它是一层**适配器自有抽象**。一份存储记录可以做到，但真正的执行语义仍然是“四份不同的投影”。

### 7.3 为什么同一份设置不能原样覆盖四组

| 字段族 | 四组现状 | 作为四组共同设置的后果 |
| --- | --- | --- |
| 策略选择 | 首领用自己的策略字段/参数；幽境用自己的策略；地花用自己的 `fightConfig`；只有秘境原生一条龙直接读全局策略。适配层目前通过 Plan 为各组分别传策略。 | 可以做一个“适配层共享默认策略”，但它是分别物化到四处并允许步骤覆盖，不是原生统一字段。 |
| 结束检测及 13 项细项 | 首领强制启用并继承调优值；秘境、幽境、地花统一入口强制关闭或由外部判定。 | 放在共同基线里，只有首领可能实际消费；其余三组不会因此采用 AutoFight 判结束。 |
| 超时 | 首领用首领任务超时；秘境/幽境统一入口固定 600 秒；地花用自身 `fightConfig.timeout`。 | 不能用一个共同值直接控制四组，必须分别改各任务时间语义或保留专用字段。 |
| `actionSchedulerByCd`、盾奶四项 | TXT 才完整消费；JSON 忽略。秘境/幽境的 TXT 与 JSON 本就是不同循环；地花走自己的配置。 | 同一个设置对不同步骤策略可能有效也可能无效；必须在每个步骤按策略类型显示适用性。 |
| 拾取八项 | 首领/秘境/幽境强制关闭；地花有自己的角色拾取和领奖后扫描；`onlyPickEliteDropsMode` 只服务自定义路径战斗。 | 不适合作为四组共用 AutoFight 字段；地花要改用其专用模型，其他三组不该出现可调假象。 |
| 持续索敌、识别模式、绘制框 | 首领及秘境/幽境统一入口可继承；地花转换时未带这些字段，全局值不直接到达；旧 TXT 自循环也不保证全支持。 | 只能作为“首领及部分统一入口 JSON”的共同默认，不能声称覆盖四组全部路径。 |
| `swimmingEnabled` | 地花模型也包含并在转换时复制，其他统一入口也可由参数读出；底层是静态状态。 | 是少数较广泛适用的安全类行为，但单个字段不足以构成完整战斗配置，且静态共享需避免异步并发串值。 |
| `teamNames` | 引擎读全局值；组级本地值不进入 `AutoFightParam`，地花仅回退路径可经全局副本使用。 | 不适合新增为四组统一组级项；且与适配层已有的队伍/场景选队语义容易冲突。 |

0.68.0 没有一个足够有意义的“非空共同核心”能让四组在同一份配置下产生一致战斗行为。广泛存在的是**同名的全局底稿**，不是**相同的生效结果**。

### 7.4 理论可行的边界模型

若目标只是减少重复配置，理论上可把“专项级组设置”定义为适配层自有的**共享默认层**，而不是替代四个专项设置：

```text
适配层共享默认层（一份逻辑记录，可有明确适用标记）
        │
        ├─ 首领投影：套用全局底稿能继承的结束检测调优、TXT CD/盾奶、索敌视觉等
        │           保留 AutoBossTimeout、奖励识别、拾取强制关闭等原生边界
        ├─ 秘境投影：仅统一入口能继承的通用项；保留外部结束、固定/任务语义与原生覆盖
        ├─ 幽境投影：只映射统一入口能继承的通用项；保留自身策略、结束、超时覆盖
        └─ 地花投影：写入自己的 autoLeyLineOutcropConfig.fightConfig 或 Param.fightConfig
                    仅映射其模型和引擎支持的子集；保留外层拾取、OCR、超时语义
```

这份共享层需要满足几个条件才可能成立：

1. **一份记录，多份有效投影。** 每个字段必须标注“对哪个任务、哪种策略真正生效”；共享层可以只收真正适合共享的字段，其余继续留在任务专用设置。共享层不是 36 项全量复制。
2. **物化目标不止一个。** 对首领/秘境/幽境，适配层通常需要临时写入并还原全局 `autoFightConfig` 等原生位置；对地花需要处理它自己的 `fightConfig`，不能认为写全局就一定透传。若要给不同步骤不同值，必须在步骤开始前切换并在结束后恢复，原生任务构造参数时取值。
3. **明确覆盖优先级。** 建议逻辑上是“步骤显式值 > 适配层共享默认 > 原生当前值（或明确的可配置默认）”；哪些字段是三态“不覆盖/设值/恢复”，哪些组有强制原生覆盖，必须固定成规则。否则空值、旧 Plan、原生实配会互相遮挡。
4. **全局单例与账号独立的限制。** 原生 `autoFightConfig` 是安装级单例；适配层的 `shared/independent` 只是自己副本的 owner 作用域。独立账号若顺序执行，可在步骤前临时物化、结束后还原；若同安装并发运行多个账号，单靠给每个 owner 存一份配置不能保证隔离。若需求是真正多账号并发独立，需要进程/安装隔离，或原生提供可按任务传入且不被后续覆盖的参数入口。
5. **不能用统一设置突破原生硬限制。** 不修改原生 BGI 时，适配层无法仅靠写配置让 JSON 支持盾奶/CD 调度、让秘境/幽境不强制关闭 AutoFight 拾取、让地花采用不支持的全局识别字段，或让全局 `timeout` 绕过首领/秘境/幽境自己的超时来源。

**结论：** 做一个适配层的“专项共享战斗基线”在理论上可行，适合作为可继承的默认值层；它的实质是“一份逻辑记录 + 每任务/每策略的投影器”。如果希望它是一套原生组级设置、原样涵盖四个内置战斗组的全部战斗行为，则不可行。真正可共享的是字段来源、默认值和配置入口；不是四组的生效规则。

## 8. 主要核对来源

以下均为只读核对；原生行为按 BetterGI `0.68.0` 标签源码，适配层按当前仓库实现。

**原生 BetterGI**

- `BetterGenshinImpact/GameTask/AutoFight/AutoFightConfig.cs`：36 个有效字段、默认值、互斥关系。
- `BetterGenshinImpact/GameTask/AutoFight/AutoFightParam.cs`：全局配置如何拷入参数；`TeamNames` 不在参数中。
- `BetterGenshinImpact/GameTask/AutoFight/AutoFightTask.cs`、`AutoFightJsonTask.cs`、`AutoFightKeyMouseTask.cs`、`FightPickupHelper.cs`、`AutoFightSeek.cs`：TXT/JSON/键鼠各字段消费差异。
- `BetterGenshinImpact/Model/OneDragonTaskItem.cs`、`GameTask/AutoBoss/AutoBossTask.cs`、`AutoDomain/AutoDomainTask.cs`、`AutoStygianOnslaught/AutoStygianOnslaughtTask.cs`：四个内置组的策略来源、参数构造和覆盖。
- `BetterGenshinImpact/GameTask/AutoLeyLineOutcrop/AutoLeyLineOutcropFightConfig.cs`、`AutoLeyLineOutcropTask.cs`：地花独立模型、有损转换、OCR 判胜负、外层拾取与寻敌。
- `BetterGenshinImpact/Core/Config/PathingPartyConfig.cs`、`Core/Script/Group/ScriptGroupProject.cs`、`GameTask/AutoPathing/PathExecutor.cs`、`Handler/AutoFightHandler.cs`、`Core/Script/Dependence/Dispatcher.cs`、`View/Pages/View/ScriptGroupConfigView.xaml`：自定义组组级配置、开关、JS/路径分发与界面范围。

**适配层**

- [`one_dragon_plan.py`](../src/bettergi_adapter/tools/one_dragon_plan.py)、[`main.js`](../src/bettergi_adapter/resources/MASOneDragon/main.js)：内置任务 Plan 字段与执行层传参。
- [`one_dragon.py`](../src/bettergi_adapter/tools/one_dragon.py)：全局叶子、快照还原、脚本配置组副本、模板合成、解析顺序、物化。
- [`AutoProxy.py`](../src/bettergi_adapter/AutoProxy.py)、[`one_dragon_bridge.py`](../src/bettergi_adapter/tools/one_dragon_bridge.py)：执行层分段、全局设置物化、自定义组透传/替代。
- [`MAS一条龙.json`](../src/bettergi_adapter/resources/MAS一条龙.json)：合成段模板及其路径配置。
- [`ProjectEditor.vue`](../frontend/src/features/user/ProjectEditor.vue)、[`api_service.py`](../src/bettergi_adapter/api_service.py)：当前自定义组界面可编辑范围与保存保留逻辑。
