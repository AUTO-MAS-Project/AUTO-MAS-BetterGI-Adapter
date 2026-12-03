import type { Value } from './operations'

/**
 * 一条龙内置 8 组（顺序即 MAS 默认执行顺序）。
 * value 参与后端判定，保持中文原样；labelKey 走 `panel.editor.*` 词表。
 */
export const ONE_DRAGON_GROUPS: { value: string; labelKey: string }[] = [
  { value: '领取邮件', labelKey: 'bettergiGroupMail' },
  { value: '领取尘歌壶奖励', labelKey: 'bettergiGroupTeapot' },
  { value: '合成树脂', labelKey: 'bettergiGroupResin' },
  { value: '自动幽境危战', labelKey: 'bettergiGroupStygian' },
  { value: '自动地脉花', labelKey: 'bettergiGroupLeyLine' },
  { value: '自动首领讨伐', labelKey: 'bettergiGroupBoss' },
  { value: '自动秘境', labelKey: 'bettergiGroupDomain' },
  { value: '领取每日奖励', labelKey: 'bettergiGroupDailyReward' },
]

export const BUILTIN_NAMES = ONE_DRAGON_GROUPS.map(item => item.value)

/** 战斗 4 项：支持同组多实例，启停与设置走执行层 Plan。 */
export const COMBAT_GROUPS = new Set(['自动秘境', '自动地脉花', '自动首领讨伐', '自动幽境危战'])

export const isBuiltinGroup = (name: string): boolean => BUILTIN_NAMES.includes(name)

/** 允许同一配置组重复入队：每行为独立实例（uid 标识）。 */
export const ALLOW_DUPLICATE_GROUPS = true

export type Kind = 'builtin' | 'custom' | 'js' | 'pathing' | 'scriptgroup' | 'keymouse'

/** 一条龙队列行实例。 */
export type Entry = {
  uid: number
  kind: Kind
  name: string
  displayName?: string
  suffix?: string
  planUid?: string
  step?: string
  enabled?: boolean
}

export type Group = { name: string; enabled: boolean }
export type Step = { name: string; uid: string; enabled: boolean }

export function parseList<T>(raw: Value | undefined): T[] {
  const data: unknown = typeof raw === 'string' && raw ? JSON.parse(raw) : raw
  return Array.isArray(data) ? (data as T[]) : []
}

export function planSteps(raw: Value | undefined): Step[] {
  const data: unknown = typeof raw === 'string' ? (raw ? JSON.parse(raw) : null) : raw
  const steps = Array.isArray(data) ? data : (data as { steps?: unknown } | null)?.steps
  return Array.isArray(steps) ? (steps as Step[]) : []
}

/**
 * 某队列实例在执行层 Plan 中的步骤名。
 * 优先沿用已绑定的 planUid（旧 Plan 中已存在的步骤），其次行内 step，最后按 uid：
 * uid 最小者沿用基名，其余为 `基名-{uid}`。「后名」不参与，改名不丢每实例设置。
 */
export function stepName(row: Entry, rows: Entry[], steps: Step[]): string {
  const bound = steps.find(step => step.uid === row.planUid)
  if (bound) return bound.name
  if (row.step) return row.step
  const uids = rows
    .filter(item => item.kind === row.kind && item.name === row.name)
    .map(item => item.uid)
  const first = uids.length ? Math.min(...uids) : row.uid
  return row.uid === first ? row.name : `${row.name}-${row.uid}`
}

export function move<T>(items: T[], from: number, to: number): T[] {
  const next = items.slice()
  next.splice(to, 0, ...next.splice(from, 1))
  return next
}

/** 前缀 tag 配色：默认=灰、脚本/JS=蓝、路径=绿、配置组=橙、录制=绯红。 */
export function kindTagClass(kind: Kind): string {
  if (kind === 'pathing') return 'gi-kind-tag-pathing'
  if (kind === 'scriptgroup') return 'gi-kind-tag-scriptgroup'
  if (kind === 'keymouse') return 'gi-kind-tag-keymouse'
  if (kind === 'custom' || kind === 'js') return 'gi-kind-tag-custom'
  return 'gi-kind-tag-default'
}

/** 地图追踪相对路径（不含 .json）→ 展示文件名（取路径最后一段）。 */
export function pathingDisplayName(rel: string): string {
  const segment = String(rel || '')
    .split('/')
    .filter(Boolean)
    .pop()
  return segment || String(rel || '')
}
