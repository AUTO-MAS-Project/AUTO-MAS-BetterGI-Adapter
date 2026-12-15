#!/usr/bin/env node
/**
 * 词条一致性：`src/bettergi_adapter/i18n/*.json` 的全部语种文件必须有同一批键。
 * 与 pytest 里的 `test_panel_editor_locales_share_one_key_set` 同口径，
 * 放在前端闸门里是因为 CI 的前端任务不装 Python。
 */
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const i18nDir = resolve(here, '../../src/bettergi_adapter/i18n')
const LOCALES = ['zh-CN', 'en-US', 'ja-JP', 'zh-TW', 'de-DE', 'sv-SE']

const tables = new Map()
for (const locale of LOCALES) {
  const path = resolve(i18nDir, `${locale}.json`)
  tables.set(locale, JSON.parse(readFileSync(path, 'utf8')))
}

const reference = tables.get('zh-CN')
const referenceKeys = Object.keys(reference).sort()
let failed = false

for (const locale of LOCALES) {
  const table = tables.get(locale)
  const keys = Object.keys(table).sort()
  const missing = referenceKeys.filter(key => !(key in table))
  const extra = keys.filter(key => !(key in reference))
  if (!missing.length && !extra.length) continue
  failed = true
  if (missing.length) process.stderr.write(`✖ ${locale} 缺少 ${missing.length} 条：${missing.slice(0, 5).join(', ')}\n`)
  if (extra.length) process.stderr.write(`✖ ${locale} 多出 ${extra.length} 条：${extra.slice(0, 5).join(', ')}\n`)
}

if (failed) process.exit(1)
process.stdout.write(`✔ ${LOCALES.length} 个语种键集一致（${referenceKeys.length} 条）\n`)
