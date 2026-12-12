/** 预览用的 `@auto-mas/blocks` 替身：真实块由宿主提供，这里只渲染可读占位。 */
import { defineComponent, h } from 'vue'

const placeholder = (name: string, note: string) =>
  defineComponent({
    name,
    props: { panel: Object, extraFields: Array, options: Array, embedded: Boolean, compact: Boolean },
    setup(_props, { slots }) {
      return () =>
        h('section', { class: 'preview-section-card' }, [
          h('div', { class: 'preview-section-head' }, [h('h3', { class: 'preview-section-title' }, `${name}（宿主块占位）`)]),
          h('div', { class: 'preview-block-note' }, note),
          slots.default ? slots.default() : null,
        ])
    },
  })

export const BasicInfoBlock = placeholder('BasicInfoBlock', '账号名 / 状态 / 备注 / 剩余天数')
export const ConfigSourceBlock = placeholder('ConfigSourceBlock', '配置来源：独立配置 / 原生配置')
export const NotifyBlock = placeholder('NotifyBlock', '推送渠道与节点详情')
export const ScriptHooksBlock = placeholder('ScriptHooksBlock', '任务前后脚本')
export const GameBindingBlock = placeholder('GameBindingBlock', '游戏与设备')
export const MaintenanceBlock = placeholder('MaintenanceBlock', '维护')
export const WebhooksBlock = placeholder('WebhooksBlock', 'Webhook')
export const DeclarativeGroup = placeholder('DeclarativeGroup', '声明式字段组')
