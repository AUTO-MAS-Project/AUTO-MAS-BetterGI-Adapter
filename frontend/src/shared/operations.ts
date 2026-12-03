import { computed, ref } from 'vue'
import type { PluginPanelChange, PluginPanelContext, PluginPanelSaveResult, PluginPanelValue } from '@auto-mas/host'

export type Value = PluginPanelValue | Value[] | { [key: string]: Value }

export function configChanges(group: string, fields: Record<string, Value>): PluginPanelChange[] {
  // 宿主可接收 JSON 配置值（例如 Groups）。CUT SDK 暂时只声明标量。
  return Object.entries(fields).map(([field, value]) => ({ group, field, value })) as PluginPanelChange[]
}

export function assertSaved(result: PluginPanelSaveResult) {
  if (!result.ok) throw new Error(result.message || '保存失败')
}

export function translate(panel: PluginPanelContext, key: string, params?: Record<string, string | number>) {
  void panel.locale.value
  for (const full of [`panel.editor.${key}`, `panel.editor.setting.${key}`]) {
    const translated = panel.t(full, params)
    if (translated && translated !== full) return translated
  }
  return key
}

export function useOperationStatus(panel: PluginPanelContext) {
  const pending = ref(0)
  const error = ref('')
  const disabled = computed(() => panel.locked.value || panel.busy.value || pending.value > 0)

  function report(cause: unknown) {
    error.value = cause instanceof Error ? cause.message : String(cause)
    panel.notify('error', error.value)
  }

  async function runOperation(operation: () => Promise<void>) {
    pending.value++
    error.value = ''
    try {
      await operation()
    } catch (cause) {
      report(cause)
    } finally {
      pending.value--
    }
  }

  return { disabled, error, report, runOperation }
}
