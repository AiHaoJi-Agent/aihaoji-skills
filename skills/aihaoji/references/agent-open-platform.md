# Ai好记 Agent Open Platform 参考

这个 skill 主要依赖开放平台的鉴权、笔记本管理、笔记列表、空白笔记创建、笔记重命名、笔记详情、记录读取和笔记移动能力。

## 目录

- [1. 校验 API Key](#1-校验-api-key)
- [权限约定](#权限约定)
- [参数来源约定](#参数来源约定)
- [2. 查询 Ai好记 笔记本树](#2-查询-ai好记-笔记本树)
  - [2.1 创建 Ai好记 笔记本](#21-创建-ai好记-笔记本)
  - [2.2 重命名 Ai好记 笔记本](#22-重命名-ai好记-笔记本)
  - [2.3 删除 Ai好记 笔记本](#23-删除-ai好记-笔记本)
  - [2.4 批量移动 Ai好记 笔记本](#24-批量移动-ai好记-笔记本)
- [3. 搜索 Ai好记内容列表](#3-搜索-ai好记内容列表)
- [3.1 创建 Ai好记空白笔记](#31-创建-ai好记空白笔记)
- [3.2 创建链接解析任务](#32-创建链接解析任务)
- [3.3 重命名 Ai好记 笔记](#33-重命名-ai好记-笔记)
- [4. 查询 Ai好记详情](#4-查询-ai好记详情)
  - [4.1 通过详情查询划线、批注、我的记录](#41-通过详情查询划线批注我的记录)
- [5. 移动单篇笔记到指定笔记本](#5-移动单篇笔记到指定笔记本)
  - [5.1 批量移动笔记](#51-批量移动笔记)
- [6. AI 自动归类整理推荐流程](#6-ai-自动归类整理推荐流程)
- [语义视图与 Markdown 导出](#semantic_view-说明)
- [推荐调用流程](#推荐调用流程)
- [配置建议与当前边界](#配置建议)
- [详情查看规则](#详情查看规则)
- [鉴权异常处理约定](#鉴权异常处理约定)

## 1. 校验 API Key

接口：

```http
GET /agent-open/api/v1/auth/verify
```

请求头：

```http
Authorization: sk-sxxxxxxxxxxxxxxxx
```

用途：

- 首次绑定时校验用户粘贴的 API Key
- 先判断是否是合法 API Key
- 再判断状态
- 再判断当前 API Key 对应用户是否是会员用户

成功返回重点：

- `data.valid`
- `data.user_id`
- `data.user_name`
- `data.key_id`
- `data.key_name`
- `data.key_status`
- `data.membership_active`
- `data.permissions`

## 权限约定

常用权限：

- `note:list`：读取笔记列表
- `note:read`：读取笔记详情、语义视图、划线、批注、我的记录
- `note:create`：创建空白笔记并写入 Markdown 正文，或提交链接解析任务
- `note:write`：编辑/重命名笔记（存量已具备写权限的 API Key 由后端自动兼容开通）
- `folder:list`：读取笔记本树
- `folder:write`：创建、重命名、删除和移动笔记本
- `note:move`：移动单篇或批量移动笔记

写入接口返回 `401` / `403` 时，优先提示用户检查 API Key 和应用是否具备 `note:create`、`note:write`、`folder:write` 或 `note:move`。

## 参数来源约定

Agent 不能编造内部 ID，所有写接口参数都必须来自读取接口或用户确认：

| 参数 | 来源 |
|---|---|
| `folder_id` | 来自 `GET /agent-open/api/v1/folders` 返回的真实笔记本 ID；用于列表筛选、路径参数和输出字段，不用于单篇移动请求体 |
| `parent_id` | 新建子笔记本时来自 `GET /agent-open/api/v1/folders` 返回的真实父级笔记本 ID；顶层笔记本传 `0`，不要传 `null` |
| `target_folder_id` | 来自 `GET /agent-open/api/v1/folders` 返回的真实目标笔记本 ID；单篇/批量移动笔记和批量移动笔记本请求体使用这个字段，与 PC 端 `/api/v1/folder/batch/move` 的 `BatchMoveRequest.target_folder_id` 保持一致；移动笔记本到根目录可传 `-1` |
| `note_id` | 来自 `GET /agent-open/api/v1/notes` 返回的真实笔记 ID，或详情接口解析出的真实 `note_id` |
| `move_item_list` | 与 PC 端移动接口同形；笔记使用 `move_type=1`，笔记本使用 `move_type=2`，`item_id` 必须是真实 `note_id` 或 `folder_id` |
| `name` | 用户输入或 AI 整理计划中生成并经用户确认的笔记本名，或重命名笔记时的新笔记名称 |
| `keyword` | 用户搜索词、URL、主题词或日期范围转换出的检索词 |
| `include_records` | 用户需要划线、批注、我的记录，或 AI 自动归类需要用户标注依据时传 `true` |

写入流程必须是：读取真实 ID -> 展示变更计划 -> 用户确认 -> 调用写接口 -> 再读接口验证结果。

## 2. 查询 Ai好记 笔记本树

接口：

```http
GET /agent-open/api/v1/folders
```

请求头：

```http
Authorization: sk-sxxxxxxxxxxxxxxxx
```

权限要求：

- `folder:list`

用途：

- 获取当前账号的笔记本树
- 支持先展示树，再继续查看某个笔记本里的笔记
- 每个节点包含笔记本名、创建时间、当前笔记本笔记数、children

返回重点：

- `data.total`
- `data.folders[].folder_id`
- `data.folders[].folder_name`
- `data.folders[].parent_id`
- `data.folders[].create_time`
- `data.folders[].note_count`
- `data.folders[].children`
- `data.folder_tree_text`

展示约束：

- 默认不要向用户展示 `folder_id`
- 对用户展示时统一称为“笔记本”，但用户说“文件夹”也视为同义触发
- 如果接口返回了 `data.folder_tree_text`，优先直接原样使用该字段
- 不要改写 `folder_tree_text` 的格式
- 不要补编号
- 不要生成 `1 / 1.1 / 1.1.1`
- 不要补“当前可见结构视图”“近似树”“根目录”这类说明
- 只有在用户明确要求原始 JSON / 调试信息时，才展开 `folders`
- 如果接口返回了 `children` 或 `parent_id`，必须按真实层级展示
- 不允许声称“接口没有树状字段”或自行编造“近似树”“可见结构视图”

## 2.1 创建 Ai好记 笔记本

接口：

```http
POST /agent-open/api/v1/folders
```

权限要求：

- `folder:write`

请求体：

```json
{
  "name": "产品研究",
  "parent_id": 0
}
```

说明：

- 创建顶层笔记本时传 `parent_id=0`；后端会归一为根级 `parent_id=None`
- 创建子笔记本时，`parent_id` 必须来自 `/folders` 返回的真实父级 `folder_id`
- 不要传 JSON `null` 创建顶层笔记本；线上接口可能返回“创建笔记本失败”
- 创建前应先调用 `GET /agent-open/api/v1/folders` 检查同级是否已有同名笔记本
- 返回重点：`data.folder_id`、`data.folder_name`、`data.parent_id`

## 2.2 重命名 Ai好记 笔记本

接口：

```http
PUT /agent-open/api/v1/folders/{folder_id}
```

权限要求：

- `folder:write`

请求体：

```json
{
  "name": "增长研究"
}
```

说明：

- 重命名前必须先从笔记本树定位真实 `folder_id`
- 默认笔记本可能被后端拒绝重命名，skill 应透传错误语义

## 2.3 删除 Ai好记 笔记本

接口：

```http
DELETE /agent-open/api/v1/folders/{folder_id}
```

权限要求：

- `folder:write`

说明：

- 删除前必须单独向用户确认
- 不允许在“AI 自动归类整理”流程里默认删除笔记本
- 如果后端因为默认笔记本、处理中任务、权限或业务规则拒绝删除，skill 应透传错误语义

## 2.4 批量移动 Ai好记 笔记本

接口：

```http
POST /agent-open/api/v1/folders/batch-move
```

权限要求：

- `folder:write`

请求体：

```json
{
  "target_folder_id": 123,
  "move_item_list": [
    {"move_type": 2, "item_id": "456", "pre_id": null}
  ]
}
```

说明：

- 字段与 PC 端 `/api/v1/folder/batch/move` 保持同形
- `move_type=2` 表示移动笔记本
- `target_folder_id=-1` 表示移动到根目录
- `pre_id` 可为空；需要指定排序位置时传同级前一个笔记本 ID
- 移动前必须确认 `item_id` 和 `target_folder_id` 都来自 `/folders` 返回

## 3. 搜索 Ai好记内容列表

接口：

```http
GET /agent-open/api/v1/notes
```

查询参数：

- `page_no`
- `page_size`
- `keyword`
- `folder_id`
- `sort_mode`
- `sort_order`

请求头：

```http
Authorization: sk-sxxxxxxxxxxxxxxxx
```

权限要求：

- `note:list`

用途：

- 通过关键词找到候选 Ai好记内容
- 用户不知道 `note_id` 时，必须先走这一步
- 支持按创建时间查最新 / 最老笔记
- 支持按 URL 检索对应笔记

补充说明：

- `sort_mode=create_time&sort_order=desc`：最新内容
- `sort_mode=create_time&sort_order=asc`：最老内容
- `keyword=<完整 URL>`：按链接找笔记
- `folder_id=<笔记本 ID>`：按笔记本筛选笔记

展示约束：

- 默认不要向用户展示 `note_id`
- 默认不要向用户展示 `folder_id`
- 用“第 1 篇 / 第 2 篇”这类自然编号展示候选笔记
- 如果是按 `folder_id` 查询结果，不允许把不在该笔记本里的笔记混进来

## 3.1 创建 Ai好记空白笔记

接口：

```http
POST /agent-open/api/v1/notes
```

权限要求：

- `note:create`

请求体：

```json
{
  "title": "会议结论",
  "folder_id": 123,
  "content_markdown": "## 结论\n\n这是正文。"
}
```

说明：

- `content_markdown` 必填，最多 100000 个字符；服务端会转换为安全 HTML 保存，开放 HTML 会作为普通文本转义。
- `title` 可选，缺省时沿用现有空白笔记标题规则；`folder_id` 可选，缺省使用默认笔记本。
- 支持标题、粗体、斜体、删除线、列表、任务列表、表格、链接、自动 URL、代码块和引用等 Markdown；普通 `http(s)` 外链图片语法降级为链接，本地图片须先调用 `POST /agent-open/api/v1/note-images` 上传拿到 `aihaoji-asset://storage_xxx` 占位符后再写入正文；仍不支持普通附件、`@` 引用、编辑正文、追加或批量创建。
- 创建前必须展示标题、目标笔记本、正文摘要和字数，并等待用户明确确认；确认后才调用写接口。
- 创建成功后必须使用返回的 `note_id` 调用详情接口，传 `semantic_view=full` 回读正文验证（私有图片将自动返回短时签名 URL，`include_export_markdown=true` 与 `images` 映射同理，请勿持久化签名地址）。

### 3.1.1 上传与清理空白笔记图片

```http
POST /agent-open/api/v1/note-images
```

权限要求：`note:create`（独立限流 `note-images.upload`，不占用 `notes.create` 每日共享池）。

请求：`multipart/form-data`，字段 `file`（必填，JPEG / PNG / GIF / WEBP / BMP / TIFF，拒绝 SVG，单张 ≤ 10MB、≤ 4000 万像素），可选 `alt`；建议携带 `Idempotency-Key` 请求头（24 小时内同文件重试返回同一 `asset_id` 并实时刷新 `preview_url` 与最新 `quota`，不同文件返回 `409`）。

返回要点：

- `asset_id`：`storage_xxx`，唯一资产标识，计入用户云空间额度；
- `preview_url` / `expires_at`：短时签名预览地址（默认 1 小时），勿持久化；
- `markdown`：`![alt](aihaoji-asset://storage_xxx)`，直接放入 `POST /notes` 的 `content_markdown` 中以绑定到新建笔记。

未绑定清理（可选）：

```http
DELETE /agent-open/api/v1/note-images/{asset_id}
```

权限要求：`note:create`。仅允许删除当前用户未绑定任何笔记的图片资产并立即释放额度；已绑定资产返回 `409`。未绑定草稿图超过 24 小时也会由服务端自动回收并释放额度。

## 3.2 创建链接解析任务

内容解析任务与空白笔记是两种不同操作：用户给出链接并要求解析时创建解析任务；用户明确要求空白笔记或保存提供的 Markdown 正文时，才使用 `POST /notes`。

### 支持的网址

仅提交下表列出的 HTTP(S) 链接，按 URL 的主机名和路径识别。域名匹配其本身或表中适用的子域名，域名出现在路径、查询参数或其他域名中时不算匹配。链接须指向具体内容，首页、个人主页和无法定位到单条内容的列表暂不支持。

| 来源 | 可识别的链接 |
| --- | --- |
| B 站 | `bilibili.com` 及 `www`、`m` 等子域名的单个视频；短链 `b23.tv` 和 `bili2233.cn` |
| 小宇宙 | `xiaoyuzhoufm.com/episode/…`，含 `www` |
| 小红书 | `xiaohongshu.com`、`rednote.com` 的单篇分享链接，或 `xhslink.com`、`xhslink.cn` 的短链，保留分享参数 |
| 抖音 | `douyin.com`、`iesdouyin.com` 的视频或分享短链，支持带 `modal_id` 的精选视频 |
| 快手 | `kuaishou.com`、`gifshow.com` 的视频或分享短链 |
| 央视 | `tv.cctv.com`、`v.cctv.com`、`tv.cctv.cn`、`v.cctv.cn` 的具体视频 |
| 知乎 | `zhihu.com` 及其子域名的 `/zvideo/…` |
| 微信公众号 | `mp.weixin.qq.com/s/…` 或带文章参数的 `mp.weixin.qq.com/s?…` |
| 今日头条 | `toutiao.com` 的具体文章、视频或分享短链 |
| 雪球 | `xueqiu.com/vod/…` 和 `www.xueqiu.com/vod/…`，提交时将主机名统一为 `xueqiu.com` |
| 喜马拉雅 | `ximalaya.com/sound/…` 的单集或 `xima.tv` 分享短链 |
| 腾讯会议 | `meeting.tencent.com/crm/…` 和 `meeting.tencent.com/cw/…` 的录制分享链接 |
| Apple 播客 | `podcasts.apple.com` 的单集链接 |

`bili2233.cn` 是可识别的 B 站输入短链，提交前将它还原成表内的单个 B 站视频长链。无法确认目标视频时，请用户提供视频原链接。小红书图文和今日头条文章是否能保存，以解析任务终态为准。

微信公众号文章、小红书图文和今日头条文章由开放平台的网页文章队列处理。遇到旧环境返回来源不支持时，提示该环境暂未开放文章解析。

**YouTube 不支持**，包括 `youtube.com`、`youtu.be` 及其子域名。B 站 `/opus/`、`/read/`，小宇宙博客，喜马拉雅 `/news/`、`/topic/`，知乎文章和问答，以及掘金、少数派、CSDN、网盘和媒体直链均不提交。混合输入时只将支持的链接列入确认计划，并逐条指出不支持的链接；全部不支持时直接说明原因。

### 小红书分享链接

- 以 URL 的主机名识别小红书和 RedNote。分享文案中的 `xhslink.com`、`xhslink.cn` 短链缺少协议时补 `https://`，保留路径和查询参数。
- 单篇笔记长链保留原始 `xsec_token`、`xsec_source` 及其编码。仅在 `/user/profile/{user_id}/{note_id}` 的路径明确包含笔记 ID 时转为 `/explore/{note_id}`，原始分享参数一起保留。单独的用户主页不创建笔记。
- 分享参数缺失、短链失效或服务端无法识别图文或视频时，提示用户在小红书 App 选择「分享 → 复制链接」，然后粘贴完整分享内容。

### 播客和音频

来源为 `xiaoyuzhou`、`ximalaya`、`apple_podcast` 时按音频处理。没有封面或抽帧图片时仍可提交创建，只有用户提供了可靠的封面地址时才传 `img_url`。回读以标题、总结、正文为准，缺图时直接展示可用的文字。

### 腾讯会议录制

将用户粘贴的原始分享文本通过标准输入传给 Skill 目录中的 `python3 scripts/extract_tencent_recordings.py`，读取返回的 JSON 列表。每项含 `url` 和 `title`。脚本只提取 `/crm/` 和 `/cw/` 的录制链接。同一份消息里的其他来源链接继续按白名单处理。

- 录制标题来自「录制」，链接来自「录制文件」或单独粘贴的录制链接。「密码」「访问密码」「观看密码」只关联同一条链接。遇到下一条链接或录制标题即停止匹配，避免串用密码。
- 在查询部分追加原始密码。已有查询参数时用 `&`，否则用 `?`，例如 EX`&`LE。已附在链接中的同一密码不再追加。
- 提交时使用脚本返回的 `url`；有录制标题时将 `title` 填到 `name`。确认清单展示录制标题和不含密码的地址。终态仍按任务状态和可读产物核验。
- 宿主无法运行脚本时，按相同规则提取。存在多条录制且密码归属不清时，只确认无法配对的条目。

### 链接任务

```http
POST /agent-open/api/v1/note-tasks
Authorization: sk-sxxxxxxxx
Content-Type: application/json
Idempotency-Key: <同一逻辑操作的稳定随机键>
```

```json
{
  "url": "https://example.com/article",
  "folder_id": 123,
  "name": "可选标题"
}
```

- Skill 创建解析任务时必须传 `url`。服务端将输入、输出语言设为中文，并在用户已设置默认模板时记录该模板。请求体不传 `ctrl_params`。
- `folder_id` 可省略；省略时使用默认笔记本。用户指定笔记本名或路径时，通过 `/folders` 查得唯一真实 ID 后填入顶层 `folder_id`。若同名或路径不明确，先请用户选定完整路径。
- `name`、`author`、`img_url` 可选；仅在调用方有可靠值时传入。
- API Key 必须具备 `note:create` 权限。仅支持服务端已识别的链接来源；不支持的来源或解析失败会返回错误，不得报告任务已创建。
- `Idempotency-Key` 用于避免超时重试重复建任务；同一操作重试必须复用同一个键及相同请求体。相同键配不同参数会得到 `409`。

### 批量提交

每批最多 15 条不同的受支持链接。去重后展示完整清单、未纳入的链接及目标笔记本，一次确认整批。超过 15 条时请用户先选定本批链接。

接口每次只接收一个 `url`。确认后按清单顺序逐条调用创建接口，每条用独立且稳定的 `Idempotency-Key`。单条失败时记录结果并继续；遇到鉴权或额度耗尽时停止提交，说明剩余条目未提交。遇到临时限流按返回的 `Retry-After` 等待，再用原键重试该条。按各自的 `data.biz_id` 回查，统一回复已保存、失败、未提交和仍在处理的条目。失败原因优先取任务的 `data.remark`，缺少时直接报告解析失败。

### 确认、幂等与状态查询

- 创建任务属于写操作：先说明解析链接和目标笔记本并等待明确确认，再按计划提交创建请求。
- 创建响应的 `code=0`、`data.success=true` 且 `data.biz_id` 有值表示任务已受理。用该 `data.biz_id` 作为 `task_id` 查询：

```http
GET /agent-open/api/v1/note-tasks/{task_id}
Authorization: sk-sxxxxxxxx
```

- 状态接口要求 `note:read`，只返回当前 API Key 用户自己的任务。按服务端返回的 `status`、`process_percent`、`remark` 如实回复；不能用 HTTP 200 推断解析完成。
- 状态为 `finish` 或 `finished` 时，以状态响应的 `data.article_biz_id` 作为笔记 ID（`data.task_id` 是解析任务 ID，不能当笔记 ID），读取 `GET /agent-open/api/v1/notes/{note_id}?semantic_view=summary`。若 `article_biz_id` 为空，说明笔记尚未落库，稍后用同一任务 ID 再查。核对返回的笔记 ID 后，使用实际标题与 `data.semantic_markdown` 在当前 Skill 会话给出简短摘要。
- 笔记没有现成总结时，改读同一笔记的 `semantic_view=full`，按需分段读取，由调用 Skill 的助手概括已读到的正文。正文也暂不可读时，告知笔记已完成、当前暂无可读内容。缺少 `note:read` 权限时说明无法查询或回读。
- 任务仍在等待、确认或处理中时，按未完成处理。当前会话可短时跟进，仍未完成就返回最新进度和任务 ID，用户再次询问时续查同一任务。只在宿主支持持续运行时继续等待。遇到 `fail`、`invalid`、`cancel` 或 `deleted` 停止等待并说明状态及接口返回的原因。
- 创建接口支持 `Idempotency-Key`，服务端保留幂等记录 24 小时；相同操作的重试复用原键。若创建结果不确定，先查询任务/状态，不要换键重发。

### 额度与限流

开放平台按当前 API Key 对应用户统计两份额度，均按北京时间自然日/自然月重置：

| 额度 | 上限 | 计入接口 |
| --- | --- | --- |
| 写入笔记 | 300 次/日、1,000 次/月 | `notes.create`、`note_tasks.create`、Agent 内容创建 |
| 笔记读取 | 2,000 次/日 | `notes.list`、`notes.get`、`notes.create`、`folders.list`、`notes.records` |

- `note_tasks.create`（链接解析任务）占用写入额度，不占用 2,000 次读取额度；`GET /note-tasks/{task_id}` 只受 API Key 自身的接口限额约束。解析进度应始终查任务状态，不要反复拉 `/notes` 列表或详情。
- 读取额度耗尽时，笔记列表、详情、笔记本列表和创建接口都会被拒绝；写入额度耗尽时，创建空白笔记和解析任务都会被拒绝。两者都要等到北京时间次日 0 点或下月 1 日 0 点才恢复。
- 限流响应沿用旧契约：HTTP 200，响应体 `code=10001`，`message` 是限流器返回的真实原因（今日写入额度、本月写入额度、接口每日/每月上限等），`Retry-After` 是距离重置的秒数。不要把 `code=10001` 一律当成 60 秒临时限流。
- 收到额度类 429 时立即停止本批提交，向用户说明是哪个额度、何时重置，并保留已创建的任务 ID；只有文案明确是临时频率限制时，才按 `Retry-After` 等待后用原 `Idempotency-Key` 重试。
- 429 的 `message` 可能包含中文额度文案，展示时原样转述，不要改写为“请求失败”。
- `PUT /agent-open/api/v1/notes/{note_id}`（重命名笔记）走独立接口级限流 `notes.rename`，不扣减上述写入笔记与笔记读取共享额度池。

## 3.3 重命名 Ai好记 笔记

接口：

```http
PUT /agent-open/api/v1/notes/{note_id}
```

权限要求：

- `note:write`（笔记编辑；存量已具备写权限的 API Key 由后端自动兼容开通）

请求体：

```json
{
  "name": "新笔记名称"
}
```

说明：

- 参数约束：`name` 必填，后端会自动去除首尾空白；去空白后不能为空，最长 200 字符，禁止包含换行符或控制字符
- 新旧名称一致时幂等返回成功
- 同笔记本内不允许重名；如后端返回重名错误，skill 应透传错误语义并请用户提供新名称
- 返回重点：`data.note_id`、`data.name`
- 限流：走独立接口级限流 `notes.rename`，不扣减写入笔记（300 次/日、1,000 次/月）与笔记读取（2,000 次/日）共享额度池
- 确认与回读流程：
  - 重命名前必须先通过 `GET /agent-open/api/v1/notes` 或详情接口定位真实 `note_id`，不允许编造 ID
  - 展示旧标题与新标题变更计划并等待用户明确确认，确认前不得调用写接口
  - 批量重命名时，一次展示完整的「旧标题 -> 新标题」清单并等待确认；确认后逐篇调用 `PUT /agent-open/api/v1/notes/{note_id}`，单篇失败时记录原因并继续，最终汇总成功与失败结果
  - 完成后调用 `GET /agent-open/api/v1/notes/{note_id}` 或列表接口回读验证新标题

## 4. 查询 Ai好记详情

接口：

```http
GET /agent-open/api/v1/notes/{note_id}
```

查询参数：

- `page_no`
- `page_size`
- `start_time_str`
- `end_time_str`
- `semantic_view`
- `semantic_chunk_no`
- `semantic_chunk_size`
- `include_export_markdown`
- `include_records`

请求头：

```http
Authorization: sk-sxxxxxxxxxxxxxxxx
```

权限要求：

- `note:read`

返回重点：

- `data.meta`
- `data.sections`
- `data.available_views`
- `data.semantic_view`
- `data.semantic_markdown`
- `data.semantic_available`
- `data.semantic_message`
- `data.export_markdown`
- `data.meta.my_record`
- `data.records_detail`

## 4.1 通过详情查询划线、批注、我的记录

查询方式：

```http
GET /agent-open/api/v1/notes/{note_id}?include_records=true
```

说明：记录能力统一走笔记详情接口，避免让 Agent 在“查看详情”和“读取记录”之间选择两套入口。

权限要求：

- `note:read`

用途：

- 读取用户对单篇笔记做过的划线、高亮、批注记录
- 读取文章级“我的记录”内容
- 给 AI 自动归类整理提供用户意图上下文

返回重点：

- `data.records_detail.note_id`
- `data.records_detail.records[].record_id`
- `data.records_detail.records[].selected_text`
- `data.records_detail.records[].record_context[]`
- `data.records_detail.records[].create_time`
- `data.records_detail.my_record`
- `data.records_detail.ai_highlights`
- `data.records_detail.ai_highlights_status`

展示约束：

- 默认不要展示内部 `record_id`
- 面向用户时按“选中文本 / 批注内容 / 所在段落 / 创建时间”整理
- 如果记录用于归类依据，可以摘要说明“依据批注/划线判断”，但不要输出整段原始 JSON

## 5. 移动单篇笔记到指定笔记本

接口：

```http
PATCH /agent-open/api/v1/notes/{note_id}/folder
```

权限要求：

- `note:move`

请求体：

```json
{
  "target_folder_id": 123
}
```

说明：

- 移动前必须先用 `GET /agent-open/api/v1/folders` 定位真实目标笔记本 ID，并作为 `target_folder_id` 传入
- 移动前必须先用 `GET /agent-open/api/v1/notes` 或上下文确认真实 `note_id`
- 返回重点：`data.note_id`、`data.folder_id`、`data.folder_name`

## 5.1 批量移动笔记

接口：

```http
POST /agent-open/api/v1/notes/batch-move
```

权限要求：

- `note:move`

请求体：

```json
{
  "target_folder_id": 123,
  "move_item_list": [
    {"move_type": 1, "item_id": "task_xxx", "pre_id": null},
    {"move_type": 1, "item_id": "task_yyy", "pre_id": null}
  ]
}
```

说明：

- 批量移动前必须先向用户展示移动计划
- `target_folder_id` 必须来自 `GET /agent-open/api/v1/folders` 返回的真实目标笔记本 ID
- `move_item_list[].item_id` 必须来自接口返回的真实 `note_id`，不允许编造
- 字段名使用 `target_folder_id` 和 `move_item_list`，不要改成 `folder_id`；这是为了和 PC 端批量移动请求保持一致
- 兼容旧字段 `note_ids`，但新文档和新调用优先使用 `move_item_list`
- 完成后建议调用 `GET /agent-open/api/v1/notes?folder_id=123` 验证结果

## 6. AI 自动归类整理推荐流程

1. `GET /agent-open/api/v1/folders` 获取已有笔记本
2. `GET /agent-open/api/v1/notes` 获取待整理笔记
3. `GET /agent-open/api/v1/notes/{note_id}` 读取标题、摘要、大纲、语义内容
4. `GET /agent-open/api/v1/notes/{note_id}?include_records=true` 读取划线、批注、我的记录
5. 生成整理计划，列出将创建的笔记本和将移动的笔记
6. 用户确认后，用 `POST /agent-open/api/v1/folders` 创建缺失笔记本
7. 用 `PATCH /agent-open/api/v1/notes/{note_id}/folder` 或 `POST /agent-open/api/v1/notes/batch-move` 移动笔记；单篇移动传 `target_folder_id`，批量移动传 `target_folder_id + move_item_list`
8. 重新查询笔记本或目标笔记列表做校验

安全约束：

- 自动整理不得静默写入，必须先展示计划
- 自动整理不得默认删除笔记本
- 不确定分类的笔记应列为“待确认”，不要强行移动

## semantic_view 说明

可选值：

- `summary`
- `highlights`
- `outline`
- `polish`
- `original`
- `full`

建议使用：

- 用户说“看总结” -> `summary`
- 用户说“看精华速览” -> `highlights`
- 用户说“看大纲” -> `outline`
- 用户说“看润色” -> `polish`
- 用户说“看原文” -> `original`
- 用户说“看全部” -> `full`

## include_export_markdown 说明

可选值：

- `true`
- `false`

建议使用：

- 用户说“查看详情 / 看详情 / 打开详情 / 看这篇笔记”时，不要默认直接返回概览；应先让用户选择：
  - 导出 Markdown 到本地
  - 直接在聊天里查看
- 用户说“看全文 / 看原文 / 看润色稿”时，也不要默认直接把长内容发在聊天里；这三类长内容与 `full` 一样，应先让用户选择：
  - 导出 Markdown 到本地
  - 直接在聊天里查看
- 只有用户明确说“看总结 / 看大纲 / 看精华速览”时，才可直接按短视图请求处理
- 如果用户选择“导出 Markdown 到本地”，调用详情接口时必须显式带上：

```http
GET /agent-open/api/v1/notes/{note_id}?include_export_markdown=true
```

- 如果用户同时明确指定了某个语义视图，例如 `summary / outline / highlights / polish / original / full`，则按所选视图一起传参，例如：

```http
GET /agent-open/api/v1/notes/{note_id}?semantic_view=full&include_export_markdown=true
```

- 导出本地 `.md` 时，优先直接使用 `data.export_markdown` 原样写入文件，不要自己重拼标题、不要补第二个重复标题、不要把多个视图混在同一份导出里
- 如果当前响应没有返回 `data.export_markdown`，要明确告知用户当前接口未返回导出内容，而不是假装已经完成 Markdown 导出

## 推荐调用流程

### 场景 A：用户不知道 note_id

1. 先搜索：

```http
GET /agent-open/api/v1/notes?keyword=Ai好记 后台数据
```

2. 拿到候选结果后，根据标题、时间、摘要选出最佳 Ai好记内容
3. 再读取详情：

```http
GET /agent-open/api/v1/notes/{note_id}?semantic_view=summary
```

### 场景 B：用户已经明确指定某篇

如果上一轮已经拿到了 `note_id`，就直接调详情接口。

补充交互约束：

- 如果用户意图是“查看详情 / 看详情 / 打开详情 / 看这篇笔记”，不要把它直接等价成“先给 summary / outline / full 的概览”
- 如果用户意图是“看全文 / 看原文 / 看润色稿”，也不要绕过询问直接发长内容；这三类请求与 `full` 一样，先进入“查看方式选择”流程：
  - A：导出 Markdown 到本地
  - B：直接在聊天里查看
- 只有当用户明确指定“看总结 / 看大纲 / 看精华速览”时，才直接视为对应短视图请求
- 对于 `full / original / polish`，在用户选择 `B` 后，再进入对应长视图的聊天分块链路
- 也就是说：
  - “看这篇笔记” ≠ 默认看 `summary`
  - “查看详情” ≠ 默认先给详情概览
  - “打开详情” ≠ 默认展开正文
  - “看全文” ≠ 默认直接展开 `full`
  - “看原文” ≠ 默认直接展开 `original`
  - “看润色稿” ≠ 默认直接展开 `polish`
- 当用户选择 A 时，详情接口必须显式携带 `include_export_markdown=true`

### 场景 C：用户要看笔记本树

```http
GET /agent-open/api/v1/folders
```

处理要求：

1. 先返回树状层级
2. 默认不展示 `folder_id`
3. 每个节点展示名称、笔记数量、创建时间
4. 如果用户点名某个笔记本，再继续查该笔记本里的笔记

### 场景 D：用户要看某个笔记本里的笔记

```http
GET /agent-open/api/v1/notes?page_no=1&page_size=10&folder_id=123
```

处理要求：

1. 如果用户说的是笔记本名，必须先从 `/folders` 结果里定位
2. 如果用户说的是树中的自然顺序或“第 1 个笔记本”，按当前会话里的树节点映射到真实节点
3. 拿到真实 `folder_id` 后，再调用 `GET /notes?...&folder_id=...`
4. 返回笔记列表时默认不展示 `note_id`
5. 默认把“笔记本名称 / 创建时间 / 文件数 / 当前页笔记列表”一起展示
6. 如果总数超过一页，要保留分页语义，支持继续看下一页

强制约束：

- 用户说“看一下Ai好记的笔记本”或“看一下Ai好记笔记本下的笔记”时，必须先查 `/folders`
- 必须先定位 `Ai好记` 对应的 `folder_id`
- 然后再调用 `GET /notes?...&folder_id=...`
- 这里的 `Ai好记` 是 `folder_name`，不是 `keyword`
- 一旦进入这条链路，`/notes` 请求必须视为 `keyword=None`
- 不允许把这个需求降级成 `keyword=Ai好记` 的关键词搜索
- 不允许把用于定位笔记本的 `folder_name=Ai好记` 继续复用成 `keyword=Ai好记`
- 不允许把关键词候选列表当成“当前笔记本下的所有笔记”
- 不允许把别的笔记本里的笔记混进当前笔记本列表

### 场景 D2：用户要在某个笔记本里搜索相关笔记

```http
GET /agent-open/api/v1/notes?page_no=1&page_size=10&folder_id=123&keyword=Ai好记
```

处理要求：

1. 必须先从 `/folders` 里定位真实 `folder_id`
2. 用户句子里用于定位笔记本的名字视为 `folder_name`
3. 用户句子里“关于 / 相关于 / 搜 / 找 / 提到”的对象才视为 `keyword`
4. 返回时必须明确这是“该笔记本内命中关键词的结果”
5. 结果数量必须以 `GET /notes?...&folder_id=...&keyword=...` 的 API 返回为准
6. 不允许再额外套用“标题严格命中”“讲这个团队本身”之类更窄的人为语义筛选
7. 不允许在 API 返回结果之上再做任何收紧结果集的人为二次筛选；接口返回什么，就展示什么
8. 如果用户后续要看某一条，再从这批 API 原始返回结果中继续查看详情

强制约束：

- 只有用户明确表达“在某个笔记本里找/搜/筛和某关键词相关的笔记”时，才允许同时传 `folder_id + keyword`
- 如果用户只是说“看一下Ai好记笔记本下的笔记”，必须视为整本浏览，不能补 `keyword`
- `folder_name` 只负责定位笔记本，`keyword` 只负责笔记本内搜索，二者不能因为文本相同就自动复用
- 如果 API 返回 5 篇，就展示 5 篇；不允许自行缩成 2 篇
- 不允许把“更相关”“更像在讲这个团队本身”“标题更明确”当作缩减返回结果的理由

### 场景 E：用户要看最近 N 篇

```http
GET /agent-open/api/v1/notes?page_no=1&page_size=N&sort_mode=create_time&sort_order=desc
```

说明：`N` 取用户在问题里给出的数量；如果用户没说，默认可取 `10`。

### 场景 F：用户要看最老 N 篇

```http
GET /agent-open/api/v1/notes?page_no=1&page_size=N&sort_mode=create_time&sort_order=asc
```

说明：`N` 取用户在问题里给出的数量；如果用户没说，默认可取 `10`。

### 场景 G：用户按 URL 找笔记

```http
GET /agent-open/api/v1/notes?page_no=1&page_size=10&keyword=https%3A%2F%2Fwww.bilibili.com%2Fvideo%2FBV...
```

## 配置建议

优先使用共享配置文件：

```text
~/.aihaoji/config.json
```

格式示例：

```json
{
  "provider": "aihaoji",
  "apiKey": "sk-sxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "baseUrl": "https://openapi.aihaoji.com",
  "userId": "user_xxx",
  "userName": "张三",
  "keyId": "agent_open_key_xxx",
  "keyName": "默认密钥"
}
```

## 当前边界

这个 skill 当前不涉及：

- API Key 自动申请
- 开放平台自动注册
- OAuth 回调授权

它只负责：

- 用已有 API Key 读你的笔记和用户记录
- 完成“校验 -> 笔记本 / 搜索 -> 详情 / 记录 / 整理写入”的调用链
- 在用户确认后创建/重命名笔记本、重命名笔记、移动笔记、移动笔记本和批量移动笔记
- 通过共享配置让 OpenClaw、Codex、Claude Code、Hermes Agent 共用同一份 Ai好记配置

## 详情查看规则

如果用户说“查看详情 / 看详情 / 打开详情 / 看这篇笔记”，要先分流成：

- `A`：导出 Markdown 到本地
- `B`：直接在聊天里查看

约束：

- 用户没有明确回答 `A` 或 `B` 前，第一条回复必须只问 `A` 或 `B`
- 用户没有明确回答 `A` 或 `B` 前，不允许输出详情概览、正文、引用摘录，或 `summary / outline / highlights / full / polish / original` 的任何内容
- `A` 路线必须调用 `GET /agent-open/api/v1/notes/{note_id}`，并显式带上 `include_export_markdown=true`
- 如果用户明确指定视图，再追加 `semantic_view=<view>`
- `A` 路线只允许把接口返回的 `data.export_markdown` 原样写入本地 `.md`，不允许自己重新拼标题，也不允许把多个不相关视图混进同一文件
- `B` 路线里，`summary`、`outline`、`highlights` 可以一次性返回
- `full`、`polish`、`original` 在聊天里必须带 `semantic_view`
- 第一次查看 `full`、`polish`、`original` 时，必须从 `semantic_chunk_no=1` 开始
- 每次回复只能使用当前请求返回的 `data.semantic_markdown`
- 用户回复“继续”后，才允许把 `semantic_chunk_no` 加 1 再请求下一块
- 导出 `.md` 时不要分块，直接使用 `data.export_markdown`
- `full`、`polish`、`original` 的聊天分块里，只允许输出当前视图的当前 chunk
- 不允许在 `full` 的 chunk 回复里混入 `summary`、`outline`、`highlights` 或自定义总结

## 鉴权异常处理约定

当校验接口、列表接口或详情接口返回 `401` / `403` 时，优先按后端明确错误语义处理。

skill 侧需要明确提示用户以下可能性：

- 粘贴的内容不是合法 API Key
- API Key 已过期
- API Key 已停用
- API Key 已删除
- 当前 API Key 对应用户不是会员用户
- API Key 缺少 `note:list`、`note:read`、`note:create`、`note:write`、`folder:list`、`folder:write` 或 `note:move`
- API Key 对应应用、用户绑定或授权关系失效

不允许只说“请求失败”或“接口异常”。

推荐提示文案：

```text
当前 Ai好记 API Key 已不可用，可能是已过期、已停用、已删除，或没有当前接口权限。
请检查开放平台里的 Key 状态、权限范围和应用绑定关系。
```

如果后端明确返回“当前 API Key 对应用户不是会员用户”，优先透传该提示，不要改写成泛化错误。
