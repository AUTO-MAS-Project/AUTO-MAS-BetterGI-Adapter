/**
 * 预览用 mock 宿主：一份假的账号配置 + 一个按路径分发的假后端。
 * 目的只是让面板渲染出真实布局，数值不必与真机一致。
 */
import { computed, ref, shallowRef } from 'vue'
import type { PluginPanelContext } from '@auto-mas/host'
import messages from '../../src/bettergi_adapter/i18n/zh-CN.json'

const table = messages as unknown as Record<string, string>

function lookup(key: string): string | undefined {
  const direct = [`plugins.bettergi_adapter.${key}`, `plugins.bettergi_adapter.panel.editor.${key}`, `plugins.bettergi_adapter.panel.editor.setting.${key}`]
  for (const full of direct) if (table[full] != null) return table[full]
  const suffix = `.${key}`
  const hit = Object.keys(table).find(full => full.endsWith(suffix))
  return hit ? table[hit] : undefined
}

const STRATEGIES = [
  '根据队伍自动选择',
  '钟离-那维莱特-万叶-希诺宁',
  '雷电将军-班尼特-行秋-香菱',
  '胡桃-夜兰-钟离-行秋',
].map(name => ({ value: name, label: name }))

const BUILTIN_GROUPS = [
  '领取邮件',
  '领取尘歌壶奖励',
  '合成树脂',
  '自动幽境危战',
  '自动地脉花',
  '自动首领讨伐',
  '自动秘境',
  '领取每日奖励',
]

const SCRIPTS = ['AAA狗粮批发', '自动钓鱼', '自动伐木', '自动采集', '自动派遣'].map(name => ({
  value: name,
  label: name,
}))

const DOMAINS = [
  { name: '无妄引咎密宫', region: '璃月', category: 'ForgeryDomain', rewards: ['追忆之注连', '绝缘之旗印'] },
  { name: '华池岩岫', region: '璃月', category: 'MasteryDomain', rewards: ['「勤劳」的教导', '「黄金」的哲学'] },
  { name: '缘觉塔', region: '须弥', category: 'MasteryDomain', rewards: ['「诤言」的教导', '「巧思」的哲学'] },
  // 真实 tp.json 里的至冬锻造本（用于覆盖「至冬」这批新秘境）
  {
    name: '妄念的创痕',
    region: '至冬',
    category: 'ForgeryDomain',
    rewards: ['苍星军势的征服', '藏窖灵浆的恣意', '凛雪帝皇的辞决'],
  },
  { name: '罪祸的终末', region: '枫丹', category: 'BlessDomain', rewards: [] },
  { name: '深水的流露', region: '枫丹', category: 'ForgeryDomain', rewards: ['昔时之歌', '黄金剧团'] },
  { name: '虹灵的净土', region: '纳塔', category: 'BlessDomain', rewards: [] },
]

const TEAMS = JSON.stringify([
  {
    name: '主队',
    strategy: '',
    advancedStrategy: '预留高级策略',
    note: '日常都用这队',
    enabled: true,
    scenes: {
      domain: [
        { region: '璃月', domain: '华池岩岫' },
        { region: '璃月', domain: '无妄引咎密宫' },
        { region: '枫丹', domain: '罪祸的终末' },
      ],
      leyline: [
        { country: '蒙德', type: '启示之花' },
        { country: '璃月', type: '藏金之花' },
      ],
      boss: [{ region: '璃月', boss: '纯水精灵' }],
    },
  },
  {
    name: '好感队',
    strategy: '雷电将军-班尼特-行秋-香菱',
    advancedStrategy: '',
    note: '',
    enabled: true,
    scenes: { domain: [], leyline: [], boss: [{ region: '璃月', boss: '纯水精灵' }] },
  },
])

const QUEUE = JSON.stringify([
  ...BUILTIN_GROUPS.map(name => ({ kind: 'builtin', name })),
  { kind: 'js', name: 'AAA狗粮批发' },
])

const PLAN = JSON.stringify({
  version: 1,
  steps: [
    { uid: 's1', kind: 'combat', name: '自动秘境', enabled: false, settings: {} },
    { uid: 's2', kind: 'combat', name: '自动首领', enabled: true, settings: {} },
  ],
})

const AUTOFIGHT_DEFAULTS = {
  enabled: false,
  enableCombatTargeting: false,
  lockLostWaitTime: 0.5,
  targetingDetectionInterval: 50,
  damageNumberRecognitionMode: 2,
  drawRecognitionResults: true,
  swimmingEnabled: true,
  actionSchedulerByCd: '',
  guardianAvatar: '',
  guardianCombatSkip: false,
  guardianAvatarHold: false,
  burstEnabled: false,
  'finishDetectConfig.fastCheckEnabled': false,
  'finishDetectConfig.fastCheckParams': '',
  'finishDetectConfig.checkAfterSwitchAvatar': false,
  'finishDetectConfig.checkEndDelay': '0.4;钟离,1.4;',
  'finishDetectConfig.beforeDetectDelay': '0.4',
  'finishDetectConfig.rotateFindEnemyEnabled': false,
  'finishDetectConfig.rotaryFactor': 12,
  'finishDetectConfig.isFirstCheck': false,
  'finishDetectConfig.checkBeforeBurst': false,
  'finishDetectConfig.skipFightEndCheckWhenEnemyVisible': false,
  'finishDetectConfig.blockCheckBeforeBattleSeconds': 0,
  'finishDetectConfig.paimonEndCheckEnabled': false,
  'finishDetectConfig.paimonEndCheckDelay': 0.2,
}

const AUTOFIGHT_GROUP = {
  autoFightEnabled: true,
  teamMode: 'native',
  teamName: '',
  strategyName: '根据队伍自动选择',
  fightFinishDetectEnabled: true,
  actionSchedulerByCd: '',
  onlyPickEliteDropsMode: 'Closed',
  pickDropsAfterFightEnabled: true,
  pickDropsAfterFightSeconds: 15,
  battleThresholdForLoot: null,
  kazuhaPickupEnabled: true,
  qinDoublePickUp: false,
  guardianAvatar: '',
  guardianCombatSkip: false,
  guardianAvatarHold: false,
  burstEnabled: false,
  kazuhaPartyName: '',
  swimmingEnabled: true,
  expBasedPickupEnabled: false,
  timeout: 120,
  enableCombatTargeting: false,
  lockLostWaitTime: 0.5,
  targetingDetectionInterval: 50,
  damageNumberRecognitionMode: 2,
  drawRecognitionResults: true,
  'finishDetectConfig.fastCheckEnabled': false,
  'finishDetectConfig.fastCheckParams': '',
  'finishDetectConfig.checkAfterSwitchAvatar': false,
  'finishDetectConfig.checkEndDelay': '0.4;钟离,1.4;',
  'finishDetectConfig.beforeDetectDelay': '0.4',
  'finishDetectConfig.rotateFindEnemyEnabled': false,
  'finishDetectConfig.rotaryFactor': 12,
  'finishDetectConfig.isFirstCheck': false,
  'finishDetectConfig.checkBeforeBurst': false,
  'finishDetectConfig.skipFightEndCheckWhenEnemyVisible': false,
  'finishDetectConfig.blockCheckBeforeBattleSeconds': 0,
  'finishDetectConfig.paimonEndCheckEnabled': false,
  'finishDetectConfig.paimonEndCheckDelay': 0.2,
}

const TEAPOT_PURCHASE_PREVIEWS: Record<string, unknown[]> = {
  teapot: ['星期三', '须臾树脂', '祝圣精华'],
  'teapot-legacy': ['须臾树脂'],
  'teapot-empty': [],
}

const CONFIG: Record<string, Record<string, unknown>> = {
  Info: {
    Name: '主号',
    Status: true,
    RemainedDay: -1,
    Notes: '日常托管',
    Base: 'independent',
    IfQuickConfig: false,
    RootPath: 'D:\\BetterGI',
    Id: '100000001',
    Password: '',
  },
  Task: { OneDragonConfigName: '默认配置' },
  Switch: { Uid: '100000001', Resource: '官服', GamePath: 'D:\\Genshin\\YuanShen.exe' },
  OneDragon: {
    Groups: BUILTIN_GROUPS,
    CustomGroups: '[]',
    Queue: QUEUE,
    Plan: PLAN,
    Teams: TEAMS,
    IfUseCustomGroups: false,
    IfUseTeams: true,
    PartyName: '主队',
    AutoBossStrategyName: '',
    DefaultAdvancedStrategy: '默认高级策略',
    DailyRewardPartyName: '好感队',
    UseExecutionLayer: true,
  },
  Notify: { Enabled: false, PushLogMode: '汇总', ToAddress: '', IfSendMail: false, IfSendStatistic: false, IfServerChan: false, ServerChanKey: '' },
  Run: { RunTimesLimit: 3, RunTimeLimit: 45, ProxyTimesLimit: 0, TaskTimeLimit: 30, HardTimeLimit: 120, ExecutionSession: 'main' },
  Game: { Enabled: true, LaunchBeforeTask: true, CloseOnFinish: false, WaitTime: 30 },
  Update: {},
  Game0: {},
}

function body<T>(data: T) {
  return { ok: true, status: 200, data: { code: 200, status: 'success', message: 'ok', data } }
}

/** 少数端点的负载就在顶层（`/editor/user/...`、`game-info`），不能再套一层 data。 */
function flat<T extends object>(payload: T) {
  return { ok: true, status: 200, data: { code: 200, status: 'success', message: 'ok', ...payload } }
}

const SEEN: string[] = []

export function createPanel(): PluginPanelContext {
  const revision = ref(1)
  const values = ref(CONFIG)

  const request = async <T,>(method: string, path: string, payload?: unknown) => {
    SEEN.push(`${method} ${path.split('?')[0]}`)
    const clean = path.split('?')[0]
    if (method === 'POST') {
      revision.value += 1
      if (clean.endsWith('/bettergi/script-group/autofight')) {
        const settings = (payload as { settings?: Record<string, unknown> } | undefined)?.settings
        if (settings) {
          Object.assign(AUTOFIGHT_GROUP, settings)
          if (typeof settings.teamMode === 'string' && settings.teamMode !== 'fixed') {
            AUTOFIGHT_GROUP.teamName = ''
          }
        }
        return body(AUTOFIGHT_GROUP) as never as T
      }
      return body({}) as never as T
    }
    if (clean.endsWith('/bettergi/strategies')) return body(STRATEGIES) as never as T
    if (clean.endsWith('/bettergi/js-scripts')) return body(SCRIPTS) as never as T
    if (clean.endsWith('/bettergi/script-groups')) return body([{ value: '默认配置组', label: '默认配置组' }]) as never as T
    if (clean.endsWith('/bettergi/key-mouse-scripts')) return body([{ value: '每日委托.json', label: '每日委托.json' }]) as never as T
    if (clean.endsWith('/bettergi/auto-pathing-tree'))
      return body([{ name: '蒙德', dirs: [{ name: '宝箱', dirs: [], files: ['蒙德/宝箱/望风山地.json', '蒙德/宝箱/坠星山谷.json'] }], files: ['蒙德/每日委托.json'] }]) as never as T
    if (clean.endsWith('/bettergi/domain-catalog')) return body(DOMAINS) as never as T
    if (clean.endsWith('/bettergi/one-dragon/configs')) return body([{ value: '默认配置', label: '默认配置' }]) as never as T
    if (clean.endsWith('/bettergi/one-dragon/custom-groups')) return body([]) as never as T
    if (clean.endsWith('/bettergi/autofight/defaults'))
      return body(AUTOFIGHT_DEFAULTS) as never as T
    if (clean.endsWith('/bettergi/script-group/autofight'))
      return body(AUTOFIGHT_GROUP) as never as T
    if (clean.endsWith('/bettergi/game-info'))
      return flat({ installPath: 'D:\\Genshin\\YuanShen.exe', globalPath: 'D:\\Genshin\\YuanShen.exe', channel: '官服' }) as never as T
    if (clean.endsWith('/bettergi/one-dragon/settings'))
      return body({
        SereniteaPotTpType: '地图传送',
        SecretTreasureObjects:
          TEAPOT_PURCHASE_PREVIEWS[new URLSearchParams(location.search).get('scene') ?? ''] ?? [],
        WeeklyDomainEnabled: true,
        PartyName: '主队',
        StrategyName: '',
        DomainName: '妄念的创痕',
        SundayWeeklySelectedValue: '1',
        MondayPartyName: '主队',
        MondayStrategyName: '',
        MondayDomainName: '无妄引咎密宫',
        MondaySelectedValue: '2',
        MondayRunDomain: true,
        TuesdayPartyName: '好感队',
        TuesdayStrategyName: '雷电将军-班尼特-行秋-香菱',
        TuesdayDomainName: '缘觉塔',
        TuesdaySelectedValue: '0',
        TuesdayRunDomain: true,
        WednesdayRunDomain: false,
        // 自动地脉花：每日 + 每周两套（用于预览表格式布局）
        // false = 每周地脉花可用（它与每日互斥，共用同一个 invert 键）
        leyLineDailyEnabled: false,
        friendshipTeam: '好感队',
        team: '主队',
        combatStrategyPath: '钟离-那维莱特-万叶-希诺宁',
        country: '蒙德',
        leyLineOutcropType: '启示之花',
        LeyLineDefaultTeam: '主队',
        LeyLineDefaultStrategy: '',
        LeyLineDefaultCountry: '璃月',
        LeyLineDefaultType: '藏金之花',
        LeyLineTimeout: 120,
        LeyLineMondayTeam: '主队',
        LeyLineMondayStrategy: '',
        LeyLineMondayCountry: '蒙德',
        LeyLineMondayType: '启示之花',
        LeyLineRunMonday: true,
        LeyLineTuesdayTeam: '好感队',
        LeyLineTuesdayStrategy: '雷电将军-班尼特-行秋-香菱',
        LeyLineTuesdayCountry: '璃月',
        LeyLineTuesdayType: '藏金之花',
        LeyLineRunTuesday: false,
        AutoBossName: '纯水精灵',
        AutoBossTeamName: '主队',
        AutoBossStrategyName: '',
        AutoBossReviveRetryCount: 3,
        AutoBossReturnToStatueAfterEachRound: false,
        AutoBossRewardRecognitionEnabled: false,
        AutoBossTimeout: 240,
      }) as never as T
    if (clean.includes('/bettergi/global-domain/settings')) return body({}) as never as T
    if (clean.includes('/bettergi/global-stygian/settings')) return body({}) as never as T
    if (clean.includes('/bettergi/script-group/detail'))
      return body({ name: '默认配置组', projects: [{ name: 'AAA狗粮批发', folderName: 'AAA狗粮批发', type: 'Javascript', status: 'Enabled', schedule: 'Daily', runNum: 1 }] }) as never as T
    if (clean.includes('/bettergi/script-readme')) return body('脚本说明占位') as never as T
    if (clean.includes('/bettergi/script-settings-ui')) return body([]) as never as T
    if (clean.startsWith('/editor/user/')) return flat({ rootConfigured: true, gamePath: 'D:\\Genshin\\YuanShen.exe' }) as never as T
    return body({}) as never as T
  }

  const panel = {
    mount: {
      pageId: 'user',
      pluginName: 'BetterGI',
      revision: 'preview',
      activationId: 'preview',
      artifacts: {},
      entry: 'user.js',
    },
    target: { kind: 'user', scriptId: '11111111-1111-1111-1111-111111111111', userId: '22222222-2222-2222-2222-222222222222', planId: null, configUid: 'preview', day: null },
    surface: 'user',
    locale: ref('zh-CN'),
    locked: ref(false),
    busy: ref(false),
    values: computed(() => values.value),
    fieldErrors: ref({}),
    groups: ref([]),
    configRevision: revision,
    scriptName: ref('BetterGI'),
    scriptType: ref('BetterGI'),
    hasBackupTargets: ref(false),
    nativeSessionActive: ref(false),
    nativeSessionLoading: ref(false),
    t: (key: string, params?: Record<string, unknown>) => {
      const text = lookup(key) ?? key
      if (!params) return text
      return Object.entries(params).reduce((acc, [name, value]) => acc.replace(new RegExp(`\\{${name}\\}`, 'g'), String(value)), text)
    },
    translate: (keys: unknown[]) => ({ locale: 'zh-CN', revision: 1, messages: Object.fromEntries(keys.map(key => [String(key), lookup(String(key)) ?? String(key)])) }),
    request: request as never,
    saveConfig: async (changes: Array<{ group: string; field: string; value: unknown }>) => {
      const next = { ...values.value }
      for (const change of changes) {
        const group = { ...(next[change.group] as Record<string, unknown>) }
        group[change.field] = change.value
        next[change.group] = group
      }
      values.value = next
      revision.value += 1
      return { ok: true, code: 'ok' }
    },
    runAction: async () => 'success' as const,
    pickPath: async () => ({ cancelled: true, path: null }),
    confirm: async () => ({ confirmed: true }),
    notify: () => undefined,
    openPage: () => undefined,
    back: () => undefined,
    openExternal: () => undefined,
    openScriptSettings: () => undefined,
    startNativeSession: async () => undefined,
    openRestoreModal: () => undefined,
    onConfigReloaded: () => () => undefined,
    showDesktopSession: () => false,
    onDesktopSessionChange: () => () => undefined,
    __seen: SEEN,
  }

  return panel as unknown as PluginPanelContext
}

export { SEEN as __seenRequests }
