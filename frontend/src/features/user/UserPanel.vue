<script setup lang="ts">
import { computed, onMounted, onScopeDispose, ref, watch } from 'vue'
import {
  HistoryOutlined,
  ReloadOutlined,
  SettingOutlined,
  SwapOutlined,
} from '@ant-design/icons-vue'
import { BasicInfoBlock, ConfigSourceBlock, NotifyBlock, ScriptHooksBlock } from '@auto-mas/blocks'
import { FieldLabelWithHint, NoData, SectionCard } from '@auto-mas/ui'
import { usePanel, type PluginPanelContext } from '@auto-mas/host'
import { useBetterGiAccount, type Domain, type Option } from '../../shared/api'
import {
  assertSaved,
  configChanges,
  translate,
  useOperationStatus,
  type Value,
} from '../../shared/operations'
import type { UserActions } from './userActions'
import type { Entry } from '../../shared/queue'
import { saveTaskFields } from '../../shared/taskFields'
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
import SettingsPicker from './SettingsPicker.vue'
import TeamSettings from './TeamSettings.vue'
import { useGroupSettings } from './useGroupSettings'
import {
  BUILTIN_GROUP_SETTING_SECTIONS,
  type DragonSettingField,
} from '../../shared/groupSettingsSchema'

/**
 * 账号编辑整页：对齐 v5.10.0-beta.1 `BetterGIUserEdit.vue`
 * 基本信息（含游戏客户端 + 配置来源 + 采集节点详情）→ 任务配置（2 栏队列 + 详情）
 * → 队伍配置 → 脚本钩子 → 通知。
 */
const props = defineProps<{ panel: PluginPanelContext }>()

const panel = usePanel(props.panel)
const { values: config, configRevision } = panel
const { disabled, error, report, runOperation } = useOperationStatus(panel)
const account = useBetterGiAccount(panel, report)
const { context, get, reloadContext } = account
const t = (key: string, params?: Record<string, string | number>) => translate(panel, key, params)
const editor: UserActions = { panel, ...account, disabled, report, runOperation, t }

function saveFields(group: string, fields: Record<string, Value>) {
  return runOperation(async () => {
    assertSaved(await panel.saveConfig(configChanges(group, fields)))
  })
}

/** 任务字段落库：共享来源写托管 `Shared`，其余写本账号（见 shared/taskFields）。 */
function saveTask(fields: Record<string, Value>) {
  return runOperation(() => saveTaskFields(editor, fields))
}

const ready = ref(false)
const strategies = ref<Option[]>([])
const domains = ref<Domain[]>([])
const oneDragonConfigs = ref<Option[]>([])
const assetError = ref('')
const dailyRewardPartyDraft = ref(
  String(editor.values.value.OneDragon?.DailyRewardPartyName ?? '')
)
const addOpen = ref(false)
const renameOpen = ref(false)
const renameTarget = ref<Entry | null>(null)
const duplicateOpen = ref(false)
const duplicateTarget = ref<Entry | null>(null)

const catalogs = useCatalogs(editor)
const queue = useDragonQueue(editor, catalogs)

/** 原生来源：MAS 任务面板整体隐藏（由 BGI 原生配置接管）。 */
const masEnabled = computed(() => config.value.Info?.Base !== 'native')
/** 当前是否共享配置（任务区横幅与标签用）。 */
const shared = computed(() => account.isShared.value)
/** 共享横幅：说明影响范围 + 使用共享配置的账号数。 */
const sharedBannerDesc = computed(
  () =>
    `${t('bettergiSharedConfigBannerDesc')}${t('bettergiSharedConfigBannerCount', {
      count: account.sharedAccountCount.value,
    })}`
)
/** 一条龙配置名展示：共享/独立用不同槽位名（后端文件名不变，仅展示）。 */
const masConfigLabel = computed(() =>
  shared.value ? t('bettergiSharedConfigSlot') : MAS_CONFIG_NAME
)
const selected = computed(() => queue.selected.value)
/** 任务字段有效视图：共享来源读托管 `Shared`，其余读本账号。 */
const oneDragon = computed(() => editor.values.value.OneDragon ?? {})

const nameLocked = computed(() => selected.value?.kind === 'builtin')
const projectGroupName = computed(() => (selected.value ? queue.groupName(selected.value) : ''))

/**
 * 内置组设置状态挂在这里（而不是面板内部）：
 * 内联面板与「放大」弹窗要共用同一份草稿，否则两边各写各的会互相覆盖。
 */
const settings = useGroupSettings(editor, {
  group: () => (selected.value?.kind === 'builtin' ? selected.value.name : ''),
  instance: () => (selected.value ? queue.groupName(selected.value) : ''),
  sections: () =>
    selected.value?.kind === 'builtin'
      ? (BUILTIN_GROUP_SETTING_SECTIONS[selected.value.name] ?? [])
      : [],
})

/**
 * 切行/实例改名/切配置来源都要重新读：步骤名由「同组行里 uid 最小者」决定，删掉首实例会让
 * 另一行继承基名，于是同一个 uid 也可能对应不同的读写键；配置来源决定读写落在哪一份
 * （Shared / 本账号 OneDragon），同名同 uid 的两侧内容完全不同，所以来源也必须进键。
 */
const settingsRowKey = (row: Entry) =>
  `${config.value.Info?.Base ?? ''}:${row.uid}:${queue.groupName(row)}`
const settingsKey = computed(() =>
  selected.value?.kind === 'builtin' && config.value.Info?.Base !== 'native'
    ? settingsRowKey(selected.value)
    : ''
)

/**
 * 配置来源切换的保存拦截：`ConfigSourceBlock` 直接调 `panel.saveConfig` 写 `Info.Base`。
 * 切来源前先把右栏草稿按**旧来源**结算（此时服务端来源还没变），失败就取消切换；
 * 写成功后 `settingsKey` 随来源变化，watcher 会 reset 并按新来源重读——旧来源的
 * 整份快照与在途读/写结果都不会带进新来源。
 */
const sourceGuardedPanel = new Proxy(panel, {
  get(target, prop, receiver) {
    if (prop !== 'saveConfig') return Reflect.get(target, prop, receiver)
    return async (
      changes: Parameters<PluginPanelContext['saveConfig']>[0],
      phase?: Parameters<PluginPanelContext['saveConfig']>[1]
    ) => {
      const switchesSource = changes.some(
        change => change.group === 'Info' && change.field === 'Base'
      )
      if (!switchesSource) return target.saveConfig(changes, phase)
      if (!(await settings.flushPending(true))) {
        panel.notify('error', t('bettergiSettingsSwitchBlocked'))
        return { ok: false, code: 'unsaved', message: 'settings unsaved' }
      }
      return target.saveConfig(changes, phase)
    }
  },
}) as PluginPanelContext

const zoomOpen = ref(false)

/**
 * 最近一次「已接受」的组键：保存失败时用它把选中行退回去。
 * 与 `settingsKey` 分开是因为后者是用户操作的目标，前者是真正落定过的状态。
 */
const appliedSettingsKey = ref('')
/** 回退选中行会再次触发下面的 watcher，用它跳过那一轮。 */
const revertingSelection = ref(false)

watch(settingsKey, async next => {
  if (revertingSelection.value) {
    revertingSelection.value = false
    return
  }
  // 切组前必须把草稿写下去：失败就留在原组——草稿与脏标记都还在，用户重试即可。
  // 若在这里继续走 reset()，界面会显示下一组的服务端值，而这一组还背着未落库的修改。
  const flushed = await settings.flushPending(true)
  if (!flushed && appliedSettingsKey.value && next !== appliedSettingsKey.value) {
    const target = queue.rows.value.find(
      row => settingsRowKey(row) === appliedSettingsKey.value
    )
    if (target) {
      revertingSelection.value = true
      queue.selectedUid.value = target.uid
    }
    props.panel.notify('error', t('bettergiSettingsSwitchBlocked'))
    return
  }
  zoomOpen.value = false
  settings.reset()
  appliedSettingsKey.value = next
  if (!next) return
  await settings.read()
})

/** 策略弹窗：顶部「通用战斗策略」与右栏策略字段共用同一个（field 为空即页面字段）。 */
const strategyOpen = ref(false)
const strategyField = ref<DragonSettingField>()

const pageStrategyLabel = computed(() => {
  const current = String(oneDragon.value.AutoBossStrategyName ?? '')
  if (!current) return ''
  return strategies.value.find(item => item.value === current)?.label ?? current
})

const strategyCurrent = computed(() => {
  const field = strategyField.value
  if (!field) return String(oneDragon.value.AutoBossStrategyName ?? '')
  const source = field.source ?? 'dragon'
  return String(settings.store.value[source]?.[field.key] ?? '')
})

function openStrategyPicker(field?: DragonSettingField) {
  strategyField.value = field
  strategyOpen.value = true
}

function confirmStrategy(value: string) {
  const field = strategyField.value
  strategyOpen.value = false
  if (!field) {
    updateOneDragon({ AutoBossStrategyName: value })
    return
  }
  settings.update(field, value)
}

/** 基本信息里的账号/密码字段（BasicInfoBlock 的 extra-fields 契约）。 */
const accountFields = computed(() => [
  {
    field: 'Id',
    type: 'text' as const,
    label: t('bettergiAccount'),
    hint: t('bettergiAccountHint'),
    placeholder: t('bettergiEnterAccount'),
  },
  {
    field: 'Password',
    type: 'password' as const,
    label: t('password'),
    hint: t('bettergiPasswordHint'),
    placeholder: t('bettergiEnterPasswordPlaceholder'),
  },
])

/**
 * 配置来源三态：shared = 托管级共享配置（任务字段与副本在托管内共用一份），
 * independent = 账号独立，native = 直接用 BetterGI 原生配置。
 */
const configModeOptions = computed(() => [
  {
    value: 'shared',
    title: t('configModeShared'),
    description: t('configModeSharedDesc'),
    icon: 'file' as const,
  },
  {
    value: 'independent',
    title: t('configModeIndependent'),
    description: t('configModeIndependentDesc'),
    icon: 'database' as const,
  },
  {
    value: 'native',
    title: t('configModeNative'),
    description: t('configModeNativeDesc'),
    icon: 'setting' as const,
  },
])

const pushLogModeOptions = computed(() => [
  { label: t('bettergiPushLogOff'), value: '关闭' },
  { label: t('bettergiPushLogList'), value: '逐条' },
  { label: t('bettergiPushLogSummary'), value: '汇总' },
])
const pushLogMode = computed(() => String(config.value.Notify?.PushLogMode ?? '汇总'))

watch(
  () => editor.values.value.OneDragon?.DailyRewardPartyName,
  next => {
    dailyRewardPartyDraft.value = String(next ?? '')
  }
)

let optionsVersion = 0
let configsVersion = 0

async function loadOptions() {
  const version = ++optionsVersion
  const revision = configRevision.value
  assetError.value = ''
  if (!context.value?.rootConfigured) return
  const results = await Promise.allSettled([
    get<{ data: Option[] }>('strategies'),
    get<{ data: Domain[] }>('domain-catalog'),
  ])
  if (version !== optionsVersion || revision !== configRevision.value) return
  const [strategyResult, domainResult] = results
  if (strategyResult.status === 'fulfilled') strategies.value = strategyResult.value.data
  if (domainResult.status === 'fulfilled') domains.value = domainResult.value.data
  const failure = results.find(result => result.status === 'rejected')
  if (failure?.status === 'rejected') assetError.value = String(failure.reason)
}

/** 一条龙配置名候选：下拉展开时按需拉取（与 v5.10.0-beta.1 同语义）。 */
async function loadOneDragonConfigs() {
  const version = ++configsVersion
  const revision = configRevision.value
  if (!context.value?.rootConfigured) return
  try {
    const result = await get<{ data: Option[] }>('one-dragon/configs')
    if (version === configsVersion && revision === configRevision.value) {
      oneDragonConfigs.value = result.data ?? []
    }
  } catch (cause) {
    if (version === configsVersion && revision === configRevision.value) report(cause)
  }
}

onScopeDispose(() => {
  optionsVersion++
  configsVersion++
})

onMounted(async () => {
  await runOperation(async () => {
    await reloadContext()
    await loadOptions()
  })
  await loadOneDragonConfigs()
  ready.value = true
})

// 配置来源切换（independent ⇄ native）会让整页任务区换语义：
// 目录快照、策略/秘境目录与一条龙配置名都需按新来源重拉。
watch(
  [
    () => config.value.Info?.Base,
    configRevision,
    () => context.value?.rootConfigured,
  ],
  () => {
    if (!ready.value) return
    void runOperation(async () => {
      await loadOptions()
      await loadOneDragonConfigs()
    })
  }
)

const retryOptions = () => void runOperation(loadOptions)

function commitDailyRewardParty() {
  const current = String(editor.values.value.OneDragon?.DailyRewardPartyName ?? '')
  if (dailyRewardPartyDraft.value === current) return
  void saveTask({ DailyRewardPartyName: dailyRewardPartyDraft.value })
}

function updateOneDragon(fields: Record<string, Value>) {
  void saveTask(fields)
}

/** 采集节点详情：`Notify.PushLogMode` 只接受三态字面量。 */
function commitPushLogMode(value: unknown) {
  void saveFields('Notify', { PushLogMode: String(value ?? '汇总') })
}

/** 「添加配置」按钮文案：共享 → 添加到独立；独立 → 添加到共享。 */
const copyTargetLabel = computed(() =>
  shared.value ? t('bettergiCopyToIndependent') : t('bettergiCopyToShared')
)

/**
 * 把当前来源的任务配置复制到另一份（shared ⇄ independent）。
 *
 * 方向由账号当前来源决定；复制会覆盖目标侧字段与同名副本文件，因此先弹确认，
 * 并在后端复制前自动归档一份当前配置（可经「配置恢复」找回）。
 */
async function copyTaskConfig() {
  const toShared = !shared.value
  const result = await panel.confirm({
    title: t('bettergiCopyTaskTitle'),
    message: toShared
      ? t('bettergiCopyToSharedConfirm')
      : t('bettergiCopyToIndependentConfirm'),
    confirmText: copyTargetLabel.value,
    cancelText: t('cancel'),
    danger: !toShared,
  })
  if (!result.confirmed) return
  await runOperation(async () => {
    const data = await editor.post<{ fields?: number; files?: number }>(
      'one-dragon/copy-task-config',
      {}
    )
    await reloadContext()
    panel.notify(
      'success',
      t('bettergiCopyTaskDone', {
        fields: data?.fields ?? 0,
        files: data?.files ?? 0,
      })
    )
  })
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
  queue.rename(target, payload)
  renameTarget.value = null
}

function removeRow(row: Entry) {
  void panel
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

/** 批量移除：与单行移除同一套确认，确认后一次落库。 */
function removeRows(rows: Entry[]) {
  void panel
    .confirm({
      title: t('bettergiMultiRemoveTitle'),
      message: t('bettergiMultiRemoveContent'),
      confirmText: t('bettergiMultiRemove'),
      cancelText: t('cancel'),
      danger: true,
    })
    .then(result => {
      if (result.confirmed) queue.removeMany(rows)
    })
}
</script>

<template>
  <div class="bettergi-page">
    <a-alert v-if="error" type="error" show-icon closable :message="error" @close="error = ''" />

    <a-alert
      v-if="context && !context.rootConfigured"
      type="warning"
      show-icon
      :message="t('pickScriptRootDirectory')"
    />

    <a-alert v-if="assetError" type="error" show-icon :message="assetError">
      <template #action>
        <a-button size="small" @click="retryOptions">
          <template #icon><ReloadOutlined /></template>
          {{ t('reload') }}
        </a-button>
      </template>
    </a-alert>

    <BasicInfoBlock :panel="panel" :extra-fields="accountFields">
      <GameClient :editor="editor" :disabled="disabled" :t="t" />

      <ConfigSourceBlock
        :panel="sourceGuardedPanel"
        embedded
        compact
        :show-actions="false"
        :quick-config-readonly="true"
        :options="configModeOptions"
        :base-binding="{ group: 'Info', field: 'Base' }"
        :quick-config-binding="shared ? undefined : { group: 'Info', field: 'IfQuickConfig' }"
      />

      <!-- 共享配置：任务字段与副本落在托管 Default，改动会同步到所有 shared 账号 -->
      <a-alert
        v-if="shared"
        type="warning"
        show-icon
        :message="t('bettergiSharedConfigBanner')"
        :description="sharedBannerDesc"
      />

      <a-row :gutter="24">
        <a-col :xs="24" :md="12">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('bettergiCollectNodeDetail')"
                :hint="t('bettergiCollectNodeDetailHint')"
                variant="form"
              />
            </template>
            <a-select
              size="large"
              class="bgi-select-full"
              :value="pushLogMode"
              :options="pushLogModeOptions"
              :disabled="disabled"
              @change="commitPushLogMode"
            />
          </a-form-item>
        </a-col>
        <a-col v-if="masEnabled" :xs="24" :md="12">
          <a-form-item>
            <template #label><span class="bgi-form-label">&nbsp;</span></template>
            <a-button size="large" block :disabled="disabled" @click="copyTaskConfig">
              <template #icon><SwapOutlined /></template>
              {{ copyTargetLabel }}
            </a-button>
          </a-form-item>
        </a-col>
      </a-row>
    </BasicInfoBlock>

    <a-form layout="vertical" class="bgi-panel">
      <SectionCard variant="plain" :title="t('taskConfiguration')">
        <template v-if="panel.hasBackupTargets?.value" #actions>
          <a-button size="small" :disabled="disabled" @click="panel.openRestoreModal?.()">
            <template #icon><HistoryOutlined /></template>
            {{ t('configRestoreTitle') }}
          </a-button>
        </template>

        <div class="bgi-stack">
          <a-alert v-if="!masEnabled" type="info" show-icon :message="t('bettergiDirectModeAlert')" />
          <a-alert
            v-if="masEnabled"
            type="info"
            show-icon
            :message="shared ? t('bettergiSharedConfigHowTo') : t('bettergiMasConfigHowTo')"
            :description="
              shared ? t('bettergiSharedConfigHowTo2') : t('bettergiMasConfigHowTo2')
            "
          />

          <a-row :gutter="24">
            <a-col :xs="24" :md="12">
              <a-form-item>
                <template #label>
                  <FieldLabelWithHint
                    :text="t('bettergiOneDragonName')"
                    :hint="t('bettergiOneDragonNameHint')"
                    variant="form"
                  />
                </template>
                <a-select
                  size="large"
                  class="bgi-select-full"
                  show-search
                  option-filter-prop="label"
                  :value="
                    masEnabled ? masConfigLabel : String(config.Task?.OneDragonConfigName ?? '')
                  "
                  :options="
                    masEnabled
                      ? [{ label: masConfigLabel, value: masConfigLabel }]
                      : oneDragonConfigs
                  "
                  :disabled="disabled || masEnabled"
                  @dropdown-visible-change="
                    (open: boolean) => {
                      if (open && !masEnabled) void loadOneDragonConfigs()
                    }
                  "
                  @change="
                    (v: unknown) =>
                      void saveFields('Task', { OneDragonConfigName: String(v ?? '') })
                  "
                />
              </a-form-item>
            </a-col>
            <a-col :xs="24" :md="12">
              <a-form-item v-if="masEnabled">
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
              <a-form-item v-else>
                <template #label>
                  <span class="bgi-form-label">&nbsp;</span>
                </template>
                <a-button
                  type="primary"
                  size="large"
                  block
                  :loading="panel.nativeSessionLoading?.value"
                  :disabled="disabled || panel.nativeSessionActive?.value"
                  @click="panel.startNativeSession?.()"
                >
                  <template #icon><SettingOutlined /></template>
                  {{ t('bettergiConfigure') }}
                </a-button>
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
                <SettingsPicker
                  :editor="editor"
                  :field="{
                    key: 'AutoBossStrategyName',
                    label: 'bettergiBattleStrategy',
                    type: 'strategy',
                    help: 'bettergiBattleStrategyHint',
                  }"
                  :value="pageStrategyLabel"
                  :disabled="disabled"
                  @pick="openStrategyPicker()"
                  @clear="updateOneDragon({ AutoBossStrategyName: '' })"
                />
              </a-col>
            </a-row>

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
                @remove-many="removeRows"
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

                  <template v-if="context?.rootConfigured">
                    <!-- 状态在页面级（settings），所以不需要按 uid 重建；放大时只渲染弹窗那一份，
                         避免同一组出现两个面板实例互相覆盖草稿 -->
                    <GroupSettings
                      v-if="selected.kind === 'builtin' && !zoomOpen"
                      :editor="editor"
                      :group="selected.name"
                      :instance="queue.groupName(selected)"
                      :strategies="strategies"
                      :domains="domains"
                      :disabled="disabled"
                      :t="t"
                      :settings="settings"
                      :on-pick-strategy="openStrategyPicker"
                      @zoom="zoomOpen = true"
                    />
                    <GroupProjects
                      v-else-if="selected.kind !== 'builtin'"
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
        :open-target="catalogs.openTarget"
      />
    </a-form>

    <ScriptHooksBlock :panel="panel" />
    <NotifyBlock :panel="panel" />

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

    <!-- 放大：与内联面板共用同一个 settings 实例（同一份草稿、同一条落库链） -->
    <a-modal
      v-model:open="zoomOpen"
      :footer="null"
      :width="980"
      :z-index="1050"
      :title="selected ? `${t('bettergiGroupSettingsZoom')} · ${queue.label(selected)}` : t('bettergiGroupSettingsZoom')"
    >
      <GroupSettings
        v-if="zoomOpen && selected && selected.kind === 'builtin'"
        embedded
        :editor="editor"
        :group="selected.name"
        :instance="queue.groupName(selected)"
        :strategies="strategies"
        :domains="domains"
        :disabled="disabled"
        :t="t"
        :settings="settings"
        :on-pick-strategy="openStrategyPicker"
      />
    </a-modal>

    <!-- 策略选择：顶部字段与右栏策略共用（field 为空表示写页面字段） -->
    <a-modal
      v-model:open="strategyOpen"
      :title="t('bettergiBattleStrategy')"
      :footer="null"
      :width="560"
      :z-index="1100"
    >
      <div v-if="strategies.length" class="bgi-picker-list">
        <a-button
          v-for="item in strategies"
          :key="item.value"
          type="text"
          block
          class="bgi-picker-item"
          :class="{ active: strategyCurrent === item.value }"
          @click="confirmStrategy(item.value)"
        >
          {{ item.label }}
        </a-button>
      </div>
      <NoData v-else :description="t('bettergiPickerSelectStrategy')" />
    </a-modal>
  </div>
</template>
