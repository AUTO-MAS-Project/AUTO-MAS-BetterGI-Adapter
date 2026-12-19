// ---- 右栏「任务设置」：内置组 → BGI 一条龙可设置字段（按任务分组）----
// 字段 key 与 BGI 一条龙 JSON 顶层 camelCase 键一致（对应 res/templates 默认配置.json）；
// 少数字段来自 BGI 全局 config.json 段（source: 'globalDomain'，见「自动秘境-刷取设置/次数与树脂」）。
export type DragonSettingField = {
  key: string
  label: string
  type: 'text' | 'number' | 'bool' | 'select' | 'multi' | 'strategy' | 'boss'
  min?: number
  max?: number
  step?: number
  /** select / multi 用：候选 */
  options?: { label: string; value: string }[]
  /** select 是否开启搜索过滤（首领等大候选集用） */
  searchable?: boolean
  /** options 已自带「默认」档（如每周秘境奖励用 0 表示默认）：不再追加空值默认项 */
  ownDefault?: boolean
  /** BGI 原生灰色说明（帮助文案），渲染为 label 右侧的 help 图标 */
  help?: string
  /** bool 反向显示/写回（true=界面勾选时存 false；用于「原粹树脂耗尽模式」等反义开关） */
  invert?: boolean
  /** 数据来源：默认一条龙 per-user JSON；globalDomain/globalStygian 走 BGI 全局 config.json 段；autoFight 为四个战斗专项共享的适配层默认值 */
  source?: 'dragon' | 'globalDomain' | 'globalStygian' | 'autoFight'
  /** 供模板 v-for key 去重：同一数据 key 可派生出多个界面字段（如互斥双开关） */
  id?: string
  /** 受控字段：仅当 masterKey 对应值 === masterValue 时可编辑（masterInvert=true 则取反判断） */
  masterKey?: string
  masterValue?: unknown
  masterInvert?: boolean
  /** 多条件启用：全部条件满足才可编辑（同一 source 内按 key 取值；数值允许 int/字符串形态相等） */
  enabledWhen?: { key: string; equals: unknown }[]
  /** 受控不可编辑时是否隐藏（默认禁用+灰显，true 则隐藏） */
  hideWhenDisabled?: boolean
}

/** 每周秘境周表行：默认（兜底）或某天，队伍/秘境/奖励/执行 key 与 BGI 一条龙顶层键一致；
    strategyKey / runKey 为 MAS 扩展（BGI 原生一条龙无 per-任务策略键与 per-天执行开关）。
    runKey 仅周一~周日行持有（default 行无此列），留空=该行不渲染执行开关 */
export type WeeklyDomainTableRow = {
  uid: string
  label: string
  partyKey: string
  strategyKey: string
  domainKey: string
  rewardKey: string
  runKey?: string
}

/** 通用周表行：仅当行内所有列都可由普通字段描述时使用（如地脉花每周刷取） */
export type WeeklyFieldTableRow = {
  uid: string
  label: string
  /** 各列字段（key 与 BGI 一条龙顶层键一致；options 用于 select 渲染） */
  fields: DragonSettingField[]
}

export type DragonSettingSection = {
  title: string
  fields: DragonSettingField[]
  /** 每周秘境表格模式、地脉花「每周刷取」表格模式、地脉花「每日地脉花」单日统一配置模式，或尘歌壶购买配置组合控件 */
  kind?: 'weekly-table' | 'weekly-field-table' | 'daily-leyline' | 'serenitea-purchase'
  enableField?: DragonSettingField
  weeklyRows?: WeeklyDomainTableRow[]
  /** 地脉花「每周刷取」表格模式（周一~周日，列=地区/任务类型/执行） */
  weeklyFieldRows?: WeeklyFieldTableRow[]
  /** 地脉花「每日地脉花」模式：单行统一配置（队伍/策略/地区/任务类型） */
  dailyFieldRow?: WeeklyFieldTableRow
}

// ---- 地区/国家候选（与 BGI 各任务各自的下拉一致，不再共用一份）----
// 合成树脂合成台地区：BGI OneDragonFlowViewModel.CraftingBenchCountry
export const CRAFTING_BENCH_REGION_OPTIONS = [
  { label: '枫丹', value: '枫丹' },
  { label: '稻妻', value: '稻妻' },
  { label: '璃月', value: '璃月' },
  { label: '蒙德', value: '蒙德' },
]

// 领取每日奖励的冒险者协会地区：BGI AdventurersGuildCountry
export const ADVENTURERS_GUILD_REGION_OPTIONS = [
  { label: '挪德卡莱', value: '挪德卡莱' },
  { label: '枫丹', value: '枫丹' },
  { label: '稻妻', value: '稻妻' },
  { label: '璃月', value: '璃月' },
  { label: '蒙德', value: '蒙德' },
]

// 地脉花国家：BGI TaskSettingsPageViewModel.LeyLineOutcropCountryList
export const LEY_LINE_COUNTRY_OPTIONS = [
  { label: '蒙德', value: '蒙德' },
  { label: '璃月', value: '璃月' },
  { label: '稻妻', value: '稻妻' },
  { label: '须弥', value: '须弥' },
  { label: '枫丹', value: '枫丹' },
  { label: '纳塔', value: '纳塔' },
  { label: '挪德卡莱', value: '挪德卡莱' },
  { label: '至冬', value: '至冬' },
]

// 地脉花类型：BGI LeyLineOutcropTypeList（启示之花=经验书，藏金之花=摩拉）
export const LEY_LINE_TYPE_OPTIONS = [
  { label: '启示之花（经验书）', value: '启示之花' },
  { label: '藏金之花（摩拉）', value: '藏金之花' },
]

// 分解圣遗物星级：BGI TaskSettingsPageViewModel.ArtifactSalvageStarList = ["4","3","2","1"]
export const ARTIFACT_STAR_OPTIONS = [
  { label: '4', value: '4' },
  { label: '3', value: '3' },
  { label: '2', value: '2' },
  { label: '1', value: '1' },
]

// 幽境危战刷取战场：BGI AutoStygianOnslaughtConfig.BossNum = 1/2/3（三个 Boss 位）
export const STYGIAN_BOSS_NUM_OPTIONS = [
  { label: '1', value: '1' },
  { label: '2', value: '2' },
  { label: '3', value: '3' },
]

// 讨伐首领候选（地区 → 首领）不在前端内置：由后端 `/bettergi/boss-catalog` 扫描 BetterGI
// 的路径资产 `GameTask/AutoBoss/Assets/Pathing` 得出（每个可讨伐首领都带一份，文件名前缀
// 即 AutoBossName），BGI 新增首领后前端无需改代码即可选到。value 存首领名（BGI
// AutoBossName 语义，留空=不指定，由 BGI 按配置决定默认），显示「首领名称-地区」
// 便于区分同名首领。

// 周日/限时奖励序号候选：与 BGI 原生下拉（SundaySelectedValueList = ["", "1", "2", "3"]）一致。
// 0 与空串在 BGI 中都表示“默认/不指定”。
// 注：每日/每周秘境均以「weekly-table」渲染（奖励联动所选秘境的物品档位），此常量保留语义注释。

// 尘歌壶进壶方式：BGI OneDragonFlowViewModel.SereniteaPotTpTypes = ["地图传送", "尘歌壶道具"]
export const SERENITEA_TP_OPTIONS = [
  { label: '地图传送', value: '地图传送' },
  { label: '尘歌壶道具', value: '尘歌壶道具' },
]

// 周一到周日（BGI JSON 里的星期键前缀与展示名）
export const WEEKDAY_KEYS = [
  { key: 'Monday', label: '周一' },
  { key: 'Tuesday', label: '周二' },
  { key: 'Wednesday', label: '周三' },
  { key: 'Thursday', label: '周四' },
  { key: 'Friday', label: '周五' },
  { key: 'Saturday', label: '周六' },
  { key: 'Sunday', label: '周日' },
]

// ---- 内置组 schema ----
// 字段 key：
//   - 默认与 BGI 一条龙 JSON 顶层键一致（PartyName/DomainName/AutoBoss*/LeyLine* 等）
//   - source:'globalDomain' 的字段对应 BetterGI 全局 config.json 段
//     （autoDomainConfig.specifyResinUse…/autoArtifactSalvageConfig.maxArtifactStar），
//     由后端按 scriptId 读写，不随用户/配置组切换。
// help 文本摘录自 BGI 界面灰字副说明，悬浮展示在字段 label 右侧。
export const BUILTIN_GROUP_SETTING_SECTIONS: Record<string, DragonSettingSection[]> = {
  合成树脂: [
    {
      title: '合成树脂',
      fields: [
        {
          key: 'CraftingBenchCountry',
          label: '合成台地区',
          type: 'select',
          options: CRAFTING_BENCH_REGION_OPTIONS,
          help: '前往指定地区合成台合成浓缩树脂',
        },
        {
          key: 'MinResinToKeep',
          label: '合成后保留原粹树脂',
          type: 'number',
          min: 0,
          max: 200,
          help: '合成浓缩树脂后保留的原粹树脂数量',
        },
      ],
    },
  ],
  自动幽境危战: [
    {
      // 刷取战场(bossNum)/战斗队伍(fightTeamName)/战斗策略(strategyName)/分解圣遗物(autoArtifactSalvage)：
      // 均存于 BGI 全局 config.json 的 autoStygianOnslaughtConfig 段（source: 'globalStygian'）。
      // 分解星级不在此配置：BGI 幽境 Param（AutoStygianOnslaughtParam）无 maxArtifactStar 参数，
      // 分解档位由全局 autoArtifactSalvageConfig 统一生效（在「自动秘境」面板配置）。
      // 队伍/策略与顶部「通用战斗队伍/策略」同段——面板非空运行时覆盖通用值，留空由通用兜底。
      title: '刷取设置',
      fields: [
        {
          key: 'bossNum',
          label: '刷取战场',
          type: 'select',
          source: 'globalStygian',
          options: STYGIAN_BOSS_NUM_OPTIONS,
          help: '选择要挑战的 Boss（1/2/3），不同编号对应幽境危战的不同战场。',
        },
        {
          key: 'fightTeamName',
          label: '战斗队伍',
          type: 'text',
          source: 'globalStygian',
          help: '填游戏内队伍名；留空不指定（由顶部「通用战斗队伍」兜底）。',
        },
        {
          key: 'strategyName',
          label: '战斗策略',
          type: 'strategy',
          source: 'globalStygian',
          help: '选择战斗策略；留空由顶部「通用战斗策略」兜底。',
        },
        {
          key: 'autoArtifactSalvage',
          label: '分解圣遗物',
          type: 'bool',
          source: 'globalStygian',
          help: '任务结束后自动分解圣遗物。',
        },
      ],
    },
    {
      // 次数与树脂：specifyResinUse=false=刷取至树脂耗尽 / true=按下方指定次数（两个互斥开关 UI）
      title: '次数与树脂',
      fields: [
        {
          id: 'stygian-exhaust',
          key: 'specifyResinUse',
          label: '刷取至树脂耗尽',
          type: 'bool',
          source: 'globalStygian',
          invert: true,
          help: '开启=刷至可用树脂耗尽后停止（与「指定树脂刷取次数」互斥）。',
        },
        {
          id: 'stygian-specify',
          key: 'specifyResinUse',
          label: '指定树脂刷取次数',
          type: 'bool',
          source: 'globalStygian',
          help: '开启=按下方指定次数刷取（与「刷取至树脂耗尽」互斥）。',
        },
        {
          key: 'originalResinUseCount',
          label: '原粹树脂刷取次数',
          type: 'number',
          source: 'globalStygian',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用原粹树脂的刷取次数。',
        },
        {
          key: 'condensedResinUseCount',
          label: '浓缩树脂刷取次数',
          type: 'number',
          source: 'globalStygian',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用浓缩树脂的刷取次数。',
        },
        {
          key: 'transientResinUseCount',
          label: '须臾树脂刷取次数',
          type: 'number',
          source: 'globalStygian',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用须臾树脂的刷取次数。',
        },
        {
          key: 'fragileResinUseCount',
          label: '脆弱树脂刷取次数',
          type: 'number',
          source: 'globalStygian',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用脆弱树脂的刷取次数。',
        },
      ],
    },
  ],
  自动地脉花: [
    {
      title: '刷取设置',
      fields: [
        {
          key: 'LeyLineTimeout',
          label: '战斗超时(秒)',
          type: 'number',
          min: 0,
          help: '单次执行最长等待时间（秒）；0 表示不限制（使用 BetterGI 默认）。',
        },
      ],
    },
    {
      title: '次数与树脂',
      fields: [
        {
          key: 'LeyLineResinExhaustionMode',
          label: '树脂耗尽模式',
          type: 'bool',
          help: '按当前树脂与库存自动计算可刷次数，结束后自动停止。',
        },
        {
          key: 'LeyLineOpenModeCountMin',
          label: '刷取次数最小值',
          type: 'bool',
          help: '与手动次数取最小值，避免超过树脂可用次数。',
        },
        {
          key: 'LeyLineRunCount',
          label: '刷取次数',
          type: 'number',
          min: 0,
          help: '填 0 则使用独立任务配置。',
        },
        {
          key: 'useFragileResin',
          label: '使用脆弱树脂',
          type: 'bool',
          help: '原粹与浓缩耗尽后，允许使用脆弱树脂继续刷取。',
        },
        {
          key: 'useTransientResin',
          label: '使用须臾树脂',
          type: 'bool',
          help: '原粹与浓缩耗尽后，允许使用须臾树脂继续刷取。',
        },
      ],
    },
    {
      // 每日地脉花：与「每周刷取」互斥（共用 leyLineDailyEnabled 开关，invert 区分）。
      // 开启后使用每日统一的一套配置（队伍/策略/地区/任务类型/执行）。
      title: '每日地脉花',
      kind: 'daily-leyline',
      enableField: {
        key: 'leyLineDailyEnabled',
        label: '开启每日地脉花',
        type: 'bool',
        help: '开启后使用每日统一配置（队伍/策略/地区/任务类型/执行），与「每周刷取」互斥。',
      },
      fields: [
        {
          key: 'friendshipTeam',
          label: '领取前切换队伍（好感队）',
          type: 'text',
          masterKey: 'team',
          masterValue: '',
          masterInvert: true,
          help: '进入战斗前切换到该队伍，留空则不切换。必须填写战斗队伍后才能填写。',
        },
      ],
      dailyFieldRow: {
        uid: 'daily',
        label: '每日',
        fields: [
          { key: 'team', label: '队伍', type: 'text' },
          { key: 'combatStrategyPath', label: '策略', type: 'strategy' },
          { key: 'country', label: '地区', type: 'select', options: LEY_LINE_COUNTRY_OPTIONS },
          {
            key: 'leyLineOutcropType',
            label: '任务类型',
            type: 'select',
            options: LEY_LINE_TYPE_OPTIONS,
          },
        ],
      },
    },
    {
      // 每周地脉花：与「每日地脉花」互斥（共用 leyLineDailyEnabled 开关，invert 区分）。
      // 表格最前为「默认」行（无执行开关），当天某字段为空时按默认行兜底；
      // 列=队伍/策略/地区/任务类型/执行。执行开关默认关闭，全部关闭=当天不执行。
      title: '每周地脉花',
      kind: 'weekly-field-table',
      enableField: {
        key: 'leyLineDailyEnabled',
        label: '开启每周地脉花',
        type: 'bool',
        invert: true,
        help: '开启后按周一~周日分别配置，与「每日地脉花」互斥。',
      },
      fields: [
        {
          key: 'friendshipTeam',
          label: '领取前切换队伍（好感队）',
          type: 'text',
          masterKey: 'LeyLineDefaultTeam',
          masterValue: '',
          masterInvert: true,
          help: '进入战斗前切换到该队伍，留空则不切换。必须填写默认战斗队伍后才能填写。',
        },
      ],
      weeklyFieldRows: [
        {
          uid: 'default',
          label: '默认',
          fields: [
            { key: 'LeyLineDefaultTeam', label: '队伍', type: 'text' },
            { key: 'LeyLineDefaultStrategy', label: '策略', type: 'strategy' },
            {
              key: 'LeyLineDefaultCountry',
              label: '地区',
              type: 'select' as const,
              options: LEY_LINE_COUNTRY_OPTIONS,
              help: '留空时使用独立任务默认设置。',
            },
            {
              key: 'LeyLineDefaultType',
              label: '任务类型',
              type: 'select' as const,
              options: LEY_LINE_TYPE_OPTIONS,
              help: '留空时使用独立任务默认设置。',
            },
          ],
        },
        ...WEEKDAY_KEYS.map(({ key, label }) => ({
          uid: key,
          label,
          fields: [
            { key: `LeyLine${key}Team`, label: '队伍', type: 'text' as const },
            { key: `LeyLine${key}Strategy`, label: '策略', type: 'strategy' as const },
            {
              key: `LeyLine${key}Country`,
              label: '地区',
              type: 'select' as const,
              options: LEY_LINE_COUNTRY_OPTIONS,
              help: '留空时使用独立任务默认设置。',
            },
            {
              key: `LeyLine${key}Type`,
              label: '任务类型',
              type: 'select' as const,
              options: LEY_LINE_TYPE_OPTIONS,
              help: '留空时使用独立任务默认设置。',
            },
            // 「执行」列的表头已说明含义，不再挂 help（原提示：仅勾选的星期执行…）
            { key: `LeyLineRun${key}`, label: '执行', type: 'bool' as const },
          ],
        })),
      ],
    },
  ],
  自动秘境: [
    {
      // 分解圣遗物 / 启用奖励识别：存于 BGI 全局 config.json 段（autoDomainConfig/autoArtifactSalvageConfig）
      title: '刷取设置',
      fields: [
        {
          key: 'autoArtifactSalvage',
          label: '分解圣遗物',
          type: 'bool',
          source: 'globalDomain',
          help: '领取奖励后自动分解圣遗物。',
        },
        {
          key: 'maxArtifactStar',
          label: '分解圣遗物星级',
          type: 'select',
          source: 'globalDomain',
          options: ARTIFACT_STAR_OPTIONS,
          help: '分解的最高星级。',
        },
        {
          key: 'rewardRecognitionEnabled',
          label: '启用奖励识别',
          type: 'bool',
          source: 'globalDomain',
          help: '每轮领取后识别奖励名称与数量，任务结束打印汇总。',
        },
      ],
    },
    {
      // 全局 config.json 的 autoDomainConfig.trainingGuide* 段（原生 0.68.0 的培养计划设置）。
      // 备选秘境/周日序号不在这里：专项用 MAS 自己的后续自动秘境步骤承担，原生两项由执行层置空。
      title: '培养计划',
      fields: [
        {
          key: 'trainingGuideCalculateRunsEnabled',
          label: '自动计算今日刷取次数',
          type: 'bool',
          source: 'globalDomain',
          help: '仅在秘境选择「根据提升指南选择秘境」时进入培养自动规划；关闭后只刷提升指南中的第一个可用秘境。',
        },
        {
          key: 'trainingGuideRunPreference',
          label: '刷取偏好',
          type: 'select',
          source: 'globalDomain',
          ownDefault: true,
          options: [
            { label: '适量刷取，依靠合成天赋收益补足材料', value: '0' },
            { label: '充分刷取，直到满足培养计划需求', value: '1' },
          ],
          enabledWhen: [{ key: 'trainingGuideCalculateRunsEnabled', equals: true }],
          help: '适量刷取会把未来合成天赋收益计入预算，预计刷取更少但可能需要补刷；充分刷取不依赖该收益，实际按 0% 预留率计算。',
        },
        {
          key: 'trainingGuideCraftingBonusReservePercent',
          label: '合成收益预留率',
          type: 'number',
          source: 'globalDomain',
          min: 0,
          max: 20,
          step: 1,
          enabledWhen: [
            { key: 'trainingGuideCalculateRunsEnabled', equals: true },
            { key: 'trainingGuideRunPreference', equals: 0 },
          ],
          help: '默认 7%，可设置 0%～20%。仅适量刷取时生效；数值越高越依赖未来合成天赋收益、预计刷取越少，但也更可能需要补刷。充分刷取时此项不生效并保留原值。',
        },
        {
          key: 'trainingGuideRewardRecognitionEnabled',
          label: '按领奖结果更新养成库存',
          type: 'bool',
          source: 'globalDomain',
          enabledWhen: [{ key: 'trainingGuideCalculateRunsEnabled', equals: true }],
          help: '默认开启，用于动态调整刷取次数；关闭后不更新库存，按初始预计体力刷取，实际材料可能有偏差。',
        },
        {
          key: 'trainingGuideRewardFailureBudgetEnabled',
          label: '识别失败时按固定预算继续',
          type: 'bool',
          source: 'globalDomain',
          enabledWhen: [
            { key: 'trainingGuideCalculateRunsEnabled', equals: true },
            { key: 'trainingGuideRewardRecognitionEnabled', equals: true },
          ],
          help: '默认关闭，奖励识别失败即结束任务。开启后，当前材料按原预规划树脂预算继续，不再动态估算。',
        },
        {
          key: 'trainingGuideLowARAdaptationEnabled',
          label: '低冒险等阶适配',
          type: 'bool',
          source: 'globalDomain',
          enabledWhen: [{ key: 'trainingGuideCalculateRunsEnabled', equals: true }],
          help: '默认关闭，适用于秘境难度未解锁时自动选择可用难度。',
        },
        {
          key: 'trainingGuideDiagnosticsEnabled',
          label: '培养计划详细诊断',
          type: 'bool',
          source: 'globalDomain',
          enabledWhen: [{ key: 'trainingGuideCalculateRunsEnabled', equals: true }],
          help: '排查问题时开启，下次任务生效。保存 OCR 原文、匹配分数、判断过程及诊断截图至 User/Diagnostics。',
        },
      ],
    },
    {
      // 次数与树脂：specifyResinUse=false=刷取至树脂耗尽 / true=按下方指定次数（两个互斥开关 UI）
      title: '次数与树脂',
      fields: [
        {
          id: 'domain-exhaust',
          key: 'specifyResinUse',
          label: '刷取至树脂耗尽',
          type: 'bool',
          source: 'globalDomain',
          invert: true,
          help: '开启=刷至可用树脂耗尽后停止（与「指定树脂刷取次数」互斥）。',
        },
        {
          id: 'domain-specify',
          key: 'specifyResinUse',
          label: '指定树脂刷取次数',
          type: 'bool',
          source: 'globalDomain',
          help: '开启=按下方指定次数刷取（与「刷取至树脂耗尽」互斥）。',
        },
        {
          key: 'originalResinUseCount',
          label: '原粹树脂刷取次数',
          type: 'number',
          source: 'globalDomain',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用原粹树脂的刷取次数。',
        },
        {
          key: 'condensedResinUseCount',
          label: '浓缩树脂刷取次数',
          type: 'number',
          source: 'globalDomain',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用浓缩树脂的刷取次数。',
        },
        {
          key: 'transientResinUseCount',
          label: '须臾树脂刷取次数',
          type: 'number',
          source: 'globalDomain',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用须臾树脂的刷取次数。',
        },
        {
          key: 'fragileResinUseCount',
          label: '脆弱树脂刷取次数',
          type: 'number',
          source: 'globalDomain',
          min: 0,
          masterKey: 'specifyResinUse',
          masterValue: true,
          help: '指定树脂刷取次数模式下使用脆弱树脂的刷取次数。',
        },
      ],
    },
    {
      // 每日秘境：队伍/秘境/周日或限时（勾选开启每日=WeeklyDomainEnabled 存 false；
      // 关闭则使用每周秘境周表）。与每周秘境同样以下拉选秘境 + 奖励联动。
      title: '每日秘境',
      kind: 'weekly-table',
      enableField: {
        key: 'WeeklyDomainEnabled',
        label: '开启每日秘境',
        type: 'bool',
        invert: true,
        help: '开启后按下方每日设置刷取；关闭则使用每周秘境周表（下方每日项冻结）。',
      },
      fields: [],
      weeklyRows: [
        {
          uid: 'daily',
          label: '每日',
          partyKey: 'PartyName',
          strategyKey: 'StrategyName',
          domainKey: 'DomainName',
          rewardKey: 'SundayEverySelectedValue',
        },
      ],
    },
    {
      // 每周秘境：默认行 + 周一~周日（开关关闭=走每日，此时每周项冻结）
      // 以周表（周几 × 队伍/秘境/奖励）呈现；奖励列按所选秘境显示三档产出物引导，
      // 实际仍把 0~3 序号写入 SelectedValue（BGI 语义不变）。
      title: '每周秘境',
      kind: 'weekly-table',
      enableField: {
        key: 'WeeklyDomainEnabled',
        label: '启用每周秘境刷取',
        type: 'bool',
        help: '启用后，每日刷取配置将会失效（下方每周项解冻）。',
      },
      fields: [],
      weeklyRows: [
        {
          uid: 'default',
          label: '默认',
          partyKey: 'PartyName',
          strategyKey: 'StrategyName',
          domainKey: 'DomainName',
          rewardKey: 'SundayWeeklySelectedValue',
        },
        ...WEEKDAY_KEYS.map(({ key, label }) => ({
          uid: key,
          label,
          partyKey: `${key}PartyName`,
          strategyKey: `${key}StrategyName`,
          domainKey: `${key}DomainName`,
          rewardKey: `${key}SelectedValue`,
          runKey: `DomainRun${key}`,
        })),
      ],
    },
  ],
  自动首领讨伐: [
    {
      title: '刷取设置',
      fields: [
        {
          key: 'AutoBossName',
          label: '选择首领',
          type: 'boss',
          help: '部分首领因机制问题未添加。',
        },
        {
          key: 'AutoBossTeamName',
          label: '切换队伍',
          type: 'text',
          help: '留空则不更换队伍；例如：首领队。',
        },
        {
          key: 'AutoBossStrategyName',
          label: '选择战斗策略',
          type: 'strategy',
          help: '仅用于首领讨伐，不覆盖其他策略设置。',
        },
        {
          key: 'AutoBossReviveRetryCount',
          label: '角色死亡后重试次数',
          type: 'number',
          min: 0,
          help: '战斗中存在角色死亡时，复活后重新讨伐当前首领。',
        },
        {
          key: 'AutoBossReturnToStatueAfterEachRound',
          label: '每轮讨伐后返回七天神像',
          type: 'bool',
          help: '开启后每次领奖后先回血，再重新前往首领。',
        },
        {
          key: 'AutoBossRewardRecognitionEnabled',
          label: '启用奖励识别',
          type: 'bool',
          help: '每轮领取后识别奖励名称与数量，任务结束打印汇总。',
        },
        {
          key: 'AutoBossTimeout',
          label: '战斗超时（秒）',
          type: 'number',
          min: 1,
          help: '单轮战斗超时秒数，超时后按失败处理（默认 240）。',
        },
      ],
    },
    {
      title: '次数与树脂',
      fields: [
        // AutoBossSpecifyRunCount 同一布尔的两个互斥界面（参考幽境危战）：
        // 刷取至原粹树脂耗尽=界面勾选时存 false（invert）；指定讨伐次数=界面勾选时存 true。
        {
          id: 'boss-exhaust',
          key: 'AutoBossSpecifyRunCount',
          label: '刷取至原粹树脂耗尽',
          type: 'bool',
          invert: true,
          help: '开启=刷至原粹树脂耗尽后停止，下方次数与树脂冻结（与「指定讨伐次数」互斥）。',
        },
        {
          id: 'boss-specify',
          key: 'AutoBossSpecifyRunCount',
          label: '指定讨伐次数',
          type: 'bool',
          help: '开启=按下方「讨伐次数」执行（与「刷取至原粹树脂耗尽」互斥）。',
        },
        {
          key: 'AutoBossRunCount',
          label: '讨伐次数',
          type: 'number',
          min: 1,
          masterKey: 'AutoBossSpecifyRunCount',
          masterValue: true,
          help: '指定成功后按成功领取奖励次数停止。',
        },
        {
          key: 'AutoBossUseTransientResin',
          label: '原粹不足时使用须臾树脂',
          type: 'bool',
          masterKey: 'AutoBossSpecifyRunCount',
          masterValue: true,
          help: '原粹不足时使用须臾树脂补充。',
        },
        {
          key: 'AutoBossUseFragileResin',
          label: '原粹不足时使用脆弱树脂',
          type: 'bool',
          masterKey: 'AutoBossSpecifyRunCount',
          masterValue: true,
          help: '原粹不足时使用脆弱树脂补充。',
        },
        {
          key: 'AutoBossTotalRunCountLimit',
          label: '累计成功领奖次数上限',
          type: 'number',
          min: 0,
          masterKey: 'AutoBossSpecifyRunCount',
          masterValue: true,
          help: '0 = 不限制；按成功领取奖励次数累计（跨运行），达到上限后跳过首领讨伐。',
        },
      ],
    },
  ],
  领取每日奖励: [
    {
      title: '每日奖励',
      fields: [
        {
          key: 'AdventurersGuildCountry',
          label: '领取奖励的冒险者协会',
          type: 'select',
          options: ADVENTURERS_GUILD_REGION_OPTIONS,
          help: '前往指定地区冒险者协会领取。',
        },
        {
          key: 'DailyRewardPartyName',
          label: '领取前切换队伍（好感队）',
          type: 'text',
          help: '用于给指定队伍加好感度；填写好感队名称。',
        },
      ],
    },
  ],
  领取尘歌壶奖励: [
    {
      title: '尘歌壶',
      kind: 'serenitea-purchase',
      fields: [
        {
          key: 'SereniteaPotTpType',
          label: '进壶方式选择',
          type: 'select',
          options: SERENITEA_TP_OPTIONS,
          help: '地图传送=大地图直达；尘歌壶道具=使用壶道具进入。',
        },
      ],
    },
  ],
}
