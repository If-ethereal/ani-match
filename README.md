# 番遇 AniMatch

遇见你的下一部本命番

番遇是一个中文动画与角色推荐项目。Python 负责图片分析、文本特征提取、推荐排序和可选的 DeepSeek Flash 接口，React 负责页面交互。

![番遇首页插画](public/summer.png)

**克隆后即可体验文字推荐和搜索。** 仓库包含 37 部动画和 72 个角色的示例资料。第三方海报、角色头像、评分快照、扩展数据库及 API 密钥均不随代码分发。没有图片时，页面显示文字卡片。

## 本地运行

请先安装 Python 3.11+ 和 Node.js 24。首次在终端执行以下命令。

```sh
git clone https://github.com/If-ethereal/ani-match.git
cd ani-match
python -m pip install -r requirements.txt
npm ci
npm run build
python app.py
```

浏览器会自动打开 [番遇](http://127.0.0.1:5180/)。后续在项目根目录执行 `python app.py`，Windows 也可以双击 [启动番遇.cmd](启动番遇.cmd)。按 Ctrl+C 停止服务。

修改 Python 后重启服务。修改种子数据后，如已导入归档，需重新导入再重启。只有修改前端才需要 `npm run build`。前端开发时，可保持 Python 服务运行，在第二个终端执行 `npm run dev`，Vite 会将 API 请求转给本机 5180 端口。

## 扩充和更新片库

可选用 [Bangumi 公开归档](https://github.com/bangumi/Archive) 扩展片库。以 2026-12-15 的快照和默认配置为例，导入后共有 2,037 部动画、32,624 个角色和 47,252 条出演关系。运行时优先读取本地的 `database/animatch.db`。请在使用外部数据和图片前核对来源条款和授权。

- 「番剧库」支持搜索、题材过滤、分页和只看有封面的作品。点进详情可查看登场角色。一部作品可能暂时没有主配角资料。
- 「找角色」页面下半部分的图鉴支持按姓名、别名或番名检索。选择「以此为参考」可锁定同名角色，再点击「找相似角色」。资料不足时，推荐结果会标明同作或同题材。
- 仅已缓存头像的角色参与本地图像特征比较。缺图的角色仍可浏览，也能按已收录的文字标签匹配。自动标签取自简介开头，可能遗漏或误判，请以角色档案为准。

在项目根目录用 Python 3.11 以上版本运行。首次下载需要系统能执行 curl，解析可选用 orjson 加速。

```powershell
# 获取最新版并校验官方 SHA-256，默认在种子库之外选取 2000 部
python -m data_pipeline.update

# 若直连 GitHub Releases 不稳定，选用下载镜像，仍核对官方清单
python -m data_pipeline.update --mirror

# 已有本次归档时可以直接离线重建，不重复下载
python -m data_pipeline.update --archive database/cache/dump-2026-12-15.210342Z.zip --manifest database/cache/latest.json

# 从官方图片 API 补图，或选用社区快照。每类最多尝试 50 个缺图项
python -m data_pipeline.download_images --limit 50
python -m data_pipeline.download_images --limit 50 --snapshots
```

导入命令可加 `--limit 5000` 调整规模。选择有中文名、有人看过且未标为 NSFW 的动画，按看过人数降序取前 N 部，另外保留全部手工条目。角色只收录实际出演的主角与配角，排除机体、组织与客串。每个季度独立计数。原有正 ID 沿用 MyAnimeList 编号，新增条目使用负的 Bangumi 编号。两份手工映射表和同作姓名比对用于保留收藏及去重。更新按新快照重建，榜单变化可能让旧条目不再入选。浏览器保存的收藏 ID 不会被改写。

### 数据代码

| 文件 | 作用 |
|---|---|
| [download.py](data_pipeline/download.py) | 获取清单、分片续传、校验 SHA-256 |
| [clean.py](data_pipeline/clean.py) | 解析 Wiki 名称、别名、集数和特征 |
| [update.py](data_pipeline/update.py) | 筛选、合并种子、建立番剧角色关联 |
| [database.py](data_pipeline/database.py) | 写入临时 SQLite 库并执行完整性检查，通过后更新正式库 |
| [download_images.py](data_pipeline/download_images.py) | 单独补图，跳过已缓存项目 |

每次更新结束后重启 Python 服务。新版本清单的校验信息仅适用于对应版本的 ZIP。不同批次的图片覆盖率会有差异。本地归档和图片来自 [Bangumi](https://github.com/bangumi/Archive)、[Bangumi-Subject](https://github.com/czy0729/Bangumi-Subject) 和 [Bangumi-OSS](https://github.com/czy0729/Bangumi-OSS)。公开分发前请确认所需授权。

## 找角色

本地纯图片匹配需要参考头像。可以将获准使用的 JPG 放到 `public/characters/<角色ID>.jpg`，ID 对应 [角色示例表](data/characters.csv) 第一列，重启服务后生效。封面同理，放在 `public/covers/<动画ID>.jpg`。也可在导入扩展库后按需运行上面的补图命令。没有本地参考头像时，仍可使用文字描述，或自行配置并按次启用云端分析。

打开 [找角色](http://127.0.0.1:5180/#characters)，输入「像芙莉莲一样」「粉色长发、有点社恐的吉他手」或拖入一张角色图。也可以在输入框粘贴图片后追加「性格温柔，不要黑发」。点击结果头像查看所属番剧，点击「以此为参考」可修改查询再提交。

本地模式利用发色、发型、性格、能力等标签计算相似度。图片模式比较分区颜色直方图、边缘方向与缩略图。上传库中同一张或近乎相同的头像时，匹配会参考对应角色档案并排除本人。其他图片只提供视觉相似度，画风、背景和裁剪会影响结果。建议用清晰单人图。支持 JPG、PNG、WebP，最大 8 MB、2000 万像素、单边 8192 像素。

### 按次启用 DeepSeek Flash

1. 把 [.env.example](.env.example) 复制为项目根目录的 `.env`。在本机填入 `DEEPSEEK_API_KEY`，也可以直接设置同名环境变量。
2. 重启 Python 服务并刷新网页。在找角色页添加描述或图片后，勾选「本次使用 DeepSeek Flash」再提交。添加或更换图片会取消勾选。
3. 本次输入和标签词表会发送至 [DeepSeek 官方接口](https://api-docs.deepseek.com/guides/vision/)，可能产生 API 费用。图片会缩小、去除元数据并重新编码。提交后开关恢复关闭。调用失败会显示错误，不会自动重试或在后台继续发送。

默认模式只访问本机，应用不会把上传图片加入角色库。请勿将密钥提交到版本库。推荐候选始终来自本地角色库，云端只负责提取查询条件。

## 从 Python 读懂推荐逻辑

| 阅读顺序 | 内容 |
| --- | --- |
| [app.py](app.py) | Flask 接收请求，校验输入并调用推荐模块 |
| [animatch/__init__.py](animatch/__init__.py) | 加载 SQLite 快照，缺库时加载番剧 JSON 和角色 CSV |
| [animatch/characters.py](animatch/characters.py) | 从 `match()` 开始，跟踪别名、排除词、稀有度权重和排序 |
| [animatch/vision.py](animatch/vision.py) | 用 Pillow 和 NumPy 从图像提取特征，比较头像 |
| [animatch/deepseek.py](animatch/deepseek.py) | 构造文字与图像请求，解析 JSON 并过滤未知标签 |
| [animatch/anime.py](animatch/anime.py) | 根据观影要求、偏好和收藏给番剧打分 |
| [test/test_app.py](test/test_app.py) | 本地单元测试，云端接口使用模拟响应，不产生调用费 |

在项目目录打开 Python 交互式解释器，即可独立试验算法。

```python
from animatch.characters import match, BY_ID

result = match("像芙莉莲一样")
for item in result["items"][:3]:
    print(BY_ID[item["id"]]["name"], item["hits"])
```

运行 `python -m unittest discover -s test -v` 验证数据、推荐逻辑和接口。

## 试试这些输入

- 想看甜甜的校园恋爱，不要催泪
- 给我推荐一部 2016 年的恋爱电影
- 想看类似《葬送的芙莉莲》的番
- 想看 13 集以内的轻松日常

在首页点击爱心收藏。下次回到首页、提交需求或换一批时，收藏会影响排序。偏好和收藏保存在当前浏览器的 localStorage 中，不跨设备同步。

## 推荐原理与边界

[番剧推荐模块](animatch/anime.py) 把中文短语切成相邻的双字词组，计算 TF-IDF 余弦相似度，将心情和口语表达映射到题材标签。直接提及的标签和相似作品优先，另外处理部分排除词、年份、电影与集数上限。收藏中相对少见的标签拥有更高权重。冷启动使用预先编排的作品顺序。

番剧推荐独立于云端接口。推荐范围限于本地片库，复杂否定、多轮对话、模糊片名和未收录的主题可能无法准确理解。短篇按最多 13 话处理。搜索框用于直接查询番名、别名、年份和标签。

## 数据与素材

- [片库](data/anime.json) 收录 37 部作品，集数对应条目所指的季度或电影。简介与题材标签由项目整理。
- [角色库](data/characters.csv) 收录 72 个角色，外貌与性格由项目整理。
- 示例使用 [MyAnimeList](https://myanimelist.net/) 条目编号，详情页提供来源链接。可选的本地 `src/ratings.json` 按动画编号记录评分。第三方作品与图片的权利归各自权利人。本项目不授予这些素材的再分发许可。
- [首页背景](public/summer.png) 使用内置 image_gen 生成，[生成提示词](docs/hero-prompt.md) 随项目保存。头像取自同一幅插画。
