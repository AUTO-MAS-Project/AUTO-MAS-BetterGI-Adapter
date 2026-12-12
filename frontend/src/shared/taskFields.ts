import type { PluginPanelContext } from '@auto-mas/host'
import { assertSaved, configChanges, type Value } from './operations'

/** 落库任务字段所需的最小契约（`useBetterGiAccount` 的返回值天然满足）。 */
export type TaskFieldTarget = {
  panel: PluginPanelContext
  isShared: { value: boolean }
  post: (path: string, fields: object) => Promise<unknown>
  reloadContext: () => Promise<void>
}

/**
 * 任务字段（`OneDragon.*`）的统一落库入口。
 *
 * - 共享来源：写托管级 `Shared` 段（所有 shared 账号共用一份），随后刷新上下文，
 *   让页面拿到最新共享字段（脚本级配置变更未必会 bump 账号页的 configRevision）；
 * - 其余来源：照旧写本账号配置（`panel.saveConfig` → FIFO 写队列）。
 *
 * 调用方负责 `runOperation` 包裹与错误提示。
 */
export async function saveTaskFields(
  target: TaskFieldTarget,
  fields: Record<string, Value>
): Promise<void> {
  if (!target.isShared.value) {
    assertSaved(await target.panel.saveConfig(configChanges('OneDragon', fields)))
    return
  }
  await target.post('one-dragon/shared-fields', { settings: fields })
  await target.reloadContext()
}
