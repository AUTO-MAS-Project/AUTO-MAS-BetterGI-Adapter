import { computed, ref, watch } from 'vue'
import type { UserActions } from './userActions'
import type { Option } from '../../shared/api'
import type { Kind } from '../../shared/queue'

/** BetterGI `AutoPathing` 目录树节点（后端 `BetterGIPathingNode`）。 */
export type PathingNode = { name: string; dirs: PathingNode[]; files: string[] }

/** `a-tree` 数据节点：key=目录相对路径，files=该目录直接包含的路径文件（含相对前缀）。 */
export type PathingTreeNode = {
  key: string
  title: string
  files: string[]
  children: PathingTreeNode[]
}

function buildTree(nodes: PathingNode[], parent = ''): PathingTreeNode[] {
  return nodes.map(node => {
    const key = parent ? `${parent}/${node.name}` : node.name
    return {
      key,
      title: node.name,
      files: node.files ?? [],
      children: buildTree(node.dirs ?? [], key),
    }
  })
}

function collectFiles(node: PathingTreeNode | null): string[] {
  if (!node) return []
  return [...new Set([...node.files, ...node.children.flatMap(child => collectFiles(child))])]
}

function findNode(nodes: PathingTreeNode[], key: string): PathingTreeNode | null {
  for (const node of nodes) {
    if (node.key === key) return node
    const hit = findNode(node.children, key)
    if (hit) return hit
  }
  return null
}

/** MAS 运行期自建的配置组：不进入「配置组」候选。 */
const isMasOwnGroup = (name: string): boolean =>
  name.startsWith('MAS-') || name === 'MAS切换账号' || name === 'MAS一条龙'

/** BetterGI 官方在线脚本站（本地检出目录无法跳转到它的页面，故用网页版仓库）。 */
const BGI_SCRIPT_SITE = 'https://s.bettergi.com/'

/**
 * 「打开目录 / 启动 BetterGI」的目标键。
 * 后端只接受这些固定键、不接受路径：目标由后端按托管 RootPath 现算，
 * 前端拿不到「打开任意路径」的能力。
 */
export type OpenTarget =
  | 'repo'
  | 'jsScript'
  | 'autoPathing'
  | 'oneDragon'
  | 'scriptGroup'
  | 'keyMouseScript'
  | 'autoFight'
  | 'exe'

/**
 * 用户页共享的 BetterGI 目录快照：JS 脚本 / 配置组 / 录制 / 地图追踪树。
 * 只读，不参与保存队列；`revision` 变化时重新拉取。
 */
export function useCatalogs(editor: UserActions) {
  const { context, panel, t, get, request, ids, report } = editor
  const revision = panel.configRevision

  const jsScripts = ref<Option[]>([])
  const scriptGroups = ref<Option[]>([])
  const keyMouseScripts = ref<Option[]>([])
  const pathingDirs = ref<PathingNode[]>([])
  const selectedPathingKey = ref('')
  const loading = ref(false)

  const pathingTreeData = computed(() => buildTree(pathingDirs.value))
  const pathingFileSet = computed(() => {
    const set = new Set<string>()
    const walk = (nodes: PathingNode[]) => {
      for (const node of nodes) {
        for (const file of node.files ?? []) set.add(file)
        walk(node.dirs ?? [])
      }
    }
    walk(pathingDirs.value)
    return set
  })

  const selectedPathingNode = computed(() =>
    findNode(pathingTreeData.value, selectedPathingKey.value)
  )
  const selectedPathingFiles = computed(() => collectFiles(selectedPathingNode.value))

  /** 目录快照签名：用于判定「来源类型可能已变」，避免每次渲染重建队列行。 */
  const signature = computed(() =>
    JSON.stringify([
      jsScripts.value.map(item => item.value),
      scriptGroups.value.map(item => item.value),
      keyMouseScripts.value.map(item => item.value),
    ])
  )

  const isJsScriptName = (name: string): boolean => jsScripts.value.some(item => item.value === name)
  const isScriptGroupName = (name: string): boolean =>
    scriptGroups.value.some(item => item.value === name)
  const isKeyMouseName = (name: string): boolean =>
    keyMouseScripts.value.some(item => item.value === name)
  const isPathingName = (name: string): boolean => pathingFileSet.value.has(name)

  /** 队列行/候选项的来源类型：按目录命中判定，全部未命中即「脚本」自定义组。 */
  function resolveKind(name: string): Kind {
    if (isJsScriptName(name)) return 'js'
    if (isKeyMouseName(name)) return 'keymouse'
    if (isPathingName(name)) return 'pathing'
    if (isScriptGroupName(name)) return 'scriptgroup'
    return 'custom'
  }

  function displayName(kind: Kind, value: string): string {
    if (kind === 'js') return jsScripts.value.find(item => item.value === value)?.label ?? value
    if (kind === 'keymouse')
      return keyMouseScripts.value.find(item => item.value === value)?.label ?? value
    if (kind === 'pathing') return value
    if (kind === 'scriptgroup') return value
    return value
  }

  async function load() {
    if (!context.value?.rootConfigured) return
    loading.value = true
    const options = (path: string) => get<{ data: Option[] }>(path).then(result => result.data)
    const results = await Promise.allSettled([
      options('js-scripts'),
      options('script-groups'),
      options('key-mouse-scripts'),
      get<{ dirs: PathingNode[] }>('auto-pathing-tree').then(result => result.dirs ?? []),
    ])
    const failure = results.find(result => result.status === 'rejected')
    if (results[0].status === 'fulfilled') jsScripts.value = results[0].value
    if (results[1].status === 'fulfilled') scriptGroups.value = results[1].value
    if (results[2].status === 'fulfilled') keyMouseScripts.value = results[2].value
    if (results[3].status === 'fulfilled') {
      pathingDirs.value = results[3].value
      const first = results[3].value[0]
      if (first && !selectedPathingKey.value) selectedPathingKey.value = first.name
    }
    loading.value = false
    if (failure?.status === 'rejected') report(failure.reason)
  }

  watch([() => context.value?.rootConfigured, revision], () => void load(), { immediate: true })

  const opening = ref<OpenTarget | ''>('')

  /** 在资源管理器中打开 BetterGI 的常用目录，或启动 BetterGI 本体（key='exe'）。 */
  async function openTarget(key: OpenTarget) {
    if (opening.value) return
    opening.value = key
    try {
      await request('POST', '/bettergi/open-path', { scriptId: ids().scriptId, key })
    } catch (cause) {
      report(cause)
    } finally {
      opening.value = ''
    }
  }

  /** 打开 BetterGI 官方在线脚本仓库。 */
  function openScriptSite() {
    panel.openExternal?.(BGI_SCRIPT_SITE)
  }

  return {
    t,
    loading,
    opening,
    jsScripts,
    scriptGroups,
    keyMouseScripts,
    pathingTreeData,
    selectedPathingKey,
    selectedPathingFiles,
    signature,
    resolveKind,
    displayName,
    isMasOwnGroup,
    openTarget,
    openScriptSite,
  }
}

export type Catalogs = ReturnType<typeof useCatalogs>
