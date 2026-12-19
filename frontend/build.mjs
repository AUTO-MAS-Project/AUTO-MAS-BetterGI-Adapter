import { resolve } from 'node:path'
import { readFileSync, rmSync, writeFileSync } from 'node:fs'

// Vue SFC 的模板按构建进程的 NODE_ENV 选择 dev/prod 编译（Vite 的 config.isProduction 与
// compiler-sfc 的 isNodeProd 都在模块加载时读取）。CI 未设置 NODE_ENV 时会走 dev 分支，
// 产物多出模板注释节点、与本地 NODE_ENV=production 的构建不一致 → 先固定环境，
// 再动态加载 vite / plugin-vue，保证各环境产物可逐字节比较。
process.env.NODE_ENV = 'production'
const { default: vue } = await import('@vitejs/plugin-vue')
const { build } = await import('vite')

const outDir = resolve(import.meta.dirname, '../src/bettergi_adapter/ui')

// 清理旧的 HTML 与 assets 产物
for (const legacy of ['user.html', 'assets']) {
  rmSync(resolve(outDir, legacy), { recursive: true, force: true })
}

const globals = {
  vue: '__AUTO_MAS_HOST__.vue',
  'vue-i18n': '__AUTO_MAS_HOST__.vueI18n',
  'ant-design-vue': '__AUTO_MAS_HOST__.antd',
  '@ant-design/icons-vue': '__AUTO_MAS_HOST__.icons',
  '@auto-mas/host': '__AUTO_MAS_HOST__.host',
  '@auto-mas/ui': '__AUTO_MAS_HOST__.ui',
  '@auto-mas/blocks': '__AUTO_MAS_HOST__.blocks',
  '@auto-mas/controls': '__AUTO_MAS_HOST__.controls',
  vuedraggable: '__AUTO_MAS_HOST__.vuedraggable',
  dayjs: '__AUTO_MAS_HOST__.dayjs',
}
const external = Object.keys(globals)

const entries = [
  { name: 'script', entry: resolve(import.meta.dirname, 'src/entries/script.ts') },
  { name: 'user', entry: resolve(import.meta.dirname, 'src/entries/user.ts') },
]

for (const { name, entry } of entries) {
  await build({
    configFile: false,
    root: import.meta.dirname,
    publicDir: false,
    // SFC 模板的 dev/prod 编译取决于构建进程的 NODE_ENV（CI 未设置时走 dev 分支，
    // 产物会多出模板注释节点、与本地 NODE_ENV=production 的构建不一致）。环境已在文件
    // 顶部固定为 production，这里保留默认 vue() 即可，保证各环境产物逐字节可比。
    plugins: [vue()],
    define: {
      'process.env.NODE_ENV': JSON.stringify('production'),
    },
    build: {
      outDir,
      emptyOutDir: false,
      assetsInlineLimit: 0,
      cssCodeSplit: false,
      lib: {
        entry,
        name: '__AUTO_MAS_PLUGIN_MODULE__',
        formats: ['iife'],
        fileName: () => `${name}.js`,
      },
      rolldownOptions: {
        external,
        output: {
          exports: 'default',
          globals,
          assetFileNames: assetInfo =>
            assetInfo.names?.some(file => file.endsWith('.css')) ? `${name}.css` : '[name][extname]',
        },
      },
    },
  })
  // 构建后的完整样式归属插件根节点，覆盖 Vue scoped 与公共面板样式。
  const stylesheet = resolve(outDir, `${name}.css`)
  const css = readFileSync(stylesheet, 'utf8')
  writeFileSync(
    stylesheet,
    `@scope (.mas-plugin-root[data-plugin-id="bettergi_adapter"]) {\n${css}\n}\n`
  )
}
