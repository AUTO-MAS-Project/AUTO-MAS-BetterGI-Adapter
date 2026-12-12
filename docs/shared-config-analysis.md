# BetterGI 专项「共享配置」模式：现状拆解 + 实现方案

> 目标：让 `Info.Base = shared` 在 BetterGI 专项真正可用（当前 UI 置灰、后端只是预留值），
> 语义对齐平台契约（托管级共享、`Default` 目录、备份来源三态），而不是再造一套私有概念。
>
> 本文只做分析与方案，不含实现代码；文末列出需要拍板的决策点。

## 0. 结论速览

1. **共享的范围**：一份「任务配置」+ 一份「MAS 副本目录」在托管内共用；
   账号私有的只剩身份（账号/密码）、服务器、游戏路径、通知、运行数据、首领累计计数。
2. **不能只共享副本目录**：BGI 的任务配置一半存在 `UserData.<user>.OneDragon.*` 字段里，
   一半落在 `data/{script}/{user}/` 副本文件里（[`config.py:87-116`](../src/bettergi_adapter/config.py)、
   [`one_dragon.py:598-612`](../src/bettergi_adapter/tools/one_dragon.py)）。
   只把目录改成共享、字段仍按账号的话，两个共享账号运行时会互相把对方的物化结果盖掉。
3. **推荐方案 A1**：新增脚本级 `BetterGIConfig.Shared` 配置组，
   字段模型与账号的 `OneDragon` 段共用一个 `ConfigGroup` 基类（账号额外挂 `BossClaimCounts`）；
   owner 目录改为 `data/{script}/Default/`；恢复池 `user_only` → `tri_state`。
4. **owner ≠ account**：配置存储用 `owner`（`Default` 或账号 UUID），
   物化组名前缀 / 日志 / 槽位 owner 仍用真实账号 ID。这是本次改造最容易出错的一点。
5. **不建议「扇出同步」**（把共享账号的字段互相抄一遍）：它是另一个功能（配置分发），
   一旦某账号离线/未加载就会用旧值反向覆盖，且与宿主 `shared = Default` 的契约不符。

改动规模：后端约 9 个文件（`config / one_dragon / one_dragon_bridge / backup_archive /
restore_service / api_service / api / AutoProxy / ScriptConfig`），前端 3 个文件为主
（`shared/api.ts`、`UserPanel.vue`、`useDragonQueue.ts` + `TeamSettings.vue`），
外加 i18n 与测试。属于 **M** 级改动（跨运行期与编辑期，但每条链路都有现成参考实现）。

---

## 1. 平台契约：三态 base 与 `Default`

### 1.1 三个字面量与来源

| 值 | 含义 | BGI 的目标行为 |
| --- | --- | --- |
| `shared` | 托管级共享配置 | 所有 shared 账号共用一份任务配置 + `Default` 副本目录 |
| `independent` | 账号独立配置（现状） | `data/{script}/{user_id}`，各账号互不影响 |
| `native` | 脚本原生配置（现状） | 不读写 MAS 配置，直接用 BGI 里选中的一条龙实配 |

常量与旧字面量归一见 [`constants.py:774-808`](../../AUTO-MAS/app/utils/common/constants.py)（宿主），
账号侧读取统一走 `read_config_base`（[`proxy_helpers.py:149-165`](../../AUTO-MAS/app/task/proxy_helpers.py)），
未知值**不会**回落成 `native`（避免静默跳过 MAS 配置）。

### 1.2 `Default` 目录与恢复来源三态

宿主约定：`shared` 来源的 MAS 配置目录是 `data/{script}/Default/...`，
`independent` 是 `data/{script}/{user_id}/...`，`native` 没有 MAS 目录。
参考实现（已安装的 MaaEnd 插件）：

- 目录：`maaend_mas_config_dir()`（`plugins/pypi/site-packages/auto_mas_maaend_adapter/config_session.py:53-60`）
- 虚拟配置路径：`plugin_config_path` 按 `Base` 返回 `Default/ConfigFile` 或 `{uid}/ConfigFile`（同包 `config/user.py:505-518`）
- 恢复池：`mas_base="tri_state"` + `current_base` / `set_base`（同包 `tools/restore_service.py:72-114, 308-330`）

宿主的 `tri_state` 语义（[`restore.py:153-167, 313-347`](../../AUTO-MAS/app/utils/common/config/restore.py)）：

- 归档时把当次 `Info.Base` 写进备份目录 `_mas_base`；
- 列表返回每个备份的来源标签；
- 恢复时若备份来源 ≠ 当前来源，**先把 `Info.Base` 写回备份时点**再执行恢复，
  于是"专项按当前 base 解析 owner"自然落到备份来源的目录 —— 跨来源恢复 = 目录重定向 + 状态切回。

### 1.3 overlay（覆写常规配置）与 BGI 的取舍

平台模型是 `task_config = base ⊕ overlay`。BGI 这边历史上把 `Info.IfQuickConfig` 变成了
**由 base 派生**并隐藏（[`config.py:107-110, 295-298, 338-349`](../src/bettergi_adapter/config.py)），
即 `native=false`，其余 `true`，且除了"原生 + 覆写"这条当前不可达的路径外没有独立的覆盖层实现。

**本次不改这个语义**：共享模式下不引入"账号级覆盖字段"（现有模型无法区分"用户显式设过"
与"字段默认值"，硬做覆盖层只会得到一份永远覆盖全部字段的假覆盖层）。
需要处理的只是宿主语义面板的文案（见 §6.6）。

---

## 2. BGI 现状拆解

### 2.1 配置被劈成两半

| 载体 | 现在的位置 | 谁在读写 |
| --- | --- | --- |
| **任务字段** | `UserData.<user>.OneDragon.*`（Groups / Queue / Teams / Plan / 队伍名 / 策略 …） | 前端 `panel.saveConfig`、`api_service` 的 `user_config.update`、`AutoProxy` 构造期 |
| **副本文件** | `data/{script}/{user}/OneDragon/*.json`、`ScriptGroup/*.json`、`GlobalDomain/*.json`、`GlobalStygian/*.json` | 右栏设置端点（`api_service`）、运行期物化（`one_dragon.write_user_one_dragon`） |
| **运行期临时槽位** | `{RootPath}/User/OneDragon/MAS独立配置.json`（跑完删/还原） | `AutoProxy`、`one_dragon.remove_one_dragon_slot` |
| **账号私有** | `Info.*`、`Switch.*`、`Notify.*`、`Data.*`、`OneDragon.BossClaimCounts` | 登录/切号/通知/统计 |

字段与副本是**同一份配置的两个投影**：字段是输入，副本是"上次物化的结果 + 右栏明细的权威源"。
这决定了共享必须同时覆盖两者 —— 否则 §0 第 2 条的数据互相覆盖问题必然出现。

### 2.2 `owner`（配置存储）目前恒为账号的落点清单

| 位置 | 用途 |
| --- | --- |
| [`config.py:318-327`](../src/bettergi_adapter/config.py) `plugin_config_path` | 账号编辑目录，恒 `data/{script}/{user}` |
| [`one_dragon.py:598-612`](../src/bettergi_adapter/tools/one_dragon.py) `per_user_script_group_path` | 配置组副本 |
| [`one_dragon.py:1180-1189`](../src/bettergi_adapter/tools/one_dragon.py) `per_user_one_dragon_path` | 一条龙副本 |
| [`one_dragon.py:2409, 2581`](../src/bettergi_adapter/tools/one_dragon.py) `per_user_global_{domain,stygian}_path` | 秘境 / 幽境副本 |
| [`one_dragon.py:645, 689, 732, 1117`](../src/bettergi_adapter/tools/one_dragon.py) `list/read/write_user_*` | 副本读写 |
| [`one_dragon.py:1492, 1570, 1808, 2460, 2633, 2791, 2818`](../src/bettergi_adapter/tools/one_dragon.py) `ensure_keymouse_groups` / `materialize_*` / `write_user_*` / `apply_user_*` / `apply_groups` | 物化与写回 |
| [`one_dragon_bridge.py:210, 238-251, 281`](../src/bettergi_adapter/tools/one_dragon_bridge.py) | 执行层自定义项解析（读副本）+ 物化组名（用账号短 id） |
| [`backup_archive.py:171-180`](../src/bettergi_adapter/tools/backup_archive.py) `mas_user_dir` / `mas_backup_root` | 备份归档与恢复目标 |
| [`restore_service.py:156-176`](../src/bettergi_adapter/tools/restore_service.py) | `mas` 池声明 `mas_base="user_only"` |
| [`AutoProxy.py:384, 786-849, 944, 1100-1106`](../src/bettergi_adapter/AutoProxy.py) | 运行期物化、全局叶子、清理、运行前归档 |
| [`ScriptConfig.py:59-66`](../src/bettergi_adapter/ScriptConfig.py) | 配置会话清理残留物化组 |
| [`api_service.py:41-64`](../src/bettergi_adapter/api_service.py) + 约 20 处 `user_id` 参数 | 编辑期读写 |

另外 `_validate_user_id` 只接受合法 UUID（[`one_dragon.py:572-584`](../src/bettergi_adapter/tools/one_dragon.py)），
所以 **不能**把 `"Default"` 当 user_id 混进去当占位符 —— 必须显式引入 owner 概念。

### 2.3 运行链路（现状）

`AutoProxy.__init__`（[`397-604`](../src/bettergi_adapter/AutoProxy.py)）按 `Base` 决定 `use_mas_config`，
随后：

1. `_backup_one_dragon_config` 快照 BGI 原生槽位/全局叶子；
2. `archive_mas_runtime_backup(script_id, user_id, overlay)` 归档本账号副本 + 字段（[`1100-1106`](../src/bettergi_adapter/AutoProxy.py)）；
3. `_write_one_dragon_config` → `write_user_one_dragon(root, script_id, user_id, …)` 物化到
   `MAS独立配置` 槽位 + `MAS-{短id}-*` 配置组（[`786-806`](../src/bettergi_adapter/AutoProxy.py)）；
4. 执行层段 `write_execution_groups(…, user_id, …)`；
5. 全局叶子：`apply_user_global_{stygian,domain}_settings(root, script_id, user_id)`；
6. 结束/异常：还原槽位与全局叶子，删除物化组。

共享模式只应改变第 2、3、4、5 步里的**配置存储 owner**，物化名、清理、日志仍按真实账号。

### 2.4 备份/恢复现状

`mas` 池 = 账号副本目录 + 页面字段侧车，恒按账号分桶、`user_only`
（[`restore_service.py:156-166`](../src/bettergi_adapter/tools/restore_service.py)）：
侧车里的 `OneDragon.*` 与 `Switch.Resource` 在恢复时回填 `UserData`（[`backup_archive.py:74-95, 241-276`](../src/bettergi_adapter/tools/backup_archive.py)）。

共享模式后这套语义不再成立：共享账号的"MAS 配置"是共享目录 + 共享字段，
备份必须标来源、恢复必须落到 `Default` / `Shared`。

### 2.5 前端现状：为什么 `shared` 置灰

[`UserPanel.vue:188-210`](../frontend/src/features/user/UserPanel.vue) 明确写了
"BetterGI 的共享配置按账号独立落地，故 shared 置灰"，三态卡片里 `shared` 是 `disabled: true`，
文案 `scriptModeDisabled` = "不支持"。`config.py:97` 的 `ui(options=["independent","native"])`
也在声明层把 `shared` 藏掉了（i18n 里其实已经有 `...Base.options.shared` 三语词条）。

除了选项，还有两处隐含假设：

- `useDragonQueue.ts:18-19` 固定槽位名 `MAS独立配置`；
- 所有 `OneDragon.*` 写入都走 `panel.saveConfig`（[`UserPanel.vue:50-53`](../frontend/src/features/user/UserPanel.vue)、
  [`useDragonQueue.ts:214-219`](../frontend/src/features/user/useDragonQueue.ts)、
  [`TeamSettings.vue:103,181`](../frontend/src/features/user/TeamSettings.vue)）。

### 2.6 为什么"只共享目录"不成立

假设 `Default` 目录共享、字段仍按账号：

1. 账号 A 编辑队列 → 写入 A 的 `OneDragon.Queue`；
2. A 运行 → 以 A 的字段物化 `Default/OneDragon/MAS独立配置.json`；
3. 账号 B 运行 → 以 B 的字段（可能还是默认 8 组）重新物化同一份文件，A 的编辑被覆盖；
4. B 打开页面看到的是 B 的字段，磁盘上却是"最后一次物化"的结果 —— 界面与磁盘不一致，
   右栏读副本、页面读字段，两套权威源开始打架。

所以**字段和目录必须同时共享**，这也是本方案的核心。

---

## 3. 候选方案对比

| 方案 | 共享内容 | 一致性 | 改动面 | 备份/恢复 | 宿主可见性 | 结论 |
| --- | --- | --- | --- | --- | --- | --- |
| **A1 脚本级 `Shared` 配置组**（推荐） | 字段进 `BetterGIConfig.Shared`，文件进 `Default/` | 单一权威源 | 中（模型 + owner 贯通） | `tri_state`，侧车拆分 | 配置 JSON 可导出、可校验、有事件 | ✅ |
| A2 插件私有 `Default/SharedFields.json` | 字段存插件文件，文件进 `Default/` | 单一权威源 | 中偏低（不动脚本 config） | 与副本同池，天然一起归档 | 宿主看不到，托管导出不带 | 备选 |
| A3 脚本级单个 `JsonDictString` 字段 | 字段塞一个 JSON 字符串 | 单一权威源 | 低 | 同上 | 有，但无类型/默认值 | 备选 |
| B 扇出同步（写一份抄给所有账号） | 各账号各存一份，互相覆盖写 | 弱（离线账号用旧值反向覆盖） | 中 | 各账号各自备份，不随共享 | 与 `shared=Default` 契约冲突 | ❌ |
| C 只共享目录 | 文件共享、字段按账号 | 破坏（§2.6） | 低 | 错位 | — | ❌ |

**推荐 A1**，理由：

- 字段模型可以**复用**：`ShareableTaskFields(ConfigGroup)` 同时被
  `BetterGIUserConfig.OneDragonFields` 与 `BetterGIConfig.SharedFields` 继承，
  描述、默认值、校验只写一次；
- 落在配置 JSON 里 → 与宿主同生命周期（`update` 走事务/提交、变更可观测、导出导入可带走）；
- 备份侧车可以把"共享字段"与"账号字段"拆开归档，恢复时分别回填，语义清晰。

A1 的唯一成本是脚本级配置多一个 Group（宿主若要在列表/导出里展示它，需要重新生成
`frontend/src/api/models/BetterGIConfig*.ts`，属宿主仓库的跟进项，不阻塞插件）。

---

## 4. 目标语义与数据模型

### 4.1 字段归属

| 归属 | 字段 | 说明 |
| --- | --- | --- |
| **共享** | `OneDragon.Groups`、`IfUseCustomGroups`、`CustomGroups`、`IfUseTeams`、`Teams`、`PartyName`、`AutoBossStrategyName`、`DailyRewardPartyName`、`Queue`、`Plan`、`UseExecutionLayer` | 这就是"任务配置"的全部输入 |
| **账号私有** | `Info.*`（含 `Base` / `IfQuickConfig` / `Id` / `Password` / 名称 / 状态 / 剩余天数 / 备注） | 身份与运行开关 |
| | `Switch.*`（`Resource` / `Uid` / `GamePath`） | 服务器与客户端路径按账号 |
| | `Notify.*`、`Data.*` | 通知与运行数据 |
| | `OneDragon.BossClaimCounts` | 首领累计领奖次数，按账号统计（见 `docs/boss-claim-limit-analysis.md`） |
| | `Task.OneDragonConfigName` | 仅原生来源使用 |

`BossClaimCounts` 必须留在账号侧：它的键是执行层步骤 uid，值是"这个账号已经成功领过几次"，
共享会把 A 的次数算到 B 头上。

### 4.2 目录布局

```
data/{script_id}/
├── {user_a}/                 # independent（现状，不变）
│   ├── OneDragon/
│   ├── ScriptGroup/
│   ├── GlobalDomain/
│   └── GlobalStygian/
├── {user_b}/                 # independent
├── Default/                  # shared（新增，所有 shared 账号共用）
│   ├── OneDragon/
│   ├── ScriptGroup/
│   ├── GlobalDomain/
│   └── GlobalStygian/
├── BetterGIBackups/          # 备份池（按账号分桶，内容按 owner 归档）
└── .mas_slot_owner / .mas_slot_backup.json   # 运行期槽位标记（脚本级，不变）
```

`Default` 与现有脚本级文件（`.mas_slot_owner`、`BetterGIBackups/`）不冲突。

### 4.3 `owner` 与 `account` 是两个概念

| 概念 | 取值 | 用在哪 |
| --- | --- | --- |
| `owner` | `"Default"` 或账号 UUID | 四个副本目录、备份归档/恢复目标 |
| `account` | 账号 UUID | `MAS-{短id}-*` 物化组名前缀、槽位 owner/backup、日志、账号状态、通知 |

**不要**把两者合并：物化组名按账号隔离是有意的（运行前清理只删自己的残留），
若改成 `Default` 前缀，多个共享账号的残留会互相误删/复用。

### 4.4 模型骨架（示意）

```python
class ShareableTaskFields(ConfigGroup):
    """一条龙任务字段中可被 shared 账号共用的部分。"""
    Groups: list[str] = ...
    IfUseCustomGroups: bool = ...
    CustomGroups: JsonListString = ...
    IfUseTeams: bool = ...
    Teams: JsonListString = ...
    PartyName: str = ...
    AutoBossStrategyName: str = ...
    DailyRewardPartyName: str = ...
    Queue: JsonListString = ...
    Plan: str = ...
    UseExecutionLayer: bool = ...

class OneDragonFields(ShareableTaskFields):
    BossClaimCounts: JsonDictString = ...   # 账号私有，挪到子类

class SharedTaskFields(ShareableTaskFields):
    SeededAt: str = ""                      # 首次播种时间（幂等标记，HIDE）

class BetterGIConfig(ScriptEntry):
    ...
    Shared: SharedTaskFields = Field(default_factory=SharedTaskFields)
```

两个实现注意点：

- `Shared` 组建议整组 `ui(visibility=UiVisibility.HIDE)`：它是数据载体，界面由账号页渲染，
  不让宿主声明式面板直接暴露；也就不必为它补 `config.Shared.*` 的 label 词条
  （I18N 键按 `config.<Group>.<Field>` 生成，继承字段不会自动复用 `OneDragon` 的词条）。
- 落地前先确认框架支持"`ConfigGroup` 基类被两个 Entry 的 Group 继承"（字段默认值、
  `model_fields_set`、YAML 序列化顺序）。本仓库已有同类先例：
  `DesktopSessionRunFields` → `BetterGIConfig.RunFields`（[`config.py:70-75, 401`](../src/bettergi_adapter/config.py)）
  与账号侧的 `AccountNameFields/...` 多基类组合，风险低；若脚本级 Entry 上不支持，
  退化为两份字段声明 + 一个共享字段名常量表（表驱动，测试断言两边键集一致）。

新增一个极薄的解析模块（建议 `tools/config_source.py`），全局只有这一处判断来源：

```python
DEFAULT_OWNER = "Default"

def config_base(user) -> str        # normalize_base_source + 缺省 independent
def config_owner(script, user) -> str          # "Default" | str(user.uid)
def task_fields(script, user)       # user.OneDragon 或 script.Shared（鸭子类型：读的键一致）
```

所有"读任务字段"的地方改为 `task_fields(...)`，所有"配置存储路径"改为 `owner`。

---

## 5. 后端改造

### 5.1 `one_dragon.py`：路径函数收 `owner`

- `_validate_user_id` → 拆成 `_validate_owner`（接受 `Default` 或 UUID）+ `_validate_user_id`（原样保留给账号语义）。
- 四个 `per_user_*_path(script_id, user_id, …)` 改名为 `per_owner_*_path(script_id, owner, …)`
  （保留旧名做转发，避免一次改爆调用点与测试）。
- `list/read/write_user_*` 增加 `owner` 形参（缺省 = user_id，向后兼容），内部用 owner 拼路径。
- `write_user_one_dragon` / `write_user_one_dragon_settings` / `apply_user_global_*` 增加 `owner`
  形参；**物化组名前缀与 `ensure_keymouse_groups` 仍用真实 `user_id`**（见 §4.3）。
- `one_dragon_bridge.build_execution_segments(..., owner=...)` 解析自定义项副本用 owner，
  `write_execution_groups` 的段名前缀仍用账号。

### 5.2 `backup_archive.py`：owner + 来源标注

- `mas_user_dir(script_id, owner)`、`mas_backup_root(script_id, user_id)`：前者换 owner，
  后者保持按账号分桶（对齐 MaaEnd）。
- `archive_mas_backup(..., base=None)`：归档后写 `_mas_base`（现在只有恢复服务的
  `snapshot` 会写，运行前归档不写，导致大部分备份没有来源标签）。
- `restore_mas_backup(..., owner, base=...)`：写回 owner 目录。
- 侧车拆分：新增 `_SHARED_KEYS`（§4.1 的共享字段），
  `group_overlay()` 拆成 `(shared_part, account_part)`；旧备份照旧全部当账号字段处理。

### 5.3 `restore_service.py`：`user_only` → `tri_state`

- `mas_base="tri_state"`，新增 `current_base` / `set_base`（读/写 `UserData.Info.Base`，与 MaaEnd 同款）；
- `_mas_owner(ctx)`：shared → `Default`，independent → `user_id`，native → `None`；
- `_mas_files`：owner 为 `None` 返回 `None`；归档 owner 目录副本 + **按来源取字段**
  （shared 取 `script.Shared`，否则取账号 `OneDragon`）+ 账号字段（`Switch.Resource`）；
- `_restore_mas`：owner 为 `None` → 明确报错"原生来源账号不使用 MAS 配置"；
  恢复完成后按来源回填 `script.Shared` 或 `user.OneDragon`，账号字段回填 user。

`backup_dir_for` 由基座从 `backup_root` 派生，无需额外声明（[`restore.py:432-498`](../../AUTO-MAS/app/utils/common/config/restore.py)）。

### 5.4 `api_service.py` / `api.py`：协议不变，owner 服务端解析

- 端点继续收 `scriptId` + `userId`，**不新增 owner 参数**（否则等于给跨账号写目录开了口子）；
  在 `api_service` 入口用 `config_owner(script, user)` 解析，再传给 `one_dragon.*`。
- 右栏设置写 `OneDragon.Plan` 的地方（`_commit_combat_settings` → `user_config.update`）
  改为写入 `task_fields` 对应的 Entry（shared 时是 `script.Shared`）。
- 新增两个共享字段端点（账号页在 shared 下用它替代 `panel.saveConfig`）：
  - `GET /bettergi/one-dragon/shared-fields?scriptId&userId` → 共享字段（含 `SeededAt`）；
  - `POST /bettergi/one-dragon/shared-fields` → 写入 `script.Shared`（要求该账号 `Base == shared`，
    否则 409；`model_validate` 做字段校验）。
- `get_editor_context` 增加 `"shared": {...} | null` 与 `"owner": "Default"|uuid`，
  供前端做视图投影（[`api.py:1372-1381`](../src/bettergi_adapter/api.py)）。
- `list_strategies` / `list_one_dragon_configs` / `list_js_scripts` 等纯 BGI 目录查询不受影响。

### 5.5 `AutoProxy.py`：构造期取一次 owner 与字段视图

- `self.config_owner = "Default" if self.config_base == SHARED else str(self.cur_user_uid)`；
- `self.od_fields = task_fields(script_config, cur_user_config)`，把现有
  `self.cur_user_config.OneDragon.X` 的读取换成 `self.od_fields.X`（约 15 处：
  [`555-604`](../src/bettergi_adapter/AutoProxy.py)、`640-670` 的队伍兜底等），
  `BossClaimCounts` 仍读账号；
- `write_user_one_dragon(..., owner=self.config_owner)`、
  `write_execution_groups(..., owner=...)`、`apply_user_global_*(..., owner=...)`、
  `cleanup_leftover_mas_groups(..., user_id=self.cur_user_item.user_id)`（账号前缀，保持）；
- `archive_mas_runtime_backup(script_id, user_id, overlay, owner, base)`：overlay 按来源取字段。

`_write_native_one_dragon`（原生 + 覆写）保持现状：`native` 不参与共享。

### 5.6 `ScriptConfig.py` / `manager.py`：无需改动（需回归）

`ScriptConfigTask` 只区分 native / 非 native，且这个会话不读也不写 MAS 配置
（只把 BGI GUI 拉起来，见 [`ScriptConfig.py:68-86`](../src/bettergi_adapter/ScriptConfig.py)），
所以共享模式不影响它；它调用的 `cleanup_leftover_mas_groups` / `remove_one_dragon_slot`
都工作在 BGI 侧（按账号前缀/按脚本标记），与 owner 无关。
`manager.main_task` 的 native 归档同理不变 —— 只需回归确认没有回归。

### 5.7 `config.py`

- `Base` 的 `ui(options=[...])` 加 `shared`（P0 起前端才真正可选）；
- 新增 `Shared` 组（§4.4）；
- `plugin_config_path`：shared → `Config.data_path/{script}/Default`，
  independent/native → `{user}`（native 仍保留账号目录，因为前端编辑仍落盘在那里）；
- `getTags`：shared 显示"一条龙：共享配置"，不再写死"MAS独立配置"；
- `apply_config_source` 钩子（[`338-349`](../src/bettergi_adapter/config.py)）扩展为**切换种子**（§7）。

---

## 6. 前端改造

### 6.1 配置来源选项

[`UserPanel.vue:188-210`](../frontend/src/features/user/UserPanel.vue)：`shared` 去掉
`disabled` / `disabledReason`，描述改成共享的真实语义（不要再说"按账号独立落地"）。
`scriptModeDisabled` 词条保留但不再使用（或改文案）。

### 6.2 共享视图投影（读）

`useBetterGiAccount`（[`shared/api.ts:16-59`](../frontend/src/shared/api.ts)）已经集中管理
`context` 与 `ids()`，是加投影的最佳位置：

```ts
const values = computed(() =>
  base.value === 'shared'
    ? { ...panel.values.value, OneDragon: context.value?.shared ?? {} }
    : panel.values.value
)
```

`context` 里带上 `shared`，`reloadContext()` 在保存共享字段后主动调用一次，
避免依赖宿主的 `configRevision`（脚本级配置变更未必会让账号页的 revision 跳变）。
受影响读取点只有三处：`UserPanel`（`oneDragon`）、`useDragonQueue`、`TeamSettings`
（`GroupSettingsPane` 走端点，不受影响）。

### 6.3 写入路由

新增一个统一入口（放在 `useBetterGiAccount` 或 `UserPanel` 的 `saveFields`）：

```ts
async function saveOneDragon(fields: Record<string, Value>) {
  if (base.value === 'shared') {
    await post('one-dragon/shared-fields', { settings: fields })
  } else {
    assertSaved(await panel.saveConfig(configChanges('OneDragon', fields)))
  }
}
```

替换三处调用点：`UserPanel.updateOneDragon` / `commitDailyRewardParty`、
`useDragonQueue.save`、`TeamSettings`（两处）。右栏设置端点不需要改前端参数
（owner 由后端按该账号 `Base` 解析）。

### 6.4 提示与文案

- 账号页顶部（配置来源下方）加一条 `a-alert`：共享配置下所有 shared 账号共用同一份
  任务配置与副本目录，修改立即影响其他账号；备份恢复同样作用于共享配置。
- 任务区/队伍区标题旁加小标签"共享"，避免用户以为在改自己的账号。
- `getTags` 的"一条龙：…"随来源变化（§5.7）。

### 6.5 i18n

新增键（zh/en/ja 三份同步，`frontend/scripts/locales.mjs` 与
`test_panel_editor_locales_share_one_key_set` 会校验键集一致）：

- `bettergiSharedConfigBanner`（横幅）
- `bettergiSharedConfigBadge`（任务区标签）
- `bettergiSharedConfigEmpty`（共享配置为空时的提示，配合种子）
- 复用/改写 `configModeSharedDesc`

### 6.6 宿主语义面板的坑

`ConfigSourceBlock` → `GeneralConfigModeSelector` 会按 `base ⊕ overlay` 渲染六种语义文案
（[`configSemantics.ts:27-50`](../../AUTO-MAS/frontend/src/components/blocks/internal/configSemantics.ts)）。
BGI 在 shared 下没有账号级覆盖层，文案里"任务期间临时覆写共享配置、结束恢复"是**不成立**的。

处理方式（择一，需要和宿主确认）：

1. shared 下不传 `quick-config-binding`（`hasQuickConfig=false` → 语义块不渲染）；
2. 宿主为 BGI 加专项文案覆盖；
3. 接受文案偏差，用横幅补一句说明（最省事，但用户会被误导）。

推荐 1（插件侧就能做，且不依赖宿主发版）。

---

## 7. 迁移与兼容

| 场景 | 行为 |
| --- | --- |
| 存量账号 | 默认仍是 `independent`，目录、字段、备份零变化 |
| 存量配置里出现 `Base=shared`（历史实验/手工改过） | 首次加载即按共享解释：读 `Shared`（空 → 默认值）与 `Default` 目录。建议在 `normalize_payload` 里对"shared 但 Shared 未播种"的账号做一次性播种（见下） |
| `independent → shared`（首次） | 若共享配置未播种（`SeededAt` 为空）：把该账号 11 个共享字段写入 `script.Shared`，并把 `data/{script}/{user}/` 四个子目录**只补缺**地复制到 `Default/`；写 `SeededAt`。已有共享配置则只切换来源，不覆盖 |
| `shared → independent` | 不改动 `Shared` 与 `Default`；该账号原独立目录若还在就继续用；若为空且 `Default` 有内容，按"只补缺"种一份，避免切回来像丢了配置 |
| `→ native` | 不读写 MAS 配置；`Shared`/`Default` 保留 |
| 切回 shared | 继续用同一份共享配置 |
| 备份 | `mas` 池 `tri_state`，备份标注来源；shared 备份的内容来自 `Default` + 共享字段 |
| 跨来源恢复 | 宿主自动把 `Info.Base` 写回备份时点；恢复写入对应 owner 目录 / Entry |
| 账号删除 | 共享配置不随账号删除（它是托管级的）；`Default` 目录同理，仅随托管删除 |

播种必须**幂等**且不能挡住切来源（失败只记日志），否则一次 IO 错误会让用户切不回独立。

---

## 8. 风险清单

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 把 owner 混进账号语义（前缀/清理/日志） | 多账号残留互删、日志串号 | §4.3 双参数原则 + 单测断言物化组名仍含账号短 id |
| 共享字段与副本漂移（有人绕过端点直接改 `Default`） | 界面与磁盘不一致 | 文档声明 `Default` 由 MAS 管理；右栏以副本为权威源的口径不变 |
| 两个共享账号同时编辑 | 后写覆盖 | 账号页横幅提示；P2 可加"最近修改者/时间"展示；平台本来就是 last-write-wins |
| 备份恢复作用于共享配置 | 影响所有 shared 账号 | UI 明确提示（宿主 `configRestoreMode` 已有"脚本级共享配置被覆盖"的提醒口径，可复用） |
| `BossClaimCounts` 被误放进共享字段 | 计数串号 | 字段归属表 + 单测（shared 下计数仍写账号） |
| 队伍表共享后与游戏内队伍名不匹配 | 切队失败 | 文档提示"共享账号请用通用队伍名"；P2 再加队伍表按账号覆盖开关 |
| `native` 账号被误判为 shared | 直接改 BGI 实配 | `read_config_base` 的回落规则（绝不回落 native）+ 端点校验 |
| 宿主语义文案误导 | 用户以为有覆盖层 | §6.6 |
| 脚本级 `Shared` 未进入宿主生成的 TS 模型 | 宿主列表/导出看不到共享字段 | 非阻塞；如需展示，宿主重新生成即可 |
| 运行期并发（同托管两个任务） | 槽位/`Default` 竞态 | 现状已假定串行（[`one_dragon.py:938-946`](../src/bettergi_adapter/tools/one_dragon.py) 注释），共享不新增假设 |

---

## 9. 测试计划

### 9.1 后端（pytest）

1. **owner 解析**：`config_owner` 三态；`_validate_owner` 接受 `Default`/UUID，拒绝穿越串。
2. **模型迁移**：`test_config_migration.py` 增加 shared 账号断言
   `info.config_path == data/{sid}/Default`；`OneDragon.BossClaimCounts` 仍在账号侧。
3. **播种**：independent→shared 首次切来源，字段与目录"只补缺"地搬到 `Default`；二次切换不覆盖；失败不影响切换。
4. **物化**：shared 账号 `write_user_one_dragon` 写入 `Default/OneDragon/…`，
   物化组名仍含该账号短 id（防 §8 第一条）。
5. **右栏读写**：shared 下 `read/write_user_global_{domain,stygian}` 落到 `Default`，
   `Plan` 写入 `script.Shared`；independent 行为不变。
6. **备份**：shared 账号归档内容来自 `Default` + 共享字段，且带 `_mas_base=shared`；
   恢复回 `Default` + `script.Shared`；跨来源恢复会先切 `Info.Base`。
7. **原生来源**：`mas` 池 `files` 返回 `None`，恢复报可读错误。
8. **运行前归档**：`archive_mas_runtime_backup` 带来源标注（回归现有测试）。

### 9.2 前端

- `npm run typecheck`、`npm run check:artifacts`（产物要提交）；
- 预览页（`frontend/preview/`）验证：shared 卡片可选、横幅出现、队列/队伍写入走新端点
  （stub 里断言请求路径）、`base=native` 时任务区仍整体隐藏；
- `locales.mjs` 三语键集一致。

### 9.3 手工验收（补进 `docs/manual-acceptance.md`）

- [ ] 新建两个账号，都设共享：A 改队列/队伍 → B 打开看到同样内容
- [ ] A、B 先后运行：`Default/OneDragon/MAS独立配置.json` 内容一致，BGI 槽位跑完删除
- [ ] 首领讨伐累计计数仍按账号分别增长
- [ ] A 切回独立：看到的是自己原来的独立配置；再切回共享：回到共享配置
- [ ] 备份列表显示来源标签；从独立账号的备份恢复到共享账号（跨来源）→ 来源自动切回
- [ ] 原生来源账号：备份池为空、恢复给出明确提示、不写任何 MAS 目录

---

## 10. 分阶段落地

### P0 —— 最小闭环（必须先做对，不追求体验）

1. `ShareableTaskFields` + `BetterGIConfig.Shared` + `config_owner` / `task_fields` 解析模块；
2. `one_dragon` 四个路径函数与设备入口收 `owner`；`AutoProxy` / `api_service` 贯通；
3. `backup_archive` / `restore_service` 的 `tri_state` + 来源标注 + 侧车拆分；
4. `config.py`：`ui(options)` 加 shared、`plugin_config_path`、`getTags`；
5. 前端：选项解禁 + 视图投影 + 写入路由 + 横幅 + i18n；
6. 测试：§9.1 的 1/2/4/5/6/7。

验收：两个共享账号编辑/运行/备份一致，独立与原生行为无回归。

### P1 —— 体验与数据安全

1. 首次切来源播种（`SeededAt` + 日志），切回独立"只补缺"；
2. 恢复预览区分"共享字段 / 账号字段"；
3. 共享账号数量提示、"共享配置为空"引导；
4. §6.6 的语义文案处理（shared 下隐藏 overlay 语义）；
5. `docs/manual-acceptance.md` 与 CHANGELOG 补齐。

### P2 —— 增强（可选）

1. 托管级「共享配置」独立编辑页（script 面板区块，复用现有组件）；
2. 队伍表"按账号覆盖"开关（解决多游戏号队伍名不同）；
3. 共享配置的修改者/时间审计提示；
4. 宿主侧生成模型同步（若宿主需要展示 `Shared`）。

---

## 11. 待拍板

| # | 问题 | 建议 |
| --- | --- | --- |
| D1 | 共享范围是否就是 §4.1 那 11 个字段？ | 是；`BossClaimCounts`、`Switch.*`、`Notify.*`、`Data.*` 明确不共享 |
| D2 | 共享字段存哪：脚本级 `Shared` 组（A1）/ 插件文件（A2）/ 单个 JSON 字段（A3）？ | A1 |
| D3 | 队伍表（`Teams` / `IfUseTeams` / `PartyName`）是否共享？ | P0 一并共享（真共享才自洽），队伍名冲突用文档提示；P2 再加覆盖开关 |
| D4 | 运行期槽位名 `MAS独立配置` 是否改成 `MAS共享配置`？ | 不改（改名会牵动备份排除、恢复、测试与历史数据），只改展示文案 |
| D5 | 是否做账号级覆盖层（overlay）？ | 不做（模型无法区分显式值/默认值，现开关又是由 base 派生） |
| D6 | 默认来源是否从 `independent` 改成 `shared`（对齐 MaaEnd/OkNte）？ | 不改：存量账号行为不变，避免升级即换配置 |
| D7 | 备份恢复共享配置会影响其他账号，接受吗？ | 接受，但 UI 必须显式提示（复用宿主跨来源恢复的提醒口径） |

---

## 12. 参考索引

**本仓库**

- 账号/托管模型：[`config.py:78-116, 318-349, 352-431`](../src/bettergi_adapter/config.py)
- 副本路径与权限校验：[`one_dragon.py:559-612, 1180-1189, 2409, 2581`](../src/bettergi_adapter/tools/one_dragon.py)
- 运行期物化：[`AutoProxy.py:397-413, 555-604, 780-861`](../src/bettergi_adapter/AutoProxy.py)
- 备份/恢复：[`backup_archive.py:171-293`](../src/bettergi_adapter/tools/backup_archive.py)、
  [`restore_service.py:78-176`](../src/bettergi_adapter/tools/restore_service.py)
- 编辑期服务：[`api_service.py:41-64, 140-162, 365-410`](../src/bettergi_adapter/api_service.py)、
  [`api.py:807-830, 1067-1130, 1361-1381`](../src/bettergi_adapter/api.py)
- 前端：[`UserPanel.vue:188-210`](../frontend/src/features/user/UserPanel.vue)、
  [`useDragonQueue.ts:18-19, 210-220`](../frontend/src/features/user/useDragonQueue.ts)、
  [`shared/api.ts:16-59`](../frontend/src/shared/api.ts)

**宿主（作为契约参考）**

- 三态常量：[`app/utils/common/constants.py:774-808`](../../AUTO-MAS/app/utils/common/constants.py)
- base 读取：[`app/task/proxy_helpers.py:129-196`](../../AUTO-MAS/app/task/proxy_helpers.py)
- `tri_state` 恢复协议：[`app/utils/common/config/restore.py:153-167, 313-347, 400-498`](../../AUTO-MAS/app/utils/common/config/restore.py)
- 配置来源语义文案：[`frontend/src/components/blocks/internal/configSemantics.ts`](../../AUTO-MAS/frontend/src/components/blocks/internal/configSemantics.ts)

**同构专项（已实现 shared，可直接照抄）**

- `plugins/pypi/site-packages/auto_mas_maaend_adapter/config_session.py:53-60`（`Default` 目录）
- 同包 `config/user.py:505-518`（`plugin_config_path`）
- 同包 `tools/restore_service.py:72-114, 308-330`（`tri_state` + owner）
- 同包 `tools/backup_archive.py:27-40, 353-450`（来源标注与池/目标解耦）

---

## 13. 实施记录（P0 已落地）

按 §11 的建议（D1–D7 全部取推荐项）实现，主线如下：

| 模块 | 落地内容 |
| --- | --- |
| `tools/config_source.py`（新增） | 唯一来源解析入口：`config_base` / `config_owner` / `task_fields` / `shared_field_payload`；首次切换的「只补缺」播种与回补（`seed_shared_from_user` / `seed_account_from_shared`，幂等、失败只记日志）；`ensure_shared_seed` 兜底存量/手工改成 shared 的配置（页面打开、运行前置检查、首次保存各兜一次） |
| `config.py` | `ShareableTaskFields` 基类被 `OneDragonFields` / `SharedTaskFields` 共用（`BossClaimCounts` 只在账号侧）；新增 `BetterGIConfig.Shared`；`Base` 的 `ui(options)` 开放 `shared`；`plugin_config_path` 按来源返回 `Default`；`getTags` 区分共享；`apply_config_source` 触发播种 |
| `one_dragon.py` | 4 个 `per_owner_*_path` + `_validate_owner`（接受 `Default` 或 UUID）；`read/write/list_user_*`、`write_user_one_dragon`、`apply_user_global_*`、`materialize_user_script_groups`、`ensure_keymouse_groups` 收 `owner`；物化组名前缀仍按账号 |
| `one_dragon_bridge.py` | `build_execution_segments(..., owner=)` 用 owner 解析自定义项副本，段名仍按账号 |
| `backup_archive.py` | `mas_owner_dir`、`split_overlay`（共享/账号字段拆分）、`read_overlay_values(config, shared)`、归档/恢复收 `owner`，运行前归档写 `_mas_base` |
| `restore_service.py` | `mas` 池 `user_only → tri_state`（`current_base` / `set_base`），owner 随来源解析，恢复时共享字段回 `script.Shared`、账号字段回 `UserData` |
| `api_service.py` / `api.py` | owner 服务端解析（不开放 owner 参数）；新增 `GET/POST /bettergi/one-dragon/shared-fields`；`get_editor_context` 增加 `owner` / `shared` / 共享 `plan`；Queue 保存侧效果抽成 `_apply_queue_side_effects` 复用 |
| `AutoProxy.py` | `config_owner` + `od_fields`（共享读 `Shared`），所有物化/全局叶子/运行前归档传 owner 与来源；`BossClaimCounts` 仍读写账号 |
| 前端 | `useBetterGiAccount` 提供 `base` / `isShared` / `values`（共享投影）；`shared/taskFields.ts` 统一任务字段落库；UserPanel 开放 shared 选项 + 横幅 + 按来源切换信息条；队列/队伍改用有效视图；三语文案同步 |
| 测试 | 新增 `tests/test_shared_config.py`（owner 解析、目录归属、播种幂等、物化 owner/前缀、备份来源标注与恢复、`tri_state` 声明、共享字段端点）；`test_ui` 增加共享来源的端到端断言 |

**P1 也已落地（体验与数据安全）**：切换播种（含切回独立「只补缺」）、`ensure_shared_seed` 兜底存量配置、
恢复预览首节标注「作用范围」（共享备份会作用到所有共享账号）、横幅显示使用共享配置的账号数、
shared 下槽位名展示为「MAS共享配置」、shared 下隐藏宿主 overlay 语义（不传 `quick-config-binding`）。

**显式复制（采集节点详情右侧按钮）**：`POST /bettergi/one-dragon/copy-task-config`，方向由账号当前来源决定
（shared → 独立、independent → 共享）；复制前自动归档当前配置，字段只取 11 个共享字段（`BossClaimCounts` 不动），
副本按子目录**覆盖同名文件**、目标侧独有文件保留。前端确认弹窗写明"覆盖哪一侧、影响范围"，成功后提示复制的字段/文件数。

**未做（按方案留给 P2）**：托管级「共享配置」独立编辑页、队伍表按账号覆盖开关、共享修改者/时间提示、宿主生成模型同步（宿主需要展示 `Shared` 时再做）。

