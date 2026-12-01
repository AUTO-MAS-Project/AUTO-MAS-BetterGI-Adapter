<script setup lang="ts">
import { computed, onScopeDispose, ref, watch } from 'vue'
import { CloudDownloadOutlined, ReloadOutlined, StopOutlined } from '@ant-design/icons-vue'
import { ConfirmActionButton, SectionCard } from '@auto-mas/ui'
import type { Editor } from './bridge'

const { editor } = defineProps<{ editor: Editor }>()
const { config, context, revision, t, get, run, save, request, editorPath, report, disabled } =
  editor

const servers = {
  官服: 'bettergiServerCn',
  B服: 'bettergiServerBili',
  亚服: 'bettergiServerAsia',
  欧服: 'bettergiServerEurope',
  美服: 'bettergiServerAmerica',
  港澳台服: 'bettergiServerTwHkMo',
}
type GameInfo = { installPath: string | null; channel: keyof typeof servers | '国际服' | null }
type Update = {
  status: 'pending' | 'running' | 'success' | 'error' | 'cancelled'
  detail: string
  log: string
}

const info = ref<GameInfo>()
const gameError = ref('')
const taskId = ref('')
const snapshot = ref<Update>()
const uidDraft = ref(String(config.value.Switch?.Uid ?? ''))

watch(
  () => config.value.Switch?.Uid,
  next => {
    uidDraft.value = String(next ?? '')
  }
)

const serverOptions = computed(() =>
  Object.entries(servers).map(([value, labelKey]) => ({ value, label: t(labelKey) }))
)
const running = computed(() => !!taskId.value)
const bili = computed(() => (info.value?.channel ?? config.value.Switch?.Resource) === 'B服')
const mismatch = computed(() => {
  const ch = info.value?.channel
  const resource = config.value.Switch?.Resource
  return ch && ch !== (resource === '官服' || resource === 'B服' ? resource : '国际服')
})
const channel = computed(() => {
  const value = info.value?.channel
  return value === '国际服' ? 'bettergiChannelGlobal' : value ? servers[value] : ''
})

let timer: ReturnType<typeof setTimeout>
let lastProgress = 0
let active = true
onScopeDispose(() => {
  active = false
  clearTimeout(timer)
})

watch(
  [() => context.value?.gamePath, () => context.value?.rootConfigured, revision],
  async ([gamePath, rootConfigured], _, cleanup) => {
    let valid = true
    cleanup(() => {
      valid = false
    })
    if (!rootConfigured) return
    gameError.value = ''
    try {
      const result = await get<GameInfo>('game-info', { detectPath: gamePath ?? '' })
      if (valid) info.value = result
    } catch (cause) {
      if (valid) gameError.value = String(cause)
    }
  },
  { immediate: true }
)

async function poll() {
  if (!active || !taskId.value) return
  gameError.value = ''
  try {
    const result = await request<Update>('GET', editorPath('/update/' + taskId.value))
    if (!taskId.value || !active) return
    if (result.log !== snapshot.value?.log) lastProgress = Date.now()
    snapshot.value = result
    if (result.status !== 'pending' && result.status !== 'running') {
      taskId.value = ''
      return
    }
    if (Date.now() - lastProgress > 300_000) {
      await stop()
      gameError.value = t('bettergiUpdateTimed')
      return
    }
    timer = setTimeout(poll, 1500)
  } catch (cause) {
    if (!active) return
    gameError.value = String(cause)
  }
}

function start() {
  return run(async () => {
    gameError.value = ''
    snapshot.value = undefined
    const result = await request<{ taskId: string }>('POST', editorPath('/update'))
    taskId.value = result.taskId
    lastProgress = Date.now()
    void poll()
  })
}

async function stop() {
  clearTimeout(timer)
  const result = await request<Update>('POST', editorPath('/update/' + taskId.value + '/stop'))
  taskId.value = ''
  snapshot.value = result
}

function commitUid() {
  const current = String(config.value.Switch?.Uid ?? '')
  if (uidDraft.value !== current) {
    void run(() => save('Switch', { Uid: uidDraft.value }))
  }
}
</script>

<template>
  <SectionCard variant="plain" :title="t('bettergiGameClient')">
    <template #actions>
      <a-space>
        <a-button
          v-if="running"
          danger
          size="small"
          @click="stop().catch(report)"
        >
          <template #icon><StopOutlined /></template>
          {{ t('stop') }}
        </a-button>
        <a-tooltip v-else :title="bili ? t('bettergiUpdateUnsupportedHint') : undefined">
          <ConfirmActionButton
            size="small"
            :title="t('checkUpdates')"
            :description="t('bettergiWillBeUpdated')"
            :ok-text="t('confirm')"
            :cancel-text="t('cancel')"
            :disabled="disabled || bili || !context?.rootConfigured"
            :confirm="start"
          >
            <template #icon><CloudDownloadOutlined /></template>
            {{ t('checkUpdates') }}
          </ConfirmActionButton>
        </a-tooltip>
        <a-button v-if="running && gameError" size="small" @click="poll">
          <template #icon><ReloadOutlined /></template>
          {{ t('reload') }}
        </a-button>
      </a-space>
    </template>

    <div class="bgi-stack">
      <a-row :gutter="[16, 0]">
        <a-col :xs="24" :md="12">
          <a-form-item :label="t('bettergiGameServer')">
            <a-select
              size="large"
              :value="String(config.Switch?.Resource ?? '官服')"
              :options="serverOptions"
              :disabled="disabled"
              @change="(val: unknown) => run(() => save('Switch', { Resource: String(val ?? '') }))"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :md="12">
          <a-form-item :label="t('bettergiAccountUid')">
            <a-input
              v-model:value="uidDraft"
              size="large"
              :disabled="disabled"
              @blur="commitUid"
              @press-enter="commitUid"
            />
          </a-form-item>
        </a-col>
      </a-row>

      <a-space wrap>
        <a-tag color="default">
          {{ info?.installPath || context?.gamePath || t('bettergiGameClientPlaceholder') }}
        </a-tag>
        <a-tag v-if="channel" color="processing">{{ t(channel) }}</a-tag>
      </a-space>

      <a-alert v-if="mismatch" type="warning" show-icon :message="t('serverMismatch')" />
      <a-alert v-if="gameError" type="error" show-icon :message="gameError" />

      <pre v-if="running || snapshot" class="bgi-log-pre" role="status">{{
        snapshot?.log || snapshot?.detail || t('bettergiUpdateConnecting')
      }}</pre>

      <a-alert
        v-if="snapshot && !running"
        :type="
          snapshot.status === 'error'
            ? 'error'
            : snapshot.status === 'success'
              ? 'success'
              : 'info'
        "
        show-icon
        :message="`${t(snapshot.status)} ${snapshot.detail}`.trim()"
      />
    </div>
  </SectionCard>
</template>
