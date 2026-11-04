# 更新、迁移和卸载

## 保存位置

程序放在你选择的固定目录；默认状态目录为 `~/.biotree-hollow`，包括 `datasets/`、`current.json`、`generated/`、`clients/`、`reports/` 和 `backups/`。`--state-dir` 可自定义位置，安装生成的 MCP 会绑定该位置。手动 CLI 检索自定义目录时，需要设置 `BIOTREE_HOLLOW_HOME`。

不要把这些本地状态文件提交到公开仓库；它们可能包含本机路径、来源文本或被备份的既有配置。

## 更新程序

下载新版本程序 ZIP 和校验文件后，在当前发行包目录运行：

```sh
python3 -X utf8 install.py update --archive /path/to/new-program.zip --sha256 /path/to/new-program.zip.sha256
python3 -X utf8 install.py install --client 原客户端
python3 -X utf8 install.py check
```

先校验并检查新程序，再备份当前程序后替换；保留用户额外文件，数据不在程序目录内，不会被更新覆盖。重新安装会刷新 Skill 与连接配置。Git 克隆目录不由此更新器覆盖：请下载发行包到新目录后重新安装。

## 更新数据

再次执行 `import-data --archive ... --sha256 ...`。数据版本保存在独立目录，验证通过才切换 `current.json`；旧版本保留，原指针写入 `previous-dataset.json`。要回退，先退出客户端，将 previous-dataset.json 的内容复制回 current.json，再执行自检和重连。

## 移动目录或同名冲突

优先选好固定目录后安装。移动程序后重新运行 install；同名配置指向旧目录时程序会停止。确认这是自己的旧安装后，使用 `--replace-existing` 备份再替换。不要覆盖用途不明的同名 Skill 或 MCP。

## 从旧 bio-beginner-qa 迁移

先安装 biotree-hollow、导入新数据包并自检。随后可以显式运行：

```sh
python3 -X utf8 install.py migrate-legacy --skill-path /path/to/skills/bio-beginner-qa
```

此命令把指定旧 Skill 备份后移出发现目录，保留旧知识库及原文。新版本确认可用后，在原客户端移除 `bio-beginner-kb` MCP，避免两个服务同时触发。旧数据包不能直接作为新版分离数据包导入，应使用新版 DATASET.json 数据包。

## 卸载

```sh
python3 -X utf8 install.py uninstall --client cursor
```

仅移除本安装记录管理且未被用户改动的服务、Skill 或规则；保留其他服务和全部数据。手动导入到 WorkBuddy/其他客户端的项目需要在客户端界面卸载，命令会提示。

卸载所有客户端后，可自行删除程序目录。需要彻底删除数据时，请自行确认并删除状态目录；卸载程序不会自动执行此操作。
