/** 表格固定首行「通用队伍」使用的直绑字段与纯映射。 */

export const DEFAULT_TEAM_ADVANCED_STRATEGY = '默认高级策略'
export type DefaultTeamField = 'name' | 'strategy' | 'advancedStrategy'

export function defaultTeamName(raw: unknown): string {
  return String(raw ?? '')
}

/** 与顶部通用战斗策略同口径：原生空值回显候选首项。 */
export function defaultTeamStrategy(
  raw: unknown,
  strategies: readonly { value: string }[]
): string {
  return String(raw ?? '') || strategies[0]?.value || ''
}

export function defaultTeamAdvanced(raw: unknown): string {
  return raw == null ? DEFAULT_TEAM_ADVANCED_STRATEGY : String(raw)
}

/** 默认行三个输入分别直绑 OneDragon 字段，不写入 Teams JSON。 */
export function defaultTeamFieldPatch(
  field: DefaultTeamField,
  value: string
): Record<string, string> {
  if (field === 'name') return { PartyName: value }
  if (field === 'strategy') return { AutoBossStrategyName: value }
  return { DefaultAdvancedStrategy: value }
}
