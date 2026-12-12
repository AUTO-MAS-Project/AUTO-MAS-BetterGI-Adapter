/**
 * 本地可视化预览：把插件自己的页面组件用替身宿主渲染出来，供截图/肉眼检查。
 * 与 build.mjs 的产物互不影响（产物仍是 IIFE + externals）。
 *
 *   npm run preview:build   → 输出到 ../temp/preview/dist
 *   npm run preview:dev     → dev server（热更）
 */
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const stub = name => resolve(here, 'preview/stubs', `${name}.ts`)

export default defineConfig({
  root: resolve(here, 'preview'),
  base: './',
  plugins: [vue()],
  resolve: {
    alias: {
      '@auto-mas/host': stub('host'),
      '@auto-mas/ui': stub('ui'),
      '@auto-mas/blocks': stub('blocks'),
      '@auto-mas/controls': stub('controls'),
    },
  },
  build: {
    outDir: resolve(here, '../temp/preview/dist'),
    emptyOutDir: true,
    target: 'chrome120',
  },
})
