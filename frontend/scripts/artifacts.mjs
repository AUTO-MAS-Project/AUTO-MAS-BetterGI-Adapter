#!/usr/bin/env node
/**
 * 产物闸门：确认 `src/bettergi_adapter/ui/*` 与 `frontend/src` 一致。
 *
 * 为什么不能直接 `git diff --exit-code`：
 * SFC 的 scoped 样式 id（`data-v-<8hex>`）与构建机器相关，本地重建与已提交产物会差若干位。
 * 这里按「首次出现顺序」把新 id 映射回 HEAD 里的 id，再做逐字节比较——等价性判断不受环境影响。
 *
 * 用法：
 *   node scripts/artifacts.mjs                 # 构建 + 与 HEAD 比对（CI / 提交前自检）
 *   node scripts/artifacts.mjs --against disk   # 构建 + 与工作区现有产物比对（"改完忘了重建"）
 *   node scripts/artifacts.mjs --no-build      # 不重新构建，只比对现有工作区
 *   node scripts/artifacts.mjs --fix           # 把归一后的产物写回工作区（准备提交时用）
 */
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const frontend = resolve(here, '..')
const repo = resolve(frontend, '..')
const artifactDir = 'src/bettergi_adapter/ui'
const ARTIFACTS = ['user.js', 'user.css', 'script.js', 'script.css']

const args = new Set(process.argv.slice(2))
const fix = args.has('--fix')
const build = !args.has('--no-build')
const headRef = readArg('--head-from') ?? 'HEAD'
/** `head`：产物是否随源码提交（CI 用）；`disk`：工作区产物是否是最新源码构建的（本地用）。 */
const against = readArg('--against') ?? 'head'

function readArg(name) {
  const index = process.argv.indexOf(name)
  return index >= 0 ? process.argv[index + 1] : undefined
}

const SCOPE_ID = /data-v-([0-9a-f]{8})/g

/** 未出现过的 scoped id，按首次出现顺序。 */
function scopeIds(text) {
  const seen = new Set()
  for (const match of text.matchAll(SCOPE_ID)) seen.add(match[1])
  return [...seen]
}

const toLF = text => text.replace(/\r\n/g, '\n')

function readHead(relativePath) {
  try {
    return execFileSync('git', ['show', `${headRef}:${relativePath}`], {
      cwd: repo,
      encoding: 'utf8',
      maxBuffer: 64 * 1024 * 1024,
      stdio: ['ignore', 'pipe', 'ignore'],
    })
  } catch {
    return null
  }
}

function firstDifference(left, right) {
  const limit = Math.min(left.length, right.length)
  for (let index = 0; index < limit; index += 1) {
    if (left[index] !== right[index]) return index
  }
  return left.length === right.length ? -1 : limit
}

/** 构建前先快照磁盘产物：`--against disk` 要拿它当基线（构建会就地覆盖）。 */
const snapshot = new Map()
for (const name of ARTIFACTS) {
  const absolute = resolve(repo, artifactDir, name)
  snapshot.set(name, existsSync(absolute) ? toLF(readFileSync(absolute, 'utf8')) : null)
}

if (build) {
  process.stdout.write('· 构建产物…\n')
  execFileSync('node', ['build.mjs'], { cwd: frontend, stdio: 'inherit' })
}

let failed = false
const diffs = []

for (const name of ARTIFACTS) {
  const relativePath = `${artifactDir}/${name}`
  const absolute = resolve(repo, relativePath)
  if (!existsSync(absolute)) {
    diffs.push(`${name}: 产物缺失`)
    failed = true
    continue
  }

  const built = toLF(readFileSync(absolute, 'utf8'))
  const baselineLabel = against === 'disk' ? '构建前的产物' : `${headRef} 提交的产物`
  const head = against === 'disk' ? (snapshot.get(name) ?? null) : readHead(relativePath)
  if (head === null) {
    diffs.push(`${name}: 读不到 ${headRef} 版本（是否为完整 git 克隆？）`)
    failed = true
    continue
  }
  const committed = toLF(head)

  const builtIds = scopeIds(built)
  const headIds = scopeIds(committed)
  let normalized = built

  if (builtIds.length !== headIds.length) {
    diffs.push(
      `${name}: scoped 样式 id 数量不一致（本次构建 ${builtIds.length} 个，已提交 ${headIds.length} 个）。\n` +
        '  新增/删除带 <style scoped> 的组件会让 id 数量变化，按序映射失效。\n' +
        '  处理：把该组件样式并入全局面板样式，或先提交一次产物（HEAD 与新构建同数量后即可按序归一）。'
    )
    failed = true
    continue
  }

  for (let index = 0; index < builtIds.length; index += 1) {
    normalized = normalized.split(`data-v-${builtIds[index]}`).join(`data-v-${headIds[index]}`)
  }

  if (normalized === committed) continue

  failed = true
  const at = firstDifference(normalized, committed)
  const from = Math.max(0, at - 60)
  diffs.push(
    `${name}: 与${baselineLabel}不一致（首个差异在偏移 ${at}）\n` +
      `  构建: …${normalized.slice(from, at + 100)}…\n` +
      `  基线: …${committed.slice(from, at + 100)}…`
  )
  if (fix) {
    writeFileSync(absolute, normalized, 'utf8')
    diffs.push(`  → 已按归一结果写回 ${relativePath}`)
  }
}

if (!failed) {
  process.stdout.write(`✔ 产物与源码一致（${ARTIFACTS.length} 个文件，scope id 已按序归一）\n`)
  process.exit(0)
}

process.stderr.write(`\n✖ 产物与源码不一致：\n\n${diffs.map(line => `- ${line}`).join('\n')}\n\n`)
if (!fix) {
  process.stderr.write('本地修：`npm run fix:artifacts`（归一后写回，再提交产物）\n')
}
process.exit(1)
