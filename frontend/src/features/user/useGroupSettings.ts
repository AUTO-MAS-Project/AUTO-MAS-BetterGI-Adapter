import { computed, onScopeDispose, ref } from 'vue'
import type { Value } from '../../shared/operations'
import type { DragonSettingField, DragonSettingSection } from '../../shared/groupSettingsSchema'
import type { UserActions } from './userActions'
import { MAS_CONFIG_NAME } from './useDragonQueue'

/**
 * 内置组设置的四份数据来源：
 * - `dragon`：一条龙 per-user 副本（绝大多数字段）；
 * - `globalDomain` / `globalStygian`：BGI 全局 `config.json` 的秘境 / 幽境段。
 * - `autoFight`：四个内置战斗专项共享的适配层 AutoFight 高级默认值。
 */
export type GroupSettingsSource =
  | 'dragon'
  | 'globalDomain'
  | 'globalStygian'
  | 'autoFight'

export const GROUP_SETTINGS_ENDPOINTS: Record<GroupSettingsSource, string> = {
  dragon: 'one-dragon/settings',
  globalDomain: 'global-domain/settings',
  globalStygian: 'global-stygian/settings',
  autoFight: 'autofight/defaults',
}


/** 字段改动到落库的静默窗口（与 v5.10.0-beta.1 的 400ms 同口径）。 */
const AUTOSAVE_MS = 400

type Settings = Record<string, Value>

/** 一批保存的按来源结果：成功来源已清脏，失败来源保留脏标记与草稿。 */
export type GroupSettingsBatchResult = {
  ok: boolean
  saved: GroupSettingsSource[]
  failed: GroupSettingsSource[]
}

export type GroupSettingsOptions = {
  /** 内置组基名（决定渲染哪套字段） */
  group: () => string
  /** 该行实例的执行层步骤名（读写键，首实例=基名，其余=基名-uid） */
  instance: () => string
  /** 当前组的分区定义（用来推导需要请求哪些来源） */
  sections: () => DragonSettingSection[]
  /** 一条龙配置名，默认独立配置槽位 */
  configName?: string
}

/**
 * 内置组设置的状态机：草稿 → 防抖落库 → 脏检查 → 串行提交。
 *
 * 与「逐字段即时 POST」的差别有三点，都是可感知的：
 * 1. 连续改动（开关连点、输入框回车）只发一次请求；
 * 2. 只提交脏来源，切组/离开时 `flushPending()` 把未决改动落库，不丢编辑；
 * 3. 提交走 promise 链串行，读回结果按 `readVersion`/`editVersion` 校验，
 *    不会用服务端旧值覆盖正在编辑的草稿。
 */
export function useGroupSettings(editor: UserActions, options: GroupSettingsOptions) {
  const { get, post, report } = editor
  const configName = options.configName ?? MAS_CONFIG_NAME

  const store = ref<Partial<Record<GroupSettingsSource, Settings>>>({})
  const loading = ref(false)
  const loadError = ref('')
  const dirty = ref<Partial<Record<GroupSettingsSource, boolean>>>({})
  /**
   * 正在尝试离页：冻结新编辑、不再排防抖、也不再自动发新的写入。
   * 期间用户要么在落库等待里，要么在离页确认弹窗里——不能一边等结果一边接新改动。
   */
  const leaving = ref(false)

  let readVersion = 0
  /** 每次「放弃未保存的更改」自增：已排进链但还没发出的写入据此失效。 */
  let epoch = 0
  let editVersion = 0
  let timer: ReturnType<typeof setTimeout> | undefined
  let chain: Promise<GroupSettingsBatchResult> = Promise.resolve({
    ok: true,
    saved: [],
    failed: [],
  })
  /**
   * 排下这次防抖时该行实例的步骤名。
   * 步骤名依赖「同组行里 uid 最小者」——删掉首实例会让另一个实例继承基名，
   * 同一个面板可能因此看到不同的 `instance`；落库必须写回编辑时的那个键。
   */
  let pendingInstance: string | undefined
  /**
   * 各来源最后一次「确定已保存」的值（读回或成功提交的快照）。
   * 用户选择放弃草稿时用它把展示值退回去：否则被放弃的 A 还留在内存里，宿主若随后
   * 取消离页、用户再改同一来源的 B，整份来源设置会把 A 一起写回去（「放弃」复活）。
   */
  let committed: Partial<Record<GroupSettingsSource, Settings>> = {}
  /**
   * 失败来源的缓存不可信：单个请求不是事务（例如一条龙先提交 Plan 再写外部副本），
   * 失败时后端可能已经部分生效。下一次要写这一来源的整份设置前必须先按权威接口回读，
   * 以新快照为底只叠加用户明确改过的键；读不回来就不发这笔写入。
   */
  const stale = new Set<GroupSettingsSource>()
  /**
   * 自上次读回/成功提交/放弃以来用户明确改过的键 → 编辑时的版本号。
   * 对账后只把这些键叠在新快照上；保存回执只清掉「本次请求实际提交到」的版本，
   * 提交期间新来的编辑（版本更大）必须留着，否则失败重试的对账会丢掉它们。
   */
  let editedKeys: Partial<Record<GroupSettingsSource, Map<string, number>>> = {}

  /** 当前组需要的来源，按字段的 `source` 推导，避免无谓请求。 */
  const sources = computed<GroupSettingsSource[]>(() => [
    ...new Set<GroupSettingsSource>([
      'dragon',
      ...options.sections().flatMap(section =>
        section.fields.map(field => field.source ?? 'dragon')
      ),
    ]),
  ])

  /**
   * 脏来源按「确实被改过」算，不再与当前组的 `sources` 求交。
   * 切行后 `sections()` 已指向新组，若这里再按新组过滤，上一组独有的脏来源会被静默丢弃。
   */
  const dirtySources = (): GroupSettingsSource[] =>
    (Object.keys(dirty.value) as GroupSettingsSource[]).filter(source => dirty.value[source])

  const hasDirty = computed(() => dirtySources().length > 0)

  /**
   * 切行时清掉展示数据与脏标记，避免新行标题下短暂显示上一行的值。
   *
   * 只在**保存成功之后**调用：调用方（切行/离页）必须先确认 `flushPending()` 为真，
   * 否则这里会把用户的草稿连同脏标记一起丢掉——下一次读回还会因为脏标记跳过该来源，
   * 结果是界面显示服务端值、磁盘上却没有这次修改。
   */
  function reset() {
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
    pendingInstance = undefined
    committed = {}
    stale.clear()
    editedKeys = {}
    readVersion++
    store.value = {}
    dirty.value = {}
    loadError.value = ''
    loading.value = false
  }

  /** 回读单个来源的权威设置（一条龙接口本身已按 Plan 合并回读）。失败返回 null。 */
  async function fetchSource(
    source: GroupSettingsSource,
    instance: string
  ): Promise<Settings | null> {
    try {
      const result = await get<{ data: Settings }>(GROUP_SETTINGS_ENDPOINTS[source], {
        configName,
        groupName: instance,
      })
      return result.data ?? {}
    } catch (cause) {
      report(cause)
      return null
    }
  }

  /** 读取当前组的设置；读取期间用户改过或换了实例就丢弃结果。 */
  async function read() {
    const wanted = sources.value
    if (!wanted.length) return
    const version = ++readVersion
    const edits = editVersion
    const instance = options.instance()
    loading.value = true
    loadError.value = ''
    try {
      const loaded = await Promise.all(
        wanted.map(async source => {
          const result = await get<{ data: Settings }>(GROUP_SETTINGS_ENDPOINTS[source], {
            configName,
            groupName: instance,
          })
          return [source, result.data ?? {}] as const
        })
      )
      if (version !== readVersion || edits !== editVersion || instance !== options.instance()) {
        return
      }
      const merged = { ...store.value }
      // 脏来源保持草稿：服务端值可能落后于用户正在编辑的内容
      for (const [source, value] of loaded) {
        committed[source] = value
        stale.delete(source)
        if (!dirty.value[source]) {
          merged[source] = value
          editedKeys[source]?.clear()
        }
      }
      store.value = merged
    } catch (cause) {
      if (version === readVersion) loadError.value = String(cause)
    } finally {
      if (version === readVersion) loading.value = false
    }
  }

  function schedule() {
    if (leaving.value) return
    pendingInstance = options.instance()
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      timer = undefined
      void save(pendingInstance)
    }, AUTOSAVE_MS)
  }

  /** 开始尝试离页：冻结新编辑与所有自动写入（防抖定时器一并停掉）。 */
  function beginLeave() {
    leaving.value = true
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
  }

  /** 离页被取消（用户选留下重试 / 守卫超时）：恢复编辑与自动保存。 */
  function endLeave() {
    leaving.value = false
  }

  /** 草稿写入 + 标记脏 + 排一次防抖落库。离页尝试期间不接受新编辑。 */
  function update(field: DragonSettingField, value: Value, related: Settings = {}) {
    if (leaving.value) return
    const source = field.source ?? 'dragon'
    store.value = {
      ...store.value,
      [source]: { ...store.value[source], [field.key]: value, ...related },
    }
    dirty.value = { ...dirty.value, [source]: true }
    editVersion++
    const keys = editedKeys[source] ?? (editedKeys[source] = new Map<string, number>())
    keys.set(field.key, editVersion)
    for (const key of Object.keys(related)) keys.set(key, editVersion)
    schedule()
  }

  /**
   * 只提交脏来源，**按来源**等待各自结算后再清脏。
   *
   * 一批里多个来源（一条龙 + 全局秘境/幽境）是并发发出的：用 `Promise.all` 会让第一笔
   * 失败就提前 reject，而另一笔仍在途——调用方此时以为「这批失败了」，用户点「放弃」
   * 也挡不住那笔随后落库。这里一律 `allSettled`，等这一批全部有结果：成功的按引用
   * 是否变过清脏，失败的留着脏标记与草稿并上报。
   *
   * 队列里只记「要保存哪些来源」的意图，**快照在出队时现取**：入队到出队之间可能已有
   * 对账回读/更早的批次确认落库，若入队时就定格整份旧快照，后面那笔会把已放弃或已修正
   * 的字段再写回去。出队时若无脏来源则直接跳过。
   */
  function save(
    instance = pendingInstance ?? options.instance()
  ): Promise<GroupSettingsBatchResult> {
    if (!dirtySources().length) return Promise.resolve({ ok: true, saved: [], failed: [] })
    const writeEpoch = epoch
    chain = chain
      .then(async (): Promise<GroupSettingsBatchResult> => {
        // 用户已经选了「放弃」：这笔还没发出去就作废（已发出的等它结算完）
        if (writeEpoch !== epoch) return { ok: true, saved: [], failed: [] }
        const pending = dirtySources()
        if (!pending.length) return { ok: true, saved: [], failed: [] }
        const batch = pending.map(source => ({
          source,
          instance,
          snapshot: store.value[source] ?? {},
        }))
        // 每个来源「本次请求实际提交到的编辑版本」：回执只确认 <= 它的编辑记录，
        // 提交期间新来的编辑（版本更大）必须留着，失败重试对账时才能叠加回去。
        const sentVersions: Partial<Record<GroupSettingsSource, number>> = {}
        for (const item of batch) sentVersions[item.source] = editVersion
        const failed: GroupSettingsSource[] = []
        // 失败来源先对账：回读权威设置，以新快照为底只叠加本次明确改过的键；
        // 读不回来就不发这一来源的整份写入，其他来源照常发。
        await Promise.all(
          batch
            .filter(item => stale.has(item.source))
            .map(async item => {
              const fresh = await fetchSource(item.source, item.instance)
              if (fresh === null) {
                failed.push(item.source)
                return
              }
              const keys = editedKeys[item.source]
              const current = store.value[item.source] ?? {}
              const rebased: Settings = { ...fresh }
              if (keys) {
                for (const key of keys.keys()) {
                  if (key in current) rebased[key] = current[key]
                }
              }
              store.value = { ...store.value, [item.source]: rebased }
              committed[item.source] = fresh
              item.snapshot = rebased
              sentVersions[item.source] = editVersion
            })
        )
        const sendable = batch.filter(item => !failed.includes(item.source))
        const settled = sendable.length
          ? await Promise.allSettled(
              sendable.map(item =>
                post(GROUP_SETTINGS_ENDPOINTS[item.source], {
                  configName,
                  groupName: item.instance,
                  settings: item.snapshot,
                })
              )
            )
          : []
        const next = { ...dirty.value }
        const saved: GroupSettingsSource[] = []
        settled.forEach((outcome, index) => {
          const item = sendable[index]
          if (outcome.status === 'fulfilled') {
            saved.push(item.source)
            // 这一份已经确认落库：记成下一次「放弃」要退回的目标
            committed[item.source] = item.snapshot
            stale.delete(item.source)
            // 只确认本次请求覆盖到的编辑版本；提交期间的新编辑继续留着。
            // 是否还脏只看是否仍有更新的编辑版本，不用对象引用比较：store 里存的是
            // 响应式代理、快照是普通对象，二者永远不相等，会造成成功后仍多写一次。
            const keys = editedKeys[item.source]
            if (keys) {
              const sent = sentVersions[item.source] ?? 0
              for (const [key, version] of [...keys]) {
                if (version <= sent) keys.delete(key)
              }
            }
            if (!keys || keys.size === 0) next[item.source] = false
          } else {
            failed.push(item.source)
            stale.add(item.source)
            report(outcome.reason)
          }
        })
        dirty.value = next
        return { ok: failed.length === 0, saved, failed }
      })
      .catch(cause => {
        report(cause)
        return { ok: false, saved: [], failed: [] }
      })
    return chain
  }

  /**
   * 冲刷未决改动：清掉防抖定时器后立即落库，返回按来源的结果。
   * `allDirty=true` 时会一直提交到不再脏（失败即停，避免死循环）——
   * 用于切组 / 离开页面这类"必须把编辑落下去"的时机。
   */
  async function flushPending(allDirty = false): Promise<GroupSettingsBatchResult> {
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
    // 先把链上已在途的写入等结算，再按当前脏标记继续（否则同一个快照可能被再发一遍）。
    const saved = new Set<GroupSettingsSource>()
    let result: GroupSettingsBatchResult = await chain
    for (const source of result.saved) saved.add(source)
    // 没有未决改动就是成功：不能把上一轮失败的 chain 当成这次 flush 的结果
    // （否则切组会被误判为保存失败、白白退回原组）。
    if (!dirtySources().length) {
      return { ok: true, saved: [...saved], failed: [] }
    }
    if (!allDirty) {
      result = await save()
      for (const source of result.saved) saved.add(source)
      return { ...result, saved: [...saved] }
    }
    while (dirtySources().length) {
      result = await save()
      for (const source of result.saved) saved.add(source)
      if (!result.ok) break
    }
    return { ...result, saved: [...saved] }
  }

  /**
   * 用户在离页确认里明确选择「放弃未保存的更改并离开」。
   *
   * 停掉防抖、作废已排队但尚未发出的写入（epoch），并清掉脏标记——此时链上在途的写入
   * 已在确认前全部结算过，之后不会再有这一笔草稿落库。草稿值留在内存里，页面卸载即消失。
   */
  function discardPending() {
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
    pendingInstance = undefined
    epoch++
    // 展示值退回到最后一次确定已保存的状态：被放弃的修改不能留在内存里，
    // 否则宿主随后取消离页、用户再改同一来源的另一项时，整份来源设置会把它一起写回。
    // 但失败来源的缓存可能落后于后端实际状态（请求不是事务），不回滚它，
    // 只标成 stale，等下一次要写这一来源时先对账（读回新快照再叠加明确编辑）。
    const reverted = { ...store.value }
    for (const source of dirtySources()) {
      if (stale.has(source)) continue
      if (committed[source] === undefined) delete reverted[source]
      else reverted[source] = { ...committed[source] }
    }
    store.value = reverted
    dirty.value = {}
    editedKeys = {}
  }

  onScopeDispose(() => {
    readVersion++
    // 状态挂在页面级时这里是整页卸载；面板级使用时是切行销毁。
    // 两种情况都把未决改动发出去，避免丢编辑。
    if (timer) {
      clearTimeout(timer)
      timer = undefined
      void save()
    }
  })

  return {
    store,
    loading,
    loadError,
    dirty,
    hasDirty,
    sources,
    read,
    reset,
    update,
    save,
    flushPending,
    discardPending,
    leaving,
    beginLeave,
    endLeave,
  }
}

export type GroupSettingsApi = ReturnType<typeof useGroupSettings>
