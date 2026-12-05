# biotree-hollow

**生信技能树十年答疑蒸馏版 · v0.1.0**

回答生信问题时，先检索收录的真实踩坑记录，再补充通用知识，并给出原文引用。适合 GEO、R/Python/Linux、单细胞等问题；当前资料不代表十年全部文章或所有生信主题均有覆盖。

这个项目把答疑规则（Skill）和本地知识库检索工具（MCP/CLI）结合起来。回答由你自己的 Agent 生成，检索工具无需模型 API 密钥，也不需要安装 R 或重新识别图片。使用在线模型时，Agent 可能将查询与检索片段发送给其模型服务。

## 先知道这一点

**程序和完整知识库均已公开，可直接从 GitHub Release 下载。** 知识库包含 331 篇文章、7317 条记录、3433 张图片，数据 ZIP 约 435 MiB。无需再向维护者索取文件或从另一台电脑传输。程序和数据分成两个 ZIP，安装时都需要；纯网页版聊天工具不在本版支持范围。

## 新手从这里开始

把下面这段话直接交给你的 Agent：

> 请按照 https://github.com/zhangj1115/biotree-hollow/blob/main/prompts/INSTALL_AGENT.txt 安装 biotree-hollow v0.1.0。请自行从 Release 下载程序和完整知识库，校验后接入当前客户端，并实际测试 BPCells NAMESPACE 报错的检索与原文引用。如果当前客户端是 WorkBuddy，请使用同目录的 WORKBUDDY.txt。

也可手动从 [v0.1.0 Release](https://github.com/zhangj1115/biotree-hollow/releases/tag/v0.1.0) 下载四个文件：

| 文件 | 用途 |
|---|---|
| [biotree-hollow-v0.1.0.zip](https://github.com/zhangj1115/biotree-hollow/releases/download/v0.1.0/biotree-hollow-v0.1.0.zip) | 程序 |
| [程序 ZIP.sha256](https://github.com/zhangj1115/biotree-hollow/releases/download/v0.1.0/biotree-hollow-v0.1.0.zip.sha256) | 校验程序 |
| [biotree-hollow-data-v0.1.0.zip](https://github.com/zhangj1115/biotree-hollow/releases/download/v0.1.0/biotree-hollow-data-v0.1.0.zip) | 完整知识库 |
| [数据 ZIP.sha256](https://github.com/zhangj1115/biotree-hollow/releases/download/v0.1.0/biotree-hollow-data-v0.1.0.zip.sha256) | 校验知识库 |

[通用安装提示语](prompts/INSTALL_AGENT.txt) · [WorkBuddy 安装提示语](prompts/WORKBUDDY.txt) · [手动安装说明](docs/INSTALL.md)

程序 ZIP 保持首次发布的字节和校验值；其中旧版文档提到的“数据单独私下提供”，已被本页及 Release 的公开下载方式取代。请使用最新在线提示语。GitHub 自动生成的 Source code.zip 不包含数据。

安装后新开聊天，要求实际调用工具、阅读原文和引用来源：

> 请用 biotree-hollow 检索：我安装 BPCells 出现 `ERROR: a 'NAMESPACE' file is required`。先检查知识库是否已导入，再检索、阅读案例，说明排查步骤并引用原文。不要把历史案例说成已在我的电脑验证。


## 客户端

| 客户端 | v0.1.0 安装能力 |
|---|---|
| Codex | 安装 Skill，通过已有 CLI 注册 MCP；无 CLI 时提供配置 |
| Claude Code | 安装 Skill，通过已有 CLI 注册用户级 MCP |
| Claude Desktop | 合并本地 MCP 配置，提供答疑指令 |
| Cursor | 合并本地 MCP 配置，可向指定项目安装规则 |
| WorkBuddy | 生成本机 MCP 配置、可上传 Skill ZIP，界面导入并信任 |
| 其他本地 Agent | 通用 MCP 配置或命令行检索 |

参见 [五种客户端说明](docs/CLIENTS.md)。适配和实际连接是两回事；验收状态见 [验证记录](docs/VALIDATION.md)。

## 常用操作

在解压后的程序目录运行，Windows 可将 `python3` 换成 `py -3`：

```sh
python3 -X utf8 install.py install --client codex
python3 -X utf8 install.py import-data --archive /path/to/biotree-hollow-data-v0.1.0.zip --sha256 /path/to/biotree-hollow-data-v0.1.0.zip.sha256
python3 -X utf8 install.py check
python3 -X utf8 kb.py search 'pthread_create() is 22' --format text
```

程序和知识库版本分别管理。默认数据和报告位于 `~/.biotree-hollow`；程序目录需长期保留。更新、卸载、旧版迁移和路径移动见 [维护说明](docs/MAINTENANCE.md)。

## 维护者

```sh
python3 -X utf8 -m unittest discover -v
python3 scripts/package.py program --output /outside/repo/biotree-hollow-v0.1.0.zip
python3 scripts/package.py data --source-project /path/to/old-kb --output /outside/repo/biotree-hollow-data-v0.1.0.zip
```

公开 CI 仅使用自建合成数据。原文和图片保留出处，不属于程序许可范围，见 [来源说明](SOURCE_NOTES.md)。
