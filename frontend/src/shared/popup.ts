/**
 * 弹层（Modal / 下拉）挂载容器：挂到**当前面板**自己的弹层槽位。
 *
 * 宿主已经把正文与弹层分槽：每个 `.mas-plugin-root[data-plugin-id]` 下有一个
 * `[data-mas-popup-host]` 专用容器（见宿主 PluginUiMount）。直接复用宿主
 * `@auto-mas/controls` 的 `resolvePluginPopupContainer`，按触发节点最近的插件根定位；
 * 不要自己 `document.querySelector` 第一个同名插件根——同屏可能有多个面板实例或嵌套
 * 面板，挂错根会让弹层样式与卸载顺序都出问题。
 *
 * antd 的 Portal 调用 `getContainer()` 时不带参数，所以这里在组件 setup 时先把自己的
 * 根节点记下来，作为「触发节点」交给宿主 helper 定位所在面板。
 */
import { getCurrentInstance } from 'vue'
import { resolvePluginPopupContainer } from '@auto-mas/controls'

export function usePopupContainer(): (triggerNode?: HTMLElement) => HTMLElement {
  const instance = getCurrentInstance()
  return triggerNode => {
    if (triggerNode) return resolvePluginPopupContainer(triggerNode)
    const self = (instance?.proxy as { $el?: Node | null } | null)?.$el ?? null
    const element =
      self && self.nodeType === 1 ? (self as HTMLElement) : (self?.parentElement ?? null)
    return resolvePluginPopupContainer(element ?? undefined)
  }
}
