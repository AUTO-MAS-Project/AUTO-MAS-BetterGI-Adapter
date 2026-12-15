<script setup lang="ts">
import { ref, watch } from 'vue'
import type { Entry } from '../../shared/queue'
import { usePopupContainer } from '../../shared/popup'

const pluginPopupContainer = usePopupContainer()

/**
 * 另存为新配置组：以当前行为前名，用户输入后名，生成「前名-后名」的新引用行。
 * 不复制真实配置组 JSON（对齐 v5.10.0-beta.1 `duplicate-group-modal`）。
 */
const props = defineProps<{
  open: boolean
  row: Entry | null
  t: (key: string) => string
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  confirm: [suffix: string]
}>()

const suffix = ref('')
const error = ref('')

/** 模板内直接调用（词表前缀由 usePanel 统一补全） */
const t = props.t

watch(
  () => [props.open, props.row] as const,
  ([open]) => {
    if (!open) return
    suffix.value = ''
    error.value = ''
  },
  { immediate: true }
)

function submit() {
  const value = suffix.value.trim()
  if (!value) {
    error.value = t('bettergiDuplicateNameRequired')
    return
  }
  if (value.length > 40) {
    error.value = t('bettergiDuplicateNameTooLong')
    return
  }
  emit('confirm', value)
  emit('update:open', false)
}

function cancel() {
  emit('update:open', false)
}
</script>

<template>
  <a-modal
    :get-container="pluginPopupContainer"
    :open="open"
    :title="t('bettergiDuplicateAsNew')"
    :ok-text="t('bettergiDuplicateOk')"
    :cancel-text="t('cancel')"
    :width="480"
    :z-index="1500"
    @ok="submit"
    @cancel="cancel"
  >
    <div class="duplicate-group-form">
      <p v-if="row" class="duplicate-group-source">
        {{ t('bettergiDuplicateSource') }}：{{ row.name }}
      </p>
      <a-input
        v-model:value="suffix"
        size="large"
        :maxlength="40"
        :status="error ? 'error' : ''"
        :placeholder="t('bettergiDuplicateNamePlaceholder')"
        @input="error = ''"
        @press-enter="submit"
      />
      <p v-if="error" class="duplicate-group-error">{{ error }}</p>
      <p class="duplicate-group-tip">{{ t('bettergiDuplicateTip') }}</p>
    </div>
  </a-modal>
</template>

<style scoped>
.duplicate-group-source {
  margin: 0 0 12px;
  color: var(--ant-color-text-secondary);
  font-size: 13px;
}

.duplicate-group-error {
  margin: 4px 0 0;
  color: var(--ant-color-error);
  font-size: 12px;
}

.duplicate-group-tip {
  margin: 8px 0 0;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
  line-height: 1.6;
}
</style>
