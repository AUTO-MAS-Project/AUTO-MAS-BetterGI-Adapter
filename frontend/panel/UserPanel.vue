<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ReloadOutlined } from '@ant-design/icons-vue'
import { SectionCard } from '@auto-mas/ui'
import GameClient from './GameClient.vue'
import DragonQueue from './DragonQueue.vue'
import TeamSettings from './TeamSettings.vue'
import { usePanel, type Domain, type HostPluginPanelContext, type Option } from './bridge'

const props = defineProps<{ panel: HostPluginPanelContext }>()
const editor = usePanel(props.panel)
const { config, context, disabled, error, t, get, report, run, save, reloadContext } = editor

const ready = ref(false)
const strategies = ref<Option[]>([])
const nativeConfigs = ref<Option[]>([])
const domains = ref<Domain[]>([])
const assetErrors = ref<string[]>([])
const dailyRewardPartyDraft = ref(String(config.value.OneDragon?.DailyRewardPartyName ?? ''))

watch(
  () => config.value.OneDragon?.DailyRewardPartyName,
  next => {
    dailyRewardPartyDraft.value = String(next ?? '')
  }
)

const nativeConfigValue = computed(() => String(config.value.Task?.OneDragonConfigName || '默认配置'))
const nativeConfigOptions = computed(() => {
  const current = nativeConfigValue.value
  const list: Option[] = [
    {
      value: current,
      label: String(config.value.Task?.OneDragonConfigName || t('defaultValue')),
    },
  ]
  for (const item of nativeConfigs.value) {
    if (item.value !== current) list.push(item)
  }
  return list
})

async function loadOptions() {
  assetErrors.value = []
  if (!context.value?.rootConfigured) return
  const reads =
    context.value.base === 'native'
      ? [
          get<{ data: Option[] }>('one-dragon/configs').then(result => {
            nativeConfigs.value = result.data
          }),
        ]
      : [
          get<{ data: Option[] }>('strategies').then(result => {
            strategies.value = result.data
          }),
          get<{ data: Domain[] }>('domain-catalog').then(result => {
            domains.value = result.data
          }),
        ]
  for (const result of await Promise.allSettled(reads)) {
    if (result.status === 'rejected') assetErrors.value.push(String(result.reason))
  }
}

onMounted(async () => {
  try {
    await reloadContext()
    ready.value = true
    await loadOptions()
  } catch (cause) {
    report(cause)
  }
})

watch([() => context.value?.base, () => context.value?.rootConfigured], () => {
  if (ready.value) void loadOptions()
})

function commitDailyRewardParty() {
  const current = String(config.value.OneDragon?.DailyRewardPartyName ?? '')
  if (dailyRewardPartyDraft.value !== current) {
    void run(() => save('OneDragon', { DailyRewardPartyName: dailyRewardPartyDraft.value }))
  }
}
</script>

<template>
  <a-form layout="vertical" class="bgi-panel">
    <a-alert
      v-if="error"
      type="error"
      show-icon
      closable
      :message="error"
      @close="error = ''"
    />

    <a-spin v-if="!ready && !error" />

    <template v-if="ready && context">
      <GameClient :editor="editor" />

      <a-alert
        v-if="!context.rootConfigured"
        type="warning"
        show-icon
        :message="t('pickScriptRootDirectory')"
      />

      <a-alert
        v-for="(message, index) in assetErrors"
        :key="index"
        type="error"
        show-icon
        :message="message"
      >
        <template v-if="index === assetErrors.length - 1" #action>
          <a-button size="small" @click="loadOptions">
            <template #icon><ReloadOutlined /></template>
            {{ t('reload') }}
          </a-button>
        </template>
      </a-alert>

      <SectionCard
        v-if="context.base === 'native'"
        variant="plain"
        :title="t('taskConfiguration')"
      >
        <div class="bgi-stack">
          <a-alert type="info" show-icon :message="t('bettergiDirectModeAlert')" />
          <a-form-item :label="t('bettergiOneDragonName')">
            <a-select
              size="large"
              show-search
              option-filter-prop="label"
              :value="nativeConfigValue"
              :options="nativeConfigOptions"
              :disabled="disabled"
              @change="
                (val: unknown) =>
                  run(() => save('Task', { OneDragonConfigName: String(val ?? '') }))
              "
            />
          </a-form-item>
        </div>
      </SectionCard>

      <template v-else>
        <SectionCard variant="plain" :title="t('taskConfiguration')">
          <a-form-item :label="t('bettergiDailyRewardParty')">
            <a-input
              v-model:value="dailyRewardPartyDraft"
              size="large"
              :disabled="disabled"
              @blur="commitDailyRewardParty"
              @press-enter="commitDailyRewardParty"
            />
          </a-form-item>
        </SectionCard>

        <DragonQueue :editor="editor" :strategies="strategies" :domains="domains" />
        <TeamSettings :editor="editor" :strategies="strategies" :domains="domains" />
      </template>
    </template>
  </a-form>
</template>
