"""Generate native client configs and apply only supported, selected adapters."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from .storage import PROJECT, digest, read_json, state_dir, write_json

NAME = 'biotree-hollow'
CLIENTS = ('codex', 'claude-code', 'claude-desktop', 'cursor', 'workbuddy', 'generic')


def backup(path, state):
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    target = state / 'backups' / (stamp + '-' + path.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    if path.is_dir():
        shutil.copytree(path, target)
    else:
        shutil.copy2(path, target)
    return target


def cli_prefix(name):
    path = shutil.which(name)
    if not path:
        return None
    if os.name == 'nt' and Path(path).suffix.lower() in ('.cmd', '.bat'):
        package = '@openai/codex/bin/codex.js' if name == 'codex' else '@anthropic-ai/claude-code/cli.js'
        entry = Path(path).parent / 'node_modules' / package
        node = shutil.which('node')
        return [node, str(entry)] if node and entry.is_file() else None
    return [path]


def run(prefix, args):
    return subprocess.run(prefix + args, capture_output=True, text=True, encoding='utf-8', timeout=60)


def spec(state):
    return {'command': sys.executable, 'args': ['-X', 'utf8', str(PROJECT / 'kb.py'), 'mcp'],
            'env': {'BIOTREE_HOLLOW_HOME': str(state)}}


def export(client, state):
    directory = state / 'generated' / client
    directory.mkdir(parents=True, exist_ok=True)
    config = spec(state)
    if client == 'workbuddy':
        config = dict(config, type='stdio', timeout=30000)
    write_json(directory / 'mcp.json', {'mcpServers': {NAME: config}})
    if client == 'codex':
        toml = '[mcp_servers."biotree-hollow"]\ncommand = %s\nargs = %s\n[mcp_servers."biotree-hollow".env]\nBIOTREE_HOLLOW_HOME = %s\n' % (
            json.dumps(config['command']), json.dumps(config['args']), json.dumps(str(state)))
        (directory / 'codex-mcp.toml').write_text(toml, encoding='utf-8')
    skill = directory / 'skills' / NAME
    shutil.copytree(PROJECT / 'skills' / NAME, skill, dirs_exist_ok=True)
    write_json(skill / 'references/location.json', {'project': str(PROJECT), 'state': str(state), 'python': sys.executable})
    with zipfile.ZipFile(directory / 'biotree-hollow-skill.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(skill.rglob('*')):
            if p.is_file():
                z.write(p, str(Path(NAME) / p.relative_to(skill)).replace('\\', '/'))
    body = (skill / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)[2].strip()
    (directory / 'ANSWER_RULES.md').write_text(body + '\n', encoding='utf-8')
    rule = '---\ndescription: 生信问题先检索 biotree-hollow 历史案例并引用\nalwaysApply: false\n---\n\n' + body + '\n'
    (directory / 'biotree-hollow.mdc').write_text(rule, encoding='utf-8')
    return directory, config


def copy_skill(source, target, state, replace=False):
    if target.is_symlink():
        raise ValueError('同名 Skill 是符号链接，未覆盖: ' + str(target))
    marker = target / 'references/location.json'
    if target.exists():
        owned = marker.is_file() and read_json(marker).get('project') == str(PROJECT)
        if not owned and not replace:
            raise ValueError('已有同名 Skill，未覆盖；确认替换请加 --replace-existing')
        identical = all((target / p.relative_to(source)).is_file() and digest(p) == digest(target / p.relative_to(source))
                        for p in source.rglob('*') if p.is_file())
        if identical:
            return
        backup(target, state)
        if owned:
            shutil.copytree(source, target, dirs_exist_ok=True)
            return
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)


def merge_config(path, config, state, replace=False, previous=None):
    if path.is_symlink():
        raise ValueError('配置文件是符号链接，未覆盖: ' + str(path))
    data = read_json(path) if path.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.get('mcpServers', {}), dict):
        raise ValueError('MCP 配置格式异常，未修改')
    servers = data.setdefault('mcpServers', {})
    old = servers.get(NAME)
    if old is not None and old != config and old != previous and not replace:
        raise ValueError('已有同名 MCP 服务，未覆盖；确认替换请加 --replace-existing')
    if old != config:
        if path.exists():
            backup(path, state)
        servers[NAME] = config
        write_json(path, data)


def configure(client, state, apply=True, replace=False, skill_dir=None, mcp_config=None, workspace=None):
    state = state_dir(state)
    directory, config = export(client, state)
    record_file = state / 'clients' / (client + '.json')
    previous = read_json(record_file) if record_file.exists() else {}
    record = {'client': client, 'program': str(PROJECT), 'generated': str(directory),
              'config': config, 'configuration': 'generated', 'agent_connection': 'not_verified'}
    if not apply:
        return record
    target = None
    if not workspace and client == 'cursor' and previous.get('rule_path'):
        workspace = Path(previous['rule_path']).parents[2]
    if not skill_dir and previous.get('skill') and previous.get('program') == str(PROJECT):
        skill_dir = Path(previous['skill']).parent
    if skill_dir:
        target = Path(skill_dir).expanduser().resolve() / NAME
    elif client == 'codex':
        target = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))) / 'skills' / NAME
    elif client == 'claude-code':
        target = Path.home() / '.claude/skills' / NAME
    if target:
        marker = target / 'references/location.json'
        owned_skill = marker.is_file() and read_json(marker).get('project') == str(PROJECT)
        if target.is_symlink() or (target.exists() and not owned_skill and not replace):
            raise ValueError('已有同名 Skill，未修改客户端；请检查后使用 --replace-existing')
    if client in ('cursor', 'claude-desktop') or mcp_config:
        if mcp_config:
            path = Path(mcp_config).expanduser().resolve()
        elif client == 'cursor':
            path = Path.home() / '.cursor/mcp.json'
        elif sys.platform == 'darwin':
            path = Path.home() / 'Library/Application Support/Claude/claude_desktop_config.json'
        elif os.name == 'nt':
            path = Path(os.environ.get('APPDATA', str(Path.home() / 'AppData/Roaming'))) / 'Claude/claude_desktop_config.json'
        else:
            path = None
        if path:
            merge_config(path, config, state, replace, previous.get('config'))
            record.update(configuration='written', config_path=str(path))
    elif client in ('codex', 'claude-code'):
        name = 'codex' if client == 'codex' else 'claude'
        prefix = cli_prefix(name)
        if prefix:
            query = run(prefix, ['mcp', 'get', NAME] + (['--json'] if client == 'codex' else []))
            exists = query.returncode == 0
            owned = previous.get('cli') == name and previous.get('program') == str(PROJECT)
            same = False
            if exists and client == 'claude-code':
                fingerprint = hashlib.sha256(query.stdout.encode('utf-8')).hexdigest()
                same = fingerprint == previous.get('registration_digest') and previous.get('config') == config
                if owned and fingerprint != previous.get('registration_digest'):
                    raise ValueError('Claude MCP 配置或状态已改变，请先核对；未覆盖')
                if not owned and not same:
                    raise ValueError('Claude 中已有同名服务，请在客户端核对并手动处理，未覆盖')
            if exists and client == 'codex':
                current = json.loads(query.stdout).get('transport', {})
                same = all(current.get(k) == config[k] for k in ('command','args','env'))
            if exists and not same and not owned and not replace:
                raise ValueError('客户端已有同名服务，未覆盖；请检查后使用 --replace-existing')
            if exists and not same and owned:
                # Never remove a registration that the user has subsequently changed.
                if client == 'codex' and any(current.get(k) != previous['config'][k] for k in ('command','args','env')):
                    raise ValueError('已有 MCP 配置被用户修改，未覆盖')
            if exists and not same:
                # Save exact client entry output; never print credentials from other entries.
                backup_path = state / 'backups' / (name + '-mcp-' + datetime.datetime.now().strftime('%Y%m%d%H%M%S%f') + '.txt')
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                backup_path.write_text(query.stdout, encoding='utf-8')
                removed = run(prefix, ['mcp','remove'] + (['--scope','user'] if client == 'claude-code' else []) + [NAME])
                if removed.returncode:
                    raise ValueError('无法替换原有 MCP；请使用生成配置手动处理')
            if not same:
                args = ['mcp','add']
                if client == 'claude-code':
                    args += ['--transport','stdio','--scope','user']
                args += ['--env', 'BIOTREE_HOLLOW_HOME=' + str(state), NAME, '--', config['command']] + config['args']
                added = run(prefix, args)
                if added.returncode:
                    restored = False
                    if exists:
                        saved_config = current if client == 'codex' else previous.get('config')
                        if saved_config and saved_config.get('command'):
                            restore_args = ['mcp', 'add']
                            if client == 'claude-code':
                                restore_args += ['--transport', 'stdio', '--scope', 'user']
                            for key, value in (saved_config.get('env') or {}).items():
                                restore_args += ['--env', key + '=' + value]
                            restore_args += [NAME, '--', saved_config['command']] + saved_config.get('args', [])
                            restored = run(prefix, restore_args).returncode == 0
                    raise ValueError('MCP 注册失败；原服务恢复状态：%s；备份位于状态目录 backups。' % restored + added.stderr[:300])
            verified = run(prefix, ['mcp','get',NAME] + (['--json'] if client == 'codex' else []))
            if verified.returncode:
                raise ValueError('MCP 注册后的读取验证失败')
            record.update(configuration='written', cli=name, registration_digest=hashlib.sha256(verified.stdout.encode('utf-8')).hexdigest())
    if workspace and client == 'cursor':
        path = Path(workspace).expanduser().resolve() / '.cursor/rules/biotree-hollow.mdc'
        if path.exists() and path.read_bytes() != (directory / path.name).read_bytes():
            if previous.get('rule_hash') != digest(path) and not replace:
                raise ValueError('已有同名 Cursor 规则，未覆盖')
            backup(path, state)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(directory / path.name, path)
        record.update(rule_path=str(path), rule_hash=digest(path))
    # Persist managed config before copying skill, so partial filesystem failures remain removable.
    write_json(record_file, record)
    if target:
        copy_skill(directory / 'skills' / NAME, target, state, replace)
        record['skill'] = str(target)
        source_skill = directory / 'skills' / NAME
        record['skill_hashes'] = {p.relative_to(source_skill).as_posix(): digest(target / p.relative_to(source_skill)) for p in source_skill.rglob('*') if p.is_file()}
    if record['configuration'] != 'written':
        record['configuration'] = 'manual_setup_required'
    write_json(record_file, record)
    return record


def uninstall(client, state):
    state = state_dir(state)
    file = state / 'clients' / (client + '.json')
    if not file.exists():
        return {'client':client, 'status':'not_managed', 'data':'preserved'}
    record = read_json(file)
    pending = []
    if record.get('config_path'):
        path = Path(record['config_path'])
        if path.exists():
            data = read_json(path)
            old = data.get('mcpServers', {}).get(NAME)
            if old == record['config']:
                backup(path, state)
                del data['mcpServers'][NAME]
                write_json(path, data)
            elif old is not None:
                pending.append('MCP 配置已改变，保留')
    if record.get('cli'):
        prefix = cli_prefix(record['cli'])
        if not prefix:
            pending.append('CLI 不可用，请手动移除 biotree-hollow 服务')
        else:
            query = run(prefix, ['mcp','get',NAME] + (['--json'] if client == 'codex' else []))
            if query.returncode == 0:
                if client == 'codex':
                    actual = json.loads(query.stdout).get('transport', {})
                    unchanged = all(actual.get(k) == record['config'][k] for k in ('command','args','env'))
                else:
                    unchanged = hashlib.sha256(query.stdout.encode('utf-8')).hexdigest() == record.get('registration_digest')
                if unchanged:
                    result = run(prefix, ['mcp','remove'] + (['--scope','user'] if client == 'claude-code' else []) + [NAME])
                    if result.returncode:
                        pending.append('CLI 移除失败')
                else:
                    pending.append('MCP 注册已改变，保留')
    if record.get('skill'):
        target = Path(record['skill'])
        if target.exists():
            actual = {p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()}
            if not target.is_symlink() and actual == record['skill_hashes']:
                backup(target, state)
                shutil.rmtree(target)
            else:
                pending.append('Skill 已修改，保留')
    if record.get('rule_path'):
        path = Path(record['rule_path'])
        if path.exists():
            if digest(path) == record['rule_hash']:
                backup(path, state)
                path.unlink()
            else:
                pending.append('Cursor 规则已修改，保留')
    if client in ('workbuddy','generic') or record['configuration'] == 'manual_setup_required':
        pending.append('请在客户端界面移除手动导入的 Skill/MCP')
    if not pending:
        file.unlink()
    return {'client':client,'status':'manual_cleanup_required' if pending else 'uninstalled', 'details':pending,'data':'preserved'}
