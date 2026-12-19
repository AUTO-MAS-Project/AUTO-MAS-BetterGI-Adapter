<script setup lang="ts">
import { NoData } from '@auto-mas/ui'
import type { Option } from '../../shared/api'
import { usePopupContainer } from '../../shared/popup'

/**
 * 统一的「战斗策略」挑选弹窗。
 * 顶部通用策略、各组策略字段、队伍表格与队伍编辑弹窗共用同一套外观和交互，
 * 不再使用会展开长列表的 a-select。
 */
const props = defineProps<{
  open: boolean
  t: (key: string) => string
  options: Option[]
  current?: string
  /** 缺省为页面标题「通用战斗策略」；队伍/自定义配置组可传入对应字段标题。 */
  title?: string
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  select: [value: string]
}>()

const pluginPopupContainer = usePopupContainer()

function choose(value: string) {
  emit('select', value)
}
</script>

<template>
  <a-modal
    :get-container="pluginPopupContainer"
    :open="props.open"
    :title="props.title || props.t('bettergiBattleStrategy')"
    :footer="null"
    :width="560"
    :z-index="1100"
    @update:open="(value: boolean) => emit('update:open', value)"
  >
    <div v-if="props.options.length" class="bgi-picker-list" role="listbox">
      <a-button
        v-for="item in props.options"
        :key="item.value"
        type="text"
        block
        class="bgi-picker-item"
        :class="{ active: props.current === item.value }"
        role="option"
        :aria-selected="props.current === item.value"
        @click="choose(item.value)"
      >
        <span class="bgi-picker-item-label">{{ item.label }}</span>
      </a-button>
    </div>
    <NoData v-else :description="props.t('bettergiPickerSelectStrategy')" />
  </a-modal>
</template>
