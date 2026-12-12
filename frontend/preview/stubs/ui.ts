/**
 * 预览用的 `@auto-mas/ui` 替身：只实现插件页面用到的零件。
 *
 * 注意：antd 组件必须**从包导入**再传给 `h()`。`h('a-switch')` 在渲染函数里会被当成
 * 普通 HTML 元素（字符串组件只在模板编译期解析），表现为"元素渲染了但没样式/没子节点"。
 */
import { defineComponent, h } from 'vue'
import { Button, Input, Modal, Popconfirm, Switch, Tooltip } from 'ant-design-vue'
import { DownOutlined, QuestionCircleOutlined } from '@ant-design/icons-vue'

export const SectionCard = defineComponent({
  name: 'SectionCard',
  props: { title: String, variant: String, collapsible: Boolean },
  setup(props, { slots }) {
    return () =>
      h('section', { class: 'preview-section-card' }, [
        h('div', { class: 'preview-section-head' }, [
          h('h3', { class: 'preview-section-title' }, props.title ?? ''),
          slots.actions ? h('div', {}, slots.actions()) : null,
        ]),
        slots.default ? slots.default() : null,
      ])
  },
})

export const FieldLabelWithHint = defineComponent({
  name: 'FieldLabelWithHint',
  props: { text: String, hint: String, variant: String },
  setup(props) {
    return () =>
      h('span', { class: 'bgi-form-label' }, [
        h('span', {}, props.text ?? ''),
        props.hint
          ? h(Tooltip, { title: props.hint }, () => h(QuestionCircleOutlined, { class: 'bgi-help-icon' }))
          : null,
      ])
  },
})

export const NoData = defineComponent({
  name: 'NoData',
  props: { description: String },
  setup(props) {
    return () => h('div', { class: 'preview-nodata' }, props.description ?? '')
  },
})

export const SwitchTile = defineComponent({
  name: 'SwitchTile',
  props: { title: String, description: String, checked: Boolean, disabled: Boolean },
  emits: ['update:checked'],
  setup(props, { emit }) {
    return () =>
      h('div', { class: 'preview-switch-tile' }, [
        h('div', { class: 'preview-switch-text' }, [
          h('div', { class: 'preview-switch-title' }, props.title ?? ''),
          h('div', { class: 'preview-switch-desc' }, props.description ?? ''),
        ]),
        h(Switch, {
          checked: props.checked,
          disabled: props.disabled,
          'onUpdate:checked': (value: boolean) => emit('update:checked', value),
        }),
      ])
  },
})

export const ConfirmActionButton = defineComponent({
  name: 'ConfirmActionButton',
  props: {
    title: String,
    description: String,
    okText: String,
    cancelText: String,
    danger: Boolean,
    disabled: Boolean,
    confirm: Function,
  },
  setup(props, { slots }) {
    return () =>
      h(
        Popconfirm,
        {
          title: props.description ?? props.title,
          okText: props.okText,
          cancelText: props.cancelText,
          disabled: props.disabled,
          onConfirm: () => props.confirm?.(),
        },
        () =>
          h(
            Button,
            { size: 'small', danger: props.danger, disabled: props.disabled, class: 'bettergi-weekly-clear' },
            () => slots.default?.()
          )
      )
  },
})

export const AppModal = defineComponent({
  name: 'AppModal',
  props: { open: Boolean, title: String, width: [Number, String], okText: String, cancelText: String },
  emits: ['update:open', 'ok', 'cancel'],
  setup(props, { emit, slots }) {
    return () =>
      h(
        Modal,
        {
          open: props.open,
          title: props.title,
          width: props.width,
          okText: props.okText,
          cancelText: props.cancelText,
          'onUpdate:open': (value: boolean) => emit('update:open', value),
          onOk: () => emit('ok'),
          onCancel: () => emit('cancel'),
        },
        slots
      )
  },
})

export const PathPickerField = defineComponent({
  name: 'PathPickerField',
  props: { value: String, placeholder: String, disabled: Boolean },
  emits: ['update:value'],
  setup(props, { emit }) {
    return () =>
      h(Input, {
        value: props.value,
        placeholder: props.placeholder,
        disabled: props.disabled,
        'onUpdate:value': (value: string) => emit('update:value', value),
      })
  },
})

// 仅脚本页使用，预览里给个占位避免解析失败
export const ProgramUpdateSettings = defineComponent({ name: 'ProgramUpdateSettings', setup: () => () => h('div') })
export const ScriptHardTimeoutField = defineComponent({ name: 'ScriptHardTimeoutField', setup: () => () => h('div') })
export const ScriptRunLimitField = defineComponent({ name: 'ScriptRunLimitField', setup: () => () => h('div') })
