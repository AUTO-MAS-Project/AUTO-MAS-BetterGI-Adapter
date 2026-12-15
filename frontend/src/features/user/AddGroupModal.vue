<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CloseOutlined,
  FolderOpenOutlined,
  GlobalOutlined,
  PlayCircleOutlined,
} from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import {
  ALLOW_DUPLICATE_GROUPS,
  kindTagClass,
  pathingDisplayName,
  type Kind,
} from '../../shared/queue'
import type { Catalogs } from './useCatalogs'
import type { DragonQueue, Identity } from './useDragonQueue'
import { usePopupContainer } from '../../shared/popup'

const pluginPopupContainer = usePopupContainer()

type Chip = Identity & { chipUid: number }
type Tab = 'scriptgroup' | 'js' | 'keymouse' | 'pathing'

const props = defineProps<{
  open: boolean
  catalogs: Catalogs
  /** 加入一条龙模式必传；仅「添加脚本到配置组」时可省略 */
  queue?: DragonQueue
  disabled: boolean
  t: (key: string) => string
  /**
   * `queue`：把候选作为配置组/脚本加入一条龙队列（默认）；
   * `projects`：只挑 JS / 录制 / 地图追踪，交给调用方回填到当前配置组（上游 addToGroupMode）。
   */
  mode?: 'queue' | 'projects'
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  /** projects 模式确认：把选中的脚本类候选交给调用方转成 project 行 */
  'add-scripts': [items: Identity[]]
}>()

/** 模板内直接调用（词表前缀由 usePanel 统一补全） */
const t = props.t
const catalogs = props.catalogs

/** projects 模式没有「配置组」这一类候选（脚本不能把一个组塞进另一个组）。 */
const projectsMode = computed(() => props.mode === 'projects')
const visibleTabs = computed<Tab[]>(() =>
  projectsMode.value
    ? (['js', 'keymouse', 'pathing'] as Tab[])
    : (['scriptgroup', 'js', 'keymouse', 'pathing'] as Tab[])
)

const tab = ref<Tab>(projectsMode.value ? 'js' : 'scriptgroup')
const chips = ref<Chip[]>([])
const draft = ref('')
const inputRef = ref<HTMLInputElement | null>(null)
const selectedChipUids = ref<Set<number>>(new Set())
/** chips 区间选择的锚点（Shift 点击 / 拖动框选的起点）。 */
const chipAnchorUid = ref<number>()
let chipSeq = 0

const editable = computed(
  () => !props.disabled && (projectsMode.value || Boolean(props.queue?.editable.value))
)

const groupCandidates = computed<Identity[]>(() => {
  if (projectsMode.value) return []
  const builtin: Identity[] = (props.queue?.rows.value ?? [])
    .filter(row => row.kind === 'builtin')
    .map(row => ({ kind: 'builtin' as Kind, key: row.name }))
  const groups = catalogs.scriptGroups.value
    .filter(option => !catalogs.isMasOwnGroup(option.value))
    .map(option => ({ kind: 'scriptgroup' as Kind, key: option.value }))
  return [...builtin, ...groups]
})

const jsCandidates = computed<Identity[]>(() =>
  catalogs.jsScripts.value.map(option => ({ kind: 'js' as Kind, key: option.value }))
)
const keyMouseCandidates = computed<Identity[]>(() =>
  catalogs.keyMouseScripts.value.map(option => ({ kind: 'keymouse' as Kind, key: option.value }))
)
const pathingFiles = computed(() => catalogs.selectedPathingFiles.value)

function identityLabel(item: Identity): string {
  if (item.kind === 'builtin') {
    const row = props.queue?.rows.value.find(entry => entry.name === item.key)
    return row && props.queue ? props.queue.label(row) : item.key
  }
  return catalogs.displayName(item.kind, item.key)
}

function prefixLabel(item: Identity): string {
  if (item.kind === 'builtin') return t('bettergiGroupPrefixDefault')
  if (item.kind === 'pathing') return t('bettergiGroupKindPathing')
  if (item.kind === 'scriptgroup') return t('bettergiGroupKindScriptGroup')
  if (item.kind === 'keymouse') return t('bettergiGroupKindKeyMouse')
  return t('bettergiGroupKindCustom')
}

const isAdded = (item: Identity): boolean =>
  chips.value.some(chip => chip.kind === item.kind && chip.key === item.key)

const isBlocked = (item: Identity): boolean =>
  // projects 模式不去重：同一支脚本在配置组里出现两次是允许的
  !projectsMode.value && !ALLOW_DUPLICATE_GROUPS && Boolean(props.queue?.inDragon(item))

function pushChip(item: Identity) {
  chips.value = [...chips.value, { ...item, chipUid: ++chipSeq }]
  void nextTick(() => inputRef.value?.focus())
}

/** 候选列表的 Shift 区间锚点：listId → 上一次点击的 key（三个 tab + 地图追踪各一份）。 */
const anchors = ref<Record<string, string>>({})

/**
 * 候选点击：普通点击追加一个并记锚点；Shift 点击把锚点到当前之间的候选整段追加。
 * 与 v5.10.0-beta.1 `BettergiAddSources` 的区间选择同口径（冻结/已在队列的跳过）。
 */
function pickCandidate(list: Identity[], item: Identity, listId: string, event: MouseEvent) {
  if (!editable.value || isBlocked(item)) return
  const anchorKey = anchors.value[listId]
  if (event.shiftKey && anchorKey) {
    const from = list.findIndex(entry => entry.key === anchorKey)
    const to = list.findIndex(entry => entry.key === item.key)
    if (from >= 0 && to >= 0) {
      const [lo, hi] = from <= to ? [from, to] : [to, from]
      for (let index = lo; index <= hi; index += 1) {
        const entry = list[index]
        if (entry && !isBlocked(entry)) pushChip(entry)
      }
      return
    }
  }
  anchors.value = { ...anchors.value, [listId]: item.key }
  pushChip(item)
}

/** 地图追踪文件列表的区间选择（候选是相对路径字符串）。 */
function pickPathingFile(file: string, event: MouseEvent) {
  if (!editable.value) return
  const list = pathingFiles.value
  const anchorKey = anchors.value.pathing
  if (event.shiftKey && anchorKey) {
    const from = list.indexOf(anchorKey)
    const to = list.indexOf(file)
    if (from >= 0 && to >= 0) {
      const [lo, hi] = from <= to ? [from, to] : [to, from]
      for (let index = lo; index <= hi; index += 1) {
        pushChip({ kind: 'pathing', key: list[index] })
      }
      return
    }
  }
  anchors.value = { ...anchors.value, pathing: file }
  pushChip({ kind: 'pathing', key: file })
}

function removeChip(chipUid: number) {
  chips.value = chips.value.filter(chip => chip.chipUid !== chipUid)
}

function selectTab(next: Tab) {
  tab.value = next
  if (next === 'pathing' && !catalogs.selectedPathingKey.value) {
    const first = catalogs.pathingTreeData.value[0]
    if (first) catalogs.selectedPathingKey.value = first.key
  }
}

/** 行内输入：`;` / `；` 分隔，按候选名或 AutoPathing 相对路径识别。 */
function commitDraft() {
  const names = draft.value
    .split(/[;；]/)
    .map(name => name.trim())
    .filter(Boolean)
  if (!names.length) return
  const pool = [...groupCandidates.value, ...jsCandidates.value, ...keyMouseCandidates.value]
  for (const name of names) {
    const hit =
      pool.find(item => item.key === name || identityLabel(item) === name) ??
      (catalogs.selectedPathingFiles.value.includes(name)
        ? { kind: 'pathing' as Kind, key: name }
        : undefined)
    if (hit) pushChip(hit)
  }
  draft.value = ''
}

function confirm() {
  if (!editable.value) return
  commitDraft()
  const pending = [...chips.value]
  chips.value = []
  selectedChipUids.value = new Set()
  emit('update:open', false)
  if (projectsMode.value) {
    emit('add-scripts', pending.map(chip => ({ kind: chip.kind, key: chip.key })))
    return
  }
  for (const chip of pending) props.queue?.add({ kind: chip.kind, key: chip.key })
}

function cancel() {
  chips.value = []
  draft.value = ''
  selectedChipUids.value = new Set()
  emit('update:open', false)
}

function selectChip(chip: Chip, event: MouseEvent) {
  // 拖动框选刚结束时浏览器还会补发一次 click：吞掉它，否则会把刚框出来的选区打回单选
  if (justDragged) {
    justDragged = false
    return
  }
  if (event.shiftKey && chipAnchorUid.value != null) {
    const range = chipRange(chipAnchorUid.value, chip.chipUid)
    if (range) {
      selectedChipUids.value = range
      return
    }
  }
  if (event.ctrlKey || event.metaKey) {
    const next = new Set(selectedChipUids.value)
    if (next.has(chip.chipUid)) next.delete(chip.chipUid)
    else next.add(chip.chipUid)
    selectedChipUids.value = next
    chipAnchorUid.value = chip.chipUid
    return
  }
  selectedChipUids.value = new Set([chip.chipUid])
  chipAnchorUid.value = chip.chipUid
}

/** chips 区间（按 chipUid 两端取索引，顺序无关）。 */
function chipRange(fromUid: number, toUid: number): Set<number> | undefined {
  const from = chips.value.findIndex(chip => chip.chipUid === fromUid)
  const to = chips.value.findIndex(chip => chip.chipUid === toUid)
  if (from < 0 || to < 0) return undefined
  const [lo, hi] = from <= to ? [from, to] : [to, from]
  const next = new Set<number>()
  for (let index = lo; index <= hi; index += 1) next.add(chips.value[index].chipUid)
  return next
}

// ---- chips 拖动框选：按下起点、划过即选中区间、抬起结束 ----
const dragging = ref(false)
let dragStartUid: number | undefined
let dragMoved = false
let justDragged = false

function startChipDrag(chip: Chip, event: MouseEvent) {
  if (event.shiftKey || event.ctrlKey || event.metaKey) return
  dragging.value = true
  dragStartUid = chip.chipUid
  dragMoved = false
  chipAnchorUid.value = chip.chipUid
  selectedChipUids.value = new Set([chip.chipUid])
}

function enterChip(chip: Chip) {
  if (!dragging.value || dragStartUid == null) return
  const range = chipRange(dragStartUid, chip.chipUid)
  if (!range) return
  if (range.size > 1) dragMoved = true
  selectedChipUids.value = range
}

function endChipDrag() {
  if (!dragging.value) return
  dragging.value = false
  justDragged = dragMoved
  dragStartUid = undefined
  dragMoved = false
  // click 在 mouseup 之后同帧派发：等它过去再把标记复位，避免"吞掉下一次点击"
  if (justDragged) {
    window.setTimeout(() => {
      justDragged = false
    }, 0)
  }
}

// 框选可能终止在 chips 之外（松手时鼠标已移出编辑器）
onMounted(() => window.addEventListener('mouseup', endChipDrag))
onBeforeUnmount(() => window.removeEventListener('mouseup', endChipDrag))

function onDraftKeydown(event: KeyboardEvent) {
  if (event.isComposing) return
  if (event.key === 'Enter' || event.key === ';' || event.key === '；') {
    event.preventDefault()
    commitDraft()
    return
  }
  if (event.key !== 'Backspace' && event.key !== 'Delete') return
  if (draft.value.trim()) return
  event.preventDefault()
  if (selectedChipUids.value.size) {
    chips.value = chips.value.filter(chip => !selectedChipUids.value.has(chip.chipUid))
    selectedChipUids.value = new Set()
    return
  }
  if (event.key === 'Backspace' && chips.value.length) {
    chips.value = chips.value.slice(0, -1)
  }
}

watch(
  () => props.open,
  open => {
    if (!open) return
    chips.value = []
    draft.value = ''
    selectedChipUids.value = new Set()
    chipAnchorUid.value = undefined
    anchors.value = {}
    void nextTick(() => inputRef.value?.focus())
  }
)
</script>

<template>
  <a-modal
    :get-container="pluginPopupContainer"
    :open="open"
    :title="projectsMode ? t('bettergiAddScriptsTitle') : t('bettergiAddToDragon')"
    :ok-text="projectsMode ? t('add') : t('bettergiAddToDragonOk')"
    :cancel-text="t('cancel')"
    :ok-button-props="{ disabled: !editable || !chips.length }"
    :width="920"
    :z-index="1200"
    :body-style="{ maxHeight: '70vh', overflowY: 'auto' }"
    class="add-dragon-modal"
    @ok="confirm"
    @cancel="cancel"
  >
    <div class="add-dragon-input-row">
      <div class="add-dragon-tag-editor add-dragon-input">
        <span
          v-for="chip in chips"
          :key="chip.chipUid"
          class="add-dragon-tag-chip"
          :title="t('bettergiChipSelectHint')"
          :class="[
            kindTagClass(chip.kind),
            { 'add-dragon-tag-chip-selected': selectedChipUids.has(chip.chipUid) },
          ]"
          @mousedown.prevent="startChipDrag(chip, $event)"
          @mouseenter="enterChip(chip)"
          @click.stop="selectChip(chip, $event)"
        >
          <span class="add-dragon-tag-chip-label">{{ identityLabel(chip) }}</span>
          <CloseOutlined
            class="add-dragon-tag-chip-remove"
            @mousedown.stop.prevent
            @click.stop="removeChip(chip.chipUid)"
          />
        </span>
        <input
          ref="inputRef"
          v-model="draft"
          class="add-dragon-tag-draft-input"
          :placeholder="chips.length ? '' : t(projectsMode ? 'bettergiInputScriptNames' : 'bettergiInputGroupNames')"
          @keydown="onDraftKeydown"
          @blur="commitDraft"
        />
      </div>

      <!-- 快捷入口：脚本从哪来、文件放哪去。后端只接受固定键，目标路径由后端按 RootPath 现算 -->
      <div class="add-dragon-dir-buttons">
        <a-space direction="vertical" size="small">
          <a-space size="small">
            <a-button size="small" @click="catalogs.openScriptSite()">
              <template #icon><GlobalOutlined /></template>
              {{ t('bettergiOpenScriptRepo') }}
            </a-button>
            <a-button
              size="small"
              :loading="catalogs.opening.value === 'jsScript'"
              @click="catalogs.openTarget('jsScript')"
            >
              <template #icon><FolderOpenOutlined /></template>
              {{ t('bettergiOpenScriptDir') }}
            </a-button>
            <a-button
              size="small"
              :loading="catalogs.opening.value === 'autoPathing'"
              @click="catalogs.openTarget('autoPathing')"
            >
              <template #icon><FolderOpenOutlined /></template>
              {{ t('bettergiOpenTaskDir') }}
            </a-button>
          </a-space>
          <a-space size="small">
            <a-button
              size="small"
              :loading="catalogs.opening.value === 'exe'"
              @click="catalogs.openTarget('exe')"
            >
              <template #icon><PlayCircleOutlined /></template>
              {{ t('bettergiOpenBgi') }}
            </a-button>
            <a-button
              size="small"
              :loading="catalogs.opening.value === 'keyMouseScript'"
              @click="catalogs.openTarget('keyMouseScript')"
            >
              <template #icon><FolderOpenOutlined /></template>
              {{ t('bettergiOpenKeyMouseDir') }}
            </a-button>
            <a-button
              size="small"
              :loading="catalogs.opening.value === 'scriptGroup'"
              @click="catalogs.openTarget('scriptGroup')"
            >
              <template #icon><FolderOpenOutlined /></template>
              {{ t('bettergiOpenScriptGroupDir') }}
            </a-button>
          </a-space>
        </a-space>
      </div>
    </div>
    <p class="add-dragon-input-tip">{{ t('bettergiInputGroupNamesTip') }}</p>

    <a-tabs
      :active-key="tab"
      size="small"
      @change="(key: string | number) => selectTab(String(key) as Tab)"
    >
      <a-tab-pane v-if="!projectsMode" key="scriptgroup" :tab="t('bettergiTabScriptGroup')">
        <div v-if="!groupCandidates.length" class="add-dragon-candidates-empty">
          <NoData :description="t('bettergiScriptGroupEmptyDir')" />
        </div>
        <div v-else class="add-dragon-candidates">
          <div
            v-for="candidate in groupCandidates"
            :key="`${candidate.kind}:${candidate.key}`"
            class="add-dragon-candidate"
            :class="{
              'add-dragon-candidate-picked': isAdded(candidate),
              'add-dragon-candidate-disabled': isBlocked(candidate),
            }"
            @click="pickCandidate(groupCandidates, candidate, 'group', $event)"
          >
            <a-tag size="small" class="add-dragon-candidate-tag" :class="kindTagClass(candidate.kind)">
              {{ prefixLabel(candidate) }}
            </a-tag>
            <span class="add-dragon-candidate-label">{{ identityLabel(candidate) }}</span>
            <a-tag v-if="!ALLOW_DUPLICATE_GROUPS && queue?.inDragon(candidate)" color="default" size="small">
              {{ t('bettergiInQueue') }}
            </a-tag>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="js" :tab="t('bettergiTabJsScript')">
        <div v-if="!jsCandidates.length" class="add-dragon-candidates-empty">
          <NoData :description="t('bettergiTabJsEmpty')" />
        </div>
        <div v-else class="add-dragon-candidates">
          <div
            v-for="candidate in jsCandidates"
            :key="candidate.key"
            class="add-dragon-candidate"
            :class="{
              'add-dragon-candidate-picked': isAdded(candidate),
              'add-dragon-candidate-disabled': isBlocked(candidate),
            }"
            @click="pickCandidate(jsCandidates, candidate, 'js', $event)"
          >
            <a-tag size="small" class="add-dragon-candidate-tag" :class="kindTagClass(candidate.kind)">
              {{ prefixLabel(candidate) }}
            </a-tag>
            <span class="add-dragon-candidate-label">{{ identityLabel(candidate) }}</span>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="keymouse" :tab="t('bettergiTabKeyMouse')">
        <div v-if="!keyMouseCandidates.length" class="add-dragon-candidates-empty">
          <NoData :description="t('bettergiKeyMouseEmptyDir')" />
        </div>
        <div v-else class="add-dragon-candidates">
          <div
            v-for="candidate in keyMouseCandidates"
            :key="candidate.key"
            class="add-dragon-candidate"
            :class="{ 'add-dragon-candidate-picked': isAdded(candidate) }"
            @click="pickCandidate(keyMouseCandidates, candidate, 'keymouse', $event)"
          >
            <a-tag size="small" class="add-dragon-candidate-tag" :class="kindTagClass(candidate.kind)">
              {{ prefixLabel(candidate) }}
            </a-tag>
            <span class="add-dragon-candidate-label">{{ identityLabel(candidate) }}</span>
          </div>
        </div>
      </a-tab-pane>

      <a-tab-pane key="pathing" :tab="t('bettergiTabPathing')">
        <p class="add-dragon-pathing-hint">{{ t('bettergiPathingSelectHint') }}</p>
        <div class="add-dragon-pathing-layout">
          <a-tree
            v-if="catalogs.pathingTreeData.value.length"
            class="add-dragon-pathing-tree"
            :tree-data="catalogs.pathingTreeData.value"
            :default-expanded-keys="[catalogs.pathingTreeData.value[0]?.key]"
            :selected-keys="[catalogs.selectedPathingKey.value]"
            @select="
              (keys: (string | number)[]) =>
                (catalogs.selectedPathingKey.value = keys[0] != null ? String(keys[0]) : '')
            "
          />
          <div v-else class="add-dragon-pathing-empty">
            <NoData :description="t('bettergiPathingEmptyTree')" />
          </div>
          <div class="add-dragon-pathing-files">
            <template v-if="pathingFiles.length">
              <div
                v-for="file in pathingFiles"
                :key="file"
                class="add-dragon-pathing-file"
                @click="pickPathingFile(file, $event)"
              >
                <span class="add-dragon-pathing-file-name">{{ pathingDisplayName(file) }}</span>
                <a-tag size="small" :class="kindTagClass('pathing')">
                  {{ t('bettergiGroupKindPathing') }}
                </a-tag>
              </div>
            </template>
            <div v-else class="add-dragon-pathing-empty">
              <NoData :description="t('bettergiPathingEmptyDir')" />
            </div>
          </div>
        </div>
      </a-tab-pane>
    </a-tabs>
  </a-modal>
</template>

<style scoped>
@import '../../styles/bettergiGroupTags.css';

.add-dragon-input-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.add-dragon-input {
  flex: 1 1 auto;
  margin-bottom: 0;
}

.add-dragon-dir-buttons {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 8px;
}

.add-dragon-input-tip {
  margin: 8px 0 12px;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
  line-height: 1.6;
}

.add-dragon-tag-editor {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 2px 11px;
  background: var(--ant-color-bg-container);
  border: 1px solid var(--ant-color-border);
  border-radius: 6px;
  cursor: text;
  transition: border-color 0.15s ease;
}

.add-dragon-tag-editor:hover {
  border-color: var(--ant-color-primary-hover);
}

.add-dragon-tag-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 1px 6px 1px 10px;
  font-size: 13px;
  line-height: 22px;
  border-radius: 11px;
  border: 1px solid transparent;
  cursor: default;
  user-select: none;
}

.add-dragon-tag-chip-selected {
  border-color: var(--ant-color-primary);
  background: var(--ant-color-primary-bg);
  box-shadow: 0 0 0 1px var(--ant-color-primary) inset;
}

.add-dragon-tag-chip-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.add-dragon-tag-chip-remove {
  flex: 0 0 auto;
  font-size: 10px;
  cursor: pointer;
  opacity: 0.6;
  padding: 2px;
  border-radius: 50%;
  transition:
    opacity 0.15s ease,
    background-color 0.15s ease;
}

.add-dragon-tag-chip-remove:hover {
  opacity: 1;
  background: rgba(0, 0, 0, 0.08);
}

.add-dragon-tag-draft-input {
  flex: 1 1 120px;
  min-width: 120px;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  line-height: 22px;
  color: var(--ant-color-text);
  padding: 1px 0;
}

.add-dragon-tag-draft-input::placeholder {
  color: var(--ant-color-text-quaternary, var(--ant-color-text-tertiary));
}

.add-dragon-candidates-empty {
  border: 1px dashed var(--ant-color-border-secondary);
  border-radius: 8px;
  padding: 24px 12px;
}

.add-dragon-candidates {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  max-height: 240px;
  overflow-y: auto;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  padding: 10px;
}

.add-dragon-candidate {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 16px;
  background: var(--ant-color-bg-container);
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease;
}

.add-dragon-candidate:hover {
  border-color: var(--ant-color-primary-border);
  background: var(--ant-color-fill-tertiary);
}

.add-dragon-candidate-picked {
  border-color: var(--ant-color-primary);
  background: var(--ant-color-primary-bg);
}

.add-dragon-candidate-disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.add-dragon-candidate-tag {
  flex: 0 0 auto;
  margin-inline-end: 0;
}

.add-dragon-candidate-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.add-dragon-pathing-hint {
  margin: 0 0 8px;
  color: var(--ant-color-text-tertiary);
  font-size: 12px;
  line-height: 1.6;
}

.add-dragon-pathing-layout {
  display: grid;
  grid-template-columns: 260px 1fr;
  gap: 12px;
  min-height: 220px;
}

.add-dragon-pathing-tree {
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  padding: 8px;
  max-height: 320px;
  overflow-y: auto;
}

.add-dragon-pathing-files {
  display: flex;
  flex-direction: column;
  gap: 4px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  padding: 8px;
  max-height: 320px;
  overflow-y: auto;
}

.add-dragon-pathing-file {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.add-dragon-pathing-file:hover {
  background: var(--ant-color-fill-tertiary);
}

.add-dragon-pathing-file-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.add-dragon-pathing-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
}
</style>
