import { createApp, h } from 'vue'
import Antd from 'ant-design-vue'
import 'ant-design-vue/dist/reset.css'
import '../src/styles/panel.css'
import '../src/styles/picker.css'
import '../src/styles/bettergiGroupTags.css'
import '../src/styles/bettergiQueueCapsule.css'
import UserPanel from '../src/features/user/UserPanel.vue'
import { createPanel } from './mock'

const errors: string[] = []
const overlay = document.createElement('pre')
overlay.id = 'preview-errors'
overlay.style.cssText =
  'position:fixed;left:0;right:0;bottom:0;max-height:30vh;overflow:auto;margin:0;padding:8px 12px;background:#fff1f0;color:#a8071a;font:12px/1.5 monospace;z-index:99999;display:none'
document.body.appendChild(overlay)

function push(message: string) {
  errors.push(message)
  overlay.textContent = errors.join('\n')
  overlay.style.display = 'block'
}

window.addEventListener('error', event => push(`error: ${event.message}`))
window.addEventListener('unhandledrejection', event => push(`unhandledrejection: ${String(event.reason)}`))
const consoleError = console.error.bind(console)
console.error = (...args: unknown[]) => {
  push(args.map(String).join(' '))
  consoleError(...args)
}

// 宿主会给面板套 .mas-plugin-root[data-plugin-id]，面板样式都按根作用域写，
// 预览必须还原这层容器，否则截图里所有样式都会"消失"。
// 宿主还把正文与弹层分槽承载：正文 .mas-plugin-content + 弹层 [data-mas-popup-host]，
// 预览保持一致，才能验证 resolvePluginPopupContainer 的挂载结果。
const host = document.querySelector('#app') as HTMLElement
host.className = 'mas-plugin-root'
host.dataset.pluginId = 'bettergi_adapter'
host.innerHTML = ''
const mountPoint = document.createElement('div')
mountPoint.className = 'mas-plugin-content'
host.appendChild(mountPoint)
const popupHost = document.createElement('div')
popupHost.className = 'mas-plugin-popup-host'
popupHost.setAttribute('data-mas-popup-host', '')
host.appendChild(popupHost)

createApp({ render: () => h(UserPanel, { panel: createPanel() }) })
  .use(Antd)
  .mount(mountPoint)

/**
 * 场景脚本：headless 截图不能交互，挂载后按 `?scene=` 自动点到位。
 * - settings（默认）：选中「自动秘境」行，让右侧设置面板露出周表
 * - add：打开「添加配置组」弹窗
 * - team：打开第一支队伍的编辑弹窗
 * - projects：滚到「配置组」区（项目编辑器）
 */
const scene = new URLSearchParams(location.search).get('scene') ?? 'settings'

const wait = (ms: number) => new Promise(resolve => setTimeout(resolve, ms))

function clickByText(text: string) {
  const button = [...document.querySelectorAll('button')].find(node => node.textContent?.includes(text))
  button?.click()
  return Boolean(button)
}

function clickTab(text: string) {
  const tab = [...document.querySelectorAll('.ant-tabs-tab')].find(node => node.textContent?.includes(text))
  ;(tab?.querySelector('.ant-tabs-tab-btn') as HTMLElement | undefined)?.click()
  return Boolean(tab)
}

/** 按显示名点队列行（内置组是全名：自动秘境 / 自动地脉花…，不要按下标点）。 */
function clickRow(label: string) {
  const row = [...document.querySelectorAll('.group-row')].find(node => node.textContent?.includes(label))
  ;(row as HTMLElement | undefined)?.click()
  return Boolean(row)
}

/** 截图用：冻结/压平弹窗的缩放动画，否则虚拟时间下会拍到 scale 中间态。 */
function flattenModalAnimation() {
  const style = document.createElement('style')
  style.textContent =
    '.ant-modal { transform: none !important; opacity: 1 !important; animation: none !important; }' +
    '.ant-modal-mask { opacity: 0.45 !important; animation: none !important; }'
  document.head.appendChild(style)
}

async function runScene() {
  flattenModalAnimation()
  await wait(500)
  if (scene === 'settings') {
    clickRow('自动秘境')
  } else if (scene === 'addscripts') {
    clickRow('AAA狗粮批发')
    await wait(900)
    clickByText('添加脚本')
  } else if (scene === 'add') {
    clickByText('添加配置组')
  } else if (scene === 'team' || scene === 'team-boss' || scene === 'team-leyline') {
    const row = document.querySelector('.bgi-team-row') as HTMLElement | undefined
    ;(row?.querySelector('button') as HTMLElement | undefined)?.click()
    await wait(1200)
    if (scene !== 'team') {
      clickTab(scene === 'team-boss' ? '自动首领讨伐' : '自动地脉花')
      await wait(600)
    }
  } else if (scene === 'leyline' || scene === 'leyline-daily') {
    clickRow('自动地脉花')
    await wait(800)
    clickTab(scene === 'leyline' ? '每周地脉花' : '每日地脉花')
    if (scene === 'leyline-daily') {
      // 每日 / 每周互斥：打开每日那一栏的开关，表格才可用
      await wait(400)
      const toggle = document.querySelector(
        '.bettergi-settings-pane .ant-tabs-tabpane-active .bettergi-weekly-top .ant-switch'
      ) as HTMLElement | undefined
      toggle?.click()
    }
  } else if (scene === 'reward') {
    clickRow('自动秘境')
    await wait(700)
    clickTab('每周秘境')
    await wait(600)
    const firstRow = document.querySelectorAll('.bettergi-weekly-table .ant-table-row')[0]
    const selector = firstRow?.querySelector('.ant-select-selector') as HTMLElement | undefined
    selector?.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
    selector?.click()
  } else if (scene === 'projects') {
    document.querySelector('.bgi-project-toolbar')?.scrollIntoView({ block: 'start' })
  } else if (scene === 'strategy') {
    clickRow('自动秘境')
    await wait(700)
    const hit = document.querySelector('.bgi-picker-hit') as HTMLElement | undefined
    hit?.click()
  } else if (scene === 'zoom') {
    clickRow('自动秘境')
    await wait(700)
    clickByText('放大')
  } else if (scene === 'weekly') {
    clickRow('自动秘境')
    await wait(600)
    clickTab('每周秘境')
  } else if (scene === 'teapot' || scene === 'teapot-legacy' || scene === 'teapot-empty') {
    clickRow('领取尘歌壶奖励')
    await wait(900)
    document.querySelector('.bettergi-serenitea-purchase')?.scrollIntoView({ block: 'start' })
  } else if (scene === 'domainpicker') {
    const rows = document.querySelectorAll('.group-row')
    ;(rows[3] as HTMLElement | undefined)?.click()
    await wait(600)
    clickTab('每周秘境')
    await wait(500)
    // 表格里每行有两个 picker：策略在前、秘境在后，取第 2 个即「秘境」列
    const pickers = document.querySelectorAll('.bettergi-weekly-table .bgi-picker-hit')
    ;(pickers[1] as HTMLElement | undefined)?.click()
  }
}

void runScene()
