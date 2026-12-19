import assert from 'node:assert/strict'
import test from 'node:test'

import {
  AUTOFIGHT_OPTION_GROUPS,
  autoFightOptionBlocks,
} from '../src/shared/autofightGroups.ts'

const field = (key, extra = {}) => ({ key, label: key, type: 'bool', ...extra })

test('四个原生 CardExpander 分组的标题和顺序固定', () => {
  assert.deepEqual(
    AUTOFIGHT_OPTION_GROUPS.map(group => group.title),
    [
      '自动检测战斗结束',
      '战斗中视觉识别配置',
      '盾奶位角色优先释放技能',
      '战斗后拾取动作',
    ]
  )
  assert.ok(AUTOFIGHT_OPTION_GROUPS.every(group => group.key))
  assert.deepEqual(
    AUTOFIGHT_OPTION_GROUPS.map(group => group.key),
    ['fightEnd', 'combatVision', 'guardian', 'pickup']
  )
})

test('按原生顺序归组，普通头尾字段不进入折叠组且保持成员顺序', () => {
  const fields = [
    field('generalHead'),
    field('endA', { autoFightGroup: 'fightEnd' }),
    field('visionA', { autoFightGroup: 'combatVision' }),
    field('guardianA', { autoFightGroup: 'guardian' }),
    field('endB', { autoFightGroup: 'fightEnd' }),
    field('pickupA', { autoFightGroup: 'pickup' }),
    field('visionB', { autoFightGroup: 'combatVision' }),
    field('guardianB', { autoFightGroup: 'guardian' }),
    field('tailA', { autoFightTail: true }),
  ]
  const blocks = autoFightOptionBlocks(fields)
  assert.deepEqual(
    blocks.map(block => block.key),
    [undefined, 'fightEnd', 'combatVision', 'guardian', 'pickup', undefined]
  )
  assert.deepEqual(
    blocks.map(block => block.fields.map(item => item.key)),
    [
      ['generalHead'],
      ['endA', 'endB'],
      ['visionA', 'visionB'],
      ['guardianA', 'guardianB'],
      ['pickupA'],
      ['tailA'],
    ]
  )
  assert.equal(blocks[0].title, undefined)
  assert.equal(blocks[1].title, '自动检测战斗结束')
})

test('不渲染没有成员的分组；普通字段仍只有一块', () => {
  const visionOnly = autoFightOptionBlocks([
    field('general'),
    field('enable', { autoFightGroup: 'combatVision' }),
    field('swim', { autoFightTail: true }),
  ])
  assert.deepEqual(
    visionOnly.map(block => block.key),
    [undefined, 'combatVision', undefined]
  )
  assert.deepEqual(
    visionOnly.map(block => block.fields.map(item => item.key)),
    [['general'], ['enable'], ['swim']]
  )

  const plain = autoFightOptionBlocks([field('a'), field('b')])
  assert.equal(plain.length, 1)
  assert.equal(plain[0].key, undefined)
  assert.deepEqual(
    plain[0].fields.map(item => item.key),
    ['a', 'b']
  )
})
