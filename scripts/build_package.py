#!/usr/bin/env python3
"""Empacota código, documentação e evidências sem dependências ou arquivos privados."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import zipfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--wheels',type=Path,help="Pasta de wheels Win64 CPython 3.11 para a edição offline")
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    files=[root/name for name in ('SKILL.md','README.md','AUDIT_CHECKLIST.md','VALIDATION.md','requirements.txt',
                                  'VERSION','CHANGELOG.md','config.example.json')]
    if args.wheels:
        files.extend([root/'INSTALAR.cmd',root/'instalar_offline.py'])
    for folder in ('scripts','tests','references','validation'):
        files.extend(p for p in (root/folder).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py','.md','.json','.txt'))
    files=sorted(files)
    for path in files:
        content=path.read_text(encoding='utf-8')
        if path.suffix=='.py': ast.parse(content,filename=str(path))
        if path.suffix=='.json': json.loads(content)
        if path.suffix=='.md':
            assert sum(line.startswith('```') for line in content.splitlines())%2==0, f'Cerca aberta: {path}'
            for link in re.findall(r'\]\(([^)]+)\)',content):
                if '://' in link or link.startswith('#'): continue
                assert (path.parent/link.split('#')[0]).is_file(), f'Link inexistente em {path}: {link}'
    results=json.loads((root/'validation/results.json').read_text(encoding='utf-8'))
    if not results["tests_run"] or results["errors"] or results["failures"] or results["skipped"]:
        raise ValueError("A bateria de testes deve terminar sem falhas nem casos ignorados.")
    for name,digest in results['sha256'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest, f'Evidência desatualizada: {name}'
    manifest={str(p.relative_to(root)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    binaries={}
    if args.wheels:
        binaries={'wheels/'+f.name:f for f in args.wheels.glob('*.whl')}
        if not binaries: raise ValueError('Sem dependências offline')
        manifest.update({n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in binaries.items()})
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.output,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            info=zipfile.ZipInfo('receptor-docking-mfcc-prep/'+path.relative_to(root).as_posix())
            info.external_attr=(0o755 if path.suffix=='.py' else 0o644)<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,path.read_bytes())
        for name,path in binaries.items():
            archive.write(path,'receptor-docking-mfcc-prep/'+name,compress_type=zipfile.ZIP_STORED)
        archive.writestr('receptor-docking-mfcc-prep/MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(args.output) as archive:
        assert archive.testzip() is None
        for name,digest in manifest.items():
            assert hashlib.sha256(archive.read('receptor-docking-mfcc-prep/'+name)).hexdigest()==digest
    print(json.dumps({'zip':str(args.output.resolve()),'files':len(manifest)+1,
                      'sha256':hashlib.sha256(args.output.read_bytes()).hexdigest()},indent=2))


if __name__=='__main__': main()
