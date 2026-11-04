import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bioqa import clients
from bioqa.storage import digest, extract_verified, import_data, read_json, write_json
from tests.fixtures import make_dataset, pack
from scripts.package import program, sanitize_tree


class DistributionTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='biotree 中文 space ')
        self.root=Path(self.temp.name).resolve()
        self.state=self.root/'state'
        self.data=self.root/'dataset'
        make_dataset(self.data)
        self.zip=self.root/'data.zip'
        self.pack=pack(self.data,self.zip)

    def tearDown(self):self.temp.cleanup()

    def run_cli(self,*args,root=ROOT):
        return subprocess.run([sys.executable,'-X','utf8',str(root/'install.py'),*map(str,args),'--state-dir',str(self.state)],
                              capture_output=True,text=True,encoding='utf-8',timeout=120)

    def test_import_idempotence_and_real_stdio(self):
        a=import_data(self.zip,self.pack['sha256'],self.state)
        b=import_data(self.zip,self.pack['sha256'],self.state)
        self.assertEqual(a,b)
        result=self.run_cli('check')
        self.assertEqual(result.returncode,0,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report['tools_tested'],6)
        self.assertEqual(report['agent_connection'],'not_verified')
        self.assertTrue(report['original_image_bytes'])
        self.assertTrue(report['citations_local'])

    def test_missing_data_status_and_protocol(self):
        result=self.run_cli('check')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['data_status'],'not_imported')

    def test_bad_packages_preserve_active_dataset(self):
        import_data(self.zip,self.pack['sha256'],self.state)
        before=(self.state/'current.json').read_bytes()
        with self.assertRaises(ValueError):import_data(self.zip,'0'*64,self.state)
        (self.data/'sources/demo/pixel.png').unlink()
        missing=self.root/'missing.zip'; meta=pack(self.data,missing)
        with self.assertRaises(ValueError):import_data(missing,meta['sha256'],self.state)
        descriptor=read_json(self.data/'DATASET.json');descriptor['schema_version']=9
        write_json(self.data/'DATASET.json',descriptor)
        incompatible=self.root/'incompatible.zip';meta=pack(self.data,incompatible)
        with self.assertRaises(ValueError):import_data(incompatible,meta['sha256'],self.state)
        self.assertEqual((self.state/'current.json').read_bytes(),before)

    def test_tampered_contents_and_traversal_rejected(self):
        bad=self.root/'bad.zip'
        with zipfile.ZipFile(self.zip) as src,zipfile.ZipFile(bad,'w') as dest:
            for name in src.namelist():
                dest.writestr(name,b'broken' if name.endswith('article.md') else src.read(name))
        with self.assertRaises(ValueError):import_data(bad,digest(bad),self.state)
        with zipfile.ZipFile(bad,'w') as z:
            z.writestr('../escape','x')
            z.writestr('DATASET.json','{}')
        with self.assertRaises(ValueError):import_data(bad,digest(bad),self.state)
        self.assertFalse((self.root/'escape').exists())

    def test_all_client_exports_reference_receiver(self):
        for client in clients.CLIENTS:
            result=self.run_cli('install','--client',client,'--configure-only')
            self.assertEqual(result.returncode,0,result.stderr)
            record=json.loads(result.stdout)['client']
            config=read_json(Path(record['generated'])/'mcp.json')['mcpServers']['biotree-hollow']
            self.assertEqual(config['command'],sys.executable)
            self.assertEqual(config['env']['BIOTREE_HOLLOW_HOME'],str(self.state))
            location=read_json(Path(record['generated'])/'skills/biotree-hollow/references/location.json')
            self.assertEqual(location['project'],str(ROOT))
            with zipfile.ZipFile(Path(record['generated'])/'biotree-hollow-skill.zip') as z:
                self.assertIn('biotree-hollow/SKILL.md',z.namelist())

    def test_merge_repeat_uninstall_preserves_other_services_and_data(self):
        config=self.root/'client.json'; skills=self.root/'skills'
        write_json(config,{'mcpServers':{'other':{'command':'keep'}},'preference':True})
        import_data(self.zip,self.pack['sha256'],self.state)
        for _ in range(2):
            result=self.run_cli('install','--client','cursor','--mcp-config',config,'--skill-dir',skills,'--workspace',self.root/'workspace')
            self.assertEqual(result.returncode,0,result.stderr)
        result=self.run_cli('uninstall','--client','cursor')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'],'uninstalled')
        self.assertEqual(read_json(config),{'mcpServers':{'other':{'command':'keep'}},'preference':True})
        self.assertFalse((skills/'biotree-hollow').exists())
        self.assertTrue((self.state/'current.json').is_file())
        self.assertTrue(list((self.state/'backups').iterdir()))

    def test_conflicts_and_modified_uninstall_preserved(self):
        config=self.root/'client.json'
        write_json(config,{'mcpServers':{'biotree-hollow':{'command':'unrelated'}}})
        result=self.run_cli('install','--client','cursor','--mcp-config',config)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(read_json(config)['mcpServers']['biotree-hollow']['command'],'unrelated')
        result=self.run_cli('install','--client','cursor','--mcp-config',config,'--replace-existing')
        self.assertEqual(result.returncode,0,result.stderr)
        write_json(config,{'mcpServers':{'biotree-hollow':{'command':'changed-by-user'}}})
        result=self.run_cli('uninstall','--client','cursor')
        self.assertEqual(json.loads(result.stdout)['status'],'manual_cleanup_required')
        self.assertEqual(read_json(config)['mcpServers']['biotree-hollow']['command'],'changed-by-user')

    def test_public_release_relocation_update_and_rollback_on_bad_hash(self):
        archive=self.root/'program.zip'; result=program(archive)
        receiver=self.root/'接收者 program';receiver.mkdir()
        extract_verified(archive,receiver,'RELEASE_MANIFEST.json')
        import_data(self.zip,self.pack['sha256'],self.state)
        check=self.run_cli('check',root=receiver)
        self.assertEqual(check.returncode,0,check.stderr)
        sentinel=receiver/'user-notes.txt';sentinel.write_text('keep')
        before=(self.state/'current.json').read_bytes()
        updated=self.run_cli('update','--archive',archive,'--sha256',result['sha256'],root=receiver)
        self.assertEqual(updated.returncode,0,updated.stderr)
        self.assertEqual(sentinel.read_text(),'keep')
        self.assertEqual((self.state/'current.json').read_bytes(),before)
        failed=self.run_cli('update','--archive',archive,'--sha256','f'*64,root=receiver)
        self.assertNotEqual(failed.returncode,0)
        self.assertEqual(self.run_cli('check',root=receiver).returncode,0)

    def test_export_sanitizes_urls_without_corrupting_json_or_code_quotes(self):
        original={'body':'run("https://example.org/api?token=sample&x=1")',
                  'links':['/mp/vote?uin=&key=&pass_ticket=&wxtoken=sample&mid=1']}
        clean=sanitize_tree(original)
        self.assertEqual(clean['body'],'run("https://example.org/api?x=1")')
        self.assertEqual(clean['links'],['/mp/vote?mid=1'])
        self.assertEqual(json.loads(json.dumps(clean)),clean)

    def test_user_skill_notes_survive_reinstall_and_uninstall(self):
        config=self.root/'client.json';skills=self.root/'skills'
        for i in range(2):
            result=self.run_cli('install','--client','cursor','--mcp-config',config,'--skill-dir',skills)
            self.assertEqual(result.returncode,0,result.stderr)
            if i==0:
                (skills/'biotree-hollow/user-note.txt').write_text('keep me')
        result=self.run_cli('uninstall','--client','cursor')
        self.assertEqual(json.loads(result.stdout)['status'],'manual_cleanup_required')
        self.assertEqual((skills/'biotree-hollow/user-note.txt').read_text(),'keep me')

    def test_codex_registration_repeat_and_failed_replacement_rollback(self):
        registry = {}
        calls = []
        fail_new = [False]
        def fake_run(prefix, args):
            calls.append(args)
            action = args[1]
            if action == 'get':
                return subprocess.CompletedProcess(args, 0 if registry else 1,
                    json.dumps({'transport': registry}) if registry else '', '')
            if action == 'remove':
                registry.clear()
                return subprocess.CompletedProcess(args,0,'','')
            if action == 'add':
                split = args.index('--')
                command = args[split+1]
                if fail_new[0] and command == sys.executable:
                    return subprocess.CompletedProcess(args,1,'','synthetic add failure')
                env = {}
                for i,value in enumerate(args[:split]):
                    if value == '--env':
                        k,v=args[i+1].split('=',1);env[k]=v
                registry.update(command=command,args=args[split+2:],env=env)
                return subprocess.CompletedProcess(args,0,'','')
            raise AssertionError(args)
        with mock.patch.object(clients,'cli_prefix',return_value=['fake-codex']), mock.patch.object(clients,'run',side_effect=fake_run):
            clients.configure('codex',self.state,skill_dir=self.root/'skills')
            first = len([c for c in calls if c[1]=='add'])
            clients.configure('codex',self.state,skill_dir=self.root/'skills')
            self.assertEqual(len([c for c in calls if c[1]=='add']),first)
            registry.clear();registry.update(command='old-python',args=['old.py','mcp'],env={'SAFE_TEST':'value'})
            (self.state/'clients/codex.json').unlink()
            fail_new[0] = True
            with self.assertRaises(ValueError):
                clients.configure('codex',self.state,replace=True,skill_dir=self.root/'skills')
            self.assertEqual(registry,{'command':'old-python','args':['old.py','mcp'],'env':{'SAFE_TEST':'value'}})

    def test_legacy_skill_backup_preserves_original_data(self):
        legacy=self.root/'legacy/bio-beginner-qa';legacy.mkdir(parents=True)
        (legacy/'SKILL.md').write_text('search_bio_qa')
        result=self.run_cli('migrate-legacy','--skill-path',legacy)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(legacy.exists())
        self.assertTrue(Path(json.loads(result.stdout)['old_skill_backup']).is_dir())

    def test_chinese_stdio_with_non_utf8_parent(self):
        import_data(self.zip,self.pack['sha256'],self.state)
        env=dict(os.environ,PYTHONIOENCODING='gbk',BIOTREE_HOLLOW_HOME=str(self.state))
        p=subprocess.run([sys.executable,str(ROOT/'kb.py'),'search','测试细胞矩阵'],env=env,capture_output=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertTrue(json.loads(p.stdout.decode('utf-8'))['results'])


if __name__=='__main__':unittest.main()
