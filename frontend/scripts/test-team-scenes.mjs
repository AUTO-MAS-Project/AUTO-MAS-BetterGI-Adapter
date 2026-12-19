import assert from 'node:assert/strict'
import test from 'node:test'

import { teamSceneTone } from '../src/shared/teamScenes.ts'

const DOMAINS = [
  { name: '角色养成本', category: 'MasteryDomain' },
  { name: '武器养成本', category: 'ForgeryDomain' },
  { name: '圣遗物本', category: 'BlessDomain' },
]

test('匹配场景按原生分类着色：秘境三类 + 首领 + 两种地脉花', () => {
  assert.equal(teamSceneTone('domain', { domain: '角色养成本' }, DOMAINS), 'blue')
  assert.equal(teamSceneTone('domain', { domain: '武器养成本' }, DOMAINS), 'green')
  assert.equal(teamSceneTone('domain', { domain: '圣遗物本' }, DOMAINS), 'orange')
  assert.equal(teamSceneTone('boss', { boss: '纯水精灵' }, DOMAINS), 'red')
  assert.equal(teamSceneTone('leyline', { type: '启示之花' }, DOMAINS), 'purple')
  assert.equal(teamSceneTone('leyline', { type: '藏金之花' }, DOMAINS), 'gold')
})

test('条件缺失或未知分类回落到中性色，不误判成其他场景', () => {
  assert.equal(teamSceneTone('domain', { domain: '不存在' }, DOMAINS), 'neutral')
  assert.equal(teamSceneTone('domain', {}, DOMAINS), 'neutral')
  assert.equal(teamSceneTone('leyline', { type: '未知花' }, DOMAINS), 'neutral')
  assert.equal(teamSceneTone('leyline', {}, DOMAINS), 'neutral')
})

test('带地区的完整条件同样按分类判断', () => {
  assert.equal(
    teamSceneTone('domain', { region: '璃月', domain: '武器养成本' }, DOMAINS),
    'green'
  )
  assert.equal(
    teamSceneTone('leyline', { country: '璃月', type: '藏金之花' }, DOMAINS),
    'gold'
  )
})
