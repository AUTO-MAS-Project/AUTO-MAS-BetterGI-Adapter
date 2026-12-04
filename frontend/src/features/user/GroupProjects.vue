<script setup lang="ts">
/**
 * 配置组项目编辑面板（对齐 v5.10.0-beta.1 `BettergiGroupProjectEditor.vue` +
 * `BettergiGroupProjectBody.vue`）。实现见 `ProjectEditor.vue`；本文件保留历史文件名并转发属性。
 */
import ProjectEditor from './ProjectEditor.vue'
import type { UserActions } from './userActions'
import type { Entry } from '../../shared/queue'
import type { Catalogs } from './useCatalogs'

defineProps<{
  editor: UserActions
  row: Entry
  name: string
  catalogs: Catalogs
  disabled: boolean
  t: (key: string) => string
}>()
</script>

<template>
  <ProjectEditor
    :editor="editor"
    :row="row"
    :name="name"
    :catalogs="catalogs"
    :disabled="disabled"
    :t="t"
  />
</template>
