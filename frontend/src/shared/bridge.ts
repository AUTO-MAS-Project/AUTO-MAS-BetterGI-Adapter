import { computed, onScopeDispose, ref, shallowRef } from 'vue'
import {
  type PluginPanelChange,
  type PluginPanelConfig,
  type PluginPanelContext,
  type PluginPanelRequestResult,
  type PluginPanelTarget,
  type PluginPanelValue,
} from '@auto-mas/host'

export type Value =
  | PluginPanelValue
  | Value[]
  | { [key: string]: Value }
export type Config = Record<string, Record<string, Value>>
export type Change = { group: string; field: string; value: Value }
export type Target = PluginPanelTarget
export type EditorContext = {
  base: 'native' | 'shared' | 'independent'
  rootConfigured: boolean
  gamePath: string
  plan: string
}
type Reply<T> = PluginPanelRequestResult<T>

export type HostPluginPanelContext = PluginPanelContext

export class RequestError extends Error {
  constructor(
    public code: number,
    message: string
  ) {
    super(message)
  }
}

export function usePanel(host: HostPluginPanelContext) {
  const optimistic = shallowRef<Config>({})
  const context = shallowRef<EditorContext>()
  const error = ref('')
  const saving = ref(false)
  const revision = ref(0)

  const localeCode = computed(() => host.locale.value)
  const target = computed(() => host.target)
  const disabled = computed(() => host.locked.value || host.busy.value || saving.value)
  const config = computed<Config>(() => {
    const base: PluginPanelConfig = host.values.value ?? {}
    const overrides = optimistic.value
    const keys = Object.keys(overrides)
    if (!keys.length) return base
    const merged: Config = { ...base }
    for (const group of keys) {
      merged[group] = { ...merged[group], ...overrides[group] }
    }
    return merged
  })

  let contextVersion = 0

  function t(key: string, params: Record<string, string | number> = {}) {
    void localeCode.value
    const hasParams = Object.keys(params).length > 0
    for (const full of [`panel.editor.${key}`, `panel.editor.setting.${key}`]) {
      const translated = host.t(full, hasParams ? params : undefined)
      if (translated && translated !== full) return translated
    }
    return key
  }

  function report(cause: unknown) {
    const message = cause instanceof Error ? cause.message : String(cause)
    error.value = message
    host.notify('error', message)
  }

  async function request<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
    const { ok, status, data } = (await host.request(method, path, body)) as Reply<T>
    if (!ok || (data?.code !== undefined && data.code !== 200)) {
      throw new RequestError(
        data?.code ?? status,
        data?.message || data?.detail || `HTTP ${status}`
      )
    }
    return data
  }

  function ids() {
    return { scriptId: host.target.scriptId!, userId: host.target.userId! }
  }

  function editorPath(suffix = '') {
    const { scriptId, userId } = ids()
    return `/editor/user/${scriptId}/${userId}${suffix}`
  }

  function get<T>(path: string, query: Record<string, string> = {}) {
    return request<T>('GET', `/bettergi/${path}?${new URLSearchParams({ ...ids(), ...query })}`)
  }

  function post<T>(path: string, fields: object) {
    return request<T>('POST', `/bettergi/${path}`, { ...ids(), ...fields })
  }

  async function reloadContext() {
    const version = ++contextVersion
    const result = await request<EditorContext>('GET', editorPath())
    if (version === contextVersion) context.value = result
  }

  const offReload = host.onConfigReloaded(() => {
    optimistic.value = {}
    revision.value++
    void reloadContext().catch(report)
  })
  onScopeDispose(offReload)

  let pending: Promise<void> = Promise.resolve()

  /**
   * 保存串行化：以 promise 链取代布尔互斥。布尔守卫会在「上一次保存尚未返回」时
   * 丢弃紧随其后的保存（连续勾选/删除即可触发），造成前后端状态失步。
   */
  function run(operation: () => Promise<void>): Promise<void> {
    pending = pending.then(async () => {
      error.value = ''
      saving.value = true
      try {
        await operation()
      } catch (cause) {
        report(cause)
      } finally {
        saving.value = false
      }
    })
    return pending
  }

  async function save(group: string, fields: Record<string, Value>) {
    const changes: Change[] = Object.entries(fields).map(([field, value]) => ({
      group,
      field,
      value,
    }))
    const result = await host.saveConfig(changes as PluginPanelChange[], 'commit')
    if (!result.ok) throw new Error(result.message || '保存失败')
    optimistic.value = {
      ...optimistic.value,
      [group]: { ...optimistic.value[group], ...fields },
    }
  }

  return {
    host,
    config,
    context,
    locale: localeCode,
    target,
    revision,
    disabled,
    saving,
    error,
    t,
    report,
    request,
    editorPath,
    ids,
    get,
    post,
    reloadContext,
    run,
    save,
    confirm: host.confirm,
    pickPath: host.pickPath,
    notify: host.notify,
  }
}

export type Editor = ReturnType<typeof usePanel>
export type Option = { label: string; value: string }
export type Domain = { name: string; region: string; category: string; rewards: string[] }
