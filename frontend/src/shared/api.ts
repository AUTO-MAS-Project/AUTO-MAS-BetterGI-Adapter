import type { PluginPanelContext } from '@auto-mas/host'
import { onScopeDispose, shallowRef, watch } from 'vue'

type Method = 'GET' | 'POST'

export type Option = { label: string; value: string }
export type Domain = { name: string; region: string; category: string; rewards: string[] }
/** 自动首领讨伐的候选首领（后端 `/bettergi/boss-catalog` 扫描 BGI 路径资产得出）。 */
export type Boss = { name: string; region: string }
type AccountContext = { rootConfigured: boolean; gamePath: string }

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
  return { context, ids, editorPath, request, get, post, reloadContext }
}
