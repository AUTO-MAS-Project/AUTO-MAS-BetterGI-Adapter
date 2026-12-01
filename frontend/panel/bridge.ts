import { computed, onScopeDispose, ref, shallowRef, type ComputedRef } from 'vue'
import locale from '../../src/bettergi_adapter/i18n/zh-CN.json'

export type Value = string | boolean | number | null | Value[] | { [key: string]: Value }
export type Config = Record<string, Record<string, Value>>
export type Change = { group: string; field: string; value: Value }
export type Target = {
  kind: 'script' | 'setup' | 'user' | 'plan' | 'settings' | 'notification' | 'tools'
  scriptId: string | null
  userId: string | null
  planId: string | null
  configUid: string
}
export type EditorContext = {
  base: 'native' | 'shared' | 'independent'
  rootConfigured: boolean
  gamePath: string
  plan: string
}
type Reply<T> = {
  ok: boolean
  status: number
  data: T & { code?: number; message?: string; detail?: string }
}

export interface HostPluginPanelContext {
  readonly target: Target
  readonly surface: Target['kind']
  readonly locale: ComputedRef<string>
  readonly locked: ComputedRef<boolean>
  readonly busy: ComputedRef<boolean>
  readonly values: ComputedRef<Config>
  readonly fieldErrors: ComputedRef<Record<string, string>>
  readonly configRevision: ComputedRef<number>
  t: (key: string, params?: Record<string, unknown>) => string
  request: (method: string, path: string, body?: unknown) => Promise<Reply<unknown>>
  saveConfig: (
    changes: Change[],
    phase?: 'draft' | 'commit'
  ) => Promise<{ ok: boolean; code?: string; message?: string }>
  runAction: (
    group: string,
    field: string,
    value?: unknown
  ) => Promise<'success' | 'cancelled' | 'error'>
  pickPath: (options: {
    mode: 'file' | 'folder'
    title?: string
    defaultPath?: string
    filters?: Array<{ name: string; extensions: string[] }>
  }) => Promise<{ cancelled?: boolean; path?: string | null; ok?: boolean; code?: string }>
  confirm: (options: {
    title?: string
    message: string
    confirmText?: string
    cancelText?: string
    danger?: boolean
  }) => Promise<{ confirmed: boolean }>
  notify: (severity: 'info' | 'success' | 'warning' | 'error', message: string) => void
  onConfigReloaded: (listener: (revision: number) => void) => () => void
}

const prefix = 'plugins.bettergi_adapter.'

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
    const base = host.values.value ?? {}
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
    const messages = locale as Record<string, string>
    const fallback =
      messages[`${prefix}panel.editor.${key}`] ??
      messages[`${prefix}panel.editor.setting.${key}`] ??
      key
    return fallback.replace(/\{(\w+)\}/g, (token, name: string) => String(params[name] ?? token))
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

  async function run(operation: () => Promise<void>) {
    if (saving.value) return
    error.value = ''
    saving.value = true
    try {
      await operation()
    } catch (cause) {
      report(cause)
    } finally {
      saving.value = false
    }
  }

  async function save(group: string, fields: Record<string, Value>) {
    const changes = Object.entries(fields).map(([field, value]) => ({ group, field, value }))
    const result = await host.saveConfig(changes, 'commit')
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
