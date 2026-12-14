"""Regressões numéricas, contratos CLI e integração com estrutura local do OpenMM."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("prepare_pdb", Path(__file__).resolve().parents[1]/"scripts"/"prepare_pdb.py")
prep = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prep)
prep.dependencies()
np, app, unit, mm = prep.np, prep.app, prep.unit, prep.mm


def protein_fixture(path, metadata=True, missing_residue=False, missing_atom=False, chain_id="A", cif=False):
    source = Path(app.__file__).parent / "data" / "test.pdb"
    pdb = app.PDBFile(str(source))
    sequence = [r.name for r in pdb.topology.residues() if r.name in prep.AA]
    mod = app.Modeller(pdb.topology, pdb.positions)
    remove = [a for a in mod.topology.atoms() if a.residue.name not in prep.AA or a.element.symbol == "H"
              or (missing_residue and a.residue.id == "18")
              or (missing_atom and a.residue.id == "7" and a.name == "NZ")]
    mod.delete(remove)
    list(mod.topology.chains())[0].id = chain_id
    stream = io.StringIO()
    (app.PDBxFile if cif else app.PDBFile).writeFile(mod.topology, mod.positions, stream, keepIds=True)
    text = stream.getvalue()
    if metadata and not cif:
        seqres = ""
        for i in range(0, len(sequence), 13):
            seqres += f"SEQRES {i//13+1:3d} {chain_id} {len(sequence):4d}  {' '.join(sequence[i:i+13])}\n"
        text = seqres + text
    if metadata and cif:
        text += "\nloop_\n_entity_poly_seq.entity_id\n_entity_poly_seq.num\n_entity_poly_seq.mon_id\n_entity_poly_seq.hetero\n"
        text += "".join(f"1 {i+1} {name} n\n" for i, name in enumerate(sequence))
        text += f"#\nloop_\n_struct_asym.id\n_struct_asym.entity_id\n{chain_id} 1\n#\n"
    path.write_text(text, encoding="utf-8")
    return sequence


def invoke(argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = prep.main(argv)
    return code, json.loads(stdout.getvalue() if code == 0 else stderr.getvalue())


class NumericTests(unittest.TestCase):
    def test_kabsch_rigid_transform(self):
        ref = np.array([[0,0,0], [1,0,0], [0,2,0], [0,0,3]], dtype=float)
        rot = np.array([[0,-1,0], [1,0,0], [0,0,1]])
        self.assertLess(prep.kabsch_rmsd(ref, ref@rot+[3,4,5])[0], 1e-10)

    def test_kabsch_reflection(self):
        ref = np.array([[0,0,0], [1,0,0], [0,2,0], [0,0,3]], dtype=float)
        self.assertGreater(prep.kabsch_rmsd(ref, ref*[-1,1,1])[0], .1)

    def test_kabsch_small_and_empty(self):
        self.assertIsNone(prep.kabsch_rmsd([], [])[0])
        for ref in ([[1,2,3]], [[0,0,0],[1,0,0]]):
            self.assertLess(prep.kabsch_rmsd(ref, np.array(ref)+[3,4,5])[0], 1e-10)

    def test_kabsch_invalid(self):
        for ref, mob in (([[0,0,0]], [[0,0,0],[1,0,0]]), ([[float('nan'),0,0]], [[0,0,0]])):
            with self.assertRaises(prep.PrepError): prep.kabsch_rmsd(ref, mob)

    def pair(self, mode, distance=1.):
        top = app.Topology(); ch = top.addChain('A'); r1 = top.addResidue('CYS' if mode=='sg' else 'ALA', ch, '1')
        r2 = r1 if mode=='same' else top.addResidue('CYS' if mode=='sg' else 'ALA',
            ch if mode in ('adjacent','gap') else top.addChain('B'), '100' if mode=='gap' else '2')
        a = top.addAtom('SG' if mode=='sg' else 'CB', app.element.sulfur if mode=='sg' else app.element.carbon, r1)
        b = top.addAtom('SG' if mode=='sg' else 'CG', app.element.sulfur if mode=='sg' else app.element.carbon, r2)
        if mode=='bonded': top.addBond(a,b)
        pos = [mm.Vec3(0,0,0), mm.Vec3(distance,0,0)] * unit.angstrom
        return top,pos

    def test_clashes_previously_ignored(self):
        for mode in ('same','adjacent','gap','sg','other'):
            with self.subTest(mode=mode):
                self.assertEqual(prep.detect_steric_clashes(*self.pair(mode))['severe_clashes_count'], 1)

    def test_bonded_and_graph_exclusions(self):
        self.assertEqual(prep.detect_steric_clashes(*self.pair('bonded'))['severe_clashes_count'], 0)
        top,pos = self.pair('same')
        a,b = list(top.atoms())
        bridge = top.addAtom('C',app.element.carbon,a.residue)
        top.addBond(a,bridge); top.addBond(bridge,b)
        pos = [mm.Vec3(0,0,0),mm.Vec3(1,0,0),mm.Vec3(0,1,0)]*unit.angstrom
        self.assertEqual(prep.detect_steric_clashes(top,pos)['severe_clashes_count'],0)

    def test_min_distance_without_clash(self):
        self.assertEqual(prep.detect_steric_clashes(*self.pair('other',3.))['min_nonbonded_distance_angstrom'],3.)

    def test_network_block(self):
        with prep.offline(), self.assertRaises(prep.PrepError):
            socket.create_connection(('example.invalid',443))

    def test_missing_dependency_error(self):
        import builtins
        original = builtins.__import__
        def controlled(name, *args, **kwargs):
            if name == 'pdbfixer': raise ImportError('simulated missing dependency')
            return original(name,*args,**kwargs)
        with patch('builtins.__import__',controlled), self.assertRaises(prep.PrepError) as caught:
            prep.dependencies()
        self.assertEqual(caught.exception.kind,'missing_dependency')


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='pdb-prep-tests-')
        cls.root = Path(cls.temp.name)
        cls.source = cls.root/'complete.pdb'
        protein_fixture(cls.source)
        cls.repaired = cls.root/'repaired.pdb'
        cls.repair_code, cls.repair_result = invoke(['repair','--input',str(cls.source), '--output',str(cls.repaired),
                                                    '--chains','A','--platform','Reference'])

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_01_repair_real_protein(self):
        self.assertEqual(self.repair_code,0,self.repair_result)
        self.assertEqual(self.repair_result['sequence_coverage'][0]['status'],'matched')
        self.assertEqual(self.repair_result['initial_energy']['status'],'ok',self.repair_result)
        self.assertTrue(self.repaired.is_file())
        self.assertTrue(Path(str(self.repaired)+'.prep.json').is_file())

    def test_02_inspect(self):
        code,r = invoke(['inspect','--input',str(self.source)])
        self.assertEqual(code,0,r)
        self.assertEqual(r['sequence_groups'][0]['residue_count'],35)
        self.assertIsNone(r['suggested_nonredundant_chains'])

    def test_03_minimize_restrained(self):
        self.assertEqual(self.repair_code,0,self.repair_result)
        out = self.root/'minimized.cif'
        code,r = invoke(['minimize','--input',str(self.repaired),'--output',str(out),
                         '--restrain-backbone','--max-steps','100','--platform','Reference',
                         '--json-out',str(self.root/'minimized.json'),'--report',str(self.root/'report.md')])
        self.assertEqual(code,0,r)
        self.assertTrue(np.isfinite(r['after']['potential_energy_kj_mol']))
        self.assertGreater(r['backbone_restraint']['restrained_atoms'],0)
        self.assertEqual(r['experimental_rmsd_audit']['ca_atoms_compared'],35)
        self.assertLess(r['after']['potential_energy_kj_mol'],r['before']['potential_energy_kj_mol'])
        self.assertTrue((self.root/'report.md').is_file())
        self.assertEqual(json.loads((self.root/'minimized.json').read_text())['output_sha256'],prep.sha256(out))

    def test_04_minimize_free(self):
        code,r=invoke(['minimize','--input',str(self.repaired),'--output',str(self.root/'free.pdb'),
                       '--max-steps','20','--platform','Reference'])
        self.assertEqual(code,0,r)
        self.assertFalse(r['backbone_restraint']['enabled'])
        self.assertEqual(r['backbone_restraint']['restrained_atoms'],0)

    def test_05_missing_residue_and_heavy_atom(self):
        src=self.root/'gap.pdb'; protein_fixture(src,missing_residue=True,missing_atom=True)
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'gap-fixed.pdb'),
                       '--chains','A','--platform','Reference'])
        self.assertEqual(code,0,r)
        self.assertEqual(r['repairs']['max_rebuilt_loop_length'],1)
        self.assertGreaterEqual(r['repairs']['predicted_missing_heavy_atoms'],1)
        self.assertIn('rebuilt_residues_require_model_review',r['review_reasons'])
        self.assertFalse(r['quality_gate_passed'])

    def test_06_no_metadata_requires_explicit_option(self):
        src=self.root/'no-seq.pdb'; protein_fixture(src,metadata=False)
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'no-seq-out.pdb'),'--chains','A'])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'sequence_metadata_required')
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'no-seq-out.pdb'),
                       '--chains','A','--allow-missing-sequence','--no-hydrogens','--platform','Reference'])
        self.assertEqual(code,0,r)
        self.assertFalse(r['quality_gate_passed']); self.assertFalse(r['eligible_for_minimization'])
        self.assertIn('sequence_coverage_unverified',r['review_reasons'])

    def test_07_partial_invalid_chain_rejected(self):
        code,r=invoke(['repair','--input',str(self.source),'--output',str(self.root/'invalid-chain.pdb'),'--chains','A,Z'])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'invalid_chains')

    def test_08_output_preservation(self):
        digest=prep.sha256(self.source)
        code,r=invoke(['repair','--input',str(self.source),'--output',str(self.source),'--chains','A'])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'path_conflict')
        self.assertEqual(digest,prep.sha256(self.source))
        code,r=invoke(['repair','--input',str(self.source),'--output',str(self.repaired),'--chains','A'])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'output_exists')

    def test_09_long_chain_mmcif_preserved(self):
        src=self.root/'long.cif'; protein_fixture(src,chain_id='LONG',cif=True)
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'long-out.cif'),'--chains','LONG',
                       '--no-hydrogens','--platform','Reference'])
        self.assertEqual(code,0,r); self.assertEqual(r['structure_audit']['protein_chains'],['LONG'])
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'long-out.pdb'),'--chains','LONG',
                       '--no-hydrogens','--platform','Reference'])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'pdb_identifier_limit')

    def test_10_invalid_arguments(self):
        for flag,value in (('--max-steps','0'),('--max-steps','-1'),('--restraint-k','nan'),('--tolerance','0')):
            code,r=invoke(['minimize','--input',str(self.repaired),'--output',str(self.root/'invalid.pdb'),flag,value])
            self.assertEqual(code,1); self.assertEqual(r['error_type'],'invalid_arguments')

    def test_11_provenance_tampering(self):
        prov=self.root/'wrong.json'; data=json.loads(Path(str(self.repaired)+'.prep.json').read_text())
        data['prepared_sha256']='bad'; prov.write_text(json.dumps(data))
        code,r=invoke(['minimize','--input',str(self.repaired),'--output',str(self.root/'wrong.pdb'),
                       '--provenance',str(prov)])
        self.assertEqual(code,1); self.assertEqual(r['error_type'],'provenance_mismatch')

    def test_12_water_energy_rejected(self):
        top=app.Topology(); ch=top.addChain('W'); res=top.addResidue('HOH',ch,'1')
        o=top.addAtom('O',app.element.oxygen,res); a=top.addAtom('H1',app.element.hydrogen,res); b=top.addAtom('H2',app.element.hydrogen,res)
        top.addBond(o,a); top.addBond(o,b)
        args=prep.argument_parser().parse_args(['minimize','--input','x.pdb','--output','y.pdb'])
        with self.assertRaises(prep.PrepError) as caught:
            prep.build_simulation(top,[mm.Vec3(0,0,0)]*3*unit.angstrom,args)
        self.assertEqual(caught.exception.kind,'unsupported_energy_system')

    def test_13_offline_unknown_template(self):
        fixer=prep.local_fixer(self.source,'Reference')
        with prep.offline(), self.assertRaises(prep.PrepError) as caught:
            fixer._downloadCCDDefinition('UNSUPPORTED')
        self.assertEqual(caught.exception.kind,'unsupported_residue')

    def test_14_multiple_chains_and_identical_sequences(self):
        pdb=app.PDBFile(str(self.source)); second=app.PDBFile(str(self.source))
        list(second.topology.chains())[0].id='B'
        mod=app.Modeller(pdb.topology,pdb.positions)
        shifted=np.asarray(second.positions.value_in_unit(unit.nanometer))+[8,0,0]
        mod.add(second.topology,shifted*unit.nanometer)
        stream=io.StringIO(); app.PDBFile.writeFile(mod.topology,mod.positions,stream,keepIds=True)
        seq=''.join(line+'\n' for line in self.source.read_text().splitlines() if line.startswith('SEQRES'))
        src=self.root/'dimer.pdb'; src.write_text(seq+seq.replace(' A ',' B ')+stream.getvalue())
        code,r=invoke(['inspect','--input',str(src)])
        self.assertEqual(code,0,r); self.assertEqual(len(r['sequence_groups']),1)
        self.assertEqual(len(r['sequence_groups'][0]['members']),2)
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'dimer-fixed.pdb'),
                       '--chains','A,B','--platform','Reference'])
        self.assertEqual(code,0,r); self.assertEqual(r['initial_energy']['status'],'ok',r)
        self.assertEqual(r['structure_audit']['protein_chains'],['A','B'])

    def test_15_isolated_cystine_not_falsely_approved(self):
        import pdbfixer
        template=app.PDBFile(str(Path(pdbfixer.__file__).parent/'templates'/'CYS.pdb'))
        list(template.topology.chains())[0].id='A'
        sg=next(a.index for a in template.topology.atoms() if a.name=='SG')
        pos=np.asarray(template.positions.value_in_unit(unit.angstrom)); pos-=pos[sg]
        first=app.Modeller(template.topology,pos*unit.angstrom)
        second=app.PDBFile(str(Path(pdbfixer.__file__).parent/'templates'/'CYS.pdb'))
        list(second.topology.chains())[0].id='B'
        pos2=pos@np.diag([-1,-1,1])+[2.03,0,0]
        first.add(second.topology,pos2*unit.angstrom)
        sulfurs=[a for a in first.topology.atoms() if a.name=='SG']
        first.topology.addBond(*sulfurs)
        stream=io.StringIO(); app.PDBFile.writeFile(first.topology,first.positions,stream,keepIds=True)
        src=self.root/'disulfide.pdb'
        src.write_text('SEQRES   1 A    1  CYS\nSEQRES   1 B    1  CYS\n'+stream.getvalue())
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'disulfide-fixed.pdb'),
                       '--chains','A,B','--platform','Reference'])
        self.assertEqual(code,0,r)
        # Um único resíduo com dois terminais não tem template nesta configuração.
        self.assertEqual(r['initial_energy']['status'],'unavailable',r)
        self.assertFalse(r['quality_gate_passed'])
        saved=app.PDBFile(str(self.root/'disulfide-fixed.pdb'))
        self.assertEqual(sum(a.name==b.name=='SG' for a,b in saved.topology.bonds()),1)

    def test_16_keep_water_separate_from_implicit_energy(self):
        pdb=app.PDBFile(str(self.source)); mod=app.Modeller(pdb.topology,pdb.positions)
        top=app.Topology(); ch=top.addChain('A'); r=top.addResidue('HOH',ch,'99'); top.addAtom('O',app.element.oxygen,r)
        mod.add(top,[mm.Vec3(50,50,50)]*unit.nanometer)
        stream=io.StringIO(); app.PDBFile.writeFile(mod.topology,mod.positions,stream,keepIds=True)
        seq=''.join(line+'\n' for line in self.source.read_text().splitlines() if line.startswith('SEQRES'))
        src=self.root/'water.pdb'; src.write_text(seq+stream.getvalue())
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'water-fixed.pdb'),
                       '--chains','A','--keep-water','--platform','Reference'])
        self.assertEqual(code,0,r); self.assertEqual(r['structure_audit']['water_residues'],1)
        self.assertFalse(r['eligible_for_minimization']); self.assertFalse(r['quality_gate_passed'])
        self.assertEqual(r['initial_energy']['status'],'unavailable')

    def test_17_nonstandard_sequence_normalization(self):
        src=self.root/'mse.pdb'
        text=self.source.read_text().replace('MET','MSE')
        lines=[]
        for line in text.splitlines():
            if line.startswith('ATOM') and line[17:20]=='MSE' and line[12:16].strip()=='SD':
                line=line[:12]+' SE '+line[16:76]+'SE'+line[78:]
            lines.append(line)
        src.write_text('\n'.join(lines)+'\n')
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'mse-fixed.pdb'),
                       '--chains','A','--no-hydrogens','--platform','Reference'])
        self.assertEqual(code,0,r)
        self.assertEqual(r['sequence_coverage'][0]['status'],'matched')
        self.assertTrue(any(x['original']=='MSE' and x['replacement']=='MET' for x in r['repairs']['replaced_nonstandard']))

    def test_18_pure_energy_excludes_restraint(self):
        pdb=app.PDBFile(str(self.repaired))
        args=prep.argument_parser().parse_args(['minimize','--input','x.pdb','--output','y.pdb','--restrain-backbone','--platform','Reference'])
        sim,count=prep.build_simulation(pdb.topology,pdb.positions,args)
        base=prep.potential_energy(sim)
        moved=np.asarray(pdb.positions.value_in_unit(unit.nanometer))+[.1,0,0]
        sim.context.setPositions(moved*unit.nanometer); sim.context.setParameter('k',1000.)
        restrained=prep.potential_energy(sim)
        sim.context.setParameter('k',0.); pure=prep.potential_energy(sim)
        self.assertAlmostEqual(pure,base,places=5)
        self.assertAlmostEqual(restrained-pure,.5*1000*.1**2*count,places=5)

    def test_19_internal_disulfide_parameterization(self):
        with prep.offline():
            fixer=prep.local_fixer(self.source,'Reference')
            fixer.applyMutations(['SER-2-CYS'],'A')
            fixer.missingResidues={}; fixer.findMissingAtoms(); fixer.addMissingAtoms(seed=2026)
        mod=app.Modeller(fixer.topology,fixer.positions)
        mod.delete([r for r in mod.topology.residues() if int(r.id)>3])
        sg=next(a.index for a in mod.topology.atoms() if a.name=='SG')
        pos=np.asarray(mod.positions.value_in_unit(unit.angstrom)); pos-=pos[sg]
        left=app.Modeller(mod.topology,pos*unit.angstrom)
        stream=io.StringIO(); app.PDBFile.writeFile(mod.topology,pos*unit.angstrom,stream,keepIds=True)
        right=app.PDBFile(io.StringIO(stream.getvalue()))
        list(right.topology.chains())[0].id='B'
        left.add(right.topology,(pos@np.diag([-1,-1,1])+[2.03,0,0])*unit.angstrom)
        left.topology.addBond(*[a for a in left.topology.atoms() if a.name=='SG'])
        stream=io.StringIO(); app.PDBFile.writeFile(left.topology,left.positions,stream,keepIds=True)
        src=self.root/'internal-ss.pdb'
        src.write_text('SEQRES   1 A    3  LEU CYS ASP\nSEQRES   1 B    3  LEU CYS ASP\n'+stream.getvalue())
        code,r=invoke(['repair','--input',str(src),'--output',str(self.root/'internal-ss-fixed.cif'),
                       '--chains','A,B','--platform','Reference'])
        self.assertEqual(code,0,r); self.assertEqual(r['initial_energy']['status'],'ok',r)
        saved=app.PDBxFile(str(self.root/'internal-ss-fixed.cif'))
        self.assertEqual(sum(a.name==b.name=='SG' for a,b in saved.topology.bonds()),1)


if __name__=='__main__':
    unittest.main(verbosity=2)
