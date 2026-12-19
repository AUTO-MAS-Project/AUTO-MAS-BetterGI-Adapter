import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import assert from 'node:assert/strict'
import { test } from 'node:test'

const bridgeSource = readFileSync(
  new URL('../src/bettergi_adapter/resources/MASOneDragon/main.js', import.meta.url),
  'utf8'
)

for (const legacyValue of [false, true]) {
  test(`旧计划中的冒险之证开关为 ${legacyValue} 时仍执行地脉花`, async () => {
    // 新版 BGI 的公开任务参数不再提供 useAdventurerHandbook。
    class LeyLineParam {
      isResinExhaustionMode = false
      openModeCountMin = false
      team = ''
      friendshipTeam = ''
      useFragileResin = false
      useTransientResin = false

      constructor(count, country, leyLineOutcropType) {
        Object.assign(this, { count, country, leyLineOutcropType })
        Object.seal(this)
      }
    }

    const calls = []
    const messages = []
    await runInNewContext(`'use strict';\n${bridgeSource}`, {
      AutoLeyLineOutcropParam: LeyLineParam,
      dispatcher: { runAutoLeyLineOutcropTask: async param => { calls.push(param) } },
      genshin: { returnMainUi: async () => {} },
      log: { info: line => messages.push(line) },
      settings: {
        plan: JSON.stringify({
          version: 1,
          steps: [
            {
              uid: 'leyline',
              name: '自动地脉花',
              enabled: true,
              settings: {
                count: 3,
                country: '蒙德',
                leyLineOutcropType: '启示之花',
                useAdventurerHandbook: legacyValue,
                useFragileResin: String(legacyValue),
                useTransientResin: String(legacyValue),
                isResinExhaustionMode: String(legacyValue),
              },
            },
          ],
        }),
      },
    })

    assert.deepEqual(messages.filter(line => line.startsWith('MAS_STEP_FAIL:')), [])
    assert.ok(messages.includes('MAS_STEP_DONE: leyline 自动地脉花'))
    assert.equal(calls.length, 1)
    const [param] = calls
    assert.deepEqual([param.count, param.country, param.leyLineOutcropType], [3, '蒙德', '启示之花'])
    assert.equal('useAdventurerHandbook' in param, false)
    assert.deepEqual([param.useFragileResin, param.useTransientResin, param.isResinExhaustionMode], [legacyValue, legacyValue, legacyValue])
    assert.equal(messages.at(-1), 'MAS_PLAN_DONE')
  })
}

test('关闭每周秘境后只使用每日秘境、队伍、策略和奖励', async () => {
  class DomainParam {
    setCombatStrategyPath(name) { return name }
  }
  const calls = []
  const messages = []
  await runInNewContext(bridgeSource, {
    AutoDomainParam: DomainParam,
    dispatcher: { runAutoDomainTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: line => messages.push(line) },
    settings: {
      plan: JSON.stringify({ version: 1, steps: [{
        uid: 'domain', name: '自动秘境', enabled: true,
        settings: {
          weeklyDomainEnabled: false, domainName: 'daily', partyName: 'today',
          combatStrategyPath: 'daily-strategy', sundaySelectedValue: '0',
          weeklyDomain: { default: { domainName: 'weekly', partyName: 'old', strategy: 'old', reward: '2' } },
        },
      }] }),
    },
  })
  assert.ok(messages.includes('MAS_STEP_DONE: domain 自动秘境'), messages.join('\n'))
  assert.equal(calls.length, 1)
  const [param] = calls
  assert.deepEqual(
    [param.domainName, param.partyName, param.combatStrategyPath, param.sundaySelectedValue],
    ['daily', 'today', 'daily-strategy', '0'],
  )
})

test('累计领奖达上限时跳过首领步骤且不调用 BGI', async () => {
  class AutoBossParam {}
  const calls = []
  const messages = []
  await runInNewContext(bridgeSource, {
    AutoBossParam,
    dispatcher: { runAutoBossTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: line => messages.push(line) },
    settings: {
      plan: JSON.stringify({ version: 1, steps: [{
        uid: 'boss', name: '自动首领讨伐', enabled: true,
        settings: {
          bossName: '急冻树', specifyRunCount: true, runCount: 2,
          bossClaimLimitReached: true,
        },
      }] }),
    },
  })
  assert.equal(calls.length, 0)
  assert.ok(
    messages.includes('MAS_STEP_SKIP_LIMIT: boss 自动首领讨伐 已达累计成功领奖上限'),
    messages.join('\n'),
  )
  assert.ok(!messages.some(line => line.startsWith('MAS_STEP_BEGIN:')))
  assert.equal(messages.at(-1), 'MAS_PLAN_DONE')
})

test('树脂耗尽模式下强制关闭补充树脂开关', async () => {
  class AutoBossParam {}
  const calls = []
  await runInNewContext(bridgeSource, {
    AutoBossParam,
    dispatcher: { runAutoBossTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: () => {} },
    settings: {
      plan: JSON.stringify({ version: 1, steps: [{
        uid: 'boss', name: '自动首领讨伐', enabled: true,
        settings: {
          bossName: '急冻树', specifyRunCount: false,
          useTransientResin: true, useFragileResin: true, runCount: 3,
        },
      }] }),
    },
  })
  assert.equal(calls.length, 1)
  const [param] = calls
  assert.equal(param.specifyRunCount, false)
  assert.equal(param.useTransientResin, false)
  assert.equal(param.useFragileResin, false)
})

test('提升指南自动规划传入培养设置并把轮数上界恢复为原生等效 9999', async () => {
  class TrainingGuideParam {
    constructor(roundNum, path) {
      this.domainRoundNum = roundNum
      this.combatStrategyPath = path ?? ''
      // 模拟 SetDefault() 从全局 AutoDomainConfig 继承的原生默认/旧值。
      this.trainingGuideCalculateRunsEnabled = true
      this.trainingGuideRunPreference = 0
      this.trainingGuideCraftingBonusReservePercent = 7
      this.trainingGuideRewardRecognitionEnabled = true
      this.trainingGuideRewardFailureBudgetEnabled = false
      this.trainingGuideLowARAdaptationEnabled = false
      this.trainingGuideDiagnosticsEnabled = false
      this.trainingGuideFallbackDomainName = '旧的原生备选'
      this.trainingGuideFallbackSundaySelectedValue = '2'
    }

    setCombatStrategyPath(name) {
      return name
    }
  }

  const calls = []
  const messages = []
  await runInNewContext(bridgeSource, {
    AutoDomainParam: TrainingGuideParam,
    dispatcher: { runAutoDomainTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: line => messages.push(line) },
    settings: {
      plan: JSON.stringify({
        version: 1,
        steps: [{
          uid: 'guide',
          name: '自动秘境',
          enabled: true,
          settings: {
            weeklyDomainEnabled: false,
            domainName: '根据提升指南选择秘境',
            specifyResinUse: true,
            originalResinUseCount: 1,
            trainingGuideCalculateRunsEnabled: true,
            trainingGuideRunPreference: '1',
            trainingGuideCraftingBonusReservePercent: '7',
            trainingGuideRewardRecognitionEnabled: 'false',
            trainingGuideRewardFailureBudgetEnabled: 'true',
            trainingGuideLowARAdaptationEnabled: true,
            trainingGuideDiagnosticsEnabled: true,
          },
        }],
      }),
    },
  })

  assert.deepEqual(messages.filter(line => line.startsWith('MAS_STEP_FAIL:')), [])
  assert.ok(messages.includes('MAS_STEP_DONE: guide 自动秘境'), messages.join('\n'))
  assert.equal(calls.length, 1)
  const [param] = calls
  // 指定树脂仅 1 次时构造值为 1，但自动培养模式必须改由原生预算决定何时停。
  assert.equal(param.domainRoundNum, 9999)
  assert.equal(param.trainingGuideCalculateRunsEnabled, true)
  assert.equal(param.trainingGuideRunPreference, 1)
  assert.equal(typeof param.trainingGuideRunPreference, 'number')
  assert.equal(param.trainingGuideCraftingBonusReservePercent, 7)
  assert.equal(typeof param.trainingGuideCraftingBonusReservePercent, 'number')
  assert.equal(param.trainingGuideRewardRecognitionEnabled, false)
  assert.equal(param.trainingGuideRewardFailureBudgetEnabled, true)
  assert.equal(param.trainingGuideLowARAdaptationEnabled, true)
  assert.equal(param.trainingGuideDiagnosticsEnabled, true)
  // Plan 不含 fallback，也必须清掉 SetDefault() 从全局继承的旧值。
  assert.equal(param.trainingGuideFallbackDomainName, '')
  assert.equal(param.trainingGuideFallbackSundaySelectedValue, '')
  assert.equal(messages.some(line => line.startsWith('MAS_PROP_UNSUPPORTED:')), false)
  assert.equal(messages.at(-1), 'MAS_PLAN_DONE')
})

test('培养自动模式未显式写总开关时按 Param 继承值决定是否放宽轮数', async () => {
  class TrainingGuideParam {
    constructor(roundNum) {
      this.domainRoundNum = roundNum
      this.trainingGuideCalculateRunsEnabled = true
      this.trainingGuideFallbackDomainName = '旧备选'
      this.trainingGuideFallbackSundaySelectedValue = '2'
    }
  }
  const calls = []
  await runInNewContext(bridgeSource, {
    AutoDomainParam: TrainingGuideParam,
    dispatcher: { runAutoDomainTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: () => {} },
    settings: {
      plan: JSON.stringify({ version: 1, steps: [{
        uid: 'inherit',
        name: '自动秘境',
        enabled: true,
        settings: {
          weeklyDomainEnabled: false,
          domainName: '根据提升指南选择秘境',
          specifyResinUse: true,
          originalResinUseCount: 1,
        },
      }] }),
    },
  })
  assert.equal(calls.length, 1)
  assert.equal(calls[0].domainRoundNum, 9999)
  assert.equal(calls[0].trainingGuideFallbackDomainName, '')
  assert.equal(calls[0].trainingGuideFallbackSundaySelectedValue, '')
})

test('手动秘境与关闭自动计算的提升指南首本模式保留原 roundNum 语义', async () => {
  class TrainingGuideParam {
    constructor(roundNum) {
      this.domainRoundNum = roundNum
      this.trainingGuideCalculateRunsEnabled = true
      this.trainingGuideRunPreference = 0
      this.trainingGuideCraftingBonusReservePercent = 7
      this.trainingGuideFallbackDomainName = '旧备选'
      this.trainingGuideFallbackSundaySelectedValue = '2'
    }
  }
  for (const [name, domainName, calculate] of [
    ['manual', '逆悬的冰河', true],
    ['guide-first-only', '根据提升指南选择秘境', false],
  ]) {
    const calls = []
    await runInNewContext(bridgeSource, {
      AutoDomainParam: TrainingGuideParam,
      dispatcher: { runAutoDomainTask: async param => { calls.push(param) } },
      genshin: { returnMainUi: async () => {} },
      log: { info: () => {} },
      settings: {
        plan: JSON.stringify({ version: 1, steps: [{
          uid: name,
          name: '自动秘境',
          enabled: true,
          settings: {
            weeklyDomainEnabled: false,
            domainName,
            specifyResinUse: true,
            originalResinUseCount: 1,
            trainingGuideCalculateRunsEnabled: calculate,
            trainingGuideRunPreference: 1,
          },
        }] }),
      },
    })
    assert.equal(calls.length, 1, name)
    assert.equal(calls[0].domainRoundNum, 1, name)
    assert.equal(calls[0].trainingGuideCalculateRunsEnabled, calculate, name)
    assert.equal(calls[0].trainingGuideRunPreference, 1, name)
    // 非自动规划也清空原生 fallback：备选完全由 MAS 步骤编排负责。
    assert.equal(calls[0].trainingGuideFallbackDomainName, '', name)
    assert.equal(calls[0].trainingGuideFallbackSundaySelectedValue, '', name)
  }
})

test('旧版 BGI 缺少 trainingGuide 属性时只记录不支持并继续运行', async () => {
  const unsupported = new Set([
    'trainingGuideCalculateRunsEnabled',
    'trainingGuideRunPreference',
    'trainingGuideCraftingBonusReservePercent',
    'trainingGuideRewardRecognitionEnabled',
    'trainingGuideRewardFailureBudgetEnabled',
    'trainingGuideLowARAdaptationEnabled',
    'trainingGuideDiagnosticsEnabled',
    'trainingGuideFallbackDomainName',
    'trainingGuideFallbackSundaySelectedValue',
  ])
  class LegacyDomainParam {
    constructor(roundNum) {
      this.domainRoundNum = roundNum
      return new Proxy(this, {
        get(target, prop, receiver) {
          if (unsupported.has(prop)) throw new Error('no suitable property or field: ' + String(prop))
          return Reflect.get(target, prop, receiver)
        },
        set(target, prop, value, receiver) {
          if (unsupported.has(prop)) throw new Error('no suitable property or field: ' + String(prop))
          return Reflect.set(target, prop, value, receiver)
        },
      })
    }
  }
  const calls = []
  const messages = []
  await runInNewContext(bridgeSource, {
    AutoDomainParam: LegacyDomainParam,
    dispatcher: { runAutoDomainTask: async param => { calls.push(param) } },
    genshin: { returnMainUi: async () => {} },
    log: { info: line => messages.push(line) },
    settings: {
      plan: JSON.stringify({ version: 1, steps: [{
        uid: 'legacy',
        name: '自动秘境',
        enabled: true,
        settings: {
          weeklyDomainEnabled: false,
          domainName: '根据提升指南选择秘境',
          specifyResinUse: true,
          originalResinUseCount: 1,
          trainingGuideCalculateRunsEnabled: true,
          trainingGuideRunPreference: 1,
          trainingGuideCraftingBonusReservePercent: 7,
          trainingGuideRewardRecognitionEnabled: false,
          trainingGuideRewardFailureBudgetEnabled: true,
          trainingGuideLowARAdaptationEnabled: true,
          trainingGuideDiagnosticsEnabled: true,
        },
      }] }),
    },
  })
  assert.equal(calls.length, 1)
  assert.equal(calls[0].domainRoundNum, 1)
  assert.ok(messages.includes('MAS_STEP_DONE: legacy 自动秘境'), messages.join('\n'))
  assert.equal(messages.some(line => line.startsWith('MAS_STEP_FAIL:')), false)
  assert.equal(messages.filter(line => line.startsWith('MAS_PROP_UNSUPPORTED:')).length, 9)
  assert.ok(messages.some(line => line.startsWith('MAS_PROP_UNSUPPORTED: trainingGuideRunPreference ')))
  assert.ok(messages.some(line => line.startsWith('MAS_PROP_UNSUPPORTED: trainingGuideFallbackDomainName ')))
  assert.equal(messages.at(-1), 'MAS_PLAN_DONE')
})
