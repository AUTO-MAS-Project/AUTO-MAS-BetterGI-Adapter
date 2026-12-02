<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { HistoryOutlined, ReloadOutlined } from '@ant-design/icons-vue'
import { SectionCard, SwitchTile } from '@auto-mas/ui'
import {
  usePanel,
  type Domain,
  type HostPluginPanelContext,
  type Option,
  type Value,
} from '../../shared/bridge'
import type { Entry } from '../../shared/queue'
import { useCatalogs } from './useCatalogs'
import { MAS_CONFIG_NAME, useDragonQueue } from './useDragonQueue'
import DragonQueue from './DragonQueue.vue'
import AddGroupModal from './AddGroupModal.vue'
import RenameGroupModal from './RenameGroupModal.vue'
import DuplicateGroupModal from './DuplicateGroupModal.vue'
import GroupSettings from './GroupSettings.vue'
import GroupProjects from './GroupProjects.vue'
import GameClient from './GameClient.vue'
import SettingInput from './SettingInput.vue'
import TeamSettings from './TeamSettings.vue'

/**
 * 账号编辑页任务区：对齐 v5.10.0-beta.1 `BetterGIUserEdit.vue`
 * 游戏客户端 → 任务配置（2 栏队列 + 详情）→ 队伍配置。
 */
const props = defineProps<{ panel: HostPluginPanelContext }>()

const editor = usePanel(props.panel)
const { config, context, disabled, error, t, get, save, run, reloadContext } = editor

const ready = ref(false)
const strategies = ref<Option[]>([])
const domains = ref<Domain[]>([])
const assetError = ref('')
const dailyRewardPartyDraft = ref(String(config.value.OneDragon?.DailyRewardPartyName ?? ''))
const addOpen = ref(false)
const renameOpen = ref(false)
const renameTarget = ref<Entry | null>(null)
const duplicateOpen = ref(false)
const duplicateTarget = ref<Entry | null>(null)

const catalogs = useCatalogs(editor)
const queue = useDragonQueue(editor, catalogs)

/** 原生来源：MAS 任务面板整体隐藏（由 BGI 原生配置接管）。 */
const masEnabled = computed(() => context.value?.base !== 'native')
const selected = computed(() => queue.selected.value)
const oneDragon = computed(() => config.value.OneDragon ?? {})

const nameLocked = computed(() => selected.value?.kind === 'builtin')
const projectGroupName = computed(() => (selected.value ? queue.groupName(selected.value) : ''))

watch(
  () => config.value.OneDragon?.DailyRewardPartyName,
  next => {
    dailyRewardPartyDraft.value = String(next ?? '')
  }
)

async function loadOptions() {
  assetError.value = ''
  if (!context.value?.rootConfigured) return
  const results = await Promise.allSettled([
    get<{ data: Option[] }>('strategies').then(result => {
      strategies.value = result.data
    }),
    get<{ data: Domain[] }>('domain-catalog').then(result => {
      domains.value = result.data
    }),
  ])
  const failure = results.find(result => result.status === 'rejected')
  if (failure?.status === 'rejected') assetError.value = String(failure.reason)
}

onMounted(async () => {
  await run(async () => {
    await reloadContext()
    await loadOptions()
  })
  ready.value = true
})

watch([() => context.value?.base, () => context.value?.rootConfigured], () => {
  if (ready.value) void run(loadOptions)
})

const retryOptions = () => void run(loadOptions)

function commitDailyRewardParty() {
  const current = String(config.value.OneDragon?.DailyRewardPartyName ?? '')
  if (dailyRewardPartyDraft.value === current) return
  void run(() => save('OneDragon', { DailyRewardPartyName: dailyRewardPartyDraft.value }))
}

function updateOneDragon(fields: Record<string, Value>) {
  void run(() => save('OneDragon', fields))
}

function openAdd() {
  if (!masEnabled.value) return
  addOpen.value = true
}

function openRename(row: Entry) {
  renameTarget.value = row
  renameOpen.value = true
}

/** 另存为新配置组：以当前行为前名，弹窗输入后名生成新引用行。 */
function openDuplicate(row: Entry) {
  duplicateTarget.value = row
  duplicateOpen.value = true
}

function confirmDuplicate(suffix: string) {
  const row = duplicateTarget.value
  if (row) queue.duplicate(row, suffix)
  duplicateTarget.value = null
}

function confirmRename(payload: { displayName: string; suffix: string }) {
  const row = renameTarget.value
  if (!row) return
  const target = queue.rows.value.find(item => item.uid === row.uid)
  if (!target) return
  if ((target.displayName ?? '') !== payload.displayName) {
    queue.rename(target, 'displayName', payload.displayName)
  }
  if ((target.suffix ?? '') !== payload.suffix) queue.rename(target, 'suffix', payload.suffix)
  renameTarget.value = null
}

function removeRow(row: Entry) {
  void props.panel
    .confirm({
      title: t('bettergiRemoveFromDragonTitle'),
      message: t('bettergiRemoveFromDragonContent'),
      confirmText: t('confirm'),
      cancelText: t('cancel'),
      danger: true,
    })
    .then(result => {
      if (result.confirmed) queue.remove(row)
    })
}
</script>

<template>
  <a-form layout="vertical" class="bgi-panel">
    <a-alert v-if="error" type="error" show-icon closable :message="error" @close="error = ''" />

    <a-alert
      v-if="context && !context.rootConfigured"
      type="warning"
      show-icon
      :message="t('pickScriptRootDirectory')"
    />

    <GameClient :editor="editor" :disabled="disabled" :t="t" />

    <a-alert v-if="assetError" type="error" show-icon :message="assetError">
      <template #action>
        <a-button size="small" @click="retryOptions">
          <template #icon><ReloadOutlined /></template>
          {{ t('reload') }}
        </a-button>
      </template>
    </a-alert>

    <SectionCard variant="plain" :title="t('taskConfiguration')">
      <template v-if="panel.hasBackupTargets?.value" #actions>
        <a-button size="small" :disabled="disabled" @click="panel.openRestoreModal?.()">
          <template #icon><HistoryOutlined /></template>
          {{ t('configRestoreTitle') }}
        </a-button>
      </template>

      <div class="bgi-stack">
        <a-alert v-if="!masEnabled" type="info" show-icon :message="t('bettergiDirectModeAlert')" />

        <a-row :gutter="24">
          <a-col :xs="24" :md="12">
            <SettingInput
              :editor="editor"
              :field="{
                key: 'OneDragonConfigName',
                label: 'bettergiOneDragonName',
                type: 'text',
                help: 'bettergiOneDragonNameHint',
              }"
              :value="masEnabled ? MAS_CONFIG_NAME : String(oneDragon.OneDragonConfigName ?? '')"
              :disabled="disabled || masEnabled"
              @change="updateOneDragon({ OneDragonConfigName: $event })"
            />
          </a-col>
          <a-col v-if="masEnabled" :xs="24" :md="12">
            <a-form-item>
              <template #label>
                <span class="bgi-form-label">{{ t('bettergiDailyRewardParty') }}</span>
              </template>
              <a-input
                v-model:value="dailyRewardPartyDraft"
                size="large"
                :disabled="disabled"
                :placeholder="t('bettergiEnterDailyRewardParty')"
                @blur="commitDailyRewardParty"
                @press-enter="commitDailyRewardParty"
              />
            </a-form-item>
          </a-col>
        </a-row>

        <template v-if="masEnabled">
          <a-row :gutter="24">
            <a-col :xs="24" :md="12">
              <SettingInput
                :editor="editor"
                :field="{
                  key: 'PartyName',
                  label: 'bettergiBattleParty',
                  type: 'text',
                  help: 'bettergiKeepExistingHint',
                }"
                :value="oneDragon.PartyName"
                :disabled="disabled"
                @change="updateOneDragon({ PartyName: $event })"
              />
            </a-col>
            <a-col :xs="24" :md="12">
              <SettingInput
                :editor="editor"
                :field="{
                  key: 'AutoBossStrategyName',
                  label: 'bettergiBattleStrategy',
                  type: 'strategy',
                  help: 'bettergiBattleStrategyHint',
                }"
                :value="oneDragon.AutoBossStrategyName"
                :options="strategies"
                :disabled="disabled"
                @change="updateOneDragon({ AutoBossStrategyName: $event })"
              />
            </a-col>
          </a-row>

          <SwitchTile
            :title="t('manageCustomGroups')"
            :checked="!!oneDragon.IfUseCustomGroups"
            :disabled="disabled"
            @update:checked="queue.setUseCustomGroups"
          />

          <div class="bettergi-groups-layout">
            <DragonQueue
              :queue="queue"
              :disabled="disabled"
              :t="t"
              @add="openAdd"
              @duplicate="openDuplicate"
              @rename="openRename"
              @copy="(row: Entry) => queue.duplicate(row)"
              @remove="removeRow"
            />

            <div class="bettergi-groups-detail-pane">
              <template v-if="selected">
                <div class="bettergi-groups-detail-header">
                  <div class="bettergi-groups-detail-title">
                    <a-tag size="small">{{ queue.prefixLabel(selected) }}</a-tag>
                    <span class="bettergi-groups-detail-name">{{ queue.label(selected) }}</span>
                  </div>
                  <div
                    class="config-group-item-capsule"
                    :class="{ active: queue.enabled(selected) }"
                    role="switch"
                    :aria-checked="queue.enabled(selected)"
                    @click="queue.toggle(selected)"
                  >
                    <span class="config-group-item-dot"></span>
                  </div>
                </div>

                <a-row :gutter="[16, 0]">
                  <a-col v-if="selected.kind !== 'builtin'" :xs="24" :md="12">
                    <a-form-item :label="t('bettergiRenameNameLabel')">
                      <a-input
                        :value="selected.displayName ?? ''"
                        size="large"
                        :disabled="disabled"
                        @blur="
                          (event: Event) =>
                            selected &&
                            queue.rename(
                              selected,
                              'displayName',
                              (event.target as HTMLInputElement).value
                            )
                        "
                      />
                    </a-form-item>
                  </a-col>
                  <a-col :xs="24" :md="selected.kind !== 'builtin' ? 12 : 24">
                    <a-form-item :label="t('bettergiRenameSuffixLabel')">
                      <a-input
                        :value="selected.suffix ?? ''"
                        size="large"
                        :disabled="disabled"
                        @blur="
                          (event: Event) =>
                            selected &&
                            queue.rename(selected, 'suffix', (event.target as HTMLInputElement).value)
                        "
                      />
                    </a-form-item>
                  </a-col>
                </a-row>

                <template v-if="context?.rootConfigured">
                  <!-- key 绑定行实例 uid：切换队列行时重建面板，避免复用上一行的本地状态 -->
                  <GroupSettings
                    v-if="selected.kind === 'builtin'"
                    :key="`group:${selected.uid}`"
                    :editor="editor"
                    :group="selected.name"
                    :instance="queue.groupName(selected)"
                    :strategies="strategies"
                    :domains="domains"
                    :disabled="disabled"
                    :t="t"
                  />
                  <GroupProjects
                    v-else
                    :key="`project:${selected.uid}`"
                    :editor="editor"
                    :row="selected"
                    :name="projectGroupName"
                    :catalogs="catalogs"
                    :disabled="disabled"
                    :t="t"
                  />
                </template>
              </template>
              <div v-else class="bettergi-groups-detail-empty">
                {{ t('choose') }}
              </div>
            </div>
          </div>
        </template>
      </div>
    </SectionCard>

    <TeamSettings
      v-if="masEnabled"
      :editor="editor"
      :strategies="strategies"
      :domains="domains"
      :disabled="disabled"
      :t="t"
    />

    <AddGroupModal
      v-model:open="addOpen"
      :catalogs="catalogs"
      :queue="queue"
      :disabled="disabled"
      :t="t"
    />

    <RenameGroupModal
      v-model:open="renameOpen"
      :row="renameTarget"
      :name-locked="nameLocked"
      :t="t"
      @confirm="confirmRename"
    />

    <DuplicateGroupModal
      v-model:open="duplicateOpen"
      :row="duplicateTarget"
      :t="t"
      @confirm="confirmDuplicate"
    />
  </a-form>
</template>
