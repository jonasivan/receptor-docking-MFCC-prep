"""Executa o CLI real sobre uma proteína local do OpenMM e conserva só relatórios."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from test_prepare_pdb import protein_fixture

parser = argparse.ArgumentParser()
parser.add_argument('--results', type=Path, required=True)
args = parser.parse_args()
args.results.mkdir(parents=True, exist_ok=True)
script = Path(__file__).resolve().parents[1]/'scripts'/'prepare_pdb.py'
with tempfile.TemporaryDirectory(prefix='pdb-prep-demo-') as directory:
    root=Path(directory)
    source=root/'local-example.pdb'
    protein_fixture(source)
    repaired=root/'repaired.cif'
    minimized=root/'minimized.cif'
    commands=[
        ['inspect','--input',str(source)],
        ['repair','--input',str(source),'--output',str(repaired),'--chains','A'],
        ['minimize','--input',str(repaired),'--output',str(minimized),
         '--restrain-backbone','--max-steps','500'],
    ]
    for command in commands:
        destination=args.results/(command[0]+'.json')
        cmd=[sys.executable,'-X','utf8',str(script),*command,'--platform','Reference','--json-out',str(destination)]
        process=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',check=False)
        if process.returncode:
            raise RuntimeError(process.stderr)
        result=json.loads(process.stdout)
        assert json.loads(destination.read_text(encoding='utf-8'))==result
        print(command[0],result['quality_status'])
    print(json.dumps({
        'energy_before':result['before']['potential_energy_kj_mol'],
        'energy_after':result['after']['potential_energy_kj_mol'],
        'ca_rmsd':result['rmsd_audit']['ca_rmsd_angstrom'],
        'experimental_ca_rmsd':result['experimental_rmsd_audit']['ca_rmsd_angstrom'],
        'force_rms':result['convergence']['saved_output_objective_force_rms_kj_mol_nm'],
        'review_reasons':result['review_reasons']},ensure_ascii=False))
