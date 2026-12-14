"""Testes independentes dos novos controles de qualidade."""
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from test_prepare_pdb import app, prep, invoke, protein_fixture, np, unit

q=prep.qc

def synthetic(points,names=None,bonds=()):
    t=app.Topology()
    c=t.addChain('A')
    atoms=[]
    for i in range(len(points)):
        name=names[i] if names else 'CA'
        r=t.addResidue('CYS' if name=='SG' else 'ALA',c,str(i+1))
        atoms.append(t.addAtom(name,app.element.sulfur if name=='SG' else app.element.carbon,r))
    for i,j in bonds: t.addBond(atoms[i],atoms[j])
    return SimpleNamespace(topology=t,positions=np.array(points,dtype=float)*unit.angstrom)

class StructureChecks(unittest.TestCase):
    def test_close_unbonded_sulfurs_are_reviewed(self):
        obj=synthetic([[0,0,0],[1.556,0,0]],['SG','SG'])
        result=q.connectivity(obj,{})
        self.assertFalse(result['current'])
        self.assertEqual(len(result['short_sulfur_pairs']),1)
        self.assertTrue(q.suspicious(result))

    def test_preserve_occupancy_and_b_factor(self):
        import gemmi
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/'original.pdb'
            protein_fixture(src)
            lines=src.read_text().splitlines(keepends=True)
            i=next(i for i,l in enumerate(lines) if l.startswith('ATOM'))
            lines[i]=lines[i][:54]+'  0.82 47.63'+lines[i][66:]
            src.write_text(''.join(lines))
            original=prep.read_structure(src)
            text,_,fields=prep.serialize_structure(original.topology,original.positions,'x.cif',src)
            st=gemmi.make_structure_from_block(gemmi.cif.read_string(text).sole_block())
            self.assertAlmostEqual(st[0][0][0][0].occ,.82,places=4)
            self.assertAlmostEqual(st[0][0][0][0].b_iso,47.63,places=4)
            self.assertEqual(fields['zero_occupancy_output'],0)

    def test_propka_terminal_group_not_sidechain(self):
        import propka.run
        model=SimpleNamespace(conformations={'AVR':SimpleNamespace(get_titratable_groups=lambda:[
            SimpleNamespace(label='C-  627 A',atom=SimpleNamespace(chain_id='A',res_num=627),type='COO',pka_value=3.5)])})
        obj=synthetic([[0,0,0]],['SG'])
        next(obj.topology.residues()).id='627'
        with patch.object(propka.run,'single',return_value=model):
            result=q.protonation(obj,7.4)
        self.assertTrue(result['sites'][0]['terminal'])
        self.assertIsNone(result['sites'][0]['observed_protonated'])
        self.assertEqual(result['compared'],0)

    def test_minimization_stops_before_energy_on_bad_ss(self):
        obj=synthetic([[0,0,0],[1.556,0,0]],['SG','SG'],[(0,1)])
        with tempfile.TemporaryDirectory() as folder:
            args=prep.argument_parser().parse_args(['minimize','--input',str(Path(folder)/'in.cif'),
                                                    '--output',str(Path(folder)/'out.cif')])
            with patch.object(prep,'read_structure',return_value=obj), patch.object(prep,'build_simulation') as sim:
                with self.assertRaises(prep.PrepError) as caught:
                    prep.minimize_structure(args)
                self.assertEqual(caught.exception.kind,'disulfide_review')
                sim.assert_not_called()

    def test_added_short_disulfide_blocks_recommendation(self):
        x=synthetic([[0,0,0],[1.556,0,0]],['SG','SG'],[(0,1)])
        ss=q.connectivity(x,{})
        self.assertEqual(ss['added'],ss['atypical_length'])
        self.assertTrue(q.suspicious(ss))
        info={'eligible_for_minimization':True,'recommend_minimization':True}
        q.attach(info,{'disulfides':ss,'review_reasons':['disulfide_review']})
        self.assertFalse(info['quality_gate_passed'] or info['eligible_for_minimization'] or info['recommend_minimization'])

    def test_lost_and_preserved_disulfide(self):
        a=synthetic([[0,0,0],[2.03,0,0]],['SG','SG'],[(0,1)])
        b=synthetic([[0,0,0],[2.03,0,0]],['SG','SG'])
        self.assertFalse(q.suspicious(q.connectivity(a,q.disulfides(a))))
        self.assertTrue(q.suspicious(q.connectivity(b,q.disulfides(a))))

    def test_clash_beyond_fixed_cutoff(self):
        x=synthetic([[0,0,0],[2.8,0,0]])
        self.assertEqual(q.overlaps(x)['overlaps'],1)
        self.assertEqual(prep.detect_steric_clashes(x.topology,x.positions)['moderate_clashes_count'],0)

    def test_exclude_covalent_neighborhood(self):
        x=synthetic([[0,0,0],[1,0,0],[2,0,0],[2.9,0,0]],bonds=[(0,1),(1,2),(2,3)])
        self.assertEqual(q.overlaps(x)['overlaps'],0)

    def test_reference_lost_atom(self):
        a={('A','1','','ALA','CA'):[0,0,0],('A','1','','ALA','CB'):[0,1,0]}
        self.assertEqual(prep.rmsd_maps(a,{list(a)[0]:[0,0,0]})['unmatched_reference_atoms'],1)

    def test_global_frame_detects_chain_translation(self):
        a={(ch,str(i),'','ALA','CA'):[i,i*i,j*4] for i in range(3) for j,ch in enumerate('AC')}
        b={k:[x,y,z+int(k[0]=='C')*2] for k,(x,y,z) in a.items()}
        r=prep.rmsd_maps(a,b)
        self.assertLess(r['per_chain_ca_rmsd_angstrom']['C'],1e-7)
        self.assertGreater(r['per_chain_ca_rmsd_global_fit_angstrom']['C'],.9)

    def test_torsion_sign(self):
        v=np.array([[0.,1.,0.],[0.,0.,0.],[1.,0.,0.],[1.,0.,1.]])
        self.assertAlmostEqual(q.torsion(*v),90.)
        v[-1,-1]=-1
        self.assertAlmostEqual(q.torsion(*v),-90.)

    def test_inverted_chirality(self):
        t=app.Topology()
        r=t.addResidue('ALA',t.addChain('A'),'1')
        for name in ['N','CA','C','O','CB']:
            t.addAtom(name,app.element.carbon,r)
        m=SimpleNamespace(topology=t,positions=np.array([[1.46,0.,0.],[0,0,0],[0,1.52,0],[0,2.76,0],[0,0,-1.5]])*unit.angstrom)
        self.assertEqual(q.geometry(m,prep.AA)['flag_counts']['inverted_or_flat_CA'],1)

    def test_unavailable_is_not_approved(self):
        x=synthetic([[0,0,0],[4,0,0]])
        with patch.object(q,'geometry',side_effect=ImportError('no reference')):
            report=q.evaluate(x,{},None,prep.AA)
        self.assertIn('geometry_unavailable',report['review_reasons'])
        self.assertIn('protonation_unavailable',report['review_reasons'])

    def test_read_only_audit_real_protein(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            src=root/'example.pdb'
            protein_fixture(src)
            dest=root/'output.cif'
            code,r=invoke(['repair','--chains','A','--input',str(src),'--output',str(dest),'--platform','Reference'])
            self.assertEqual(code,0,r)
            self.assertEqual(r['structural_qc']['protonation']['status'],'ok')
            self.assertGreater(r['structural_qc']['protonation']['compared'],0)
            digest=prep.sha256(dest)
            code,r=invoke(['audit','--input',str(dest),'--original',str(src),'--ph','7.4'])
            self.assertEqual(code,0,r)
            self.assertEqual(prep.sha256(dest),digest)
            self.assertEqual(r['structural_qc']['geometry']['assessed']['ramachandran'],33)
            self.assertIn('A:HIS27',r['structural_qc']['protonation']['histidines'])
            self.assertEqual(r['structural_qc']['disulfides']['added'],[])
