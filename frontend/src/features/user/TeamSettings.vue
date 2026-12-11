<script setup lang="ts">
import { computed, ref } from 'vue'
import draggable from 'vuedraggable'
import {
  CopyOutlined,
  DeleteOutlined,
  EditOutlined,
  FolderOpenOutlined,
  HolderOutlined,
  PlusOutlined,
} from '@ant-design/icons-vue'
import { NoData, SectionCard, SwitchTile } from '@auto-mas/ui'
import type { UserActions } from './userActions'
import type { Domain, Option } from '../../shared/api'
import { assertSaved, configChanges, type Value } from '../../shared/operations'
import {
  AUTO_BOSS_CATALOG,
  LEY_LINE_COUNTRY_OPTIONS,
  LEY_LINE_TYPE_OPTIONS,
} from '../../shared/groupSettingsSchema'
import { move, parseList } from '../../shared/queue'
import type { OpenTarget } from './useCatalogs'
import SettingInput from './SettingInput.vue'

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
  disabled: boolean
  t: (key: string) => string
  /** 打开 BetterGI 目录（「打开策略目录」用；缺省时不渲染该按钮） */
  openTarget?: (key: OpenTarget) => void
}>()

const { panel, runOperation } = props.editor
const config = panel.values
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

const bossRegions = options(AUTO_BOSS_CATALOG.map(item => item.region))
const domainRegions = computed(() => options(props.domains.map(item => item.region)))

const draftStrategyOptions = computed<Option[]>(() => {
  const list: Option[] = [{ value: '', label: t('defaultValue') }]
  if (draft.value?.strategy && !props.strategies.some(item => item.value === draft.value?.strategy)) {
    list.push({ value: draft.value.strategy, label: draft.value.strategy })
  }
  return [...list, ...props.strategies]
})

const empty = (): Team => ({
  name: '',
  strategy: '',
  note: '',
  enabled: true,
  scenes: { domain: [], leyline: [], boss: [] },
})

/** 弹窗表单的绑定源：`draft` 未就绪时给一份空壳，避免模板里满地可选链。 */
const form = computed<Team>(() => draft.value ?? empty())

function update(fields: Record<string, Value>) {
  void runOperation(async () => {
    assertSaved(await panel.saveConfig(configChanges('OneDragon', fields)))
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
    assertSaved(await panel.saveConfig(configChanges('OneDragon', { Teams: JSON.stringify(next) })))
    // 只有落库成功才关弹窗：失败时保留草稿让用户接着改
    closeModal()
  })
}

function toggle(at: number, enabled: boolean) {
  persist(rows.value.map((row, idx) => (idx === at ? { ...row, enabled } : row)))
}

function regionOptions(scene: Scene, current?: string): Option[] {
  const base = scene === 'domain' ? domainRegions.value : bossRegions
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
  AUTO_BOSS_CATALOG.filter(item => !region || item.region === region).map(item => ({
    value: item.name,
    label: item.label,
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
        <draggable
          v-else
          :model-value="rows"
          item-key="name"
          handle=".bgi-team-drag"
          :animation="200"
          :disabled="disabled || modalOpen"
          class="bgi-team-list"
          @end="onDragEnd"
        >
          <template #item="{ element, index: at }: { element: Team; index: number }">
            <div
              class="bgi-team-row"
              :class="{
                'bgi-team-row--selected': modalOpen && index === at,
                'bgi-team-row--disabled': element.enabled === false,
              }"
            >
              <span class="bgi-team-drag" :title="t('bettergiTeamDragTip')">
                <HolderOutlined />
              </span>
              <a-checkbox
                :checked="element.enabled !== false"
                :disabled="disabled"
                @change="
                  (event: { target: { checked: boolean } }) => toggle(at, event.target.checked)
                "
              />
              <button type="button" class="bgi-team-title" :disabled="disabled" @click="edit(at)">
                {{ element.name }}
              </button>
              <a-tag v-if="element.note" color="default">{{ element.note }}</a-tag>
              <span class="bgi-team-scenes">
                <a-tag
                  v-for="tag in sceneTags(element)"
                  :key="tag.key"
                  size="small"
                  class="bgi-team-scene-tag"
                >
                  {{ tag.text }}
                </a-tag>
              </span>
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
                    @click="persist([...rows.slice(0, at + 1), element, ...rows.slice(at + 1)])"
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
            </div>
          </template>
        </draggable>

        <a-modal
          v-model:open="modalOpen"
          :title="index === undefined ? t('bettergiTeamAdd') : t('bettergiTeamEditTitle')"
          :width="760"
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
                  <a-form-item :label="t('bettergiTeamStrategyColumn')">
                    <a-select
                      v-model:value="form.strategy"
                      size="large"
                      show-search
                      option-filter-prop="label"
                      :options="draftStrategyOptions"
                      :disabled="disabled"
                    />
                  </a-form-item>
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
                    <a-row :gutter="[12, 8]" align="bottom">
                      <template v-if="scene.kind === 'leyline'">
                        <a-col :xs="24" :sm="10">
                          <SettingInput
                            :editor="editor"
                            :field="{
                              key: 'country',
                              label: 'bettergiTeamSceneCountry',
                              type: 'select',
                            }"
                            :value="condition.country"
                            :options="LEY_LINE_COUNTRY_OPTIONS"
                            :disabled="disabled"
                            @change="condition.country = String($event)"
                          />
                        </a-col>
                        <a-col :xs="24" :sm="10">
                          <SettingInput
                            :editor="editor"
                            :field="{
                              key: 'type',
                              label: 'bettergiTeamSceneLeylineType',
                              type: 'select',
                            }"
                            :value="condition.type"
                            :options="LEY_LINE_TYPE_OPTIONS"
                            :disabled="disabled"
                            @change="condition.type = String($event)"
                          />
                        </a-col>
                      </template>
                      <template v-else>
                        <a-col :xs="24" :sm="scene.kind === 'domain' ? 6 : 10">
                          <a-form-item :label="t('bettergiTeamSceneRegion')">
                            <a-select
                              size="large"
                              :value="condition.region ?? ''"
                              :options="regionOptions(scene.kind, condition.region)"
                              :disabled="disabled"
                              @change="(value: unknown) => changeRegion(condition, String(value ?? ''))"
                            />
                          </a-form-item>
                        </a-col>
                        <template v-if="scene.kind === 'domain'">
                          <a-col :xs="24" :sm="7">
                            <SettingInput
                              :editor="editor"
                              :field="{
                                key: 'domain',
                                label: 'bettergiTeamSceneDomain',
                                type: 'select',
                              }"
                              :value="condition.domain"
                              :options="domainsInRegion(condition.region)"
                              :disabled="disabled"
                              @change="changeDomain(condition, $event)"
                            />
                          </a-col>
                          <a-col :xs="24" :sm="7">
                            <SettingInput
                              :editor="editor"
                              :field="{
                                key: 'reward',
                                label: 'bettergiColReward',
                                type: 'select',
                              }"
                              :value="condition.reward"
                              :options="rewardsOf(condition.domain)"
                              :disabled="disabled"
                              @change="condition.reward = String($event)"
                            />
                          </a-col>
                        </template>
                        <a-col v-else :xs="24" :sm="10">
                          <SettingInput
                            :editor="editor"
                            :field="{
                              key: 'boss',
                              label: 'bettergiTeamSceneBoss',
                              type: 'select',
                              searchable: true,
                            }"
                            :value="condition.boss"
                            :options="bossesInRegion(condition.region)"
                            :disabled="disabled"
                            @change="condition.boss = String($event)"
                          />
                        </a-col>
                      </template>
                      <a-col :xs="24" :sm="4">
                        <a-form-item label=" ">
                          <a-button
                            danger
                            block
                            size="large"
                            :disabled="disabled"
                            @click="form.scenes[scene.kind].splice(at, 1)"
                          >
                            <template #icon><DeleteOutlined /></template>
                            {{ t('remove') }}
                          </a-button>
                        </a-form-item>
                      </a-col>
                    </a-row>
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
      </div>
    </div>
  </SectionCard>
</template>

<style scoped>
.bgi-team-list {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  overflow: hidden;
}

.bgi-team-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
}

.bgi-team-row:last-child {
  border-bottom: none;
}

.bgi-team-row--selected {
  background: var(--ant-color-primary-bg);
}

.bgi-team-row--disabled .bgi-team-title {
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
}

.bgi-team-scene-tag {
  margin-inline-end: 0;
}

.bgi-team-title {
  flex: 1;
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
</style>
