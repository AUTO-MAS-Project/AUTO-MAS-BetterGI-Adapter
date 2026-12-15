/** `@auto-mas/controls` 预览替身（插件常规页面不用，仅防止解析失败）。 */
export function createCustomControl(spec: unknown) {
  return spec
}

/** 与宿主 resolvePluginPopupContainer 同口径：触发节点最近的插件根 → 其专用弹层槽位。 */
export function resolvePluginPopupContainer(triggerNode?: HTMLElement): HTMLElement {
  const scope = triggerNode?.closest?.('.mas-plugin-root[data-plugin-id]') as HTMLElement | null
  const host = scope?.querySelector?.(':scope > [data-mas-popup-host]') as HTMLElement | null
  return host ?? document.body
}
