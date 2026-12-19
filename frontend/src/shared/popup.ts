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
import { getCurrentInstance, onMounted } from 'vue'
import { resolvePluginPopupContainer } from '@auto-mas/controls'

/**
 * Modal 的 `$el` 是已经传送到 body 的 Portal 根节点，不能拿它反查插件根；
 * 组件若以文字/注释锚点挂载，则取其所在的父元素（仍在插件正文内）。
 */
function popupAnchor(value: unknown): HTMLElement | undefined {
  if (!value || typeof value !== 'object') return undefined
  const node = value as Node
  if (node.nodeType === 1) return value as HTMLElement
  return node.parentElement ?? undefined
}

function insidePluginRoot(element: HTMLElement | undefined): boolean {
  return Boolean(element?.closest?.('.mas-plugin-root[data-plugin-id]'))
}

/**
 * 向上找仍在插件正文 DOM 里的祖先组件，用它的挂载节点定位所属插件根。
 * `$root` 是宿主应用根，不能用；Modal 自己的 `$el` 也已传送到 body，须跳过。
 */
function pluginAnchor(
  instance = getCurrentInstance()
): HTMLElement | undefined {
  for (let current = instance; current; current = current.parent) {
    for (const value of [current.proxy?.$el, current.vnode?.el]) {
      const anchor = popupAnchor(value)
      if (insidePluginRoot(anchor)) return anchor
    }
  }
  return undefined
}

export function usePopupContainer(): (triggerNode?: HTMLElement) => HTMLElement {
  const instance = getCurrentInstance()
  let mountedAnchor: HTMLElement | undefined
  onMounted(() => {
    mountedAnchor = pluginAnchor(instance)
  })
  return triggerNode => {
    const direct = popupAnchor(triggerNode)
    if (insidePluginRoot(direct)) return resolvePluginPopupContainer(direct)
    return resolvePluginPopupContainer(mountedAnchor ?? pluginAnchor(instance))
  }
}
