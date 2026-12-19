<script setup lang="ts">
import { computed, ref } from 'vue'
import draggable from 'vuedraggable'
import {
  CopyOutlined,
  DeleteOutlined,
  DownOutlined,
  EditOutlined,
  FolderOpenOutlined,
  HolderOutlined,
  PlusOutlined,
} from '@ant-design/icons-vue'
import { NoData, SectionCard, SwitchTile } from '@auto-mas/ui'
import type { UserActions } from './userActions'
import type { Boss, Domain, Option } from '../../shared/api'
import { type Value } from '../../shared/operations'
import { saveTaskFields } from '../../shared/taskFields'
import {
  type DragonSettingField,
  LEY_LINE_COUNTRY_OPTIONS,
  LEY_LINE_TYPE_OPTIONS,
} from '../../shared/groupSettingsSchema'
import { move, parseList } from '../../shared/queue'
import type { OpenTarget } from './useCatalogs'
import SettingInput from './SettingInput.vue'
import { usePopupContainer } from '../../shared/popup'
import SettingsPicker from './SettingsPicker.vue'
import StrategyPickerModal from './StrategyPickerModal.vue'

const pluginPopupContainer = usePopupContainer()

type Scene = 'domain' | 'leyline' | 'boss'
type Condition = Record<string, string>
type Team = {
  name: string
  strategy: string
  note: string
  enabled: boolean
  scenes: Record<Scene, Condition[]>
}

/**
 * 队伍配置：位于「任务配置」下方，胶囊开关控制启停；
 * 开启后按「战斗场景」为战斗任务选队（对齐 v5.10.0-beta.1 `BettergiTeamSettings.vue`）。
 */
const props = defineProps<{
  editor: UserActions
  strategies: Option[]
  domains: Domain[]
  /** 自动首领讨伐的候选首领（后端扫描 BGI 路径资产得出，新增首领无需改前端） */
  bosses: Boss[]
  disabled: boolean
  t: (key: string) => string
  /** 打开 BetterGI 目录（「打开策略目录」用；缺省时不渲染该按钮） */
  openTarget?: (key: OpenTarget) => void
}>()

const { runOperation } = props.editor
const config = props.editor.values
/** 模板内直接调用（词表前缀由页面翻译函数补全） */
const t = props.t
const editor = props.editor
const disabled = computed(() => props.disabled)

const oneDragon = computed(() => config.value.OneDragon ?? {})
const rows = computed(() => parseList<Team>(oneDragon.value.Teams))
const draft = ref<Team>()
const index = ref<number>()
const modalOpen = ref(false)
const validation = ref('')
const activeScene = ref<Scene>('domain')

const scenes: { kind: Scene; label: string; add: string }[] = [
  { kind: 'domain', label: 'bettergiTeamSceneDomainTab', add: 'bettergiTeamSceneAddDomain' },
  { kind: 'leyline', label: 'bettergiTeamSceneLeylineTab', add: 'bettergiTeamSceneAddLeyline' },
  { kind: 'boss', label: 'bettergiTeamSceneBossTab', add: 'bettergiTeamSceneAddBoss' },
]

function options(values: string[]): Option[] {
  return [...new Set(values)].filter(Boolean).map(value => ({ value, label: value }))
}

/** select 候选前补一个「默认」空值档（与 SettingInput 的默认项同口径）。 */
const withDefault = (choices: Option[]): Option[] => [
  { value: '', label: t('defaultValue') },
  ...choices,
]
const bossRegions = computed(() => options(props.bosses.map(item => item.region)))
const domainRegions = computed(() => options(props.domains.map(item => item.region)))

const empty = (): Team => ({
  name: '',
  strategy: '',
  note: '',
  enabled: true,
  scenes: { domain: [], leyline: [], boss: [] },
})

/** 弹窗表单的绑定源：`draft` 未就绪时给一份空壳，避免模板里满地可选链。 */
const form = computed<Team>(() => draft.value ?? empty())

const teamStrategyField: DragonSettingField = {
  key: 'strategy',
  label: 'bettergiTeamStrategyColumn',
  type: 'strategy',
}

/** 队伍策略：空值为「默认」，其余按策略列表显示名称，沿用旧下拉的兜底展示。 */
function strategyLabel(value?: string): string {
  const raw = String(value ?? '')
  if (!raw) return t('defaultValue')
  return props.strategies.find(item => item.value === raw)?.label ?? raw
}

/** 表格行和编辑弹窗共用同一个策略挑选弹窗，仅写入目标不同。 */
const strategyPickerOpen = ref(false)
const strategyTarget = ref<{ kind: 'draft' } | { kind: 'row'; index: number } | null>(null)
const pickedStrategyCurrent = computed(() => {
  const target = strategyTarget.value
  if (target?.kind === 'draft') return draft.value?.strategy ?? ''
  if (target?.kind === 'row') return rows.value[target.index]?.strategy ?? ''
  return ''
})
const pickedStrategyOptions = computed<Option[]>(() => {
  const list: Option[] = [{ value: '', label: t('defaultValue') }]
  const current = pickedStrategyCurrent.value
  if (current && !props.strategies.some(item => item.value === current)) {
    list.push({ value: current, label: current })
  }
  return [...list, ...props.strategies.filter(item => item.value)]
})

function openDraftStrategyPicker() {
  strategyTarget.value = { kind: 'draft' }
  strategyPickerOpen.value = true
}

function openRowStrategyPicker(at: number) {
  strategyTarget.value = { kind: 'row', index: at }
  strategyPickerOpen.value = true
}

function setRowStrategy(at: number, value: string) {
  if (rows.value[at]?.strategy === value) return
  persist(
    rows.value.map((row, index) => (index === at ? { ...row, strategy: value } : row))
  )
}

function clearDraftStrategy() {
  if (draft.value) draft.value.strategy = ''
}

function selectTeamStrategy(value: string) {
  const target = strategyTarget.value
  strategyPickerOpen.value = false
  if (target?.kind === 'draft') {
    if (draft.value) draft.value.strategy = value
  } else if (target?.kind === 'row') {
    setRowStrategy(target.index, value)
  }
}

function update(fields: Record<string, Value>) {
  void runOperation(async () => {
    await saveTaskFields(editor, fields)
  })
}

function persist(next: Team[]) {
  update({ Teams: JSON.stringify(next) })
}

function edit(at?: number) {
  index.value = at
  validation.value = ''
  activeScene.value = 'domain'
  const row = at === undefined ? empty() : (JSON.parse(JSON.stringify(rows.value[at])) as Team)
  row.scenes = { ...empty().scenes, ...row.scenes }
  draft.value = row
  modalOpen.value = true
}

function closeModal() {
  modalOpen.value = false
  draft.value = undefined
}

/** 拖拽排序：只算新顺序，`@end` 时整表落库（与队列列表同口径）。 */
function onDragEnd(event: { oldIndex?: number; newIndex?: number }) {
  const { oldIndex, newIndex } = event
  if (oldIndex == null || newIndex == null || oldIndex === newIndex) return
  if (disabled.value) return
  persist(move(rows.value, oldIndex, newIndex))
}

/** 行内场景摘要：把已配条件渲染成标签（与 v5.10.0-beta.1 一致）。 */
function sceneTags(team: Team): { key: string; text: string }[] {
  const tags: { key: string; text: string }[] = []
  const push = (kind: Scene, condition: Condition) => {
    const text =
      kind === 'domain'
        ? [condition.region, condition.domain].filter(Boolean).join(' / ')
        : kind === 'leyline'
          ? [condition.country, condition.type].filter(Boolean).join(' / ')
          : [condition.region, condition.boss].filter(Boolean).join(' / ')
    if (text) tags.push({ key: `${kind}:${text}`, text })
  }
  for (const condition of team.scenes.domain ?? []) push('domain', condition)
  for (const condition of team.scenes.leyline ?? []) push('leyline', condition)
  for (const condition of team.scenes.boss ?? []) push('boss', condition)
  return tags
}

function submit() {
  if (!draft.value) return
  const name = draft.value.name.trim()
  if (!name) {
    validation.value = t('bettergiTeamNameRequired')
    return
  }
  const editing = index.value
  if (rows.value.some((row, at) => at !== editing && row.name === name)) {
    validation.value = t('bettergiTeamNameExists')
    return
  }
  const scenes = draft.value.scenes
  const team: Team = {
    ...draft.value,
    name,
    scenes: {
      domain: scenes.domain.filter(condition => condition.domain?.trim()),
      leyline: scenes.leyline.filter(
        condition => condition.country?.trim() && condition.type?.trim()
      ),
      boss: scenes.boss.filter(condition => condition.boss?.trim()),
    },
  }
  const next =
    editing === undefined
      ? [...rows.value, team]
      : rows.value.map((row, at) => (at === editing ? team : row))
  void runOperation(async () => {
    await saveTaskFields(editor, { Teams: JSON.stringify(next) })
    // 只有落库成功才关弹窗：失败时保留草稿让用户接着改
    closeModal()
  })
}

function toggle(at: number, enabled: boolean) {
  persist(rows.value.map((row, idx) => (idx === at ? { ...row, enabled } : row)))
}

function regionOptions(scene: Scene, current?: string): Option[] {
  const base = scene === 'domain' ? domainRegions.value : bossRegions.value
  const list: Option[] = [{ value: '', label: t('choose') }]
  for (const item of base) list.push({ value: item.value, label: item.value })
  if (current && !base.some(item => item.value === current)) list.push({ value: current, label: current })
  return list
}

function changeRegion(condition: Condition, nextRegion: string) {
  condition.region = nextRegion
  delete condition.domain
  delete condition.reward
  delete condition.boss
}

function changeDomain(condition: Condition, domain: Value) {
  condition.domain = String(domain)
  delete condition.reward
}

const domainsInRegion = (region?: string): Option[] =>
  options(
    props.domains.filter(item => !region || item.region === region).map(item => item.name)
  )

const rewardsOf = (domain?: string): Option[] =>
  options(props.domains.find(item => item.name === domain)?.rewards ?? [])

const bossesInRegion = (region?: string): Option[] =>
  props.bosses
    .filter(item => !region || item.region === region)
    .map(item => ({
      value: item.name,
      label: [item.name, item.region].filter(Boolean).join('-'),
    }))
</script>

<template>
  <SectionCard variant="plain" :title="t('bettergiTeamConfig')">
    <div class="bgi-stack">
      <SwitchTile
        :title="t('bettergiTeamConfig')"
        :description="t(oneDragon.IfUseTeams ? 'bettergiTeamGeneralHint' : 'bettergiTeamOffTip')"
        :checked="!!oneDragon.IfUseTeams"
        :disabled="disabled"
        @update:checked="(checked: boolean) => update({ IfUseTeams: checked })"
      />

      <div v-if="oneDragon.IfUseTeams" class="bgi-stack">
        <div class="bgi-team-toolbar">
          <a-button type="primary" :disabled="disabled" @click="edit()">
            <template #icon><PlusOutlined /></template>
            {{ t('bettergiTeamAdd') }}
          </a-button>
          <a-button v-if="openTarget" :disabled="disabled" @click="openTarget('autoFight')">
            <template #icon><FolderOpenOutlined /></template>
            {{ t('bettergiTeamOpenStrategyDir') }}
          </a-button>
        </div>

        <NoData v-if="!rows.length" :description="t('bettergiTeamEmpty')" />
        <div v-else class="bgi-team-table" role="table">
          <div class="bgi-team-table-header" role="row">
            <span role="columnheader" />
            <span role="columnheader">{{ t('bettergiTeamEnabledColumn') }}</span>
            <span role="columnheader">{{ t('bettergiTeamNameColumn') }}</span>
            <span role="columnheader">{{ t('bettergiTeamStrategyColumn') }}</span>
            <span role="columnheader">{{ t('bettergiTeamNoteColumn') }}</span>
            <span role="columnheader">{{ t('bettergiTeamSceneColumn') }}</span>
            <span role="columnheader">{{ t('bettergiTeamActionsColumn') }}</span>
          </div>
          <draggable
            :model-value="rows"
            item-key="name"
            handle=".bgi-team-drag"
            :animation="200"
            :disabled="disabled || modalOpen"
            class="bgi-team-list"
            role="rowgroup"
            @end="onDragEnd"
          >
            <template #item="{ element, index: at }: { element: Team; index: number }">
              <div
                class="bgi-team-row"
                role="row"
                :class="{
                  'bgi-team-row--selected': modalOpen && index === at,
                  'bgi-team-row--disabled': element.enabled === false,
                }"
              >
                <span class="bgi-team-drag" :title="t('bettergiTeamDragTip')" role="cell">
                  <HolderOutlined />
                </span>
                <span class="bgi-team-enabled" role="cell">
                  <a-checkbox
                    :checked="element.enabled !== false"
                    :disabled="disabled"
                    @change="
                      (event: { target: { checked: boolean } }) =>
                        toggle(at, event.target.checked)
                    "
                  />
                </span>
                <button
                  type="button"
                  class="bgi-team-title"
                  role="cell"
                  :disabled="disabled"
                  @click="edit(at)"
                >
                  {{ element.name }}
                </button>
                <div class="bgi-team-strategy" role="cell">
                  <button
                    type="button"
                    class="bgi-team-strategy-button"
                    :disabled="disabled"
                    :title="strategyLabel(element.strategy)"
                    @click="openRowStrategyPicker(at)"
                  >
                    <span class="bgi-team-strategy-label">{{ strategyLabel(element.strategy) }}</span>
                    <DownOutlined class="bgi-team-strategy-arrow" />
                  </button>
                </div>
                <div class="bgi-team-note" role="cell">
                  <a-tag v-if="element.note" color="default">{{ element.note }}</a-tag>
                  <span v-else class="bgi-team-muted">—</span>
                </div>
                <span class="bgi-team-scenes" role="cell">
                  <a-tag
                    v-for="tag in sceneTags(element)"
                    :key="tag.key"
                    size="small"
                    class="bgi-team-scene-tag"
                  >
                    {{ tag.text }}
                  </a-tag>
                  <span v-if="!sceneTags(element).length" class="bgi-team-muted">—</span>
                </span>
                <span class="bgi-team-actions" role="cell">
                  <a-space size="small">
                    <a-tooltip :title="t('bettergiTeamEdit')">
                      <a-button size="small" :disabled="disabled" @click="edit(at)">
                        <template #icon><EditOutlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-tooltip :title="t('bettergiTeamDuplicate')">
                      <a-button
                        size="small"
                        :disabled="disabled"
                        @click="
                          persist([...rows.slice(0, at + 1), element, ...rows.slice(at + 1)])
                        "
                      >
                        <template #icon><CopyOutlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-tooltip :title="t('bettergiTeamDelete')">
                      <a-button
                        size="small"
                        danger
                        :disabled="disabled"
                        @click="persist(rows.filter((_, idx) => idx !== at))"
                      >
                        <template #icon><DeleteOutlined /></template>
                      </a-button>
                    </a-tooltip>
                  </a-space>
                </span>
              </div>
            </template>
          </draggable>
        </div>

        <a-modal
          :get-container="pluginPopupContainer"
          v-model:open="modalOpen"
          :title="index === undefined ? t('bettergiTeamAdd') : t('bettergiTeamEditTitle')"
          :width="920"
          :ok-text="t('save')"
          :cancel-text="t('cancel')"
          @ok="submit"
          @cancel="closeModal"
        >
          <div v-if="draft" class="bgi-stack">
            <!-- 显式 vertical：不依赖外层 form 的 layout，否则弹窗里会出现
                 「文字在左、控件在右」的横向排布（与左右两列不一致） -->
            <a-form layout="vertical" class="bgi-team-form">
              <a-row :gutter="[16, 0]">
                <a-col :xs="24" :md="8">
                  <a-form-item :label="t('bettergiTeamNameColumn')">
                    <a-input v-model:value="form.name" size="large" :disabled="disabled" />
                  </a-form-item>
                </a-col>
                <a-col :xs="24" :md="8">
                  <SettingsPicker
                    :editor="editor"
                    :field="teamStrategyField"
                    :value="strategyLabel(form.strategy)"
                    :disabled="disabled"
                    @pick="openDraftStrategyPicker"
                    @clear="clearDraftStrategy"
                  />
                </a-col>
                <a-col :xs="24" :md="8">
                  <a-form-item :label="t('bettergiTeamNoteColumn')">
                    <a-input v-model:value="form.note" size="large" :disabled="disabled" />
                  </a-form-item>
                </a-col>
              </a-row>
            </a-form>

            <a-alert type="info" show-icon :message="t('bettergiTeamSceneDialogTip')" />

            <a-tabs v-model:activeKey="activeScene" size="small">
              <a-tab-pane v-for="scene in scenes" :key="scene.kind" :tab="t(scene.label)">
                <div class="bgi-stack">
                  <div
                    v-for="(condition, at) in form.scenes[scene.kind]"
                    :key="at"
                    class="bgi-condition-row"
                  >
                    <template v-if="scene.kind === 'leyline'">
                      <span class="bgi-condition-label">{{ t('bettergiTeamSceneCountry') }}</span>
                      <a-select
                        class="bgi-condition-field"
                        size="large"
                        :value="condition.country ?? ''"
                        :options="withDefault(LEY_LINE_COUNTRY_OPTIONS)"
                        :disabled="disabled"
                        @change="(value: unknown) => (condition.country = String(value ?? ''))"
                      />
                      <span class="bgi-condition-label">{{ t('bettergiTeamSceneLeylineType') }}</span>
                      <a-select
                        class="bgi-condition-field"
                        size="large"
                        :value="condition.type ?? ''"
                        :options="withDefault(LEY_LINE_TYPE_OPTIONS)"
                        :disabled="disabled"
                        @change="(value: unknown) => (condition.type = String(value ?? ''))"
                      />
                    </template>
                    <template v-else>
                      <span class="bgi-condition-label">{{ t('bettergiTeamSceneRegion') }}</span>
                      <a-select
                        class="bgi-condition-field"
                        size="large"
                        :value="condition.region ?? ''"
                        :options="regionOptions(scene.kind, condition.region)"
                        :disabled="disabled"
                        @change="(value: unknown) => changeRegion(condition, String(value ?? ''))"
                      />
                      <template v-if="scene.kind === 'domain'">
                        <span class="bgi-condition-label">{{ t('bettergiTeamSceneDomain') }}</span>
                        <a-select
                          class="bgi-condition-field"
                          size="large"
                          show-search
                          option-filter-prop="label"
                          :value="condition.domain ?? ''"
                          :options="withDefault(domainsInRegion(condition.region))"
                          :disabled="disabled"
                          @change="changeDomain(condition, $event)"
                        />
                        <span class="bgi-condition-label">{{ t('bettergiColReward') }}</span>
                        <a-select
                          class="bgi-condition-field"
                          size="large"
                          :value="condition.reward ?? ''"
                          :options="withDefault(rewardsOf(condition.domain))"
                          :disabled="disabled"
                          @change="(value: unknown) => (condition.reward = String(value ?? ''))"
                        />
                      </template>
                      <template v-else>
                        <span class="bgi-condition-label">{{ t('bettergiTeamSceneBoss') }}</span>
                        <a-select
                          class="bgi-condition-field"
                          size="large"
                          show-search
                          option-filter-prop="label"
                          :value="condition.boss ?? ''"
                          :options="withDefault(bossesInRegion(condition.region))"
                          :disabled="disabled"
                          @change="(value: unknown) => (condition.boss = String(value ?? ''))"
                        />
                      </template>
                    </template>
                    <a-button
                      class="bgi-condition-remove"
                      danger
                      size="large"
                      :disabled="disabled"
                      @click="form.scenes[scene.kind].splice(at, 1)"
                    >
                      <template #icon><DeleteOutlined /></template>
                      {{ t('remove') }}
                    </a-button>
                  </div>

                  <div>
                    <a-button :disabled="disabled" @click="form.scenes[scene.kind].push({})">
                      <template #icon><PlusOutlined /></template>
                      {{ t(scene.add) }}
                    </a-button>
                  </div>
                </div>
              </a-tab-pane>
            </a-tabs>

            <a-alert v-if="validation" type="error" show-icon :message="validation" />
          </div>
        </a-modal>
        <StrategyPickerModal
          v-model:open="strategyPickerOpen"
          :t="t"
          :options="pickedStrategyOptions"
          :current="pickedStrategyCurrent"
          @select="selectTeamStrategy"
        />
      </div>
    </div>
  </SectionCard>
</template>

<style scoped>
.bgi-team-table {
  --bgi-team-columns: 28px 44px minmax(120px, 1.05fr) minmax(170px, 1.45fr) minmax(100px, 0.8fr) minmax(220px, 1.8fr) 112px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  overflow-x: auto;
  background: var(--ant-color-bg-container);
}

.bgi-team-table-header {
  display: grid;
  grid-template-columns: var(--bgi-team-columns);
  align-items: center;
  gap: 8px;
  min-width: 920px;
  padding: 9px 12px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  background: var(--ant-color-fill-quaternary, rgba(128, 128, 128, 0.06));
  color: var(--ant-color-text-secondary);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.5;
}

.bgi-team-list {
  display: flex;
  flex-direction: column;
  min-width: 920px;
}

.bgi-team-row {
  display: grid;
  grid-template-columns: var(--bgi-team-columns);
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  background: var(--ant-color-bg-container);
  transition: background 0.15s ease;
}

.bgi-team-row:hover {
  background: var(--ant-color-fill-alter, rgba(128, 128, 128, 0.04));
}

.bgi-team-row:last-child {
  border-bottom: none;
}

.bgi-team-row--selected {
  background: var(--ant-color-primary-bg, rgba(22, 119, 255, 0.08));
}

.bgi-team-row--disabled .bgi-team-title,
.bgi-team-row--disabled .bgi-team-strategy,
.bgi-team-row--disabled .bgi-team-note,
.bgi-team-row--disabled .bgi-team-scenes {
  opacity: 0.55;
}

.bgi-team-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 拖拽热区：只这一小块能拖，行内按钮与勾选不误触 */
.bgi-team-drag {
  flex: 0 0 auto;
  display: inline-flex;
  padding: 2px;
  border-radius: 4px;
  color: var(--ant-color-text-quaternary);
  cursor: grab;
}

.bgi-team-scenes {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
  min-width: 0;
  align-items: center;
}

.bgi-team-scene-tag {
  margin-inline-end: 0;
}

.bgi-team-title {
  width: 100%;
  min-width: 0;
  border: none;
  background: transparent;
  padding: 4px 0;
  color: var(--ant-color-text);
  font: inherit;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bgi-team-enabled {
  display: inline-flex;
  align-items: center;
  justify-content: flex-start;
}

.bgi-team-strategy {
  min-width: 0;
}

.bgi-team-strategy-button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  width: 100%;
  min-height: 34px;
  padding: 5px 10px;
  border: 1px solid var(--ant-color-border, #d9d9d9);
  border-radius: 6px;
  background: var(--ant-color-bg-container);
  color: var(--ant-color-text);
  font: inherit;
  line-height: 1.5;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    color 0.15s ease,
    background 0.15s ease;
}

.bgi-team-strategy-button:hover:not(:disabled) {
  border-color: var(--ant-color-primary, #1677ff);
  background: var(--ant-color-primary-bg, rgba(22, 119, 255, 0.06));
  color: var(--ant-color-primary, #1677ff);
}

.bgi-team-strategy-button:focus-visible {
  outline: 2px solid var(--ant-color-primary, #1677ff);
  outline-offset: 1px;
}

.bgi-team-strategy-button:disabled {
  cursor: not-allowed;
}

.bgi-team-strategy-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bgi-team-strategy-arrow {
  flex: none;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
}

.bgi-team-note {
  display: flex;
  align-items: center;
  min-width: 0;
}

.bgi-team-note :deep(.ant-tag) {
  max-width: 100%;
  margin-inline-end: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bgi-team-actions {
  display: inline-flex;
  justify-content: flex-end;
  min-width: 0;
}

.bgi-team-muted {
  color: var(--ant-color-text-quaternary, rgba(0, 0, 0, 0.25));
}
/* 场景条件行：标签固定、控件等宽铺开，长标签不换行（避免控件被挤到下一行） */
.bgi-condition-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-fill-quaternary);
}

.bgi-condition-label {
  flex: 0 0 auto;
  white-space: nowrap;
  color: var(--ant-color-text-secondary);
}

.bgi-condition-field {
  flex: 1 1 0;
  min-width: 0;
}

.bgi-condition-remove {
  flex: 0 0 auto;
}
</style>
