<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { QuestionCircleOutlined } from '@ant-design/icons-vue'
import { SwitchTile } from '@auto-mas/ui'
import type { UserActions } from './userActions'
import type { Option } from '../../shared/api'
import type { Value } from '../../shared/operations'
import type { DragonSettingField } from '../../shared/groupSettingsSchema'

const props = defineProps<{
  field: DragonSettingField
  editor: UserActions
  value?: Value
  options?: Option[]
  disabled?: boolean
  /** 表格单元格等场景：列头已经写了标题，这里不再重复渲染 label */
  hideLabel?: boolean
}>()
const emit = defineEmits<{ change: [value: Value] }>()

const selected = computed(() => (props.value == null ? '' : String(props.value)))
const choices = computed(() => props.options ?? props.field.options ?? [])
const textDraft = ref(props.value == null ? '' : String(props.value))

watch(
  () => props.value,
  next => {
    textDraft.value = next == null ? '' : String(next)
  }
)

const multi = computed<string[]>(() =>
  Array.isArray(props.value)
    ? props.value.map(String)
    : typeof props.value === 'string' && props.value
      ? props.value
          .split(/[,;，；、｜|]/)
          .map(item => item.trim())
          .filter(Boolean)
      : []
)

const multiOptions = computed(() => {
  const translated = choices.value.map(item => ({ value: item.value, label: props.editor.t(item.label) }))
  const extras = multi.value
    .filter(item => !choices.value.some(option => option.value === item))
    .map(item => ({ value: item, label: item }))
  return [...translated, ...extras]
})

const selectOptions = computed<Option[]>(() => {
  const items: Option[] = []
  // 候选自带默认档时（如奖励列的 0）不再追加空值默认项，否则下拉里会出现两个「默认」
  if (!props.field.ownDefault && !choices.value.some(item => item.value === '')) {
    items.push({ value: '', label: props.editor.t('defaultValue') })
  }
  if (selected.value && !choices.value.some(item => item.value === selected.value)) {
    items.push({ value: selected.value, label: selected.value })
  }
  for (const item of choices.value) items.push({ value: item.value, label: props.editor.t(item.label) })
  return items
})

function onNumberChange(next: number | string | null) {
  if (next === null || next === '') return
  const num = Number(next)
  if (!Number.isFinite(num)) return
  if (props.field.min !== undefined && num < props.field.min) return
  if (props.field.max !== undefined && num > props.field.max) return
  emit('change', num)
}

function commitText() {
  const current = props.value == null ? '' : String(props.value)
  if (textDraft.value !== current) emit('change', textDraft.value)
}
</script>

<template>
  <SwitchTile
    v-if="field.type === 'bool'"
    :title="editor.t(field.label)"
    :description="field.help ? editor.t(field.help) : undefined"
    :checked="field.invert ? !value : !!value"
    :disabled="disabled"
    @update:checked="(checked: boolean) => emit('change', checked !== !!field.invert)"
  />
  <a-form-item v-else>
    <template v-if="!hideLabel" #label>
      <span class="bgi-form-label">
        <span>{{ editor.t(field.label) }}</span>
        <a-tooltip v-if="field.help" :title="editor.t(field.help)">
          <QuestionCircleOutlined class="bgi-help-icon" />
        </a-tooltip>
      </span>
    </template>

    <a-select
      v-if="field.type === 'multi'"
      mode="multiple"
      size="large"
      :value="multi"
      :options="multiOptions"
      :disabled="disabled"
      @change="(values: unknown) => emit('change', Array.isArray(values) ? values.map(String) : [])"
    />
    <a-select
      v-else-if="['select', 'strategy', 'boss'].includes(field.type)"
      size="large"
      :show-search="field.searchable || field.type === 'boss' || field.type === 'strategy'"
      option-filter-prop="label"
      :value="selected"
      :options="selectOptions"
      :disabled="disabled"
      @change="(value: unknown) => emit('change', String(value ?? ''))"
    />
    <a-input-number
      v-else-if="field.type === 'number'"
      size="large"
      class="bgi-number-full"
      :value="typeof value === 'number' ? value : value === '' || value == null ? null : Number(value)"
      :min="field.min"
      :max="field.max"
      :step="field.step"
      :disabled="disabled"
      @change="onNumberChange"
    />
    <a-input
      v-else
      v-model:value="textDraft"
      size="large"
      :disabled="disabled"
      @blur="commitText"
      @press-enter="commitText"
    />
  </a-form-item>
</template>
