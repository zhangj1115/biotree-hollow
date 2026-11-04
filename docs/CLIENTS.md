# 客户端接入

先按 INSTALL.md 导入数据。所有客户端使用同一程序和本地数据，不需要复制五份资料。以下命令在程序目录执行；Windows 可使用 `py -3` 替代 `python3`。

## Codex

```sh
python3 -X utf8 install.py install --client codex
```

安装到现有 `CODEX_HOME/skills`（未设置时为 `~/.codex/skills`），通过已有 Codex CLI 添加 `biotree-hollow` MCP。没有 CLI 时生成 `generated/codex/codex-mcp.toml`，按客户端的 MCP 配置入口合并该片段；不要覆盖整个配置文件。重新连接后可显式使用 `$biotree-hollow`。

## Claude Code

```sh
python3 -X utf8 install.py install --client claude-code
```

安装到 `~/.claude/skills`，通过已有 `claude mcp add --scope user` 注册。无 CLI 时参照生成的 `mcp.json` 添加本地 stdio 服务。新聊天可显式使用 `/biotree-hollow`。

官方参考：[本地 MCP](https://code.claude.com/docs/en/mcp)、[Skills](https://code.claude.com/docs/en/skills)。

## Claude Desktop

```sh
python3 -X utf8 install.py install --client claude-desktop
```

在 macOS 的 `~/Library/Application Support/Claude/claude_desktop_config.json` 或 Windows 的 `%APPDATA%\Claude\claude_desktop_config.json` 合并此服务，修改前备份，保留其他服务。重启客户端，在本地 MCP 管理页面检查连接。把生成的 `ANSWER_RULES.md` 用作答疑指令；此安装流程不宣称自动装入 Desktop 的 Skill 系统。

官方参考：[本地 MCP 设置](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)。

## Cursor

```sh
python3 -X utf8 install.py install --client cursor --workspace "/path/to/your/project"
```

合并 `~/.cursor/mcp.json`，并向指定项目的 `.cursor/rules/biotree-hollow.mdc` 写入答疑规则。不传 `--workspace` 时只配置 MCP，规则在生成目录中供手动添加。新开聊天启用规则或明确要求先检索本知识库。

官方参考：[MCP 配置](https://prod.cursor.com/help/customization/mcp)。

## WorkBuddy

```sh
python3 -X utf8 install.py install --client workbuddy
```

该适配生成文件，不擅自改写 WorkBuddy 未公开的内部设置。查看命令输出的 `generated` 目录，完成：

1. 在技能页面选择“添加技能 → 上传技能”，上传生成的 `biotree-hollow-skill.zip`。这是本机绑定的包，含本机程序位置，不要转发给其他电脑。
2. 在本地 MCP/连接器添加入口，导入同目录 `mcp.json`；若界面只提供字段表单，分别填写其中的 command、args 和 env，不能把整条命令塞进 command。
3. 完成客户端要求的信任和启用，重连或新开任务。不同版本入口名称可能不同，以当前版本界面为准。
4. 让 WorkBuddy 实际调用状态、搜索、条目读取和图片工具。若当前版本没有自定义 MCP 入口，已安装 Skill 仍可通过 `scripts/query.py` 使用命令行检索；把接入方式报告为“CLI”，不要声称 MCP 已连接。

不要把数百 MB 数据 ZIP 上传到 Skill 页面。Skill、MCP 配置和完整知识库是三种不同文件。

官方参考：[技能上传](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)、[连接器与 stdio 参数](https://open.workbuddy.cn/docs/connector)。

## 其他 Agent

```sh
python3 -X utf8 install.py install --client generic
```

把生成的配置合并到支持 stdio MCP 的客户端；Skill 安装位置由该客户端规定，可使用生成的技能 ZIP 或明确的 `--skill-dir`。没有 MCP 但能执行本地命令时：

```sh
python3 -X utf8 kb.py status
python3 -X utf8 kb.py search 'BPCells NAMESPACE' --limit 6
python3 -X utf8 kb.py read '搜索返回的 entry_id'
```

客户端既不支持本地 MCP，也不能运行本地命令时，本版无法接入。
