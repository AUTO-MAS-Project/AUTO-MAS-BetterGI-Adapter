<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { Value } from '../../shared/operations'
import {
  AUTOFIGHT_GROUP_FIELDS,
  autoFightOptionBlocks,
} from '../../shared/autofightSchema'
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
  /** 队列行持有的原脚本/配置组名；多实例首次保存时用于解析来源，落盘仍按 name。 */
  sourceName?: string
  disabled?: boolean
}>()

const emit = defineEmits<{ saved: [] }>()

type Settings = Record<string, Value>
const AUTOSAVE_MS = 500
const optionBlocks = computed(() => autoFightOptionBlocks(AUTOFIGHT_GROUP_FIELDS))

const data = ref<Settings>({})
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
let revision = 0
let savedRevision = 0
let timer: ReturnType<typeof setTimeout> | undefined
/** 仅暂存自上次读取/保存以来用户真正改过的字段，避免把整表再提交成显式操作。 */
let pending: Settings = {}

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
  pending = {}
  try {
    const result = await props.editor.get<{ data: Settings }>(
      'script-group/autofight',
      { name: props.name, sourceName: props.sourceName ?? '' }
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
  pending[key] = value
  revision++
  schedule()
}

async function saveNow(name = props.name) {
  clearTimer()
  if (props.disabled || revision <= savedRevision || saving.value) return
  const sending = revision
  const snapshot = { ...pending }
  saving.value = true
  let ok = false
  try {
    const result = await props.editor.post<{ data: Settings }>(
      'script-group/autofight',
      { name, sourceName: props.sourceName ?? '', settings: snapshot }
    )
    savedRevision = Math.max(savedRevision, sending)
    const nextData = result.data ?? { ...data.value }
    if (revision === sending) {
      pending = {}
      data.value = nextData
    } else {
      // 保存期间的新编辑继续留在 pending，不能被这次响应覆盖或丢弃。
      for (const key of Object.keys(snapshot)) {
        if (key in pending && Object.is(pending[key], snapshot[key])) delete pending[key]
      }
      data.value = { ...nextData, ...pending }
    }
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
        <template
          v-for="(block, index) in optionBlocks"
          :key="block.key || `general-${index}`"
        >
          <div v-if="!block.key" class="bettergi-autofight-general">
            <SettingInput
              v-for="field in block.fields"
              :key="field.key"
              :editor="editor"
              :field="field"
              :value="data[field.key]"
              :options="field.options"
              :disabled="disabled"
              @change="update(field.key, $event)"
            />
          </div>
          <details v-else class="bettergi-autofight-option-group">
            <summary class="bettergi-autofight-option-summary">
              <span class="bettergi-autofight-option-heading">
                <span class="bettergi-autofight-option-title">{{ t(block.title || '') }}</span>
                <span
                  v-if="block.description"
                  class="bettergi-autofight-option-description"
                >{{ t(block.description) }}</span>
              </span>
            </summary>
            <div class="bettergi-autofight-option-body">
              <SettingInput
                v-for="field in block.fields"
                :key="field.key"
                :editor="editor"
                :field="field"
                :value="data[field.key]"
                :options="field.options"
                :disabled="disabled"
                @change="update(field.key, $event)"
              />
            </div>
          </details>
        </template>
      </div>
    </a-spin>
  </div>
</template>
