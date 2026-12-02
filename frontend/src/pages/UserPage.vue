<script setup lang="ts">
import UserPanel from '../features/user/UserPanel.vue'
import type { HostPluginPanelContext } from '../shared/bridge'

/**
 * 账号编辑页入口：只做薄壳。
 *
 * 整页（基本信息 → 配置来源 → 任务配置 → 脚本钩子 → 通知）都收在 `UserPanel` 里，
 * 保证 `BasicInfoBlock` / `GameClient` / `ConfigSourceBlock` / `TaskConfiguration` /
 * `TeamSettings` / `ScriptHooksBlock` / `NotifyBlock` 共用同一个 `usePanel(props.panel)`
 * 实例（对齐 v5.10.0-beta.1 `BetterGIUserEdit.vue` 的单一 editor 语义）。
 */
defineProps<{ panel: HostPluginPanelContext }>()
</script>

<template>
  <UserPanel :panel="panel" />
</template>
