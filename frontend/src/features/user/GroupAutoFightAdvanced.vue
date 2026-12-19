<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Option } from '../../shared/api'
import type { Value } from '../../shared/operations'
import {
  AUTOFIGHT_GROUP_FIELDS,
  autoFightOptionBlocks,
} from '../../shared/autofightSchema'
import type { DragonSettingField } from '../../shared/groupSettingsSchema'
import type { UserActions } from './userActions'
import SettingInput from './SettingInput.vue'
import SettingsPicker from './SettingsPicker.vue'
import StrategyPickerModal from './StrategyPickerModal.vue'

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
const strategies = ref<Option[]>([])
const strategyOpen = ref(false)
const teamOpen = ref(false)
const TEAM_NATIVE = '__bettergi_team_native__'
const TEAM_INHERIT = '__bettergi_team_inherit__'
const TEAM_KEEP = '__bettergi_team_keep__'
const teamField: DragonSettingField = {
  key: 'teamSelection',
  label: '选择战斗队伍',
  type: 'text',
  help: '独立选队，与四项内置组的任务专用队伍同级：指定队伍压过顶部通用队伍；跟随通用在未设置通用队伍时不切换；旧组未设置时保持原生默认行为。路径追踪项目由原生执行器在路线开始前自动切队；JS／键鼠是否消费组级队伍配置取决于项目本身。',
}
const configuredTeams = computed(() => {
  const raw = props.editor.values.value.OneDragon?.Teams
  try {
    const list = typeof raw === 'string' ? JSON.parse(raw) : raw
    if (!Array.isArray(list)) return []
    return list
      .filter(
        item =>
          item && typeof item.name === 'string' && item.name && item.enabled !== false
      )
      .map(item => ({
        name: String(item.name),
        strategy: String(item.strategy ?? ''),
      }))
  } catch {
    return []
  }
})
const strategyLabel = computed(() => {
  const raw = String(data.value.strategyName ?? '')
  if (!raw) return strategies.value[0]?.label ?? ''
  return strategies.value.find(item => item.value === raw)?.label ?? raw
})
const strategyCurrent = computed(
  () => String(data.value.strategyName ?? '') || strategies.value[0]?.value || ''
)
const teamMode = computed(() => String(data.value.teamMode ?? 'native'))
const teamName = computed(() => String(data.value.teamName ?? ''))
const teamLabel = computed(() => {
  if (teamMode.value === 'fixed') return teamName.value || '指定队伍'
  if (teamMode.value === 'inherit') return '跟随通用战斗队伍'
  if (teamMode.value === 'keep') return '不切换（保持当前队伍）'
  return '未设置（沿用原生默认）'
})
const teamCurrent = computed(() => {
  if (teamMode.value === 'fixed') return teamName.value
  if (teamMode.value === 'inherit') return TEAM_INHERIT
  if (teamMode.value === 'keep') return TEAM_KEEP
  return TEAM_NATIVE
})
const teamOptions = computed<Option[]>(() => [
  { value: TEAM_NATIVE, label: '未设置（沿用原生默认）' },
  { value: TEAM_INHERIT, label: '跟随通用战斗队伍' },
  { value: TEAM_KEEP, label: '不切换（保持当前队伍）' },
  ...configuredTeams.value.map(team => ({
    value: team.name,
    label: team.name,
  })),
])

async function loadStrategies() {
  try {
    const result = await props.editor.get<{ data: Option[] }>('strategies')
    strategies.value = result.data ?? []
  } catch (cause) {
    props.editor.report(cause)
  }
}

onMounted(() => void loadStrategies())

function openStrategyPicker() {
  if (props.disabled) return
  strategyOpen.value = true
}

function chooseStrategy(value: string) {
  update('strategyName', value)
  strategyOpen.value = false
}

function openTeamPicker() {
  if (props.disabled) return
  teamOpen.value = true
}

function chooseTeam(value: string) {
  teamOpen.value = false
  if (value === TEAM_INHERIT) update('teamMode', 'inherit')
  else if (value === TEAM_KEEP) update('teamMode', 'keep')
  else if (value === TEAM_NATIVE) update('teamMode', 'native')
  else {
    update('teamMode', 'fixed')
    update('teamName', value)
  }
}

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
            <template
              v-for="field in block.fields"
              :key="field.key"
            >
              <SettingsPicker
                v-if="field.key === 'strategyName'"
                :editor="editor"
                :field="field"
                :value="strategyLabel"
                :disabled="disabled"
                @pick="openStrategyPicker"
                @clear="update('strategyName', '')"
              />
              <template v-else-if="field.key === 'actionSchedulerByCd'">
                <SettingsPicker
                  :editor="editor"
                  :field="teamField"
                  :value="teamLabel"
                  :disabled="disabled"
                  @pick="openTeamPicker"
                  @clear="update('teamMode', 'inherit')"
                />
                <SettingInput
                  :editor="editor"
                  :field="field"
                  :value="data[field.key]"
                  :options="field.options"
                  :disabled="disabled"
                  @change="update(field.key, $event)"
                />
              </template>
              <SettingInput
                v-else
                :editor="editor"
                :field="field"
                :value="data[field.key]"
                :options="field.options"
                :disabled="disabled"
                @change="update(field.key, $event)"
              />
            </template>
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
              <template
                v-for="field in block.fields"
                :key="field.key"
              >
                <SettingsPicker
                  v-if="field.key === 'strategyName'"
                  :editor="editor"
                  :field="field"
                  :value="strategyLabel"
                  :disabled="disabled"
                  @pick="openStrategyPicker"
                  @clear="update('strategyName', '')"
                />
                <SettingInput
                  v-else
                  :editor="editor"
                  :field="field"
                  :value="data[field.key]"
                  :options="field.options"
                  :disabled="disabled"
                  @change="update(field.key, $event)"
                />
              </template>
            </div>
          </details>
        </template>
      </div>
    </a-spin>
    <StrategyPickerModal
      v-model:open="strategyOpen"
      :t="t"
      :title="t('选择战斗策略')"
      :options="strategies"
      :current="strategyCurrent"
      @select="chooseStrategy"
    />
    <StrategyPickerModal
      v-model:open="teamOpen"
      :t="t"
      :title="t('选择战斗队伍')"
      :options="teamOptions"
      :current="teamCurrent"
      @select="chooseTeam"
    />
  </div>
</template>
