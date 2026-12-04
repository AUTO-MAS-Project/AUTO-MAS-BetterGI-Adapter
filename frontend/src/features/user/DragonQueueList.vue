<script setup lang="ts">
import { computed } from 'vue'
import draggable from 'vuedraggable'
import {
  ClearOutlined,
  CopyOutlined,
  EditOutlined,
  HolderOutlined,
  PlusOutlined,
  SaveOutlined,
} from '@ant-design/icons-vue'
import { ConfirmActionButton, NoData } from '@auto-mas/ui'
import { kindTagClass, type Entry } from '../../shared/queue'
import type { DragonQueue } from './useDragonQueue'

const props = defineProps<{
  queue: DragonQueue
  disabled: boolean
  t: (key: string) => string
}>()

const emit = defineEmits<{
  add: []
  duplicate: [row: Entry]
  rename: [row: Entry]
  copy: [row: Entry]
  remove: [row: Entry]
}>()

const rows = computed({
  get: () => props.queue.rows.value,
  set: (next: Entry[]) => props.queue.reorder(next),
})

const movable = computed(() => !props.disabled && props.queue.editable.value)

function pick(row: Entry) {
  if (!props.queue.editable.value) return
  props.queue.selectedUid.value = row.uid
}

function remove(row: Entry) {
  if (!movable.value) return
  emit('remove', row)
}
</script>

<template>
  <div class="bettergi-groups-pane bettergi-groups-list-pane">
    <div class="bettergi-groups-toolbar">
      <a-space size="small">
        <a-button type="primary" ghost size="small" :disabled="!movable" @click="emit('add')">
          <template #icon><PlusOutlined /></template>
          {{ t('bettergiAddToDragon') }}
        </a-button>
        <ConfirmActionButton
          size="small"
          danger
          tone="danger"
          :title="t('bettergiClearDragon')"
          :description="t('bettergiClearDragonTitle')"
          :ok-text="t('confirm')"
          :cancel-text="t('cancel')"
          :disabled="!movable || !rows.length"
          :confirm="() => queue.clear()"
        >
          <template #icon><ClearOutlined /></template>
          {{ t('bettergiClearDragon') }}
        </ConfirmActionButton>
      </a-space>
    </div>

    <NoData v-if="!rows.length" :description="t('emptyQueue')" />
    <draggable
      v-else
      v-model="rows"
      item-key="uid"
      handle=".group-row-drag-area"
      :animation="200"
      :disabled="!movable"
      ghost-class="group-row-ghost"
      chosen-class="group-row-chosen"
      drag-class="group-row-drag"
      class="bettergi-groups-list"
    >
      <template #item="{ element }: { element: Entry }">
        <div
          class="group-row"
          :class="{
            'group-row-selected': queue.selectedUid.value === element.uid,
            'group-row-disabled': !movable,
          }"
          @click="pick(element)"
          @contextmenu.prevent="remove(element)"
        >
          <div class="group-row-drag-area">
            <HolderOutlined class="group-row-drag-handle" aria-hidden="true" />
            <span class="group-row-name">
              <a-tag size="small" class="group-row-kind-tag" :class="kindTagClass(element.kind)">
                {{ queue.prefixLabel(element) }}
              </a-tag>
              <span class="group-row-label">{{ queue.label(element) }}</span>
            </span>
          </div>

          <span v-if="movable" class="group-row-actions" @click.stop>
            <a-tooltip :title="t('bettergiDuplicateAsNew')">
              <a-button
                size="small"
                type="text"
                class="group-row-action-btn"
                :aria-label="t('bettergiDuplicateAsNew')"
                @click.stop="emit('duplicate', element)"
              >
                <template #icon><SaveOutlined /></template>
              </a-button>
            </a-tooltip>
            <a-tooltip :title="t('bettergiRenameAsNew')">
              <a-button
                size="small"
                type="text"
                class="group-row-action-btn"
                :aria-label="t('bettergiRenameAsNew')"
                @click.stop="emit('rename', element)"
              >
                <template #icon><EditOutlined /></template>
              </a-button>
            </a-tooltip>
            <a-tooltip :title="t('bettergiCopySameAs')">
              <a-button
                size="small"
                type="text"
                class="group-row-action-btn"
                :aria-label="t('bettergiCopySameAs')"
                @click.stop="emit('copy', element)"
              >
                <template #icon><CopyOutlined /></template>
              </a-button>
            </a-tooltip>
          </span>

          <div
            class="config-group-item-capsule group-row-capsule"
            :class="{ active: queue.enabled(element), disabled: !movable }"
            role="switch"
            :aria-checked="queue.enabled(element)"
            @click.stop="queue.toggle(element)"
          >
            <span class="config-group-item-dot"></span>
          </div>
        </div>
      </template>
    </draggable>
  </div>
</template>

<style scoped>
@import '../../styles/bettergiGroupTags.css';
@import '../../styles/bettergiQueueCapsule.css';

.bettergi-groups-pane {
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
}

.bettergi-groups-list-pane {
  padding-bottom: 8px;
}

.bettergi-groups-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
}

.bettergi-groups-list {
  padding: 0 8px;
  max-height: 560px;
  overflow-y: auto;
}

.group-row {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 8px;
  border: none;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  border-radius: 6px;
  background: transparent;
  color: var(--ant-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    background-color 0.2s ease,
    border-color 0.2s ease;
}

.group-row:last-child {
  border-bottom: none;
}

.group-row:hover {
  background: var(--ant-color-fill-quaternary);
}

.group-row-selected {
  background: var(--ant-color-primary-bg);
}

.group-row-disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.group-row-chosen,
.group-row-drag {
  cursor: grabbing;
}

.group-row-ghost {
  opacity: 0.45;
  background: var(--ant-color-primary-bg);
}

.group-row-drag-area {
  flex: 2 1 auto;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: grab;
}

.group-row-drag-handle {
  flex: 0 0 auto;
  padding: 4px;
  border-radius: 4px;
  color: var(--ant-color-text-quaternary);
  font-size: 15px;
}

.group-row-name {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  overflow: hidden;
}

.group-row-kind-tag {
  margin-inline-end: 0;
  flex: 0 0 auto;
}

.group-row-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.group-row-actions {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.group-row-action-btn {
  color: var(--ant-color-text-tertiary);
}

.group-row-action-btn:hover {
  color: var(--ant-color-primary);
}

.group-row-capsule {
  flex: 0 0 auto;
}

.group-row-capsule.disabled {
  pointer-events: none;
}
</style>
