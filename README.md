# biotree-hollow

**生信技能树十年答疑蒸馏版 · v0.1.0**

回答生信问题时，先检索收录的真实踩坑记录，再补充通用知识，并给出原文引用。适合 GEO、R/Python/Linux、单细胞等问题；当前资料不代表十年全部文章或所有生信主题均有覆盖。

这个项目把答疑规则（Skill）和本地知识库检索工具（MCP/CLI）结合起来。回答由你自己的 Agent 生成，检索工具无需模型 API 密钥，也不需要安装 R 或重新识别图片。使用在线模型时，Agent 可能将查询与检索片段发送给其模型服务。

## 先知道这一点

**公开仓库和程序发行包不含完整知识库。** 完整数据包由维护者单独提供，当前包含 331 篇文章、7317 条记录。只有安装 Skill 而未导入数据，无法查询这些历史案例。纯网页版聊天工具不在本版支持范围。

## 新手从这里开始

1. 从 [v0.1.0 Release](https://github.com/zhangj1115/biotree-hollow/releases/tag/v0.1.0) 下载 `biotree-hollow-v0.1.0.zip` 与同名 `.sha256`。不要把自动生成的 Source code.zip 当作完整发行包。
2. 向维护者取得 `biotree-hollow-data-v0.1.0.zip` 和 `biotree-hollow-data-v0.1.0.zip.sha256`。**这两个数据文件没有公开 GitHub 下载地址**；如果它们在另一台 Mac 上，先通过 U 盘、网盘私密分享等方式传到待安装的 Windows/Mac。
3. 将 [通用安装提示语](prompts/INSTALL_AGENT.txt) 交给自己的 Agent；WorkBuddy 用户可使用 [WorkBuddy 安装提示语](prompts/WORKBUDDY.txt)。先填写提示语开头的两个数据文件在当前电脑上的完整路径，再交给 Agent；不要填另一台电脑的路径。
4. 无法让 Agent 执行终端命令时，按 [手动安装说明](docs/INSTALL.md) 操作。
5. 安装后新开聊天，使用下面的验收问题，并要求实际调用工具、阅读原文和引用来源。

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
python3 scripts/package.py private-data --source-project /path/to/old-kb --output /outside/repo/biotree-hollow-data-v0.1.0.zip
```

公开 CI 仅使用自建合成数据。原文和图片保留出处，不属于程序许可范围，见 [来源说明](SOURCE_NOTES.md)。
