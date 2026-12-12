<script setup lang="ts">
import { computed } from 'vue'
import { AUTO_BOSS_CATALOG } from '../../shared/groupSettingsSchema'
import type { DragonSettingField } from '../../shared/groupSettingsSchema'
import type { Option } from '../../shared/api'
import type { Value } from '../../shared/operations'
import type { UserActions } from './userActions'
import SettingInput from './SettingInput.vue'
import SettingsPicker from './SettingsPicker.vue'

/**
 * 字段分发：策略 / 首领走「只读字段 + 挑选项弹窗」，其余走普通控件。
 * 两端渲染出的 label / help / 禁用态一致，父组件只关心 `change` 与 `pick`。
 */
const props = defineProps<{
  field: DragonSettingField
  editor: UserActions
  value?: Value
  options?: Option[]
  disabled?: boolean
  hideLabel?: boolean
}>()

const emit = defineEmits<{ change: [value: Value]; pick: [] }>()

const usesPicker = computed(
  () => props.field.type === 'strategy' || props.field.type === 'boss'
)

/** 首领存的是名字、显示的是 `名-地区`（与上游 AUTO_BOSS_CATALOG 同口径）。 */
const display = computed(() => {
  const raw = props.value == null ? '' : String(props.value)
  if (props.field.type !== 'boss' || !raw) return raw
  return AUTO_BOSS_CATALOG.find(item => item.name === raw)?.label ?? raw
})
</script>

<template>
  <SettingsPicker
    v-if="usesPicker"
    :field="field"
    :editor="editor"
    :value="display"
    :disabled="disabled"
    :hide-label="hideLabel"
    @pick="emit('pick')"
    @clear="emit('change', '')"
  />
  <SettingInput
    v-else
    :field="field"
    :editor="editor"
    :value="value"
    :options="options"
    :disabled="disabled"
    :hide-label="hideLabel"
    @change="emit('change', $event)"
  />
</template>
