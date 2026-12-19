<!-- auto-mas:i18n
{"display_name_i18n":{"de_DE":"BetterGI-Adapter","sv_SE":"BetterGI-adapter","zh_TW":"BetterGI 專項","zh_CN":"BetterGI 专项","en":"BetterGI adapter","ja":"BetterGI アダプター"},"description_i18n":{"de_DE":"BetterGI-Aufgaben ausführen und Genshin-Impact-Konten und Konfigurationssicherungen verwalten.","sv_SE":"Kör BetterGI-uppgifter och hantera Genshin Impact-konton och säkerhetskopior av inställningarna.","zh_TW":"使用 BetterGI 執行原神一條龍，管理帳號配置和備份。","zh_CN":"使用 BetterGI 运行原神一条龙，管理账号配置和备份。","en":"Run BetterGI tasks and manage Genshin Impact accounts and configuration backups.","ja":"BetterGI で原神のタスクを実行し、アカウント設定とバックアップを管理します。"},"tags_i18n":{"de_DE":["Genshin Impact", "Skriptadapter"],"sv_SE":["Genshin Impact", "Skriptadapter"],"zh_TW":["原神","腳本轉接"],"zh_CN":["原神","脚本适配"],"en":["Genshin Impact","Script adapter"],"ja":["原神","スクリプト"]}}
-->

# AUTO-MAS BetterGI Adapter

需要高于 5.9.0 且已接入 BetterGI 插件的 AUTO-MAS 5.x 宿主。从插件中心安装并启用 BetterGI。已有托管由宿主在升级时识别，沿用原账号、队列和配置目录。新建托管时选择 BetterGI 安装目录，然后在账号页设置原神客户端及一条龙。

配对 SDK 为 `auto-mas-core>=5.10.0b2.dev6,<6` 的新配置模型。桌面分身写回剩余天数、同步节点报告模式依赖宿主 #2630 及之后的 `dev` 快照（`sdk/v5.10.0b2.dev6` 标签早于该修复，发布验收请使用包含该修复的宿主构建）；插件侧不另造运行态双写。

发布标签与包版本一致时，GitHub Actions 在 `pypi` 环境构建并发布 `auto-mas-bettergi-adapter`。

## 发布验收

CI、演练和发布按插件声明的 `auto-mas-core` 依赖匹配主仓 SDK 标签。手动运行 `publish.yml` 可在 Windows 和 Linux 上严格验收，不会上传 PyPI。
