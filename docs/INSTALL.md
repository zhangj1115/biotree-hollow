# Windows 与 Mac 安装

## 下载与校验

从 [GitHub v0.1.0 Release](https://github.com/zhangj1115/biotree-hollow/releases/tag/v0.1.0) 下载程序 ZIP、程序 `.sha256`、完整数据 ZIP 和数据 `.sha256`，共四个文件。程序和数据均已公开，不需要另找维护者或预先准备本地数据。

程序建议解压到固定的短路径：Windows 如 `C:\bioqa\biotree-hollow`，Mac 如 `~/biotree-hollow`。不要在临时目录安装后删除程序。数据包交给导入程序处理，不必手动解压。建议保留至少 3 GB 可用磁盘空间。

程序 ZIP 校验：

```powershell
Get-FileHash .\biotree-hollow-v0.1.0.zip -Algorithm SHA256
Get-Content .\biotree-hollow-v0.1.0.zip.sha256
```

```sh
shasum -a 256 -c biotree-hollow-v0.1.0.zip.sha256
```

Windows 对比两条命令的摘要，应完全一致（大小写不影响）。数据 ZIP 会在导入时自动校验外部 SHA256、内部文件清单、数据库和来源文件；失败不切换当前数据。

## Python 环境

需要 Python 3.9+，SQLite 支持 FTS5；推荐 Python 3.12。项目运行时只使用标准库，不要求 pip 安装依赖。安装入口会检查已有 Python。

没有兼容 Python 时，可使用已有 Conda 创建独立环境：

```sh
conda create -n biotree-hollow python=3.12 -y
conda activate biotree-hollow
```

没有 Conda 时先按 [Miniconda 官方说明](https://www.anaconda.com/docs/getting-started/miniconda/install)安装，再运行上述命令。在激活的环境使用 `python -X utf8 install.py ...`，不要改用 `py -3`，它可能选择另一个解释器。无需改动 R、系统库或其他分析环境。

安装后的客户端使用解释器绝对路径；不要删除这个 Python 环境。

## Windows

打开 PowerShell，进入解压后的程序目录。下面以 Codex 为例，其他客户端替换 `--client`：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 install --client codex
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 import-data --archive "C:\Downloads\biotree-hollow-data-v0.1.0.zip" --sha256 "C:\Downloads\biotree-hollow-data-v0.1.0.zip.sha256"
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 check
```

这里的 ExecutionPolicy 仅作用于本次进程，不修改系统策略。也可直接使用：

```powershell
py -3 -X utf8 install.py install --client codex
py -3 -X utf8 install.py check
```

## Mac

```sh
sh install.sh install --client codex
sh install.sh import-data --archive "$HOME/Downloads/biotree-hollow-data-v0.1.0.zip" --sha256 "$HOME/Downloads/biotree-hollow-data-v0.1.0.zip.sha256"
sh install.sh check
```

## 客户端选择

`--client` 可选 `codex`、`claude-code`、`claude-desktop`、`cursor`、`workbuddy`、`generic`。每次只配置一个；可以重复运行以接入其他客户端，它们共享本机数据。

需要先查看配置、不自动修改客户端时，加 `--configure-only`。生成物位于 `~/.biotree-hollow/generated/<client>/`。

`manual_setup_required` 表示仍需按 [客户端说明](CLIENTS.md) 导入配置或启用服务，不表示已接通。

## 安装成功的三个层次

1. 配置已生成或写入。
2. `install.py check` 的独立进程检索通过。
3. 新开的 Agent 聊天实际调用 `get_bio_kb_status`、`search_bio_qa` 和 `read_bio_entry` 并给出引用。

独立自检不会伪装成第三项。工具没有出现在当前聊天时，重新连接 MCP 或重启客户端；仍失败则查看客户端日志和本地 `~/.biotree-hollow/reports/`。
