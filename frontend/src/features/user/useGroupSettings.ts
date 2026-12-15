import { computed, onScopeDispose, ref } from 'vue'
import type { Value } from '../../shared/operations'
import type { DragonSettingField, DragonSettingSection } from '../../shared/groupSettingsSchema'
import type { UserActions } from './userActions'
import { MAS_CONFIG_NAME } from './useDragonQueue'

/**
 * 内置组设置的三份数据来源：
 * - `dragon`：一条龙 per-user 副本（绝大多数字段）；
 * - `globalDomain` / `globalStygian`：BGI 全局 `config.json` 的秘境 / 幽境段。
 */
export type GroupSettingsSource = 'dragon' | 'globalDomain' | 'globalStygian'

export const GROUP_SETTINGS_ENDPOINTS: Record<GroupSettingsSource, string> = {
  dragon: 'one-dragon/settings',
  globalDomain: 'global-domain/settings',
  globalStygian: 'global-stygian/settings',
}


/** 字段改动到落库的静默窗口（与 v5.10.0-beta.1 的 400ms 同口径）。 */
const AUTOSAVE_MS = 400

type Settings = Record<string, Value>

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

  let readVersion = 0
  let editVersion = 0
  let timer: ReturnType<typeof setTimeout> | undefined
  let chain: Promise<boolean> = Promise.resolve(true)
  /**
   * 排下这次防抖时该行实例的步骤名。
   * 步骤名依赖「同组行里 uid 最小者」——删掉首实例会让另一个实例继承基名，
   * 同一个面板可能因此看到不同的 `instance`；落库必须写回编辑时的那个键。
   */
  let pendingInstance: string | undefined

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
    readVersion++
    store.value = {}
    dirty.value = {}
    loadError.value = ''
    loading.value = false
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
        if (!dirty.value[source]) merged[source] = value
      }
      store.value = merged
    } catch (cause) {
      if (version === readVersion) loadError.value = String(cause)
    } finally {
      if (version === readVersion) loading.value = false
    }
  }

  function schedule() {
    pendingInstance = options.instance()
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      timer = undefined
      void save(pendingInstance)
    }, AUTOSAVE_MS)
  }

  /** 草稿写入 + 标记脏 + 排一次防抖落库。 */
  function update(field: DragonSettingField, value: Value, related: Settings = {}) {
    const source = field.source ?? 'dragon'
    store.value = {
      ...store.value,
      [source]: { ...store.value[source], [field.key]: value, ...related },
    }
    dirty.value = { ...dirty.value, [source]: true }
    editVersion++
    schedule()
  }

  /** 只提交脏来源；成功后按「引用是否变过」决定清不清脏标记。 */
  function save(instance = pendingInstance ?? options.instance()): Promise<boolean> {
    const pending = dirtySources()
    if (!pending.length) return chain
    const batch = pending.map(source => ({
      source,
      instance,
      snapshot: store.value[source] ?? {},
    }))
    chain = chain
      .then(async () => {
        await Promise.all(
          batch.map(item =>
            post(GROUP_SETTINGS_ENDPOINTS[item.source], {
              configName,
              groupName: item.instance,
              settings: item.snapshot,
            })
          )
        )
        const next = { ...dirty.value }
        for (const item of batch) {
          // 提交期间又被改过（引用变了）就保留脏标记，等下一轮再提交
          if (store.value[item.source] === item.snapshot) next[item.source] = false
        }
        dirty.value = next
        return true
      })
      .catch(cause => {
        report(cause)
        return false
      })
    return chain
  }

  /**
   * 冲刷未决改动：清掉防抖定时器后立即落库。
   * `allDirty=true` 时会一直提交到不再脏（失败即停，避免死循环）——
   * 用于切组 / 离开页面这类"必须把编辑落下去"的时机。
   */
  async function flushPending(allDirty = false): Promise<boolean> {
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
    // 没有未决改动就是成功：不能把上一轮失败的 chain 当成这次 flush 的结果
    // （否则切组会被误判为保存失败、白白退回原组）。
    if (!dirtySources().length) return true
    if (!allDirty) return save()
    let ok = true
    while (dirtySources().length) {
      ok = await save()
      if (!ok) break
    }
    return ok
  }

  /**
   * 用户在离页确认里明确选择「放弃未保存的更改并离开」。
   *
   * 只停掉尚未触发的防抖与卸载补交；草稿留在内存里，页面卸载时随之消失。
   * 如果宿主之后因别的脏草稿取消了导航，页面仍在、草稿仍可重试，不会被静默清掉。
   */
  function discardPending() {
    if (timer) {
      clearTimeout(timer)
      timer = undefined
    }
    pendingInstance = undefined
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
  }
}

export type GroupSettingsApi = ReturnType<typeof useGroupSettings>
