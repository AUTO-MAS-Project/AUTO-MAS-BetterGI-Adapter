<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import type { Value } from '../../shared/operations'
import { AUTOFIGHT_GROUP_FIELDS } from '../../shared/autofightSchema'
import type { UserActions } from './userActions'
import SettingInput from './SettingInput.vue'

/**
 * 自定义 ScriptGroup 的「战斗策略高级」页。
 * 直接读写 owner 副本的 config.pathingConfig.autoFightEnabled/autoFightConfig。
 */
const props = defineProps<{
  editor: UserActions
  t: (key: string) => string
  name: string
  disabled?: boolean
}>()

const emit = defineEmits<{ saved: [] }>()

type Settings = Record<string, Value>
const AUTOSAVE_MS = 500

const data = ref<Settings>({})
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
let revision = 0
let savedRevision = 0
let timer: ReturnType<typeof setTimeout> | undefined

function clearTimer() {
  if (timer) {
    clearTimeout(timer)
    timer = undefined
  }
}

async function load() {
  clearTimer()
  loading.value = true
  loadError.value = ''
  revision = 0
  savedRevision = 0
  try {
    const result = await props.editor.get<{ data: Settings }>(
      'script-group/autofight',
      { name: props.name }
    )
    data.value = result.data ?? {}
  } catch (cause) {
    loadError.value = String(cause)
    props.editor.report(cause)
  } finally {
    loading.value = false
  }
}

watch(() => props.name, () => void load(), { immediate: true })

function schedule() {
  clearTimer()
  if (props.disabled) return
  const name = props.name
  timer = setTimeout(() => void saveNow(name), AUTOSAVE_MS)
}

function update(key: string, value: Value) {
  if (props.disabled) return
  data.value = { ...data.value, [key]: value }
  revision++
  schedule()
}

async function saveNow(name = props.name) {
  clearTimer()
  if (props.disabled || revision <= savedRevision || saving.value) return
  const sending = revision
  const snapshot = { ...data.value }
  saving.value = true
  let ok = false
  try {
    const result = await props.editor.post<{ data: Settings }>(
      'script-group/autofight',
      { name, settings: snapshot }
    )
    savedRevision = Math.max(savedRevision, sending)
    if (revision === sending) data.value = result.data ?? snapshot
    emit('saved')
    ok = true
  } catch (cause) {
    props.editor.report(cause)
  } finally {
    saving.value = false
    if (ok && revision > savedRevision) schedule()
  }
}

onBeforeUnmount(() => {
  clearTimer()
  if (revision > savedRevision) void saveNow()
})
</script>

<template>
  <div class="bettergi-autofight-group">
    <a-alert
      class="bettergi-autofight-notice"
      type="info"
      show-icon
      :message="t('bettergiAutoFightGroupNotice')"
    />
    <a-spin :spinning="loading || saving" size="small">
      <a-alert v-if="loadError" type="error" show-icon :message="loadError" />
      <div v-else-if="!loading" class="bettergi-settings-fields">
        <SettingInput
          v-for="field in AUTOFIGHT_GROUP_FIELDS"
          :key="field.key"
          :editor="editor"
          :field="field"
          :value="data[field.key]"
          :options="field.options"
          :disabled="disabled"
          @change="update(field.key, $event)"
        />
      </div>
    </a-spin>
  </div>
</template>
