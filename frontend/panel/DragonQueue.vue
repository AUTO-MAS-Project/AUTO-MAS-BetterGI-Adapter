<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import draggable from 'vuedraggable'
import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  ClearOutlined,
  CopyOutlined,
  DeleteOutlined,
  HolderOutlined,
  PlusOutlined,
  ReloadOutlined,
} from '@ant-design/icons-vue'
import { ConfirmActionButton, NoData, SectionCard, SwitchTile } from '@auto-mas/ui'
import type { Domain, Editor, Option, Value } from './bridge'
import {
  builtins,
  combat,
  move,
  parseList,
  planSteps,
  stepName,
  type Entry,
  type Group,
  type Kind,
} from './queue'
import GroupSettings from './GroupSettings.vue'
import GroupProjects from './GroupProjects.vue'

const { editor, strategies, domains } = defineProps<{
  editor: Editor
  strategies: Option[]
  domains: Domain[]
}>()
const { config, context, t, get, request, disabled, save, run, reloadContext } = editor

type Catalog = { label: string; kind: Kind; options: Option[] }
type Tree = { name: string; files: string[]; dirs: Tree[] }

const slots = ref<Catalog[]>([])
const categories = [
  { kind: 'builtin', label: 'builtin', options: [] },
  { kind: 'custom', label: 'bettergiGroupKindCustom', options: [] },
  { kind: 'scriptgroup', label: 'bettergiGroupKindScriptGroup', options: [] },
  { kind: 'js', label: 'bettergiGroupKindJs', options: [] },
  { kind: 'pathing', label: 'bettergiGroupKindPathing', options: [] },
  { kind: 'keymouse', label: 'bettergiGroupKindKeyMouse', options: [] },
] satisfies Catalog[]

const catalogs = computed<Catalog[]>(() =>
  categories.map(category => ({
    ...category,
    options:
      category.kind === 'builtin'
        ? Object.entries(builtins).map(([value, key]) => ({ value, label: t(key) }))
        : (slots.value.find(item => item.kind === category.kind)?.options ?? []),
  }))
)
const kindOptions = computed(() =>
  catalogs.value.map(entry => ({ value: entry.kind, label: t(entry.label) }))
)

const loading = ref(false)
const catalogError = ref('')
const pickedKind = ref<Kind>('builtin')
const pickedName = ref<string>()
const candidates = computed(
  () => catalogs.value.find(category => category.kind === pickedKind.value)?.options ?? []
)

const selectedId = ref<number>()
const displayNameDraft = ref('')
const suffixDraft = ref('')

const oneDragon = computed(() => config.value.OneDragon ?? {})
const custom = computed(() => parseList<Group>(oneDragon.value.CustomGroups))
const groups = computed(() => parseList<string>(oneDragon.value.Groups))
const steps = computed(() => planSteps(context.value?.plan ?? ''))

const rows = computed<Entry[]>(() => {
  const stored = parseList<Entry>(oneDragon.value.Queue)
  const primary =
    stored.length || !groups.value.length
      ? stored
      : Object.keys(builtins).map(name => ({ name, kind: 'builtin' as const }) as Entry)
  const variants = primary.filter(row => row.name !== '__mas_stamina_combat__')
  let next = Math.max(0, ...variants.map(row => row.uid ?? 0))
  const queue = variants.map(row => {
    const kind = Object.hasOwn(builtins, row.name)
      ? 'builtin'
      : row.kind && row.kind !== 'builtin' && row.kind !== 'custom'
        ? row.kind
        : sourceKind(row.name)
    return { ...row, kind, uid: row.uid ?? ++next }
  })
  if (oneDragon.value.IfUseCustomGroups) {
    for (const row of custom.value) {
      if (!queue.some(item => item.name === row.name)) {
        queue.push({ ...row, kind: sourceKind(row.name), uid: ++next })
      }
    }
  }
  return queue
})

const selected = computed(() => rows.value.find(row => row.uid === selectedId.value))
watch(
  selected,
  next => {
    displayNameDraft.value = next?.displayName ?? ''
    suffixDraft.value = next?.suffix ?? ''
  },
  { immediate: true }
)

const draggableRows = computed({
  get: () => rows.value,
  set: (next: Entry[]) => {
    if (disabled.value) return
    void run(() => persist(next))
  },
})

function sourceKind(name: string): Kind {
  return (
    slots.value.find(
      category =>
        category.kind !== 'custom' && category.options.some(option => option.value === name)
    )?.kind ?? 'custom'
  )
}

function flatten(nodes: Tree[], parent = ''): Option[] {
  return nodes.flatMap(node => {
    const prefix = `${parent}${node.name}/`
    return [
      ...node.files.map(file => ({
        value: prefix + file.replace(/\.json$/i, ''),
        label: prefix + file,
      })),
      ...flatten(node.dirs, prefix),
    ]
  })
}

async function loadCatalogs() {
  if (!context.value?.rootConfigured || loading.value) return
  loading.value = true
  catalogError.value = ''
  const options = (path: string) => get<{ data: Option[] }>(path).then(result => result.data)
  const results = await Promise.allSettled([
    get<{ data: Group[] }>('one-dragon/custom-groups', {
      configName: 'MAS独立配置',
      useMasConfig: 'true',
    }).then(result => result.data.map(row => ({ value: row.name, label: row.name }))),
    options('script-groups'),
    options('js-scripts'),
    get<{ dirs: Tree[] }>('auto-pathing-tree').then(result => flatten(result.dirs)),
    options('key-mouse-scripts'),
  ])
  slots.value = categories.slice(1).flatMap((category, index) => {
    const result = results[index]
    if (result.status === 'fulfilled') return [{ ...category, options: result.value }]
    catalogError.value = String(result.reason)
    return slots.value.filter(item => item.kind === category.kind)
  })
  loading.value = false
}

watch([() => context.value?.rootConfigured, editor.revision], () => void loadCatalogs(), {
  immediate: true,
})

function label(row: Entry) {
  const base =
    row.displayName ||
    catalogs.value
      .find(item => item.kind === row.kind)
      ?.options.find(item => item.value === row.name)?.label ||
    row.name
  return row.suffix ? `${base} · ${row.suffix}` : base
}

function enabled(row: Entry) {
  if (row.kind !== 'builtin')
    return row.enabled ?? custom.value.find(item => item.name === row.name)?.enabled ?? true
  if (!groups.value.includes(row.name)) return false
  if (!combat.has(row.name)) return true
  return (
    steps.value.find(step => step.name === stepName(row, rows.value, steps.value))?.enabled !==
    false
  )
}

function isCustom(row: Entry) {
  return row.kind === 'custom' || row.kind === 'js' || row.kind === 'scriptgroup'
}

function setCustomGroups(checked: boolean) {
  void run(async () => {
    const next =
      custom.value.length || !checked
        ? custom.value
        : (
            await get<{ data: Group[] }>('one-dragon/custom-groups', {
              configName: 'MAS独立配置',
              useMasConfig: 'true',
            })
          ).data
    await save('OneDragon', { IfUseCustomGroups: checked, CustomGroups: JSON.stringify(next) })
  })
}

async function persist(next: Entry[], fields: Record<string, Value> = {}) {
  await reloadContext()
  const batch = next.map(row => {
    const name = stepName(row, rows.value, steps.value)
    if (row.kind === 'builtin') {
      return { ...row, step: undefined, planUid: steps.value.find(step => step.name === name)?.uid }
    }
    return {
      ...row,
      step: name === row.name ? undefined : name,
      enabled: row.enabled ?? enabled(row),
    }
  })
  await save('OneDragon', {
    Queue: JSON.stringify(batch),
    ...(next.some(row => row.kind === 'builtin' && combat.has(row.name))
      ? { UseExecutionLayer: true }
      : {}),
    ...fields,
  })
  await reloadContext()
}

function toggle(row: Entry, checked: boolean) {
  void run(async () => {
    if (row.kind === 'builtin') {
      const group = row.name
      if (combat.has(group)) {
        const query = new URLSearchParams({
          ...editor.ids(),
          name: stepName(row, rows.value, steps.value),
          enabled: String(checked),
        })
        await request('POST', '/bettergi/one-dragon/plan/step-enabled?' + query)
        await persist(rows.value, { Groups: [...new Set([...groups.value, group])] })
      } else {
        const next = checked
          ? [...new Set([...groups.value, group])]
          : groups.value.filter(name => name !== group)
        await persist(rows.value, { Groups: next })
      }
    } else {
      await persist(
        rows.value.map(item => (item.uid === row.uid ? { ...item, enabled: checked } : item))
      )
    }
  })
}

function add(kind: Kind, name: string | undefined, alias?: Entry) {
  if (!name) return
  return run(async () => {
    const row: Entry = { kind, name, uid: Math.max(0, ...rows.value.map(item => item.uid)) + 1 }
    if (alias) {
      row.displayName = alias.displayName
      row.suffix = alias.suffix
    }
    const fields: Record<string, Value> = {}
    if (kind === 'builtin') fields.Groups = [...new Set([...groups.value, name])]
    if (isCustom(row)) {
      fields.IfUseCustomGroups = true
      fields.CustomGroups = JSON.stringify([
        ...custom.value.filter(item => item.name !== name),
        { name, enabled: true },
      ])
    }
    await persist([...rows.value, row], fields)
    selectedId.value = row.uid
    if (!alias) pickedName.value = undefined
  })
}

function remove(row: Entry) {
  void run(async () => {
    const next = rows.value.filter(item => item.uid !== row.uid)
    const fields: Record<string, Value> = {}
    if (!next.some(item => item.name === row.name)) {
      if (row.kind === 'builtin') fields.Groups = groups.value.filter(name => name !== row.name)
      if (isCustom(row))
        fields.CustomGroups = JSON.stringify(custom.value.filter(item => item.name !== row.name))
    }
    await persist(next, fields)
    if (selectedId.value === row.uid) selectedId.value = undefined
  })
}

function clear() {
  return run(async () => {
    await persist([], { Groups: [], CustomGroups: '[]' })
    selectedId.value = undefined
  })
}

function reorder(from: number, to: number) {
  if (disabled.value || from === to) return
  void run(() => persist(move(rows.value, from, to)))
}

function commitRename(row: Entry, field: 'displayName' | 'suffix', raw: string) {
  const value = raw.trim()
  if ((row[field] ?? '') === value) return
  void run(() =>
    persist(rows.value.map(item => (item.uid === row.uid ? { ...item, [field]: value } : item)))
  )
}
</script>

<template>
  <SectionCard variant="plain" :title="t('queue')">
    <template #actions>
      <a-space>
        <a-button
          size="small"
          :disabled="disabled || loading || !context?.rootConfigured"
          :loading="loading"
          @click="loadCatalogs"
        >
          <template #icon><ReloadOutlined /></template>
          {{ t('reload') }}
        </a-button>
        <ConfirmActionButton
          v-if="rows.length"
          size="small"
          danger
          tone="danger"
          :title="t('clearQueue')"
          :description="t('confirmClearQueue')"
          :ok-text="t('confirm')"
          :cancel-text="t('cancel')"
          :disabled="disabled"
          :confirm="clear"
        >
          <template #icon><ClearOutlined /></template>
          {{ t('clearQueue') }}
        </ConfirmActionButton>
      </a-space>
    </template>

    <div class="bgi-stack">
      <a-row :gutter="[12, 12]" align="bottom">
        <a-col :xs="24" :sm="7">
          <a-form-item :label="t('source')">
            <a-select
              v-model:value="pickedKind"
              size="large"
              :options="kindOptions"
              :disabled="disabled"
              @change="pickedName = undefined"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :sm="12">
          <a-form-item :label="t('bettergiEnterGroupName')">
            <a-select
              v-model:value="pickedName"
              size="large"
              show-search
              allow-clear
              option-filter-prop="label"
              :placeholder="t('choose')"
              :options="candidates"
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
              :disabled="disabled || !pickedName"
              @click="add(pickedKind, pickedName)"
            >
              <template #icon><PlusOutlined /></template>
              {{ t('add') }}
            </a-button>
          </a-form-item>
        </a-col>
      </a-row>

      <SwitchTile
        :title="t('manageCustomGroups')"
        :checked="!!oneDragon.IfUseCustomGroups"
        :disabled="disabled || !context?.rootConfigured"
        @update:checked="setCustomGroups"
      />

      <a-alert v-if="catalogError" type="error" show-icon :message="catalogError" />

      <a-row :gutter="[24, 16]">
        <a-col :xs="24" :lg="9">
          <div class="bgi-queue-panel">
            <NoData v-if="!rows.length" :description="t('emptyQueue')" />
            <draggable
              v-else
              v-model="draggableRows"
              item-key="uid"
              :animation="200"
              handle=".bgi-drag-handle"
              :disabled="disabled"
            >
              <template #item="{ element, index }: { element: Entry; index: number }">
                <div
                  class="bgi-queue-row"
                  :class="{
                    'bgi-queue-row--selected': selectedId === element.uid,
                    'bgi-queue-row--disabled': !enabled(element),
                  }"
                >
                  <span class="bgi-drag-handle" :title="t('move')">
                    <HolderOutlined />
                  </span>
                  <a-checkbox
                    :checked="enabled(element)"
                    :disabled="disabled"
                    @change="
                      (e: { target: { checked: boolean } }) => toggle(element, e.target.checked)
                    "
                  />
                  <button
                    type="button"
                    class="bgi-queue-title"
                    @click="selectedId = element.uid"
                  >
                    {{ label(element) }}
                  </button>
                  <a-space size="small">
                    <a-button
                      size="small"
                      type="text"
                      :disabled="disabled || index === 0"
                      @click="reorder(index, index - 1)"
                    >
                      <template #icon><ArrowUpOutlined /></template>
                    </a-button>
                    <a-button
                      size="small"
                      type="text"
                      :disabled="disabled || index === rows.length - 1"
                      @click="reorder(index, index + 1)"
                    >
                      <template #icon><ArrowDownOutlined /></template>
                    </a-button>
                  </a-space>
                </div>
              </template>
            </draggable>
          </div>
        </a-col>

        <a-col :xs="24" :lg="15">
          <div class="bgi-detail-panel">
            <template v-if="selected">
              <div class="bgi-detail-header">
                <h4 class="bgi-detail-title">{{ label(selected) }}</h4>
                <a-space>
                  <a-button
                    size="small"
                    :disabled="disabled"
                    @click="add(selected.kind, selected.name, selected)"
                  >
                    <template #icon><CopyOutlined /></template>
                    {{ t('duplicate') }}
                  </a-button>
                  <a-button size="small" danger :disabled="disabled" @click="remove(selected)">
                    <template #icon><DeleteOutlined /></template>
                    {{ t('remove') }}
                  </a-button>
                </a-space>
              </div>

              <a-row :gutter="[16, 0]">
                <a-col v-if="selected.kind !== 'builtin'" :xs="24" :md="12">
                  <a-form-item :label="t('bettergiRenameNameLabel')">
                    <a-input
                      v-model:value="displayNameDraft"
                      size="large"
                      :disabled="disabled"
                      @blur="commitRename(selected, 'displayName', displayNameDraft)"
                      @press-enter="commitRename(selected, 'displayName', displayNameDraft)"
                    />
                  </a-form-item>
                </a-col>
                <a-col :xs="24" :md="selected.kind !== 'builtin' ? 12 : 24">
                  <a-form-item :label="t('bettergiRenameSuffixLabel')">
                    <a-input
                      v-model:value="suffixDraft"
                      size="large"
                      :disabled="disabled"
                      @blur="commitRename(selected, 'suffix', suffixDraft)"
                      @press-enter="commitRename(selected, 'suffix', suffixDraft)"
                    />
                  </a-form-item>
                </a-col>
              </a-row>

              <template v-if="context?.rootConfigured">
                <GroupSettings
                  v-if="selected.kind === 'builtin'"
                  :key="selected.uid"
                  :editor="editor"
                  :group="selected.name"
                  :instance="stepName(selected, rows, steps)"
                  :strategies="strategies"
                  :domains="domains"
                />
                <GroupProjects
                  v-else
                  :key="selected.uid"
                  :editor="editor"
                  :row="selected"
                  :name="stepName(selected, rows, steps)"
                  :catalogs="catalogs"
                />
              </template>
            </template>
            <NoData v-else :description="t('choose')" />
          </div>
        </a-col>
      </a-row>
    </div>
  </SectionCard>
</template>
