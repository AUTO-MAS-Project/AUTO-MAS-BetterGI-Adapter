<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  DeleteOutlined,
  PlusOutlined,
  ReloadOutlined,
  SaveOutlined,
} from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import { RequestError, type Editor, type Option, type Value } from './bridge'
import { move, type Entry, type Kind } from './queue'
import SettingInput from './SettingInput.vue'
import type { DragonSettingField } from './groupSettingsSchema'

type Project = {
  name: string
  folderName?: string
  status?: string
  jsScriptSettingsObject?: Record<string, Value>
} & Record<string, Value | undefined>
type Group = { projects?: Project[] } & Record<string, unknown>
type Source = { kind: Kind; label: string; options: Option[] }
type LayoutItem = {
  type?: string
  name?: string
  label?: string
  default?: Value
  options?: Array<
    string | { label?: string; name?: string; text?: string; key?: string; value?: string }
  >
}

const props = defineProps<{
  editor: Editor
  row: Entry
  name: string
  catalogs: Source[]
}>()
const { t, get, post, run, disabled, revision, report } = props.editor

const group = ref<Group>()
const loadError = ref('')
const kind = ref<Kind>('js')
const pick = ref<string>()
const index = ref<number>()
const items = ref<LayoutItem[]>([])
const readme = ref('')
const values = ref<Record<string, Value>>({})

const projects = computed(() => group.value?.projects ?? [])
const sources = computed(() =>
  props.catalogs.filter(source => ['js', 'pathing', 'keymouse'].includes(source.kind))
)
const sourceOptions = computed(() =>
  sources.value.map(source => ({ value: source.kind, label: t(source.label) }))
)
const projectOptions = computed(
  () => sources.value.find(source => source.kind === kind.value)?.options ?? []
)

let readVersion = 0
let editVersion = 0

function makeProject(sourceKind: Kind, value: string): Project {
  const parts = value.split('/')
  const file = parts.pop()
  const label = props.catalogs
    .find(source => source.kind === sourceKind)
    ?.options.find(item => item.value === value)?.label
  return {
    type: sourceKind === 'js' ? 'Javascript' : sourceKind === 'keymouse' ? 'KeyMouse' : 'Pathing',
    name: sourceKind === 'pathing' ? file + '.json' : (label ?? value),
    folderName: sourceKind === 'pathing' ? parts.join('/') : value,
    status: 'Enabled',
    schedule: 'Daily',
    runNum: 1,
  }
}

async function load() {
  const version = ++readVersion
  group.value = undefined
  loadError.value = ''
  index.value = undefined
  editVersion++
  try {
    const result = await get<{ data: Group }>('script-group/detail', { name: props.name })
    if (version === readVersion) group.value = result.data
  } catch (cause) {
    if (version !== readVersion) return
    if (cause instanceof RequestError && cause.code === 404 && props.row.kind !== 'scriptgroup') {
      group.value = {
        projects: ['js', 'pathing', 'keymouse'].includes(props.row.kind)
          ? [makeProject(props.row.kind, props.row.name)]
          : [],
      }
    } else {
      loadError.value = String(cause)
    }
  }
}

watch(
  () => props.name,
  () => void load(),
  { immediate: true }
)
watch(revision, () => {
  if (index.value === undefined) void load()
})

async function persist(next: Project[]) {
  const updated = {
    ...group.value,
    projects: next.map((item, idx) => ({ ...item, index: idx + 1 })),
  }
  await post('script-group/save', { name: props.name, data: updated })
  group.value = updated
  index.value = undefined
  editVersion++
}

async function edit(at: number) {
  const version = ++editVersion
  const project = projects.value[at]
  index.value = at
  items.value = []
  readme.value = ''
  values.value = { ...project.jsScriptSettingsObject }
  if (project.type !== 'Javascript' || !project.folderName) return
  try {
    const query = { folder: project.folderName }
    const [layout, documentation] = await Promise.all([
      get<{ data: LayoutItem[] }>('script-settings-ui', query),
      get<{ data: string }>('script-readme', query),
    ])
    if (version !== editVersion) return
    items.value = layout.data
    readme.value = documentation.data
  } catch (cause) {
    if (version === editVersion) report(cause)
  }
}

function choices(item: LayoutItem): Option[] {
  return (item.options ?? []).map(option => {
    if (typeof option === 'string') return { value: option, label: option }
    const label = option.label ?? option.name ?? option.text ?? option.value ?? ''
    return { label, value: option.value ?? option.key ?? option.name ?? label }
  })
}

function field(item: LayoutItem): DragonSettingField {
  const itemKind = item.type?.toLowerCase() ?? ''
  let type: DragonSettingField['type'] = 'text'
  if (
    ['multi-checkbox', 'multicheckbox', 'multi_select', 'multi-select', 'multiselect'].includes(
      itemKind
    ) ||
    Array.isArray(item.default)
  )
    type = 'multi'
  else if (
    ['checkbox', 'switch', 'bool', 'boolean', 'toggle'].includes(itemKind) ||
    typeof item.default === 'boolean'
  )
    type = 'bool'
  else if (
    item.options?.length ||
    ['select', 'dropdown', 'combo', 'combobox', 'radio'].includes(itemKind)
  )
    type = 'select'
  return {
    key: item.name ?? '',
    label: item.label ?? item.name ?? '',
    type,
    options: choices(item),
  }
}

function fieldValue(item: LayoutItem) {
  const value = values.value[item.name!] ?? item.default
  return field(item).type === 'bool' && typeof value === 'string'
    ? !['', 'false', '0', '否', 'no', 'off'].includes(value.trim().toLowerCase())
    : value
}

function addProject() {
  if (!pick.value) return
  const nextPick = pick.value
  pick.value = undefined
  void run(() => persist([...projects.value, makeProject(kind.value, nextPick)]))
}

function submit() {
  const at = index.value
  if (at === undefined) return
  void run(() =>
    persist(
      projects.value.map((item, i) =>
        i === at ? { ...item, jsScriptSettingsObject: values.value } : item
      )
    )
  )
}
</script>

<template>
  <div class="bgi-stack bgi-sub-card">
    <a-divider orientation="left">{{ t('bettergiProjectConfigTab') }}</a-divider>

    <template v-if="loadError">
      <a-alert type="error" show-icon :message="loadError">
        <template #action>
          <a-button size="small" @click="load">
            <template #icon><ReloadOutlined /></template>
            {{ t('reload') }}
          </a-button>
        </template>
      </a-alert>
    </template>
    <a-spin v-else-if="!group" />
    <div v-else class="bgi-stack">
      <a-row :gutter="[12, 12]" align="bottom">
        <a-col :xs="24" :sm="8">
          <a-form-item :label="t('source')">
            <a-select
              v-model:value="kind"
              size="large"
              :options="sourceOptions"
              :disabled="disabled"
              @change="pick = undefined"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :sm="11">
          <a-form-item :label="t('project')">
            <a-select
              v-model:value="pick"
              size="large"
              show-search
              allow-clear
              option-filter-prop="label"
              :placeholder="t('choose')"
              :options="projectOptions"
              :disabled="disabled"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :sm="5">
          <a-form-item label=" ">
            <a-button
              type="primary"
              size="large"
              block
              :disabled="disabled || !pick"
              @click="addProject"
            >
              <template #icon><PlusOutlined /></template>
              {{ t('add') }}
            </a-button>
          </a-form-item>
        </a-col>
      </a-row>

      <NoData v-if="!projects.length" :description="t('bettergiProjectEmpty')" />
      <div v-else class="bgi-queue-panel">
        <div
          v-for="(project, at) in projects"
          :key="at"
          class="bgi-queue-row"
          :class="{
            'bgi-queue-row--selected': index === at,
            'bgi-queue-row--disabled': project.status === 'Disabled',
          }"
        >
          <a-checkbox
            :checked="project.status !== 'Disabled'"
            :disabled="disabled"
            @change="
              (e: { target: { checked: boolean } }) =>
                run(() =>
                  persist(
                    projects.map((item, i) =>
                      i === at
                        ? { ...item, status: e.target.checked ? 'Enabled' : 'Disabled' }
                        : item
                    )
                  )
                )
            "
          />
          <button type="button" class="bgi-queue-title" @click="edit(at)">
            {{ project.name }}
          </button>
          <a-space size="small">
            <a-button
              size="small"
              :disabled="disabled || at === 0"
              @click="run(() => persist(move(projects, at, at - 1)))"
            >
              <template #icon><ArrowUpOutlined /></template>
            </a-button>
            <a-button
              size="small"
              :disabled="disabled || at === projects.length - 1"
              @click="run(() => persist(move(projects, at, at + 1)))"
            >
              <template #icon><ArrowDownOutlined /></template>
            </a-button>
            <a-button
              size="small"
              danger
              :disabled="disabled"
              @click="run(() => persist(projects.filter((_, i) => i !== at)))"
            >
              <template #icon><DeleteOutlined /></template>
            </a-button>
          </a-space>
        </div>
      </div>

      <a-card v-if="index !== undefined" size="small" :title="projects[index]?.name">
        <div class="bgi-stack">
          <template v-for="(item, at) in items" :key="item.name ?? at">
            <a-divider
              v-if="['separator', 'section', 'divider'].includes(item.type ?? '')"
              orientation="left"
            >
              {{ item.label }}
            </a-divider>
            <SettingInput
              v-else-if="item.name"
              :editor="editor"
              :field="field(item)"
              :value="fieldValue(item)"
              :disabled="disabled"
              @change="values[item.name] = $event"
            />
          </template>
          <NoData v-if="!items.length" :description="t('bettergiProjectNoSettingsFile')" />
          <a-collapse v-if="readme" class="bgi-collapse">
            <a-collapse-panel key="readme" :header="t('bettergiProjectReadmeTab')">
              <pre class="bgi-log-pre">{{ readme }}</pre>
            </a-collapse-panel>
          </a-collapse>
          <a-space>
            <a-button v-if="items.length" type="primary" :disabled="disabled" @click="submit">
              <template #icon><SaveOutlined /></template>
              {{ t('save') }}
            </a-button>
            <a-button @click="index = undefined">{{ t('cancel') }}</a-button>
          </a-space>
        </div>
      </a-card>
    </div>
  </div>
</template>
