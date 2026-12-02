<script setup lang="ts">
import { computed, onScopeDispose, ref, watch } from 'vue'
import { CloudDownloadOutlined, ReloadOutlined, StopOutlined } from '@ant-design/icons-vue'
import { FieldLabelWithHint, SectionCard } from '@auto-mas/ui'
import type { Editor } from '../../shared/bridge'

/**
 * 游戏客户端：对齐 v5.10.0-beta.1 `BettergiGameClientSection.vue`。
 * 服务器与 UID 走账号配置；客户端路径与渠道识别走 `/editor/user/...`（game-info / update）。
 */
const props = defineProps<{
  editor: Editor
  disabled: boolean
  t: (key: string) => string
}>()

const { config, context, revision, get, run, save, request, editorPath, pickPath, report } =
  props.editor

const SERVERS = {
  官服: 'bettergiServerCn',
  B服: 'bettergiServerBili',
  亚服: 'bettergiServerAsia',
  欧服: 'bettergiServerEurope',
  美服: 'bettergiServerAmerica',
  港澳台服: 'bettergiServerTwHkMo',
}
type Server = keyof typeof SERVERS

type GameInfo = { installPath: string | null; globalPath: string | null; channel: string | null }
type Update = {
  status: 'pending' | 'running' | 'success' | 'error' | 'cancelled'
  detail: string
  log: string
}

/** 服务器 → 客户端渠道（与后端校验同口径）。 */
const EXPECTED_CHANNEL: Record<string, string> = {
  官服: '官服',
  B服: 'B服',
  亚服: '国际服',
  欧服: '国际服',
  美服: '国际服',
  港澳台服: '国际服',
}

const info = ref<GameInfo>()
const gameError = ref('')
const taskId = ref('')
const snapshot = ref<Update>()
const uidDraft = ref(String(config.value.Switch?.Uid ?? ''))
const pathDraft = ref('')

const editable = computed(() => !props.disabled)
/** 模板内直接调用（词表前缀由 usePanel 统一补全） */
const t = props.t

const serverOptions = computed(() =>
  Object.entries(SERVERS).map(([value, key]) => ({ value, label: t(key) }))
)
const resource = computed<Server>(() => {
  const value = String(config.value.Switch?.Resource ?? '官服')
  return (value in SERVERS ? value : '官服') as Server
})
const running = computed(() => Boolean(taskId.value))
const channel = computed(() => info.value?.channel ?? '')
const channelLabel = computed(() => {
  if (channel.value === '官服') return t('bettergiChannelOfficial')
  if (channel.value === 'B服') return t('bettergiChannelBili')
  if (channel.value === '国际服') return t('bettergiChannelGlobal')
  return channel.value
})
/** B 服版本节奏与官服不同，用官服清单更新会写坏客户端：以后端硬拒为准。 */
const updateUnsupported = computed(
  () => (channel.value || EXPECTED_CHANNEL[resource.value] || '') === 'B服'
)
const mismatch = computed(() => {
  if (!channel.value) return false
  return EXPECTED_CHANNEL[resource.value] !== channel.value
})
const displayedPath = computed(
  () => pathDraft.value || info.value?.installPath || context.value?.gamePath || ''
)

let active = true
let readVersion = 0
let timer: ReturnType<typeof setTimeout> | undefined
let lastProgress = 0

onScopeDispose(() => {
  active = false
  if (timer) clearTimeout(timer)
})

watch(
  () => config.value.Switch?.Uid,
  next => {
    uidDraft.value = String(next ?? '')
  }
)

function normalize(value: string): string {
  return value.replace(/\\/g, '/').replace(/\/+$/, '').trim().toLowerCase()
}

async function loadInfo() {
  if (!context.value?.rootConfigured) return
  const version = ++readVersion
  const detect = context.value.gamePath ?? ''
  const result = await get<GameInfo>('game-info', { detectPath: detect })
  if (!active || version !== readVersion) return
  info.value = result
  if (!pathDraft.value) {
    pathDraft.value = String(config.value.Switch?.GamePath ?? result.installPath ?? '')
  }
}

watch(
  [() => context.value?.gamePath, () => context.value?.rootConfigured, revision],
  () => void run(loadInfo),
  { immediate: true }
)

async function poll() {
  if (!active || !taskId.value) return
  gameError.value = ''
  try {
    const result = await request<Update>('GET', editorPath('/update/' + taskId.value))
    if (!active || !taskId.value) return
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
  if (timer) clearTimeout(timer)
  const result = await request<Update>('POST', editorPath('/update/' + taskId.value + '/stop'))
  taskId.value = ''
  snapshot.value = result
}

function commitUid() {
  if (uidDraft.value === String(config.value.Switch?.Uid ?? '')) return
  void run(() => save('Switch', { Uid: uidDraft.value }))
}

async function commitPath(value: string) {
  const next = value.trim()
  pathDraft.value = next
  const globalPath = info.value?.globalPath ?? ''
  // 与 BGI 当前路径一致 → 存空（跟随语义，BGI 改了自动跟），否则存显式覆盖值
  const payload = globalPath && normalize(next) === normalize(globalPath) ? '' : next
  if (payload === String(config.value.Switch?.GamePath ?? '')) return
  await run(() => save('Switch', { GamePath: payload }))
}

async function pickGamePath() {
  const picked = await pickPath({ mode: 'file', filters: [{ name: 'exe', extensions: ['exe'] }] })
  if (!picked.path) return
  await commitPath(picked.path)
}

async function clearGamePath() {
  pathDraft.value = info.value?.globalPath ?? ''
  await commitPath(pathDraft.value)
}

function commitResource(value: unknown) {
  void run(() => save('Switch', { Resource: String(value ?? '官服') }))
}

function retry() {
  void run(loadInfo).catch(report)
}
</script>

<template>
  <SectionCard variant="plain" :title="t('bettergiGameClient')">
    <template #actions>
      <a-space>
        <a-button v-if="running" danger size="small" @click="stop().catch(report)">
          <template #icon><StopOutlined /></template>
          {{ t('stop') }}
        </a-button>
        <a-tooltip v-else :title="updateUnsupported ? t('bettergiUpdateUnsupportedHint') : undefined">
          <a-button
            size="small"
            :disabled="!editable || updateUnsupported || !context?.rootConfigured"
            @click="start"
          >
            <template #icon><CloudDownloadOutlined /></template>
            {{ t('checkUpdates') }}
          </a-button>
        </a-tooltip>
        <a-button v-if="!running" size="small" :disabled="!editable" @click="retry">
          <template #icon><ReloadOutlined /></template>
          {{ t('reload') }}
        </a-button>
      </a-space>
    </template>

    <div class="bgi-stack">
      <a-row :gutter="24">
        <a-col :xs="24" :md="12">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('bettergiAccountUid')"
                :hint="t('bettergiUidHint')"
                variant="form"
              />
            </template>
            <a-input
              v-model:value="uidDraft"
              size="large"
              :placeholder="t('bettergiEnterUid')"
              :disabled="!editable"
              @blur="commitUid"
              @press-enter="commitUid"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :md="12">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('bettergiGameServer')"
                :hint="t('bettergiGameServerHint')"
                variant="form"
              />
            </template>
            <a-select
              size="large"
              class="bgi-select-full"
              :value="resource"
              :options="serverOptions"
              :disabled="!editable"
              @change="commitResource"
            />
          </a-form-item>
        </a-col>
      </a-row>

      <div class="game-client-row">
        <a-form-item>
          <template #label>
            <FieldLabelWithHint
              :text="t('bettergiGameClient')"
              :hint="t('bettergiGameClientHint')"
              variant="form"
            />
          </template>
          <a-input
            v-model:value="pathDraft"
            size="large"
            :placeholder="t('bettergiGameClientPlaceholder')"
            :disabled="!editable"
            @blur="commitPath(pathDraft)"
            @press-enter="commitPath(pathDraft)"
          >
            <template #suffix>
              <a-space size="small">
                <a-button type="link" size="small" :disabled="!editable" @click="pickGamePath">
                  {{ t('choose') }}
                </a-button>
                <a-button type="link" size="small" :disabled="!editable" @click="clearGamePath">
                  {{ t('bettergiGameClientFollow') }}
                </a-button>
              </a-space>
            </template>
          </a-input>
        </a-form-item>
        <span class="game-client-check">
          <a-tag v-if="channel" color="processing">{{ channelLabel }}</a-tag>
          <a-tag v-else color="default">{{ t('bettergiGameClientUnknown') }}</a-tag>
        </span>
      </div>

      <a-space wrap v-if="displayedPath">
        <a-tag color="default">{{ displayedPath }}</a-tag>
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
