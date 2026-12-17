import type {
  PluginPanelConfig,
  PluginPanelContext,
  PluginPanelFields,
} from '@auto-mas/host'
import { computed, onScopeDispose, shallowRef, watch } from 'vue'

type Method = 'GET' | 'POST'

export type Option = { label: string; value: string }
export type Domain = { name: string; region: string; category: string; rewards: string[] }
/** 自动首领讨伐的候选首领（后端 `/bettergi/boss-catalog` 扫描 BGI 路径资产得出）。 */
export type Boss = { name: string; region: string }
type AccountContext = {
  base?: string
  owner?: string
  /** shared 来源时托管共享配置的任务字段（账号页据此投影） */
  shared?: Record<string, unknown> | null
  /** 使用共享配置的账号数（含当前账号） */
  sharedAccounts?: number
  rootConfigured: boolean
  gamePath: string
  plan?: string
}

export class RequestError extends Error {
  constructor(public code: number, message: string) {
    super(message)
  }
}

export function useBetterGiAccount(panel: PluginPanelContext, report: (cause: unknown) => void) {
  const context = shallowRef<AccountContext>()
  let contextVersion = 0

  function ids() {
    const { scriptId, userId } = panel.target
    if (!scriptId || !userId) throw new Error('BetterGI 账号不存在')
    return { scriptId, userId }
  }

  async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
    const { ok, status, data } = await panel.request<T>(method, path, body)
    if (!ok || (data?.code !== undefined && data.code !== 200)) {
      throw new RequestError(data?.code ?? status, data?.message || data?.detail || `HTTP ${status}`)
    }
    return data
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

  /** 当前配置来源（三态）；优先取服务端上下文（来源切换后立即生效）。 */
  const base = computed(() =>
    String(context.value?.base ?? panel.values.value.Info?.Base ?? 'independent')
  )
  /** 是否使用托管级共享配置（任务字段写托管 `Shared` 段、副本落 `Default`）。 */
  const isShared = computed(() => base.value === 'shared')
  /** 使用共享配置的账号数（含当前账号；上下文未加载时按 1 计）。 */
  const sharedAccountCount = computed(() => Number(context.value?.sharedAccounts ?? 1))

  /**
   * 任务字段的有效视图：shared 来源用托管 `Shared` 覆盖 `OneDragon`，
   * 其余来源直接返回本账号配置。页面里所有 `*.OneDragon.*` 读取都应走它，
   * 否则共享账号会看到自己切来源前遗留的独立字段。
   */
  const values = computed<PluginPanelConfig>(() => {
    const current = panel.values.value
    if (!isShared.value) return current
    const shared = (context.value?.shared ?? {}) as PluginPanelFields
    return {
      ...current,
      OneDragon: { ...(current.OneDragon ?? {}), ...shared },
    }
  })

  async function reloadContext() {
    const version = ++contextVersion
    try {
      const result = await request<AccountContext>('GET', editorPath())
      if (version === contextVersion) context.value = result
    } catch (cause) {
      if (version === contextVersion) throw cause
    }
  }

  watch(panel.configRevision, () => void reloadContext().catch(report))
  onScopeDispose(() => { contextVersion++ })
  return {
    context,
    ids,
    editorPath,
    request,
    get,
    post,
    base,
    isShared,
    sharedAccountCount,
    values,
    reloadContext,
  }
}
