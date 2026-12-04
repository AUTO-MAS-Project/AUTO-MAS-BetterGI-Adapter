<script setup lang="ts">
/**
 * 内置配置组设置面板（对齐 v5.10.0-beta.1 `BettergiDragonGroupSettings.vue`）。
 * 实现见 `GroupSettingsPane.vue`；本文件保留历史文件名并转发属性。
 */
import GroupSettingsPane from './GroupSettingsPane.vue'
import type { UserActions } from './userActions'
import type { Domain, Option } from '../../shared/api'

defineProps<{
  editor: UserActions
  group: string
  instance: string
  strategies: Option[]
  domains: Domain[]
  disabled: boolean
  t: (key: string) => string
}>()
</script>

<template>
  <GroupSettingsPane
    :editor="editor"
    :group="group"
    :instance="instance"
    :strategies="strategies"
    :domains="domains"
    :disabled="disabled"
    :t="t"
  />
</template>
