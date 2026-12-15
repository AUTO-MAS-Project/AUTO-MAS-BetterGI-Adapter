<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Entry } from '../../shared/queue'
import { usePopupContainer } from '../../shared/popup'

const pluginPopupContainer = usePopupContainer()

const props = defineProps<{
  open: boolean
  row: Entry | null
  /** 前名（配置组名称）是否锁定：内置组沿用系统固定名 */
  nameLocked: boolean
  t: (key: string) => string
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  confirm: [payload: { displayName: string; suffix: string }]
}>()

const name = ref('')
const suffix = ref('')
const error = ref('')

/** 模板内直接调用（词表前缀由 usePanel 统一补全） */
const t = props.t

watch(
  () => [props.open, props.row] as const,
  ([open, row]) => {
    if (!open || !row) return
    name.value = row.displayName ?? ''
    suffix.value = row.suffix ?? ''
    error.value = ''
  },
  { immediate: true }
)

const title = computed(() => t('bettergiRenameTitle'))

function submit() {
  const nextName = name.value.trim()
  const nextSuffix = suffix.value.trim()
  if (nextName && nextName.length > 40) {
    error.value = t('bettergiRenameTooLong')
    return
  }
  emit('confirm', { displayName: nextName, suffix: nextSuffix })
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
    :title="title"
    :ok-text="t('bettergiRenameOk')"
    :cancel-text="t('cancel')"
    :width="480"
    :z-index="1500"
    @ok="submit"
    @cancel="cancel"
  >
    <div class="rename-group-form">
      <p v-if="row" class="rename-group-source">
        {{ t('bettergiRenameSource') }}：{{ row.name }}
      </p>
      <a-form layout="horizontal" :label-col="{ span: 6 }" :wrapper-col="{ span: 18 }">
        <a-form-item>
          <template #label>
            <span class="rename-group-label">{{ t('bettergiRenameNameLabel') }}</span>
          </template>
          <a-input
            v-model:value="name"
            size="large"
            :maxlength="40"
            :disabled="nameLocked"
            :status="error ? 'error' : ''"
            :placeholder="t('bettergiRenameNamePlaceholder')"
            @input="error = ''"
            @press-enter="submit"
          />
        </a-form-item>
        <a-form-item>
          <template #label>
            <span class="rename-group-label">{{ t('bettergiRenameSuffixLabel') }}</span>
          </template>
          <a-input
            v-model:value="suffix"
            size="large"
            :maxlength="40"
            :placeholder="t('bettergiRenamePlaceholder')"
            @press-enter="submit"
          />
        </a-form-item>
      </a-form>
      <p v-if="nameLocked" class="rename-group-note">{{ t('bettergiRenameLockedTip') }}</p>
      <p v-if="error" class="rename-group-error">{{ error }}</p>
      <p class="rename-group-tip">{{ t('bettergiRenameTip') }}</p>
    </div>
  </a-modal>
</template>

<style scoped>
.rename-group-source {
  margin: 0 0 12px;
  color: var(--ant-color-text-secondary);
  font-size: 13px;
}

.rename-group-label {
  font-weight: 600;
}

.rename-group-note {
  margin: 0;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
  line-height: 1.6;
}

.rename-group-error {
  margin: 4px 0 0;
  color: var(--ant-color-error);
  font-size: 12px;
}

.rename-group-tip {
  margin: 8px 0 0;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
  line-height: 1.6;
}
</style>
