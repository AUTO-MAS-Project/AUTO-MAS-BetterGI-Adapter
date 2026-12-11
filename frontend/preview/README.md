# 本地可视化预览

把插件自己的页面组件（`src/features/**`）用**替身宿主**渲染成静态站，用来肉眼检查布局与交互；
不参与正式产物（正式产物仍是 `build.mjs` 打出的 IIFE + externals）。

## 为什么需要它

正式包依赖宿主注入的 `__AUTO_MAS_HOST__`（vue / antd / `@auto-mas/ui` / `@auto-mas/blocks`），
纯静态 HTML 打不开。预览用 Vite 的 alias 把 `@auto-mas/*` 换成 `preview/stubs/*`，
其余依赖（vue、ant-design-vue、icons、vuedraggable）直接走 `node_modules`。

## 跑起来

```powershell
cd frontend
$env:NODE_ENV=''
npm run preview:dev      # dev server，热更
# 或
npm run preview:build    # 输出到 ../temp/preview/dist
```

`preview:build` 之后随便起个静态服务器：

```powershell
python -m http.server 8898 --bind 127.0.0.1 --directory ../temp/preview/dist
```

## 场景参数

`?scene=` 会在挂载后自动点到位（headless 截图不能交互，所以靠这个）：

| scene | 效果 |
| --- | --- |
| `settings`（默认） | 选中队列第 4 行「自动秘境」，露出右侧设置面板 |
| `weekly` | 同上 + 切到「每周秘境」tab（看周表） |
| `domainpicker` | 同上 + 点开秘境三栏弹窗 |
| `zoom` | 同上 + 点「放大」，在弹窗里渲染同一份设置状态 |
| `strategy` | 同上 + 点开与顶部「通用战斗策略」共用的策略弹窗 |
| `add` | 打开「添加配置组」弹窗（queue 模式） |
| `addscripts` | 选中脚本行 → 打开「添加脚本」弹窗（projects 模式，只有三个 tab） |
| `team` | 打开第一支队伍的编辑弹窗 |
| `projects` | 滚到项目编辑器区 |

## 截图

```powershell
$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
& $edge --headless=new --disable-gpu --no-first-run --hide-scrollbars `
  --user-data-dir="$env:TEMP\edge-shot-$(Get-Random)" `
  --window-size=1560,1300 --virtual-time-budget=14000 `
  --screenshot="..\temp\preview\weekly.png" `
  "http://127.0.0.1:8898/?scene=weekly"
```

要点：

- 每次用**新的** `--user-data-dir`，同一个 profile 并发跑会 dump 出空内容；
- `--virtual-time-budget` 给足（≥12s）：场景脚本里有 `wait()` 串行点击；
- 页面加载/渲染异常会显示在底部红色覆盖层（`#preview-errors`，截在图里，不用开控制台）。

## 替身的边界

- `stubs/ui.ts` 里 antd 组件必须**从包导入**再交给 `h()`。`h('a-switch')` 在渲染函数里是普通
  HTML 元素（字符串组件只在模板编译期解析），会渲染出没样式的空标签。
- `stubs/blocks.ts` 的四个"块"（基本信息 / 配置来源 / 推送 / 前后脚本）只是占位卡片，
  真实布局由宿主提供，别拿它们判断这些区域的视觉。
- `mock.ts` 的假后端按路径分发，覆盖 `/bettergi/*` 与 `/editor/user/*`。新增页面请求时，
  漏了分支不会报错，只会拿到空对象——需要在截图里确认目标区域是否真的出数据。
