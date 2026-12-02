<script setup lang="ts">
import { BasicInfoBlock, ConfigSourceBlock, NotifyBlock, ScriptHooksBlock } from '@auto-mas/blocks'
import UserPanel from '../features/user/UserPanel.vue'
import type { HostPluginPanelContext } from '../shared/bridge'

defineProps<{ panel: HostPluginPanelContext }>()
</script>

<template>
  <div class="bettergi-page">
    <BasicInfoBlock :panel="panel" :extra-fields="['Id', 'Password']" />
    <ConfigSourceBlock :panel="panel" />
    <UserPanel :panel="panel" />
    <ScriptHooksBlock :panel="panel" />
    <NotifyBlock :panel="panel" />
  </div>
</template>

<style scoped>
.bettergi-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
</style>
