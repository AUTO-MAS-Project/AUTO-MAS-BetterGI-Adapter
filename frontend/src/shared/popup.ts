/** 宿主给面板套的根容器（插件样式都按根作用域书写）。 */

/**
 * 弹层（Modal / Select 下拉）的挂载容器。
 *
 * 插件样式统一写在 `.mas-plugin-root[data-plugin-id]` 之下，而 antd 默认把弹层
 * 传送到 `body`——那样根作用域样式命中不到，弹窗里的样式会整体失效。把弹层挂回
 * 宿主给插件准备的那个容器，样式与作用域才对得上。
 */
export function pluginPopupContainer(): HTMLElement {
  return (
    document.querySelector<HTMLElement>(
      '.mas-plugin-root[data-plugin-id="bettergi_adapter"]',
    ) ?? document.body
  )
}
