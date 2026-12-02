<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { CloseOutlined } from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import {
  ALLOW_DUPLICATE_GROUPS,
  kindTagClass,
  pathingDisplayName,
  type Kind,
} from '../../shared/queue'
import type { Catalogs } from './useCatalogs'
import type { DragonQueue, Identity } from './useDragonQueue'

type Chip = Identity & { chipUid: number }
type Tab = 'scriptgroup' | 'js' | 'keymouse' | 'pathing'

const props = defineProps<{
  open: boolean
  catalogs: Catalogs
  queue: DragonQueue
  disabled: boolean
  t: (key: string) => string
}>()

const emit = defineEmits<{ 'update:open': [value: boolean] }>()

/** 模板内直接调用（词表前缀由 usePanel 统一补全） */
const t = props.t
const catalogs = props.catalogs

const tab = ref<Tab>('scriptgroup')
const chips = ref<Chip[]>([])
const draft = ref('')
const inputRef = ref<HTMLInputElement | null>(null)
const selectedChipUids = ref<Set<number>>(new Set())
let chipSeq = 0

const editable = computed(() => !props.disabled && props.queue.editable.value)

const groupCandidates = computed<Identity[]>(() => {
  const builtin: Identity[] = props.queue.rows.value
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
    const row = props.queue.rows.value.find(entry => entry.name === item.key)
    return row ? props.queue.label(row) : item.key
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
  !ALLOW_DUPLICATE_GROUPS && props.queue.inDragon(item)

function pushChip(item: Identity) {
  chips.value = [...chips.value, { ...item, chipUid: ++chipSeq }]
  void nextTick(() => inputRef.value?.focus())
}

function pick(item: Identity) {
  if (!editable.value || isBlocked(item)) return
  pushChip(item)
}

function pickPathingFile(file: string) {
  if (!editable.value) return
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
  for (const chip of pending) props.queue.add({ kind: chip.kind, key: chip.key })
}

function cancel() {
  chips.value = []
  draft.value = ''
  selectedChipUids.value = new Set()
  emit('update:open', false)
}

function selectChip(chip: Chip, event: MouseEvent) {
  if (event.ctrlKey || event.metaKey) {
    const next = new Set(selectedChipUids.value)
    if (next.has(chip.chipUid)) next.delete(chip.chipUid)
    else next.add(chip.chipUid)
    selectedChipUids.value = next
    return
  }
  selectedChipUids.value = new Set([chip.chipUid])
}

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
    void nextTick(() => inputRef.value?.focus())
  }
)
</script>

<template>
  <a-modal
    :open="open"
    :title="t('bettergiAddToDragon')"
    :ok-text="t('bettergiAddToDragonOk')"
    :cancel-text="t('cancel')"
    :ok-button-props="{ disabled: !editable || !chips.length }"
    :width="920"
    :z-index="1200"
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
          :class="[
            kindTagClass(chip.kind),
            { 'add-dragon-tag-chip-selected': selectedChipUids.has(chip.chipUid) },
          ]"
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
          :placeholder="chips.length ? '' : t('bettergiInputGroupNames')"
          @keydown="onDraftKeydown"
          @blur="commitDraft"
        />
      </div>
    </div>
    <p class="add-dragon-input-tip">{{ t('bettergiInputGroupNamesTip') }}</p>

    <a-tabs
      :active-key="tab"
      size="small"
      @change="(key: string | number) => selectTab(String(key) as Tab)"
    >
      <a-tab-pane key="scriptgroup" :tab="t('bettergiTabScriptGroup')">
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
            @click="pick(candidate)"
          >
            <a-tag size="small" class="add-dragon-candidate-tag" :class="kindTagClass(candidate.kind)">
              {{ prefixLabel(candidate) }}
            </a-tag>
            <span class="add-dragon-candidate-label">{{ identityLabel(candidate) }}</span>
            <a-tag v-if="!ALLOW_DUPLICATE_GROUPS && queue.inDragon(candidate)" color="default" size="small">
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
            @click="pick(candidate)"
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
            @click="pick(candidate)"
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
                @click="pickPathingFile(file)"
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

.add-dragon-modal :deep(.ant-modal-body) {
  max-height: 70vh;
  overflow-y: auto;
}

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
