import type { DragonSettingField } from './groupSettingsSchema'

/**
 * 「战斗策略高级」的原生风格分组元数据。
 *
 * 只描述界面呈现，不改变字段 key、来源或持久化格式；单独成模块也便于纯 TS 单测。
 */
export type AutoFightOptionGroupKey = NonNullable<
  DragonSettingField['autoFightGroup']
>

export type AutoFightOptionBlock = {
  /** 有值表示原生 CardExpander 风格分组；缺省为普通字段块。 */
  key?: AutoFightOptionGroupKey
  title?: string
  description?: string
  fields: DragonSettingField[]
}

/** 与 BetterGI 0.68.0 ScriptGroupConfigView.xaml 的 CardExpander 顺序一致。 */
export const AUTOFIGHT_OPTION_GROUPS: {
  key: AutoFightOptionGroupKey
  title: string
  description?: string
}[] = [
  {
    key: 'fightEnd',
    title: '自动检测战斗结束',
    description: '检测到战斗已经结束的情况下，停止自动战斗功能',
  },
  {
    key: 'combatVision',
    title: '战斗中视觉识别配置',
  },
  {
    key: 'guardian',
    title: '盾奶位角色优先释放技能',
    description: '战斗过程实时检测盾奶位角色并释放 E 战技（空选为关闭此功能）',
  },
  {
    key: 'pickup',
    title: '战斗后拾取动作',
    description: '战斗后执行的动作便于拾取掉落物',
  },
]

/**
 * 将高级战斗字段排成原生风格：普通项在前，随后按原生顺序生成四个分组，
 * 超时/游泳等尾部普通项放在最后。没有成员的组不渲染。
 */
export function autoFightOptionBlocks(
  fields: DragonSettingField[]
): AutoFightOptionBlock[] {
  const general = fields.filter(
    field => !field.autoFightGroup && !field.autoFightTail
  )
  const blocks: AutoFightOptionBlock[] = general.length
    ? [{ fields: general }]
    : []
  for (const group of AUTOFIGHT_OPTION_GROUPS) {
    const grouped = fields.filter(field => field.autoFightGroup === group.key)
    if (grouped.length) blocks.push({ ...group, fields: grouped })
  }
  const tail = fields.filter(
    field => !field.autoFightGroup && field.autoFightTail
  )
  if (tail.length) blocks.push({ fields: tail })
  return blocks
}
