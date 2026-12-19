<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  CheckCircleFilled,
  ClearOutlined,
  DeleteOutlined,
  HolderOutlined,
  PlusOutlined,
} from '@ant-design/icons-vue'
import draggable from 'vuedraggable'
import { NoData } from '@auto-mas/ui'
import type { UserActions } from './userActions'
import { RequestError, type Option } from '../../shared/api'
import type { Value } from '../../shared/operations'
import type { DragonSettingField } from '../../shared/groupSettingsSchema'
import { pathingDisplayName, type Entry } from '../../shared/queue'
import type { Catalogs, PathingTreeNode } from './useCatalogs'
import SettingInput from './SettingInput.vue'
import AddGroupModal from './AddGroupModal.vue'
import GroupAutoFightAdvanced from './GroupAutoFightAdvanced.vue'
import { usePopupContainer } from '../../shared/popup'

const pluginPopupContainer = usePopupContainer()

type Project = {
  name?: string
  folderName?: string
  index?: number
  type?: string
  status?: string
  schedule?: string
  runNum?: number
  allowJsNotification?: boolean
  allowJsHTTPHash?: string
  jsScriptSettingsObject?: Record<string, Value>
}
type GroupJson = { projects?: Project[] }
type LayoutItem = {
  type?: string
  name?: string
  label?: string
  default?: Value | string[] | boolean
  options?: Array<
    string | { label?: string; name?: string; text?: string; key?: string; value?: string }
  >
}
type Source = { value: string; label: string; options: Option[] }

/**
 * 配置组 / 脚本 / 路径 / 录制的项目编辑面板：对齐 v5.10.0-beta.1
 * `BettergiGroupProjectEditor.vue` + `BettergiGroupProjectBody.vue`，
 * 项目行可拖拽排序、双击打开「脚本配置 / 说明」弹窗。
 */
const props = defineProps<{
  editor: UserActions
  row: Entry
  /** 读写键（实例名：首实例=基名，其余=基名-uid） */
  name: string
  catalogs: Catalogs
  disabled: boolean
  t: (key: string) => string
}>()

const { get, post, runOperation } = props.editor
/** 模板内直接调用（词表前缀由页面翻译函数补全） */
const t = props.t
const disabled = computed(() => props.disabled)

const group = ref<GroupJson>()
const editorTab = ref<'projects' | 'autofight'>('projects')
const loadError = ref('')
const loading = ref(false)
const kind = ref('js')
/** 待加入的候选（可多选：一次把多个脚本/路径/录制追加进当前配置组）。 */
const pick = ref<string[]>([])
/** 「添加脚本」弹窗（复用加入一条龙的候选面板，只挑脚本类） */
const addOpen = ref(false)
const editing = ref<number>()
const modalOpen = ref(false)
const modalLoading = ref(false)
const modalSaving = ref(false)
const modalTab = ref('config')
const modalTitle = ref('')
const layout = ref<LayoutItem[]>([])
const readme = ref('')
const values = ref<Record<string, Value>>({})
const selected = ref<Set<number>>(new Set())
const anchor = ref(-1)

type Row = Project & { rowUid: number }
let rowSeq = 0
const rows = ref<Row[]>([])

const editable = computed(() => !props.disabled)

/** 地图追踪目录树 → 可加入配置组的路径候选（value 为相对路径）。 */
function flattenPathing(nodes: PathingTreeNode[]): Option[] {
  return nodes.flatMap(node => [
    ...node.files.map(file => ({ value: file, label: pathingDisplayName(file) })),
    ...flattenPathing(node.children),
  ])
}

const sources = computed<Source[]>(() => [
  { value: 'js', label: props.t('bettergiGroupKindJs'), options: props.catalogs.jsScripts.value },
  {
    value: 'pathing',
    label: props.t('bettergiGroupKindPathing'),
    options: flattenPathing(props.catalogs.pathingTreeData.value),
  },
  {
    value: 'keymouse',
    label: props.t('bettergiGroupKindKeyMouse'),
    options: props.catalogs.keyMouseScripts.value,
  },
])

const sourceOptions = computed(() =>
  sources.value.map(source => ({ value: source.value, label: source.label }))
)
const projectOptions = computed(
  () => sources.value.find(source => source.value === kind.value)?.options ?? []
)
const standalone = computed(
  () => (props.row.kind === 'js' || props.row.kind === 'pathing') && !group.value?.projects
)

function makeRow(project: Project): Row {
  return { ...project, rowUid: ++rowSeq }
}

function makeProject(sourceKind: string, value: string): Project {
  const segments = value.split('/')
  const file = segments.pop() ?? value
  const label = sources.value
    .find(source => source.value === sourceKind)
    ?.options.find(option => option.value === value)?.label
  const type =
    sourceKind === 'js' ? 'Javascript' : sourceKind === 'keymouse' ? 'KeyMouse' : 'Pathing'
  const project: Project = {
    type,
    name: sourceKind === 'pathing' ? `${file}.json` : (label ?? value),
    folderName: sourceKind === 'pathing' ? segments.join('/') : value,
    status: 'Enabled',
    schedule: 'Daily',
    runNum: 1,
  }
  // 与 v5.10.0-beta.1 的 toScriptGroupProjectRow 同口径：脚本/录制项目带上通知与
  // HTTP 哈希两个字段（缺字段时 BGI 侧按默认值走，但落库形态就与上游不一致了）。
  if (type !== 'Pathing') {
    project.allowJsNotification = true
    project.allowJsHTTPHash = ''
  }
  if (type === 'Javascript') project.jsScriptSettingsObject = {}
  return project
}

async function load() {
  loading.value = true
  loadError.value = ''
  group.value = undefined
  rows.value = []
  selected.value = new Set()
  anchor.value = -1
  editing.value = undefined
  modalOpen.value = false
  try {
    const result = await get<{ data: GroupJson }>('script-group/detail', { name: props.name })
    group.value = result.data
  } catch (cause) {
    // JS / 路径 / 录制 尚无 per-user 副本：合成为单项目配置组，便于继续追加脚本
    if (cause instanceof RequestError && cause.code === 404 && props.row.kind !== 'scriptgroup') {
      group.value = { projects: [makeProject(props.row.kind, props.row.name)] }
    } else {
      loadError.value = String(cause)
    }
  } finally {
    loading.value = false
    rows.value = (group.value?.projects ?? []).map(makeRow)
  }
}

watch(() => `${props.row.kind}:${props.name}`, () => void load(), { immediate: true })

/** 把一份行数组整份落库（projects 顺序 + 各项目设置 → per-user 副本）。 */
async function saveRows(next: Row[]) {
  const body = next.map((row, index) => {
    const { rowUid: _dropped, ...rest } = row
    void _dropped
    return { ...rest, index: index + 1 }
  })
  // 必须已经读到组详情：否则会把「读失败」当成空组，把整组覆盖成只剩这几个项目。
  if (!group.value) throw new Error(t('bettergiProjectGroupNotLoaded'))
  await post('script-group/save', {
    name: props.name,
    data: { ...group.value, projects: body },
  })
  group.value = { ...group.value, projects: body }
  rows.value = next
}

/** 落库：整份配置组 json（projects 顺序 + 各项目设置）写 per-user 副本。 */
async function persist(next: Row[]): Promise<boolean> {
  let saved = false
  await runOperation(async () => {
    await saveRows(next)
    saved = true
  })
  return saved
}

/**
 * 乐观写入：先改界面再落盘，失败回滚（与 v5.10.0-beta.1 `addProjects` 同口径）。
 * 只在"批量添加"这类**操作后立刻要看到结果**的路径上用；删除/排序仍走 `persist`。
 */
function persistOptimistic(next: Row[]): void {
  const previous = rows.value
  rows.value = next
  void runOperation(async () => {
    try {
      await saveRows(next)
    } catch (cause) {
      rows.value = previous
      throw cause
    }
  })
}

function selectRow(row: Row, index: number, event: MouseEvent) {
  if (!editable.value) return
  if (event.shiftKey && anchor.value >= 0) {
    const lo = Math.min(anchor.value, index)
    const hi = Math.max(anchor.value, index)
    selected.value = new Set(rows.value.slice(lo, hi + 1).map(item => item.rowUid))
    return
  }
  if (event.ctrlKey || event.metaKey) {
    anchor.value = index
    const next = new Set(selected.value)
    if (next.has(row.rowUid)) next.delete(row.rowUid)
    else next.add(row.rowUid)
    selected.value = next
    return
  }
  anchor.value = index
  selected.value = new Set([row.rowUid])
}

function choices(item: LayoutItem): Option[] {
  return (item.options ?? []).map(option => {
    if (typeof option === 'string') return { value: option, label: option }
    const label = option.label ?? option.name ?? option.text ?? option.value ?? ''
    return { label, value: option.value ?? option.key ?? option.name ?? label }
  })
}

function field(item: LayoutItem): DragonSettingField {
  const raw = (item.type ?? '').toLowerCase()
  let type: DragonSettingField['type'] = 'text'
  if (
    ['multi-checkbox', 'multicheckbox', 'multi_select', 'multi-select', 'multiselect'].includes(
      raw
    ) ||
    Array.isArray(item.default)
  )
    type = 'multi'
  else if (
    ['checkbox', 'switch', 'bool', 'boolean', 'toggle'].includes(raw) ||
    typeof item.default === 'boolean'
  )
    type = 'bool'
  else if (
    (item.options?.length ?? 0) > 0 ||
    ['select', 'dropdown', 'combo', 'combobox', 'radio'].includes(raw)
  )
    type = 'select'
  return {
    key: item.name ?? '',
    label: item.label ?? item.name ?? '',
    type,
    options: choices(item),
  }
}

function truthy(value: unknown): boolean {
  if (typeof value === 'boolean') return value
  if (typeof value === 'number') return value !== 0
  if (typeof value === 'string')
    return !['', 'false', '0', '否', 'no', 'off'].includes(value.trim().toLowerCase())
  return Boolean(value)
}

function layoutValue(item: LayoutItem): Value {
  const name = item.name ?? ''
  const raw = values.value[name] ?? (item.default as Value)
  if (field(item).type === 'bool' && typeof raw === 'string') return truthy(raw)
  if (Array.isArray(raw)) return raw.map(String)
  return raw
}

function setValue(name: string | undefined, value: Value) {
  if (!name) return
  values.value = { ...values.value, [name]: value }
}

async function openProject(at: number) {
  if (!editable.value) return
  const project = rows.value[at]
  editing.value = at
  modalTitle.value = project.name ?? project.folderName ?? props.name
  modalTab.value = 'config'
  layout.value = []
  readme.value = ''
  values.value = { ...(project.jsScriptSettingsObject ?? {}) }
  modalOpen.value = true
  if (project.type !== 'Javascript' || !project.folderName) return
  modalLoading.value = true
  try {
    const query = { folder: project.folderName }
    const [definitions, documentation] = await Promise.all([
      get<{ data: LayoutItem[] }>('script-settings-ui', query),
      get<{ data: string }>('script-readme', query),
    ])
    layout.value = definitions.data
    readme.value = documentation.data
  } finally {
    modalLoading.value = false
  }
}

async function saveProject() {
  const at = editing.value
  if (at === undefined) return
  modalSaving.value = true
  try {
    const next = rows.value.map((row, index) =>
      index === at ? { ...row, jsScriptSettingsObject: { ...values.value } } : row
    )
    if (await persist(next)) modalOpen.value = false
  } finally {
    modalSaving.value = false
  }
}

/** 详情读取成功前不允许写入：读失败当空组写回会把整组项目覆盖掉。 */
const ready = computed(() => Boolean(group.value))

function addProject() {
  if (!ready.value) return
  const values = pick.value
  if (!values.length) return
  pick.value = []
  persistOptimistic([...rows.value, ...values.map(value => makeRow(makeProject(kind.value, value)))])
}

function addProjects(items: Project[]) {
  if (!ready.value || !items.length) return
  persistOptimistic([...rows.value, ...items.map(makeRow)])
}

/** 弹窗里挑中的脚本类候选 → project 行（与行内单个添加同一套 makeProject 口径）。 */
function addScripts(items: { kind: string; key: string }[]) {
  if (!ready.value || !items.length) return
  persistOptimistic([
    ...rows.value,
    ...items.map(item => makeRow(makeProject(item.kind, item.key))),
  ])
}

function removeSelected() {
  if (!selected.value.size) return
  const next = rows.value.filter(row => !selected.value.has(row.rowUid))
  selected.value = new Set()
  void persist(next)
}

function clearProjects() {
  selected.value = new Set()
  void persist([])
}

const sortable = computed(() => editable.value && rows.value.length > 1)
const dragModel = computed({
  get: () => rows.value,
  set: (next: Row[]) => void persist(next),
})

function toggleStatus(at: number, checked: boolean) {
  void persist(
    rows.value.map((row, index) =>
      index === at ? { ...row, status: checked ? 'Enabled' : 'Disabled' } : row
    )
  )
}

/** 供父级「添加脚本到配置组」流程调用。 */
/** 供父级「添加脚本到配置组」流程调用的对外面（与上游同名）。 */
defineExpose({
  reload: load,
  addProjects,
  removeSelectedProjects: removeSelected,
  clearProjects,
})
</script>

<template>
  <div class="bgi-project-shell">
    <a-tabs v-model:activeKey="editorTab" class="bettergi-settings-tabs">
      <a-tab-pane key="projects" :tab="t('bettergiGroupProjectsTab')">
    <div v-if="editable" class="bgi-project-toolbar">
      <a-space size="small">
        <a-button size="small" :disabled="standalone || !ready" @click="addOpen = true">
          <template #icon><PlusOutlined /></template>
          {{ t('bettergiAddScriptsTitle') }}
        </a-button>
        <a-button size="small" danger :disabled="!selected.size" @click="removeSelected">
          <template #icon><DeleteOutlined /></template>
          {{ t('bettergiProjectRemoveScript') }}
        </a-button>
        <a-button size="small" danger :disabled="!ready || !rows.length || standalone" @click="clearProjects">
          <template #icon><ClearOutlined /></template>
          {{ t('bettergiProjectClearScript') }}
        </a-button>
      </a-space>
      <span class="bgi-project-toolbar-tip">
        {{ standalone ? t('bettergiProjectStandaloneTip') : t('bettergiProjectToolbarTip') }}
      </span>
    </div>

    <a-row v-if="editable" :gutter="[12, 12]" align="bottom">
      <a-col :xs="24" :sm="8">
        <a-form-item :label="t('source')">
          <a-select
            v-model:value="kind"
            size="large"
            :options="sourceOptions"
            :disabled="disabled"
            @change="pick = []"
          />
        </a-form-item>
      </a-col>
      <a-col :xs="24" :sm="11">
        <a-form-item :label="t('project')">
          <a-select
            mode="multiple"
            size="large"
            show-search
            allow-clear
            option-filter-prop="label"
            :max-tag-count="3"
            :placeholder="t('bettergiProjectAddScript')"
            :value="pick"
            :options="projectOptions"
            :disabled="disabled"
            @change="(values: unknown) => (pick = Array.isArray(values) ? values.map(String) : [])"
          />
        </a-form-item>
      </a-col>
      <a-col :xs="24" :sm="5">
        <a-form-item label=" ">
          <a-button
            type="primary"
            size="large"
            block
            :disabled="disabled || !ready || !pick.length"
            @click="addProject"
          >
            <template #icon><PlusOutlined /></template>
            {{ t('add') }}
          </a-button>
        </a-form-item>
      </a-col>
    </a-row>

    <a-alert v-if="loadError" type="error" show-icon :message="loadError" />

    <a-spin v-else :spinning="loading" size="small">
      <NoData v-if="!rows.length" :description="t('bettergiProjectEmpty')" />
      <draggable
        v-else
        v-model="dragModel"
        item-key="rowUid"
        handle=".bgi-project-drag-area"
        :animation="200"
        :disabled="!sortable"
        ghost-class="bgi-project-ghost"
        chosen-class="bgi-project-chosen"
        class="bgi-project-list"
      >
        <template #item="{ element, index }: { element: Row; index: number }">
          <div
            class="bgi-project-row"
            :class="{
              'bgi-project-row-selected': selected.has(element.rowUid),
              'bgi-project-row-disabled': element.status === 'Disabled',
            }"
            @click="selectRow(element, index, $event)"
            @dblclick.stop="openProject(index)"
          >
            <div class="bgi-project-drag-area">
              <HolderOutlined v-if="sortable" class="bgi-project-drag-handle" aria-hidden="true" />
              <span class="bgi-project-name">{{ element.name || element.folderName || '—' }}</span>
              <span v-if="element.folderName" class="bgi-project-folder">
                {{ element.folderName }}
              </span>
            </div>
            <a-space size="small" @click.stop>
              <a-checkbox
                :checked="element.status !== 'Disabled'"
                :disabled="disabled"
                @change="
                  (event: { target: { checked: boolean } }) =>
                    toggleStatus(index, event.target.checked)
                "
              />
              <CheckCircleFilled
                v-if="selected.has(element.rowUid)"
                class="bgi-project-selected-icon"
              />
            </a-space>
          </div>
        </template>
      </draggable>

      <p v-if="rows.length && !standalone" class="bgi-project-tip">
        {{ t('bettergiProjectListTip') }}
      </p>
    </a-spin>
      </a-tab-pane>
      <a-tab-pane key="autofight" :tab="t('bettergiAutoFightAdvancedTab')">
        <GroupAutoFightAdvanced
          :key="props.name"
          :editor="editor"
          :t="t"
          :name="props.name"
          :source-name="props.row.name"
          :disabled="disabled"
          @saved="load"
        />
      </a-tab-pane>
    </a-tabs>

    <a-modal
      :get-container="pluginPopupContainer"
      v-model:open="modalOpen"
      :title="modalTitle"
      :ok-text="t('bettergiProjectSettingsSave')"
      :cancel-text="t('cancel')"
      :confirm-loading="modalSaving"
      :width="860"
      :z-index="1100"
      wrap-class-name="bgi-project-zoom-modal"
      @ok="saveProject"
    >
      <a-tabs v-model:activeKey="modalTab" size="small">
        <a-tab-pane key="config" :tab="t('bettergiProjectConfigTab')">
          <a-spin :spinning="modalLoading" size="small">
            <div v-if="layout.length" class="bgi-project-settings-fields">
              <template v-for="(item, index) in layout" :key="item.name || index">
                <div
                  v-if="['separator', 'section', 'divider'].includes((item.type ?? '').toLowerCase())"
                  class="bgi-project-separator"
                  :class="{ 'bgi-project-separator-first': index === 0 }"
                >
                  {{ item.label }}
                </div>
                <div v-else-if="item.name" class="bgi-project-setting-row">
                  <span class="bgi-project-setting-label">{{ item.label || item.name }}</span>
                  <SettingInput
                    :editor="editor"
                    :field="field(item)"
                    :value="layoutValue(item)"
                    :options="choices(item)"
                    :disabled="disabled"
                    @change="setValue(item.name, $event)"
                  />
                </div>
              </template>
            </div>
            <NoData v-else :description="t('bettergiProjectNoSettingsFile')" />
          </a-spin>
        </a-tab-pane>
        <a-tab-pane key="readme" :tab="t('bettergiProjectReadmeTab')">
          <div v-if="readme" class="bgi-project-readme">
            <pre>{{ readme }}</pre>
          </div>
          <NoData v-else :description="t('bettergiProjectReadmeEmpty')" />
        </a-tab-pane>
      </a-tabs>
    </a-modal>

    <!-- 添加脚本：与「添加配置组」共用同一套候选面板（projects 模式只挑 JS / 录制 / 地图追踪） -->
    <AddGroupModal
      v-model:open="addOpen"
      :catalogs="catalogs"
      :disabled="disabled"
      :t="t"
      mode="projects"
      @add-scripts="addScripts"
    />
  </div>
</template>

<style scoped>
.bgi-project-selected-icon {
  color: var(--ant-color-primary);
  font-size: 15px;
}

/* 放大弹窗内由弹窗体滚动，项目列表不再产生第二条滚动条 */
:global(.bgi-project-zoom-modal .bgi-project-list) {
  max-height: none;
  overflow-y: visible;
}
</style>
