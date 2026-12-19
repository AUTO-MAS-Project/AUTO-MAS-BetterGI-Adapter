export type TeamSceneKind = 'domain' | 'leyline' | 'boss'

export type TeamSceneTone =
  | 'blue'
  | 'green'
  | 'orange'
  | 'red'
  | 'purple'
  | 'gold'
  | 'neutral'

export type TeamSceneDomain = { name: string; category: string }

/**
 * 队伍表格「匹配场景」标签配色。
 *
 * 秘境用 BGI domain-catalog 的 category：
 * MasteryDomain=角色养成材料（蓝）、ForgeryDomain=武器养成材料（绿）、BlessDomain=圣遗物（橙）。
 */
export function teamSceneTone(
  kind: TeamSceneKind,
  condition: Record<string, string>,
  domains: TeamSceneDomain[]
): TeamSceneTone {
  if (kind === 'boss') return 'red'
  if (kind === 'leyline') {
    if (condition.type?.includes('启示之花')) return 'purple'
    if (condition.type?.includes('藏金之花')) return 'gold'
    return 'neutral'
  }
  const category = domains.find(item => item.name === condition.domain)?.category
  if (category === 'MasteryDomain') return 'blue'
  if (category === 'ForgeryDomain') return 'green'
  if (category === 'BlessDomain') return 'orange'
  return 'neutral'
}
