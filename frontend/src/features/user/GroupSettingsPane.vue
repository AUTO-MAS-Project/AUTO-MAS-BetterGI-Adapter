<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { QuestionCircleOutlined, ReloadOutlined } from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import type { UserActions } from './userActions'
import type { Boss, Domain, Option } from '../../shared/api'
import type { Value } from '../../shared/operations'
import {
  BUILTIN_GROUP_SETTING_SECTIONS,
  type DragonSettingField,
  type DragonSettingSection,
  type WeeklyDomainTableRow,
} from '../../shared/groupSettingsSchema'
import SettingInput from './SettingInput.vue'

const props = defineProps<{
  editor: UserActions
  /** 内置组基名（如「自动秘境」） */
  group: string
  /** 该行实例的执行层步骤名（形如 自动秘境-3） */
  instance: string
  strategies: Option[]
  domains: Domain[]
  /** 自动首领讨伐的候选首领（后端扫描 BGI 路径资产得出，新增首领无需改前端） */
  bosses: Boss[]
  disabled: boolean
  t: (key: string) => string
}>()

const { get, post, runOperation, reloadContext } = props.editor
/** 模板内直接调用（词表前缀由页面翻译函数补全） */
const t = props.t
const editor = props.editor
const disabled = computed(() => props.disabled)
const strategies = computed(() => props.strategies)

const endpoints = {
  dragon: 'one-dragon/settings',
  globalDomain: 'global-domain/settings',
  globalStygian: 'global-stygian/settings',
}
type Source = keyof typeof endpoints
type Settings = Record<string, Value>

/** per-user 一条龙槽位名（后端固定）。 */
const configName = 'MAS独立配置'
/** 「根据提升指南选择秘境」哨兵：须与 BetterGI AutoDomainTask 常量逐字一致。 */
const GUIDE = '根据提升指南选择秘境'

const sections = computed<DragonSettingSection[]>(
  () => BUILTIN_GROUP_SETTING_SECTIONS[props.group] ?? []
)
const activeTab = ref('')
watch(
  sections,
  next => {
    activeTab.value = next[0]?.title ?? ''
  },
  { immediate: true }
)

const sources = computed<Source[]>(() => [
  ...new Set<Source>([
    'dragon',
    ...sections.value.flatMap(section =>
      section.fields.map(field => field.source ?? 'dragon')
    ),
  ]),
])
const data = ref<Partial<Record<Source, Settings>>>({})
const loading = ref(false)
const loadError = ref('')
let readVersion = 0

async function load() {
  if (!sections.value.length) return
  const version = ++readVersion
  const query = { configName, groupName: props.instance }
  loading.value = true
  loadError.value = ''
  try {
    const result = await Promise.all(
      sources.value.map(
        async source =>
          [source, (await get<{ data: Settings }>(endpoints[source], query)).data] as const
      )
    )
    if (version === readVersion) data.value = Object.fromEntries(result)
  } catch (cause) {
    if (version === readVersion) loadError.value = String(cause)
  } finally {
    if (version === readVersion) loading.value = false
  }
}

watch([() => props.instance, () => props.group, props.editor.panel.configRevision], () => void load(), {
  immediate: true,
})

function fieldValue(field: DragonSettingField): Value | undefined {
  const value = data.value[field.source ?? 'dragon']?.[field.key]
  if (
    field.type === 'select' &&
    value === '0' &&
    field.options?.some(option => option.value === '') &&
    !field.options.some(option => option.value === '0')
  )
    return ''
  return value
}

function locked(field: DragonSettingField): boolean {
  if (!field.masterKey) return false
  const master = data.value[field.source ?? 'dragon']?.[field.masterKey] ?? ''
  return (master === field.masterValue) === !!field.masterInvert
}

/** 周表/每日段的整段启用开关（invert 时界面语义与存储值相反）。 */
function sectionEnabled(section: DragonSettingSection): boolean {
  const field = section.enableField
  if (!field) return true
  const raw = Boolean(fieldValue(field))
  return field.invert ? !raw : raw
}

function toggleSection(section: DragonSettingSection, checked: boolean) {
  const field = section.enableField
  if (!field) return
  write(field, field.invert ? !checked : checked)
}

/** 首领候选：存名字、显示「名-地区」（与 BGI AutoBossName 语义一致）。 */
const bossOptions = computed<Option[]>(() =>
  props.bosses.map(item => ({
    value: item.name,
    label: [item.name, item.region].filter(Boolean).join('-'),
  }))
)

function options(field: DragonSettingField): Option[] {
  if (field.type === 'strategy') return props.strategies
  if (field.type === 'boss') return bossOptions.value
  return field.options ?? []
}

const domainOptions = computed<Option[]>(() => [
  { value: GUIDE, label: t('bettergiDomainPickerGuide') },
  ...props.domains.map(item => ({
    value: item.name,
    label: [item.name, item.region].filter(Boolean).join(' · '),
  })),
])

const weeklyField = (key: string, label: string, type: DragonSettingField['type']) =>
  ({ key, label, type }) as DragonSettingField

const domainValue = (row: WeeklyDomainTableRow): Value | undefined =>
  data.value.dragon?.[row.domainKey]
const domainHit = (row: WeeklyDomainTableRow) =>
  props.domains.find(item => item.name === domainValue(row))
const isArtifactDomain = (row: WeeklyDomainTableRow): boolean =>
  domainHit(row)?.category === 'BlessDomain'

function rewards(row: WeeklyDomainTableRow): Option[] {
  const items = domainHit(row)?.rewards
  return [
    { value: '0', label: t('defaultValue') },
    ...(items?.length ? items : ['1', '2', '3']).map((label, index) => ({
      value: String(index + 1),
      label,
    })),
  ]
}

/** 奖励列可编辑：已选秘境、非提升指南、非圣遗物本。 */
function rewardEnabled(row: WeeklyDomainTableRow): boolean {
  const name = String(domainValue(row) ?? '').trim()
  if (!name || name === GUIDE) return false
  return !isArtifactDomain(row)
}

function write(field: DragonSettingField, value: Value, related: Settings = {}) {
  const source = field.source ?? 'dragon'
  const fields = { [field.key]: value, ...related }
  void runOperation(async () => {
    await post(endpoints[source], { configName, groupName: props.instance, settings: fields })
    data.value[source] = { ...data.value[source], ...fields }
  })
}

function writeRelated(field: DragonSettingField, value: Value, related: Settings) {
  write(field, value, related)
}

/** 服务端写入后刷新编辑器上下文（战斗 4 项会同步 Plan 步骤）。 */
async function refresh() {
  await load()
  await reloadContext()
}
</script>

<template>
  <div class="bettergi-settings-pane">
    <a-spin :spinning="loading" size="small">
      <a-alert v-if="loadError" type="error" show-icon :message="loadError">
        <template #action>
          <a-button size="small" @click="refresh">
            <template #icon><ReloadOutlined /></template>
            {{ t('reload') }}
          </a-button>
        </template>
      </a-alert>

      <NoData v-else-if="!sections.length" :description="t('bettergiGroupSettingsNone')" />

      <a-tabs v-else v-model:activeKey="activeTab" class="bettergi-settings-tabs">
        <a-tab-pane v-for="section in sections" :key="section.title" :tab="t(section.title)">
          <!-- 每周秘境 / 每日秘境：周表（默认 + 周一~周日） -->
          <div v-if="section.kind === 'weekly-table'" class="bettergi-weekly-wrap">
            <div class="bettergi-weekly-top">
              <a-switch
                :checked="sectionEnabled(section)"
                :disabled="disabled"
                @change="(checked: boolean) => toggleSection(section, checked)"
              />
              <span class="bettergi-weekly-label">{{ t(section.enableField?.label ?? '') }}</span>
              <a-tooltip v-if="section.enableField?.help" :title="t(section.enableField.help)">
                <QuestionCircleOutlined class="bettergi-help-icon" />
              </a-tooltip>
            </div>
            <div class="bettergi-weekly-rows">
              <div v-for="row in section.weeklyRows ?? []" :key="row.uid" class="bettergi-weekly-row">
                <span class="bettergi-weekly-row-label">{{ t(row.label) }}</span>
                <a-row :gutter="[12, 12]" align="middle">
                  <a-col :xs="24" :sm="12" :md="6">
                    <SettingInput
                      :editor="editor"
                      :field="weeklyField(row.partyKey, 'bettergiColParty', 'text')"
                      :value="data.dragon?.[row.partyKey]"
                      :disabled="disabled || !sectionEnabled(section)"
                      @change="write(weeklyField(row.partyKey, '', 'text'), $event)"
                    />
                  </a-col>
                  <a-col :xs="24" :sm="12" :md="6">
                    <SettingInput
                      :editor="editor"
                      :field="weeklyField(row.strategyKey, 'bettergiColStrategy', 'strategy')"
                      :value="data.dragon?.[row.strategyKey]"
                      :options="strategies"
                      :disabled="disabled || !sectionEnabled(section)"
                      @change="write(weeklyField(row.strategyKey, '', 'strategy'), $event)"
                    />
                  </a-col>
                  <a-col :xs="24" :sm="12" :md="6">
                    <SettingInput
                      :editor="editor"
                      :field="weeklyField(row.domainKey, 'bettergiColDomain', 'select')"
                      :value="domainValue(row)"
                      :options="domainOptions"
                      :disabled="disabled || !sectionEnabled(section)"
                      @change="
                        writeRelated(weeklyField(row.domainKey, '', 'select'), $event, {
                          [row.rewardKey]: '0',
                        })
                      "
                    />
                  </a-col>
                  <a-col :xs="24" :sm="12" :md="6">
                    <SettingInput
                      :editor="editor"
                      :field="weeklyField(row.rewardKey, 'bettergiColReward', 'select')"
                      :value="String(data.dragon?.[row.rewardKey] || '0')"
                      :options="rewards(row)"
                      :disabled="disabled || !sectionEnabled(section) || !rewardEnabled(row)"
                      @change="write(weeklyField(row.rewardKey, '', 'select'), $event)"
                    />
                  </a-col>
                </a-row>
                <a-row v-if="row.runKey" :gutter="[12, 0]">
                  <a-col :xs="24">
                    <SettingInput
                      :editor="editor"
                      :field="weeklyField(row.runKey, 'bettergiColRun', 'bool')"
                      :value="data.dragon?.[row.runKey] ?? true"
                      :disabled="disabled || !sectionEnabled(section)"
                      @change="write(weeklyField(row.runKey, '', 'bool'), $event)"
                    />
                  </a-col>
                </a-row>
              </div>
            </div>
          </div>

          <!-- 每日地脉花 / 每周地脉花：顶部开关 + 好感队输入 + 行表 -->
          <div
            v-else-if="section.kind === 'weekly-field-table' || section.kind === 'daily-leyline'"
            class="bettergi-weekly-wrap"
          >
            <div class="bettergi-weekly-top">
              <a-switch
                :checked="sectionEnabled(section)"
                :disabled="disabled"
                @change="(checked: boolean) => toggleSection(section, checked)"
              />
              <span class="bettergi-weekly-label">{{ t(section.enableField?.label ?? '') }}</span>
              <a-tooltip v-if="section.enableField?.help" :title="t(section.enableField.help)">
                <QuestionCircleOutlined class="bettergi-help-icon" />
              </a-tooltip>
            </div>
            <div v-if="section.fields.length" class="bettergi-weekly-fields">
              <SettingInput
                v-for="field in section.fields"
                :key="field.id || field.key"
                :editor="editor"
                :field="field"
                :value="fieldValue(field)"
                :disabled="disabled || !sectionEnabled(section) || locked(field)"
                @change="write(field, $event)"
              />
            </div>
            <div class="bettergi-weekly-rows">
              <div
                v-for="row in section.weeklyFieldRows ??
                (section.dailyFieldRow ? [section.dailyFieldRow] : [])"
                :key="row.uid"
                class="bettergi-weekly-row"
              >
                <span class="bettergi-weekly-row-label">{{ t(row.label) }}</span>
                <a-row :gutter="[12, 12]" align="middle">
                  <a-col
                    v-for="field in row.fields"
                    :key="field.key"
                    :xs="24"
                    :sm="12"
                    :md="6"
                  >
                    <SettingInput
                      :editor="editor"
                      :field="field"
                      :value="fieldValue(field)"
                      :options="options(field)"
                      :disabled="disabled || !sectionEnabled(section)"
                      @change="write(field, $event)"
                    />
                  </a-col>
                </a-row>
              </div>
            </div>
          </div>

          <!-- 普通分组：字段列表 -->
          <div v-else class="bettergi-settings-fields">
            <SettingInput
              v-for="field in section.fields"
              :key="field.id || field.key"
              :editor="editor"
              :field="field"
              :value="fieldValue(field)"
              :options="options(field)"
              :disabled="disabled || locked(field)"
              @change="write(field, $event)"
            />
          </div>
        </a-tab-pane>
      </a-tabs>
    </a-spin>
  </div>
</template>

<style scoped>
.bettergi-settings-pane {
  width: 100%;
}

.bettergi-settings-tabs :deep(.ant-tabs-nav) {
  margin-bottom: 10px;
}

.bettergi-settings-fields {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bettergi-weekly-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bettergi-weekly-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bettergi-weekly-label {
  font-weight: 600;
}

.bettergi-weekly-fields {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bettergi-weekly-rows {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bettergi-weekly-row {
  padding: 10px 12px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-fill-quaternary);
}

.bettergi-weekly-row-label {
  display: inline-block;
  margin-bottom: 8px;
  font-weight: 600;
  color: var(--ant-color-text);
}

.bettergi-help-icon {
  color: var(--ant-color-text-tertiary);
  cursor: help;
}
</style>
