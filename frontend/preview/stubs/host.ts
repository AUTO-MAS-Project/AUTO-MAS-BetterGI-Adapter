/**
 * 本地预览用的宿主替身（仅 dev，不进产物）。
 * 真实宿主由 `@auto-mas/host` 提供，这里只补插件页面实际用到的那部分契约。
 */
import type { PluginPanelContext } from '@auto-mas/host'

/** 真机由宿主实现（内部走 save 队列）；预览直接给同一对象。 */
export function usePanel(panel: PluginPanelContext): PluginPanelContext {
  return panel
}
