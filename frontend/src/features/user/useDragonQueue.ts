import { computed, ref, watch } from 'vue'
import type { UserActions } from './userActions'
import { type Value } from '../../shared/operations'
import { saveTaskFields } from '../../shared/taskFields'
import {
  ALLOW_DUPLICATE_GROUPS,
  COMBAT_GROUPS,
  ONE_DRAGON_GROUPS,
  isBuiltinGroup,
  parseList,
  planSteps,
  stepName,
  type Entry,
  type Group,
  type Kind,
} from '../../shared/queue'
import type { Catalogs } from './useCatalogs'

/** 独立配置使用的 per-user 一条龙槽位名（后端固定）。 */
export const MAS_CONFIG_NAME = 'MAS独立配置'

type QueueRow = {
  kind?: string
  name?: string
  displayName?: string
  suffix?: string
  uid?: number
  planUid?: string
  step?: string
  enabled?: boolean
}

export type Identity = { kind: Kind; key: string }

/** 写入 `CustomGroups` 的来源类型：路径/录制为独立队列项，不污染自定义配置组表。 */
const CUSTOM_MEMBERS: Kind[] = ['custom', 'scriptgroup', 'js']

/**
 * 一条龙队列：左栏行实例、启停、增删、拖拽排序与落库。
 *
 * 队列是**唯一真相源**：`OneDragon.Queue` 保存顺序与成员（允许同名多实例，每行独立
 * uid），行启停由 `Groups`（内置）/`CustomGroups`（自定义）承载；战斗 4 项的每实例
 * 启停写执行层 `Plan` 步骤。
 */
export function useDragonQueue(editor: UserActions, catalogs: Catalogs) {
  const { panel, t, disabled, runOperation, request, reloadContext } = editor
  // 任务字段有效视图：shared 来源读托管 Shared，其余读本账号（见 shared/api.ts）
  const config = editor.values

  const editable = computed(() => config.value.info?.mode !== 'native')
  const planRaw = computed(() => String(config.value.OneDragon?.Plan ?? ''))
  const steps = computed(() => planSteps(config.value.OneDragon?.Plan))
  const groups = computed<string[]>(() => parseList<string>(config.value.OneDragon?.Groups))
  const customGroups = computed<Group[]>(() =>
    parseList<Group>(config.value.OneDragon?.CustomGroups)
  )

  let sequence = 0

  /**
   * 战斗 4 项每实例启停的本地覆盖（行 uid → 启用 + 写入时的 Plan 快照）。
   *
   * Plan 才是真相源，但宿主 `panel.values` 要等一次往返才刷新，而目录快照加载完成
   * 之类的事件会立刻触发队列重建；覆盖表保证用户刚点下的状态不会在重建期间被旧
   * Plan 顶回去。按行 uid 索引：uid 在重建间稳定，改名/排序都不会串行。
   *
   * 覆盖**只活到这次写入被权威回读确认**为止：Plan 字符串一变（保存后的回读、备份
   * 恢复、原生编辑回写…）或宿主配置修订号一变，就丢弃与当前快照不符的覆盖，绝不让
   * 一次旧点击盖过后续回读——否则恢复备份把某行从关变回开时，页面还停在旧覆盖上。
   */
  const planOverrides = ref<Map<number, { enabled: boolean; plan: string }>>(new Map())
  const setPlanOverride = (uid: number, enabled: boolean) =>
    planOverrides.value.set(uid, { enabled, plan: planRaw.value })
  const dropPlanOverride = (uid: number) => planOverrides.value.delete(uid)
  watch(planRaw, plan => {
    if (!planOverrides.value.size) return
    for (const [uid, item] of [...planOverrides.value]) {
      if (item.plan !== plan) planOverrides.value.delete(uid)
    }
  })
  watch(panel.configRevision, () => {
    // 宿主的权威回读落地：所有旧覆盖都让位
    if (planOverrides.value.size) planOverrides.value.clear()
  })

  /** 落库条目 → 行实例：沿用已持久化 uid，缺失时才按自增序号补齐。 */
  function normalize(list: QueueRow[]): Entry[] {
    const valid = list.filter(
      (row): row is QueueRow & { name: string } => Boolean(row.name && String(row.name).trim())
    )
    // 每次归一都从当前最大 uid 重新起算：重建结果只取决于输入，避免同一队列
    // 反复重建时行 uid 漂移（选择态与 Plan 步骤名都按 uid 定位）。
    sequence = Math.max(0, ...valid.map(row => Number(row.uid ?? 0)))
    return valid.map(row => {
      const name = String(row.name)
      // 内置 8 组名恒为 builtin（与后端 parse_one_dragon_queue 同口径强制归一）。
      // 其余优先按目录快照校正；快照未加载（一律 custom）时沿用落库 kind，
      // 否则首次渲染会把路径/录制行误降级成「脚本」。
      const resolved = catalogs.resolveKind(name)
      const stored: Kind =
        row.kind === 'js' ||
        row.kind === 'pathing' ||
        row.kind === 'scriptgroup' ||
        row.kind === 'keymouse'
          ? row.kind
          : 'custom'
      const kind: Kind = isBuiltinGroup(name)
        ? 'builtin'
        : resolved === 'custom'
          ? stored
          : resolved
      return {
        uid: Number(row.uid ?? ++sequence),
        kind,
        name,
        displayName: row.displayName,
        suffix: row.suffix,
        planUid: row.planUid,
        step: row.step,
        enabled: row.enabled,
      }
    })
  }

  /** 无持久化队列时的种子：8 内置（顺序即默认执行顺序）+ 已启用的自定义组。 */
  function seed(): Entry[] {
    const list: QueueRow[] = ONE_DRAGON_GROUPS.map(group => ({
      kind: 'builtin',
      name: group.value,
    }))
    if (config.value.OneDragon?.IfUseCustomGroups) {
      for (const group of customGroups.value) {
        if (catalogs.resolveKind(group.name) !== 'custom') continue
        list.push({ kind: 'custom', name: group.name, enabled: group.enabled })
      }
    }
    return normalize(list)
  }

  const rows = ref<Entry[]>([])

  /**
   * 队列水位：`Queue` 内容或目录快照变化时重建行实例。
   * 只在真实变更时重建，避免每次渲染都换成新的 uid（选择态与拖拽会失稳）。
   */
  watch(
    () => [String(config.value.OneDragon?.Queue ?? ''), catalogs.signature.value].join('\u0001'),
    () => {
      const stored = parseList<QueueRow>(config.value.OneDragon?.Queue)
      const next = stored.length ? normalize(stored) : seed()
      rows.value = next
      // 丢弃已移除行实例的覆盖，避免 uid 被后续新增行复用时串到别的实例
      if (planOverrides.value.size) {
        for (const uid of [...planOverrides.value.keys()]) {
          if (!next.some(row => row.uid === uid)) planOverrides.value.delete(uid)
        }
      }
    },
    { immediate: true }
  )

  const selectedUid = ref<number>()
  const selected = computed(() => rows.value.find(row => row.uid === selectedUid.value) ?? null)

  watch(rows, next => {
    if (selectedUid.value && !next.some(row => row.uid === selectedUid.value)) {
      selectedUid.value = undefined
    }
  })

  function builtinLabelKey(name: string): string {
    return ONE_DRAGON_GROUPS.find(group => group.value === name)?.labelKey ?? ''
  }

  const prefixLabel = (row: Entry): string => {
    if (row.kind === 'builtin') return t('bettergiGroupPrefixDefault')
    if (row.kind === 'pathing') return t('bettergiGroupKindPathing')
    if (row.kind === 'scriptgroup') return t('bettergiGroupKindScriptGroup')
    if (row.kind === 'keymouse') return t('bettergiGroupKindKeyMouse')
    return t('bettergiGroupKindCustom')
  }

  function label(row: Entry): string {
    const key = builtinLabelKey(row.name)
    const fallback = key ? t(key) : catalogs.displayName(row.kind, row.name)
    const base = row.displayName || fallback || row.name
    return row.suffix ? `${base}-${row.suffix}` : base
  }

  function enabled(row: Entry): boolean {
    if (row.kind === 'builtin') {
      if (COMBAT_GROUPS.has(row.name)) {
        // 战斗 4 项按**行实例**启停，真相在 Plan 的 step.enabled：`Queue` 不给内置行
        // 存 enabled（persist 只写非内置），所以这里必须回读 Plan，否则刷新后恒为「开」。
        // 本地覆盖只在「点下 → Plan 回读」这段窗口内生效（宿主 values 往返才刷新）。
        const overridden = planOverrides.value.get(row.uid)
        if (overridden !== undefined && overridden.plan === planRaw.value) {
          return overridden.enabled
        }
        const step = steps.value.find(item => item.name === groupName(row))
        return !step || step.enabled !== false
      }
      return groups.value.includes(row.name)
    }
    return row.enabled !== false
  }

  function inDragon(item: Identity): boolean {
    return rows.value.some(row => row.kind === item.kind && row.name === item.key)
  }

  function hasOther(row: Entry, list: Entry[] = rows.value): boolean {
    return list.some(item => item.uid !== row.uid && item.name === row.name)
  }

  /** 该行的执行层步骤名（战斗组按实例区分，其余等于基名）。 */
  function groupName(row: Entry): string {
    return stepName(row, rows.value, steps.value)
  }

  /** 队列落库：顺序/成员写 `Queue`，附带字段写同组其他键。 */
  async function persist(next: Entry[], fields: Record<string, Value> = {}) {
    const payload = next.map(row => {
      const entry: Record<string, Value> = { kind: row.kind, name: row.name, uid: row.uid }
      if (row.displayName) entry.displayName = row.displayName
      if (row.suffix) entry.suffix = row.suffix
      if (row.kind === 'builtin' && COMBAT_GROUPS.has(row.name)) {
        const bound = steps.value.find(step => step.name === stepName(row, next, steps.value))
        if (bound) entry.planUid = bound.uid
      } else if (row.step) {
        entry.step = row.step
      }
      if (row.kind !== 'builtin') entry.enabled = row.enabled !== false
      return entry
    })
    const combat = next.some(row => row.kind === 'builtin' && COMBAT_GROUPS.has(row.name))
    await saveTaskFields(editor, {
      Queue: JSON.stringify(payload),
      ...fields,
      ...(combat && config.value.OneDragon?.UseExecutionLayer !== true && { UseExecutionLayer: true }),
    })
    await reloadContext()
  }

  /**
   * 批量写 Plan 步骤启用状态：**一次请求、一次写入**。
   * 逐条调用会在中途失败时留下「部分已落库」，而界面只能整体回滚 —— 界面与磁盘就分叉了。
   */
  async function planStepsEnabled(steps: { name: string; enabled: boolean }[]) {
    if (!steps.length) return
    const query = new URLSearchParams(editor.ids())
    await request('POST', '/bettergi/one-dragon/plan/steps-enabled?' + query, steps)
  }

  async function toggle(row: Entry) {
    if (!editable.value) return
    void runOperation(async () => {
      const next = !enabled(row)
      if (row.kind === 'builtin') {
        const merged = next
          ? [...new Set([...groups.value, row.name])]
          : groups.value.filter(name => name !== row.name)
        if (COMBAT_GROUPS.has(row.name)) {
          // 先记本地覆盖再落库：Plan 回读之前宿主可能因目录/队列变化重建行实例，
          // 覆盖表保证界面停在用户刚点下的状态；落库失败则回滚到权威值。
          const previous = planOverrides.value.get(row.uid)
          setPlanOverride(row.uid, next)
          try {
            await planStepsEnabled([{ name: groupName(row), enabled: next }])
          } catch (cause) {
            if (previous === undefined) dropPlanOverride(row.uid)
            else planOverrides.value.set(row.uid, previous)
            throw cause
          }
          await persist(
            rows.value.map(item => (item.uid === row.uid ? { ...item, enabled: next } : item)),
            { Groups: merged }
          )
          // 写入已被宿主回读确认：让权威 Plan 接手
          dropPlanOverride(row.uid)
          return
        }
        await persist(rows.value, { Groups: merged })
        return
      }
      const updated = rows.value.map(item =>
        item.uid === row.uid ? { ...item, enabled: next } : item
      )
      await persist(updated, customFields(updated))
    })
  }

  /**
   * `CustomGroups` 与队列中自定义行的启用状态同步：
   * 以现有管理表为底（保留尚未入队/被移除的组），再用行实例的 enabled 覆盖。
   */
  function customFields(next: Entry[]): Record<string, Value> {
    const rowsByKind = next.filter(row => CUSTOM_MEMBERS.includes(row.kind))
    // 以现有管理表为底（保留不在队列里的组），再用行实例的启用状态覆盖/补齐
    const merged: Group[] = customGroups.value.map(group => ({ ...group }))
    for (const row of rowsByKind) {
      const found = merged.find(group => group.name === row.name)
      if (found) found.enabled = row.enabled !== false
      else merged.push({ name: row.name, enabled: row.enabled !== false })
    }
    if (!merged.length) return {}
    return { CustomGroups: JSON.stringify(merged) }
  }

  function add(item: Identity) {
    if (!editable.value) return
    if (!ALLOW_DUPLICATE_GROUPS && inDragon(item)) return
    void runOperation(async () => {
      const alias = rows.value.find(row => row.kind === item.kind && row.name === item.key)
      const row: Entry = {
        uid: Math.max(0, ...rows.value.map(entry => entry.uid)) + 1,
        kind: item.kind,
        name: item.key,
        displayName: alias?.displayName,
        enabled: true,
      }
      const next = [...rows.value, row]
      const fields: Record<string, Value> = {}
      if (item.kind === 'builtin') {
        fields.Groups = [...new Set([...groups.value, item.key])]
      } else if (item.kind === 'custom' || item.kind === 'scriptgroup') {
        fields.IfUseCustomGroups = true
      }
      Object.assign(fields, customFields(next))
      if (item.kind === 'custom' || item.kind === 'scriptgroup') {
        const merged = [...customGroups.value.filter(group => group.name !== item.key)]
        merged.push({ name: item.key, enabled: true })
        fields.CustomGroups = JSON.stringify(merged)
      }
      await persist(next, fields)
      selectedUid.value = row.uid
    })
  }

  /** 复制相同：同一配置组追加一个独立实例（不复制真实配置组内容）。 */
  function duplicate(row: Entry, suffix?: string) {
    if (!editable.value) return
    void runOperation(async () => {
      const copy: Entry = {
        ...row,
        uid: Math.max(0, ...rows.value.map(entry => entry.uid)) + 1,
        suffix: suffix ?? row.suffix,
        planUid: undefined,
        step: undefined,
      }
      const next = [...rows.value, copy]
      await persist(next, customFields(next))
      selectedUid.value = copy.uid
    })
  }

  function remove(row: Entry) {
    if (!editable.value) return
    void runOperation(async () => {
      const next = rows.value.filter(item => item.uid !== row.uid)
      const fields: Record<string, Value> = {}
      if (!hasOther(row)) {
        if (row.kind === 'builtin') {
          fields.Groups = groups.value.filter(name => name !== row.name)
        } else if (CUSTOM_MEMBERS.includes(row.kind)) {
          fields.CustomGroups = JSON.stringify(
            customGroups.value.filter(group => group.name !== row.name)
          )
        }
      }
      await persist(next, fields)
      if (selectedUid.value === row.uid) selectedUid.value = undefined
    })
  }

  /**
   * 批量启停：语义与逐行 `toggle` 完全一致（内置写 `Groups`、战斗 4 项写 Plan 步骤、
   * 其余写行实例 `enabled`），但**合成一次落库**——逐行调用会各自快照 `rows.value`
   * 后并发提交，后写覆盖先写，批量取消会互相吞掉。
   */
  function setEnabled(targets: Entry[], next: boolean) {
    if (!editable.value) return
    void runOperation(async () => {
      const uids = new Set(
        targets.filter(row => enabled(row) !== next).map(row => row.uid)
      )
      if (!uids.size) return
      const merged = new Set(groups.value)
      const steps: { uid: number; name: string }[] = []
      for (const row of rows.value) {
        if (!uids.has(row.uid) || row.kind !== 'builtin') continue
        if (next) merged.add(row.name)
        else merged.delete(row.name)
        if (COMBAT_GROUPS.has(row.name)) steps.push({ uid: row.uid, name: groupName(row) })
      }
      // 战斗 4 项：先记本地覆盖再写 Plan 步骤，任一失败整体回滚
      const previous = new Map<number, { enabled: boolean; plan: string } | undefined>()
      for (const step of steps) {
        previous.set(step.uid, planOverrides.value.get(step.uid))
        setPlanOverride(step.uid, next)
      }
      try {
        await planStepsEnabled(steps.map(step => ({ name: step.name, enabled: next })))
      } catch (cause) {
        for (const [uid, item] of previous) {
          if (item === undefined) dropPlanOverride(uid)
          else planOverrides.value.set(uid, item)
        }
        throw cause
      }
      const updated = rows.value.map(item =>
        uids.has(item.uid) ? { ...item, enabled: next } : item
      )
      await persist(updated, { Groups: [...merged], ...customFields(updated) })
      // 写入已被宿主回读确认：让权威 Plan 接手
      for (const step of steps) dropPlanOverride(step.uid)
    })
  }

  /** 批量移除：与逐行 `remove` 同口径，只是合成一次写入。 */
  function removeMany(targets: Entry[]) {
    if (!editable.value || !targets.length) return
    void runOperation(async () => {
      const gone = new Set(targets.map(row => row.uid))
      const next = rows.value.filter(row => !gone.has(row.uid))
      const groupsGone = new Set<string>()
      const customGone = new Set<string>()
      for (const row of targets) {
        if (hasOther(row, next)) continue
        if (row.kind === 'builtin') groupsGone.add(row.name)
        else if (CUSTOM_MEMBERS.includes(row.kind)) customGone.add(row.name)
      }
      const fields: Record<string, Value> = {}
      if (groupsGone.size) {
        fields.Groups = groups.value.filter(name => !groupsGone.has(name))
      }
      if (customGone.size) {
        fields.CustomGroups = JSON.stringify(
          customGroups.value.filter(group => !customGone.has(group.name))
        )
      }
      await persist(next, fields)
      if (selectedUid.value != null && gone.has(selectedUid.value)) {
        selectedUid.value = undefined
      }
    })
  }

  function clear() {
    if (!editable.value) return
    void runOperation(async () => {
      await persist([], { Groups: [], CustomGroups: '[]' })
      selectedUid.value = undefined
    })
  }

  function reorder(next: Entry[]) {
    if (!editable.value || disabled.value) return
    rows.value = next
    void runOperation(() => persist(next))
  }

  function rename(row: Entry, names: { displayName: string; suffix: string }) {
    const displayName = names.displayName.trim()
    const suffix = names.suffix.trim()
    if ((row.displayName ?? '') === displayName && (row.suffix ?? '') === suffix) return
    void runOperation(() =>
      persist(rows.value.map(item => item.uid === row.uid ? { ...item, displayName, suffix } : item))
    )
  }

  return {
    editable,
    rows,
    selected,
    selectedUid,
    steps,
    groups,
    customGroups,
    label,
    prefixLabel,
    enabled,
    inDragon,
    groupName,
    toggle,
    setEnabled,
    add,
    duplicate,
    remove,
    removeMany,
    clear,
    reorder,
    rename,
    persist,
    customFields,
  }
}

export type DragonQueue = ReturnType<typeof useDragonQueue>
