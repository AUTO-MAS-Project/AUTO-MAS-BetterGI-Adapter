import {
  BUILTIN_GROUP_SETTING_SECTIONS,
  type DragonSettingField,
  type DragonSettingSection,
} from './groupSettingsSchema'
export { autoFightOptionBlocks } from './autofightGroups'
export type { AutoFightOptionBlock } from './autofightGroups'

/**
 * 「战斗策略高级」字段。
 *
 * 四个内置战斗组共享适配层的 AutoFight 默认值记录，但每个标签页只展示该任务
 * 真正会消费的字段；写入目标由后端按任务投影，不是把同一扁平对象套给四组。
 * 自定义 ScriptGroup 使用自己独立的组级 pathingConfig.autoFightConfig。
 */

export const AUTOFIGHT_ADVANCED_TITLE = 'bettergiAutoFightAdvancedTab'

const DAMAGE_MODE_OPTIONS = [
  { label: '禁用', value: '0' },
  { label: 'OCR识别', value: '1' },
  { label: '颜色识别', value: '2' },
]

const AVATAR_INDEX_OPTIONS = ['1', '2', '3', '4'].map(value => ({
  label: `队伍位置 ${value}`,
  value,
}))

const ONLY_ELITE_OPTIONS = [
  { label: '关闭功能', value: 'Closed' },
  { label: '非精英允许自动拾取', value: 'AllowAutoPickupForNonElite' },
  { label: '非精英关闭自动拾取', value: 'DisableAutoPickupForNonElite' },
]

const shared = (
  key: string,
  label: string,
  type: DragonSettingField['type'],
  extra: Partial<DragonSettingField> = {}
): DragonSettingField => ({ key, label, type, source: 'autoFight', ...extra })

const groupField = (
  key: string,
  label: string,
  type: DragonSettingField['type'],
  extra: Partial<DragonSettingField> = {}
): DragonSettingField => ({ key, label, type, ...extra })

const sharedEnabled = shared(
  'enabled',
  '启用共享战斗默认',
  'bool',
  {
    help:
      '总开关。关闭时以下字段不覆盖原生配置；开启后由适配层在运行前临时写入适用的原生位置，结束后还原。四个内置战斗组共用这一份默认值。',
  }
)

const sharedTargeting: DragonSettingField[] = [
  shared('enableCombatTargeting', '战斗中持续索敌', 'bool', {
    autoFightGroup: 'combatVision',
    help: '战斗过程中情况允许时持续尝试面朝敌人。仅对实际使用统一 AutoFight 引擎的路径生效。',
  }),
  shared('lockLostWaitTime', '脱锁等待时间（秒）', 'number', {
    min: 0,
    step: 0.1,
    autoFightGroup: 'combatVision',
    help: '敌人不可见时等待多久后开始旋转索敌；仅在持续索敌启用时有意义。',
  }),
  shared('damageNumberRecognitionMode', '伤害数字识别模式', 'select', {
    options: DAMAGE_MODE_OPTIONS,
    ownDefault: true,
    autoFightGroup: 'combatVision',
    help: '血条无法定位时用伤害数字辅助找敌人：禁用 / OCR识别 / 颜色识别。',
  }),
  shared('targetingDetectionInterval', '索敌识别间隔（毫秒）', 'number', {
    min: 1,
    max: 200,
    step: 1,
    autoFightGroup: 'combatVision',
    help: '每次索敌视觉识别之间的间隔；越小越灵敏，也更耗性能。',
  }),
  shared('drawRecognitionResults', '绘制识别结果位置', 'bool', {
    autoFightGroup: 'combatVision',
    help: '在遮罩窗口上显示血条、伤害数字等识别框，仅用于观察和调试。',
  }),
]

const sharedSwimming = shared(
  'swimmingEnabled',
  '游泳检测（自动战斗过程中）',
  'bool',
  {
    autoFightTail: true,
    help: '识别到战斗中游泳时先尝试回战斗节点，失败则去七天神像。底层为静态状态，任务顺序执行后还原。',
  }
)

const sharedActionScheduler = shared(
  'actionSchedulerByCd',
  '根据技能CD优化出招人员',
  'text',
  {
    help:
      '仅 TXT 战斗策略消费。当角色元素战技 CD 未结束时跳过其出招；可填角色名或“角色+秒数”，分号分隔多种，例如 白术;钟离,12。JSON 策略不使用本项。',
  }
)

const sharedGuardian: DragonSettingField[] = [
  shared('guardianAvatar', '盾奶位角色在队伍中的位置', 'select', {
    options: AVATAR_INDEX_OPTIONS,
    autoFightGroup: 'guardian',
    help: '仅 TXT 策略可用。选择盾奶位在队伍中的位置，留空即关闭整套盾奶辅助。',
  }),
  shared('guardianCombatSkip', '禁用该角色的战斗策略', 'bool', {
    autoFightGroup: 'guardian',
    help: '仅 TXT：跳过盾奶位原本的脚本出招，由盾奶辅助逻辑接管其技能。',
  }),
  shared('burstEnabled', '盾奶位自动释放 Q 爆发', 'bool', {
    autoFightGroup: 'guardian',
    help: '仅 TXT：盾奶位 E 不可用时尝试自动释放元素爆发；需先指定盾奶位。',
  }),
  shared('guardianAvatarHold', '盾奶位 E 战技长按', 'bool', {
    autoFightGroup: 'guardian',
    help: '仅 TXT：开启为长按 E，关闭为短按；需先指定盾奶位。',
  }),
]

const finish = (
  key: string,
  label: string,
  type: DragonSettingField['type'],
  extra: Partial<DragonSettingField> = {}
): DragonSettingField =>
  shared(`finishDetectConfig.${key}`, label, type, {
    autoFightGroup: 'fightEnd',
    ...extra,
  })

/** 首领是四组中唯一真正继承结束检测调优的任务；其他三组已关闭或由外部判定。 */
const bossFinishDetect: DragonSettingField[] = [
  finish('fastCheckEnabled', '更快触发战斗结束检查', 'bool', {
    help: '完成一轮动作后，满足条件就提前触发一次战斗结束检查。',
  }),
  finish('fastCheckParams', '更快触发战斗结束检查参数', 'text', {
    help: '数字表示距上次检查超过该秒数触发，角色名表示其动作后触发；分号分隔，例如 5;白术。',
  }),
  finish('checkAfterSwitchAvatar', '切人后再执行战斗结束检查', 'bool', {
    help: '仅 JSON 策略：把检查时机调整到切人后，无需等上一动作后摇。',
  }),
  finish('checkEndDelay', '检查战斗结束的延时', 'text', {
    help: '触发检查前等待动作后摇结束。可写 0.4，或按角色覆盖，例如 0.4;钟离,1.4;。',
  }),
  finish('beforeDetectDelay', '按键触发后检查延时', 'text', {
    help: '按下切换队伍后等待多久检查屏幕色块；过小可能误判，过大可能真的切出队伍界面。',
  }),
  finish('rotateFindEnemyEnabled', '旋转寻找敌人位置', 'bool', {
    help: '仅 TXT：打开队伍界面检查前先检测敌人，判断是否靠近或旋转寻找。与“敌人可见时跳过检查”互斥。',
  }),
  finish('rotaryFactor', '旋转速度', 'number', {
    min: 1,
    max: 13,
    step: 1,
    help: '旋转寻敌速度，范围 1–13，越大越快；仅 TXT 旋转寻敌启用时生效。',
  }),
  finish('isFirstCheck', '尝试面敌（首次出招前检查）', 'bool', {
    help: '仅 TXT：开战寻敌，首次出招前检查一次；需开启旋转寻敌。',
  }),
  finish('checkBeforeBurst', 'Q 前检测', 'bool', {
    help: '仅 TXT：释放元素爆发前检查战斗是否已经结束；依赖旋转寻敌。',
  }),
  finish('skipFightEndCheckWhenEnemyVisible', '敌人可见时跳过战斗结束检查', 'bool', {
    help: '检测到敌人血条时暂不判结束；与旋转寻敌互斥。',
  }),
  finish('blockCheckBeforeBattleSeconds', '开战后阻断结束检查（秒）', 'number', {
    min: 0,
    max: 10,
    step: 0.1,
    help: '开战后该时间内检查直接按未结束处理；0 表示不阻断，最大 10 秒。',
  }),
  finish('paimonEndCheckEnabled', '派蒙辅助检测', 'bool', {
    help: '按 L 后当派蒙头像可见时提前跳出战斗结束检测。',
  }),
  finish('paimonEndCheckDelay', '派蒙检测延时（秒）', 'number', {
    min: 0.05,
    max: 0.4,
    step: 0.05,
    help: '按 L 后等待该时间再检测派蒙头像，范围 0.05–0.4 秒。',
  }),
]

// 以下任务自身的高级项仍走一条龙 Plan，不是四组共享 AutoFight 默认值。
// 它们从各组原来的「刷取设置」/「每日讨伐」页移入本页，字段 key、存储和运行时映射不变。
const bossTaskAdvanced: DragonSettingField[] = [
  groupField('AutoBossReviveRetryCount', '角色死亡后重试次数', 'number', {
    min: 0,
    autoFightTail: true,
    help: '战斗中存在角色死亡时，复活后重新讨伐当前首领。',
  }),
  groupField('AutoBossReturnToStatueAfterEachRound', '每轮讨伐后返回七天神像', 'bool', {
    autoFightTail: true,
    help: '开启后每次领奖后先回血，再重新前往首领。',
  }),
  groupField('AutoBossTimeout', '战斗超时（秒）', 'number', {
    min: 1,
    autoFightTail: true,
    help: '单轮战斗超时秒数，超时后按失败处理（默认 240）。',
  }),
]

const leyLineTaskAdvanced: DragonSettingField[] = [
  groupField('LeyLineTimeout', '战斗超时(秒)', 'number', {
    min: 0,
    autoFightTail: true,
    help: '单次执行最长等待时间（秒）；0 表示不限制（使用 BetterGI 默认）。',
  }),
]

/**
 * 四个内置战斗组的「战斗策略高级」字段。
 * 未列入的字段不是遗漏，而是对该任务被原生强制覆盖、无对应模型或不消费。
 */
export const AUTOFIGHT_BUILTIN_SECTIONS: Record<
  string,
  DragonSettingSection[]
> = {
  自动首领讨伐: [
    {
      title: AUTOFIGHT_ADVANCED_TITLE,
      fields: [
        sharedEnabled,
        sharedActionScheduler,
        ...bossFinishDetect,
        ...sharedTargeting,
        ...sharedGuardian,
        ...bossTaskAdvanced,
        sharedSwimming,
      ],
    },
  ],
  自动秘境: [
    {
      title: AUTOFIGHT_ADVANCED_TITLE,
      fields: [
        sharedEnabled,
        sharedActionScheduler,
        ...sharedTargeting,
        sharedSwimming,
      ],
    },
  ],
  自动幽境危战: [
    {
      title: AUTOFIGHT_ADVANCED_TITLE,
      fields: [
        sharedEnabled,
        sharedActionScheduler,
        ...sharedTargeting,
        sharedSwimming,
      ],
    },
  ],
  自动地脉花: [
    {
      title: AUTOFIGHT_ADVANCED_TITLE,
      fields: [
        sharedEnabled,
        sharedActionScheduler,
        ...sharedGuardian,
        ...leyLineTaskAdvanced,
        sharedSwimming,
      ],
    },
  ],
}

// 仅调整右栏标签页的从左到右顺序；schema 各分区仍可按原有语义维护。
const BUILTIN_SECTION_ORDER: Record<string, string[]> = {
  自动地脉花: ['每日地脉花', '每周地脉花', '次数与树脂'],
  自动秘境: ['每日秘境', '每周秘境', '刷取设置', '次数与树脂', '培养计划'],
}

/** 归并内置组原有分区与高级分区；右栏与页面级草稿状态共用。 */
export function builtinGroupSettingSections(
  group: string
): DragonSettingSection[] {
  const base = BUILTIN_GROUP_SETTING_SECTIONS[group] ?? []
  const order = BUILTIN_SECTION_ORDER[group]
  const ordered = order
    ? [
        ...order.flatMap(title => base.filter(section => section.title === title)),
        ...base.filter(section => !order.includes(section.title)),
      ]
    : base
  return [
    ...ordered,
    ...(AUTOFIGHT_BUILTIN_SECTIONS[group] ?? []),
  ]
}

// ---- 自定义 ScriptGroup：35 个组级有效字段 + autoFightEnabled ----
// 原生 camelCase 键；finishDetectConfig 子项展平为点路径。teamNames 在 0.68.0
// 不进 AutoFightParam 且由引擎读全局，因此不在这里提供可编辑假象。
const groupBool = (
  key: string,
  label: string,
  help?: string,
  extra: Partial<DragonSettingField> = {}
) => groupField(key, label, 'bool', { help, ...extra })
const groupNumber = (
  key: string,
  label: string,
  extra: Partial<DragonSettingField> = {}
) => groupField(key, label, 'number', extra)
const groupText = (
  key: string,
  label: string,
  help?: string,
  extra: Partial<DragonSettingField> = {}
) => groupField(key, label, 'text', { help, ...extra })
const groupFinish = (
  key: string,
  label: string,
  type: DragonSettingField['type'],
  extra: Partial<DragonSettingField> = {}
) =>
  groupField(`finishDetectConfig.${key}`, label, type, {
    autoFightGroup: 'fightEnd',
    ...extra,
  })

export const AUTOFIGHT_GROUP_FIELDS: DragonSettingField[] = [
  // 普通项：组级开关、策略与 CD 调度（对应原生顶部通用区）。
  groupBool(
    'autoFightEnabled',
    '使用组级战斗配置',
    '开启后，本配置组内走普通 AutoFight 的路径战斗/脚本动作使用下面的组级配置。关闭不会禁止战斗，而是回退全局自动战斗配置。开启此项时会自动启用上方地图追踪配置。'
  ),
  groupText(
    'strategyName',
    '选择战斗策略',
    '组级战斗使用的策略名称；隐藏的「根据队伍自动选择」也由此配置。'
  ),
  groupText(
    'actionSchedulerByCd',
    '根据技能CD优化出招人员',
    '仅 TXT 策略消费。角色名或“角色+秒数”，分号分隔；例如 白术;钟离,12。'
  ),

  // 自动检测战斗结束：原生分组头开关 + finishDetectConfig 调优。
  groupBool(
    'fightFinishDetectEnabled',
    '自动检测战斗结束',
    '检测到战斗结束后停止自动战斗。组级值按 TXT/JSON/键鼠引擎支持范围生效。',
    { autoFightGroup: 'fightEnd' }
  ),
  groupFinish('fastCheckEnabled', '更快触发战斗结束检查', 'bool'),
  groupFinish(
    'fastCheckParams',
    '更快触发战斗结束检查参数',
    'text',
    { help: '秒数或角色名，分号分隔，例如 5;白术。' }
  ),
  groupFinish(
    'checkAfterSwitchAvatar',
    '切人后再执行结束检查',
    'bool',
    { help: '仅 JSON 策略。' }
  ),
  groupFinish('checkEndDelay', '检查战斗结束的延时', 'text'),
  groupFinish('beforeDetectDelay', '按键触发后检查延时', 'text'),
  groupFinish(
    'rotateFindEnemyEnabled',
    '旋转寻找敌人位置',
    'bool',
    { help: '仅 TXT；与敌人可见跳过检查互斥。' }
  ),
  groupFinish('rotaryFactor', '旋转速度', 'number', { min: 1, max: 13, step: 1 }),
  groupFinish('isFirstCheck', '尝试面敌（首次检查）', 'bool', {
    help: '仅 TXT；依赖旋转寻敌。',
  }),
  groupFinish('checkBeforeBurst', 'Q 前检测', 'bool', {
    help: '仅 TXT；依赖旋转寻敌。',
  }),
  groupFinish('skipFightEndCheckWhenEnemyVisible', '敌人可见时跳过结束检查', 'bool'),
  groupFinish(
    'blockCheckBeforeBattleSeconds',
    '开战后阻断结束检查（秒）',
    'number',
    { min: 0, max: 10, step: 0.1 }
  ),
  groupFinish('paimonEndCheckEnabled', '派蒙辅助检测', 'bool'),
  groupFinish('paimonEndCheckDelay', '派蒙检测延时（秒）', 'number', {
    min: 0.05,
    max: 0.4,
    step: 0.05,
  }),

  // 战斗中视觉识别配置。
  groupBool(
    'enableCombatTargeting',
    '战斗中持续索敌',
    '战斗过程中情况允许时持续尝试面朝敌人；键鼠录制不启动。',
    { autoFightGroup: 'combatVision' }
  ),
  groupNumber('lockLostWaitTime', '脱锁等待时间（秒）', {
    min: 0,
    step: 0.1,
    autoFightGroup: 'combatVision',
    help: '敌人不可见后等待多久开始旋转索敌。',
  }),
  groupField('damageNumberRecognitionMode', '伤害数字识别模式', 'select', {
    options: DAMAGE_MODE_OPTIONS,
    ownDefault: true,
    autoFightGroup: 'combatVision',
    help: '血条不可见时用伤害数字辅助定位敌人。',
  }),
  groupNumber('targetingDetectionInterval', '索敌识别间隔（毫秒）', {
    min: 1,
    max: 200,
    step: 1,
    autoFightGroup: 'combatVision',
    help: '两次索敌识别之间的间隔。',
  }),
  groupBool(
    'drawRecognitionResults',
    '绘制识别结果位置',
    '在遮罩上画出识别到的血条、伤害数字框，仅用于观察。',
    { autoFightGroup: 'combatVision' }
  ),

  // 盾奶位角色优先释放技能。
  groupField('guardianAvatar', '盾奶位角色在队伍中的位置', 'select', {
    options: AVATAR_INDEX_OPTIONS,
    autoFightGroup: 'guardian',
    help: '仅 TXT；留空关闭整套盾奶辅助。',
  }),
  groupBool(
    'guardianCombatSkip',
    '禁用该角色的战斗策略',
    '仅 TXT：由盾奶辅助接管该角色技能，跳过其原本出招。',
    { autoFightGroup: 'guardian' }
  ),
  groupBool(
    'burstEnabled',
    '盾奶位自动释放 Q 爆发',
    '仅 TXT：盾奶位 E 不可用时尝试自动释放元素爆发。',
    { autoFightGroup: 'guardian' }
  ),
  groupBool(
    'guardianAvatarHold',
    '盾奶位战技长按',
    '仅 TXT：开为长按 E，关为短按。',
    { autoFightGroup: 'guardian' }
  ),

  // 战斗后拾取动作（保持原生顺序）。
  groupBool(
    'pickDropsAfterFightEnabled',
    '扫描掉落物光柱',
    '战斗结束后旋转视角寻找光柱并靠近，仅在无万叶和琴时兜底。',
    { autoFightGroup: 'pickup' }
  ),
  groupNumber('pickDropsAfterFightSeconds', '扫描掉落物光柱最大时长（秒）', {
    min: 0,
    max: 86400,
    step: 1,
    autoFightGroup: 'pickup',
  }),
  groupBool(
    'kazuhaPickupEnabled',
    '聚集材料动作（万叶/琴拾取）',
    '战斗结束后存在万叶或琴则执行聚材料；也是二次拾取与经验值判断的前置总开关。',
    { autoFightGroup: 'pickup' }
  ),
  groupBool(
    'qinDoublePickUp',
    '二次拾取',
    '琴首次拾取空时再拾取；万叶即使刚用过技能也强制再拾取。需开启聚集材料动作。',
    { autoFightGroup: 'pickup' }
  ),
  groupBool(
    'expBasedPickupEnabled',
    '基于经验值判断拾取',
    '仅精英经验值图标出现时执行角色拾取；依赖聚集材料总开关。',
    { autoFightGroup: 'pickup' }
  ),
  groupText(
    'battleThresholdForLoot',
    '拾取战斗人次阈值',
    '仅 TXT 策略消费；留空表示不启用，填入不小于 2 的整数时低于该战斗人次跳过拾取。',
    { autoFightGroup: 'pickup' }
  ),
  groupField('onlyPickEliteDropsMode', '只拾取精英掉落模式', 'select', {
    options: ONLY_ELITE_OPTIONS,
    ownDefault: true,
    autoFightGroup: 'pickup',
    help: '仅路径追踪的 fight 点位生效，需要路线勾选区分怪物拾取。非精英点：Allow 只关角色/光柱拾取并保留 AutoPick；Disable 连 AutoPick 一起暂停。',
  }),
  groupText(
    'kazuhaPartyName',
    '万叶拾取队伍名',
    '当前队没有合适拾取角色时切到该队伍完成拾取。',
    { autoFightGroup: 'pickup' }
  ),

  // 普通项尾部：超时与游泳检测（与原生展开器之后的顺序一致）。
  groupNumber('timeout', '自动战斗超时（秒）', {
    min: 1,
    max: 86400,
    step: 1,
    autoFightTail: true,
    help: '组级超时，达到后停止战斗；不会用全局 timeout 覆盖。',
  }),
  groupBool(
    'swimmingEnabled',
    '游泳检测（自动战斗过程中）',
    '先回战斗节点，失败则去七天神像。底层为静态状态。',
    { autoFightTail: true }
  ),
]
