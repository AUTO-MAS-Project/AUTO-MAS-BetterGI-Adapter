<script setup lang="ts">
import { CloseOutlined, DownOutlined, QuestionCircleOutlined } from '@ant-design/icons-vue'
import type { DragonSettingField } from '../../shared/groupSettingsSchema'
import type { UserActions } from './userActions'

/**
 * 只读的选择字段：点击弹出候选弹窗，右侧箭头/清除按钮与 v5.10.0-beta.1 一致。
 * 用于策略、首领、秘境这类"候选多、需要分组浏览"的字段——普通下拉放不下，
 * 直接平铺也不是一条龙的挑法。
 */
const props = defineProps<{
  field: DragonSettingField
  editor: UserActions
  /** 已选值的展示文本（首领显示 `名-地区`，秘境显示 `名 · 地区`） */
  value?: string
  disabled?: boolean
  /** 表格单元格等由列头提供标题的场景 */
  hideLabel?: boolean
}>()

const emit = defineEmits<{ pick: []; clear: [] }>()
</script>

<template>
  <a-form-item>
    <template v-if="!hideLabel" #label>
      <span class="bgi-form-label">
        <span>{{ editor.t(field.label) }}</span>
        <a-tooltip v-if="field.help" :title="editor.t(field.help)">
          <QuestionCircleOutlined class="bgi-help-icon" />
        </a-tooltip>
      </span>
    </template>
    <!-- 点击热区挂在外层：a-input 的 click 是组件事件，点在框内空白/后缀不一定冒泡到 -->
    <div
      class="bgi-picker-hit"
      @click="disabled ? undefined : emit('pick')"
    >
      <a-input
        :value="value"
        readonly
        size="large"
        class="bgi-picker-input"
        :placeholder="editor.t('choose')"
        :disabled="disabled"
      >
        <template #suffix>
          <CloseOutlined
            v-if="value"
            class="bgi-picker-clear"
            @click.stop="disabled ? undefined : emit('clear')"
          />
          <DownOutlined v-else class="bgi-picker-arrow" />
        </template>
      </a-input>
    </div>
  </a-form-item>
</template>
