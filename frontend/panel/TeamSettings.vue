<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  CopyOutlined,
  DeleteOutlined,
  PlusOutlined,
  SaveOutlined,
} from '@ant-design/icons-vue'
import { SectionCard, SwitchTile } from '@auto-mas/ui'
import type { Domain, Editor, Option, Value } from './bridge'
import {
  AUTO_BOSS_CATALOG,
  LEY_LINE_COUNTRY_OPTIONS,
  LEY_LINE_TYPE_OPTIONS,
} from './groupSettingsSchema'
import { move, parseList } from './queue'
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

const props = defineProps<{
  editor: Editor
  strategies: Option[]
  domains: Domain[]
}>()
const { config, disabled, t, run, save } = props.editor

const oneDragon = computed(() => config.value.OneDragon ?? {})
const rows = computed(() => parseList<Team>(oneDragon.value.Teams))
const draft = ref<Team>()
const index = ref<number>()
const validation = ref('')
const activeScene = ref<Scene>('domain')

const scenes: { kind: Scene; label: string; add: string }[] = [
  { kind: 'domain', label: 'bettergiTeamSceneDomainTab', add: 'bettergiTeamSceneAddDomain' },
  { kind: 'leyline', label: 'bettergiTeamSceneLeylineTab', add: 'bettergiTeamSceneAddLeyline' },
  { kind: 'boss', label: 'bettergiTeamSceneBossTab', add: 'bettergiTeamSceneAddBoss' },
]
const options = (items: string[]) =>
  [...new Set(items)].filter(Boolean).map(value => ({ value, label: value }))
const bossRegions = options(AUTO_BOSS_CATALOG.map(item => item.region))
const domainRegions = computed(() => options(props.domains.map(item => item.region)))

const draftStrategyOptions = computed(() => {
  const list: Option[] = [{ value: '', label: t('defaultValue') }]
  if (
    draft.value?.strategy &&
    !props.strategies.some(item => item.value === draft.value?.strategy)
  ) {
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

function update(fields: Record<string, Value>) {
  void run(() => save('OneDragon', fields))
}
const persist = (nextRows: Team[]) => update({ Teams: JSON.stringify(nextRows) })

function edit(at?: number) {
  index.value = at
  validation.value = ''
  activeScene.value = 'domain'
  const row = at === undefined ? empty() : (JSON.parse(JSON.stringify(rows.value[at])) as Team)
  row.scenes = { ...empty().scenes, ...row.scenes }
  draft.value = row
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
  const draftScenes = draft.value.scenes
  const team: Team = {
    ...draft.value,
    name,
    scenes: {
      domain: draftScenes.domain.filter(condition => condition.domain?.trim()),
      leyline: draftScenes.leyline.filter(
        condition => condition.country?.trim() && condition.type?.trim()
      ),
      boss: draftScenes.boss.filter(condition => condition.boss?.trim()),
    },
  }
  const next =
    editing === undefined
      ? [...rows.value, team]
      : rows.value.map((row, at) => (at === editing ? team : row))
  void run(async () => {
    await save('OneDragon', { Teams: JSON.stringify(next) })
    draft.value = undefined
  })
}

function toggle(at: number, enabled: boolean) {
  persist(rows.value.map((row, idx) => (idx === at ? { ...row, enabled } : row)))
}

function regionOptionsFor(scene: Scene, current?: string) {
  const base = scene === 'domain' ? domainRegions.value : bossRegions
  const list: Option[] = [{ value: '', label: t('choose') }]
  for (const item of base) list.push({ value: item.value, label: t(item.label) })
  if (current && !base.some(item => item.value === current)) {
    list.push({ value: current, label: current })
  }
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
</script>

<template>
  <SectionCard variant="plain" :title="t('bettergiTeamConfig')">
    <div class="bgi-stack">
      <a-row :gutter="[16, 0]">
        <a-col :xs="24" :md="12">
          <SettingInput
            :editor="editor"
            :field="{ key: 'PartyName', label: 'bettergiBattleParty', type: 'text' }"
            :value="oneDragon.PartyName"
            :disabled="disabled"
            @change="update({ PartyName: $event })"
          />
        </a-col>
        <a-col :xs="24" :md="12">
          <SettingInput
            :editor="editor"
            :field="{
              key: 'AutoBossStrategyName',
              label: 'bettergiBattleStrategy',
              type: 'strategy',
            }"
            :value="oneDragon.AutoBossStrategyName"
            :options="strategies"
            :disabled="disabled"
            @change="update({ AutoBossStrategyName: $event })"
          />
        </a-col>
      </a-row>

      <SwitchTile
        :title="t('bettergiTeamConfig')"
        :description="
          t(oneDragon.IfUseTeams ? 'bettergiTeamGeneralHint' : 'bettergiTeamOffTip')
        "
        :checked="!!oneDragon.IfUseTeams"
        :disabled="disabled"
        @update:checked="(checked: boolean) => update({ IfUseTeams: checked })"
      />

      <div v-if="oneDragon.IfUseTeams" class="bgi-stack">
        <div v-if="rows.length" class="bgi-queue-panel">
          <div
            v-for="(row, at) in rows"
            :key="at"
            class="bgi-queue-row"
            :class="{
              'bgi-queue-row--selected': !!draft && index === at,
              'bgi-queue-row--disabled': row.enabled === false,
            }"
          >
            <a-checkbox
              :checked="row.enabled !== false"
              :disabled="disabled"
              @change="
                (e: { target: { checked: boolean } }) => toggle(at, e.target.checked)
              "
            />
            <button type="button" class="bgi-queue-title" :disabled="disabled" @click="edit(at)">
              {{ row.name }}
            </button>
            <a-tag v-if="row.note" color="default">{{ row.note }}</a-tag>
            <a-space size="small">
              <a-button
                size="small"
                :disabled="disabled || at === 0 || !!draft"
                @click="persist(move(rows, at, at - 1))"
              >
                <template #icon><ArrowUpOutlined /></template>
              </a-button>
              <a-button
                size="small"
                :disabled="disabled || at === rows.length - 1 || !!draft"
                @click="persist(move(rows, at, at + 1))"
              >
                <template #icon><ArrowDownOutlined /></template>
              </a-button>
              <a-button
                size="small"
                :disabled="disabled || !!draft"
                @click="persist([...rows.slice(0, at + 1), row, ...rows.slice(at + 1)])"
              >
                <template #icon><CopyOutlined /></template>
              </a-button>
              <a-button
                size="small"
                danger
                :disabled="disabled || !!draft"
                @click="persist(rows.filter((_, idx) => idx !== at))"
              >
                <template #icon><DeleteOutlined /></template>
              </a-button>
            </a-space>
          </div>
        </div>

        <div v-if="!draft">
          <a-button type="primary" :disabled="disabled" @click="edit()">
            <template #icon><PlusOutlined /></template>
            {{ t('bettergiTeamAdd') }}
          </a-button>
        </div>

        <a-card v-else size="small">
          <div class="bgi-stack">
            <a-row :gutter="[16, 0]">
              <a-col :xs="24" :md="8">
                <a-form-item :label="t('bettergiTeamNameColumn')">
                  <a-input v-model:value="draft.name" size="large" :disabled="disabled" />
                </a-form-item>
              </a-col>
              <a-col :xs="24" :md="8">
                <a-form-item :label="t('bettergiBattleStrategy')">
                  <a-select
                    v-model:value="draft.strategy"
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
                  <a-input v-model:value="draft.note" size="large" :disabled="disabled" />
                </a-form-item>
              </a-col>
            </a-row>

            <a-alert type="info" show-icon :message="t('bettergiTeamSceneDialogTip')" />

            <a-tabs v-model:activeKey="activeScene" size="small">
              <a-tab-pane v-for="scene in scenes" :key="scene.kind" :tab="t(scene.label)">
                <div class="bgi-stack">
                  <div
                    v-for="(condition, at) in draft.scenes[scene.kind]"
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
                              :options="regionOptionsFor(scene.kind, condition.region)"
                              :disabled="disabled"
                              @change="(val: unknown) => changeRegion(condition, String(val ?? ''))"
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
                              :options="
                                options(
                                  domains
                                    .filter(
                                      item => !condition.region || item.region === condition.region
                                    )
                                    .map(item => item.name)
                                )
                              "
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
                              :options="
                                options(
                                  domains.find(item => item.name === condition.domain)?.rewards ??
                                    []
                                )
                              "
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
                            :options="
                              AUTO_BOSS_CATALOG.filter(
                                item => !condition.region || item.region === condition.region
                              ).map(item => ({ value: item.name, label: item.label }))
                            "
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
                            @click="draft.scenes[scene.kind].splice(at, 1)"
                          >
                            <template #icon><DeleteOutlined /></template>
                            {{ t('remove') }}
                          </a-button>
                        </a-form-item>
                      </a-col>
                    </a-row>
                  </div>

                  <div>
                    <a-button :disabled="disabled" @click="draft.scenes[scene.kind].push({})">
                      <template #icon><PlusOutlined /></template>
                      {{ t(scene.add) }}
                    </a-button>
                  </div>
                </div>
              </a-tab-pane>
            </a-tabs>

            <a-alert v-if="validation" type="error" show-icon :message="validation" />

            <a-space>
              <a-button type="primary" :disabled="disabled" @click="submit">
                <template #icon><SaveOutlined /></template>
                {{ t('save') }}
              </a-button>
              <a-button @click="draft = undefined">{{ t('cancel') }}</a-button>
            </a-space>
          </div>
        </a-card>
      </div>
    </div>
  </SectionCard>
</template>
