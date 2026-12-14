"""Auditoria offline de proteínas. Os limites são de triagem, não de certificação."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout, redirect_stderr
import io
import math
import importlib.metadata
import numpy as np
from openmm import app, unit

RADII = {"C": 1.70, "O": 1.52, "N": 1.55, "S": 1.80, "P": 1.80, "Se": 1.90}
CHI = {"ARG": ("CG","CD"), "ASN": ("CG","OD1"), "ASP": ("CG","OD1"),
       "GLN": ("CG","CD"), "GLU": ("CG","CD"), "HIS": ("CG","ND1"),
       "ILE": ("CG1","CD1"), "LEU": ("CG","CD1"), "LYS": ("CG","CD"),
       "MET": ("CG","SD"), "PHE": ("CG","CD1"), "TRP": ("CG","CD1"),
       "TYR": ("CG","CD1")}

def rid(r):
    return f"{r.chain.id}:{r.name}{r.id}{r.insertionCode.strip()}"

def aid(a):
    return rid(a.residue)+"."+a.name

def xyz(obj):
    return np.asarray(obj.positions.value_in_unit(unit.angstrom), dtype=float)

def disulfides(obj, chains=None):
    coords=xyz(obj)
    return {"--".join(sorted((aid(a),aid(b)))):float(np.linalg.norm(coords[a.index]-coords[b.index]))
            for a,b in obj.topology.bonds() if a.name==b.name=="SG" and
            (chains is None or (a.residue.chain.id in chains and b.residue.chain.id in chains))}

def short_sulfur_pairs(obj):
    """Examina inclusive pares que o leitor ainda não classificou como ligados."""
    sulfur=[a for a in obj.topology.atoms() if a.residue.name=="CYS" and a.name=="SG"]
    coords=xyz(obj)
    result={}
    for i,a in enumerate(sulfur):
        for b in sulfur[i+1:]:
            distance=float(np.linalg.norm(coords[a.index]-coords[b.index]))
            if distance<1.8:
                result["--".join(sorted((aid(a),aid(b))))]=distance
    return result

def input_metadata(path):
    """Compara apenas átomos com ID e conformação inequívocos."""
    import gemmi
    from pathlib import Path
    path=Path(path)
    if path.suffix.lower()==".pdb":
        st=gemmi.read_pdb(str(path))
    else:
        st=gemmi.make_structure_from_block(gemmi.cif.read_file(str(path)).sole_block())
    values={}
    ambiguous=set()
    zero=0
    for chain in st[0]:
        for r in chain:
            for a in r:
                k=(chain.name,str(r.seqid.num),r.seqid.icode.strip(),r.name,a.name)
                if k in values or a.altloc not in ("","\x00"," "):
                    ambiguous.add(k)
                if a.occ==0: zero+=1
                values[k]=(float(a.occ),float(a.b_iso))
    cis=sorted({x.partner_n.chain_name+":"+x.partner_n.res_id.name+str(x.partner_n.res_id.seqid)
                for x in st.cispeps})
    return {k:v for k,v in values.items() if k not in ambiguous}, {
        "zero_occupancy_atoms":zero,"ambiguous_atom_keys":len(ambiguous),"annotated_cis":cis}

def restore_fields(text,topology,source,cif):
    """O escritor mmCIF do OpenMM 8.6 coloca 0.0 em occupancy e B_iso_or_equiv."""
    import gemmi
    from io import StringIO
    source_values,details=input_metadata(source)
    atoms=list(topology.atoms())
    values=[]
    matched=0
    for atom in atoms:
        r=atom.residue
        key=(r.chain.id,r.id,r.insertionCode.strip(),r.name,atom.name)
        v=source_values.get(key)
        if v is not None:
            matched+=1
        else:
            v=(1.,0.)
        if not all(math.isfinite(x) for x in v): raise ValueError("Ocupação ou fator B inválido.")
        values.append(v)
    if cif:
        doc=gemmi.cif.read_string(text)
        table=doc.sole_block().find("_atom_site.",["occupancy","B_iso_or_equiv"])
        if len(table)!=len(atoms): raise ValueError("Contagem inesperada na tabela atom_site.")
        for row,(occ,b) in zip(table,values):
            row[0]=f"{occ:.4f}"
            row[1]=f"{b:.4f}"
        text=doc.as_string()
    else:
        result=StringIO()
        it=iter(values)
        for line in text.splitlines(keepends=True):
            if line.startswith(("ATOM  ","HETATM")):
                occ,b=next(it)
                fields=f"{occ:6.2f}{b:6.2f}"
                if len(fields)!=12: raise ValueError("Metadados fora dos limites do PDB. Use mmCIF.")
                line=line[:54]+fields+line[66:]
            result.write(line)
        text=result.getvalue()
    return text,{**details,"matched_input_atoms":matched,"model_defaults":len(values)-matched,
                 "zero_occupancy_output":sum(v[0]==0 for v in values)}

def connectivity(obj, original_ss):
    current=disulfides(obj)
    known=original_ss is not None
    return {"original":original_ss,"current":current,"short_sulfur_pairs":short_sulfur_pairs(obj),
            "added":sorted(set(current)-set(original_ss)) if known else None,
            "lost":sorted(set(original_ss)-set(current)) if known else None,
            "atypical_length":[k for k,v in current.items() if not 1.8 <= v <= 2.3]}

def suspicious(ss):
    return bool(ss["added"] or ss["lost"] or ss["atypical_length"] or ss.get("short_sulfur_pairs"))

def overlaps(obj):
    from scipy.spatial import cKDTree
    atoms=list(obj.topology.atoms())
    heavy=[a for a in atoms if a.element and a.element.symbol!="H"]
    chosen=[a for a in heavy if a.element.symbol in RADII]
    graph=defaultdict(set)
    for a,b in obj.topology.bonds():
        graph[a.index].add(b.index)
        graph[b.index].add(a.index)
    pos=xyz(obj)[[a.index for a in chosen]]
    tree=cKDTree(pos)
    count=0
    worst=[]
    for i,a in enumerate(chosen):
        near={a.index}
        for _ in range(3):
            near=near.union(*(graph[x] for x in near))
        for j in tree.query_ball_point(pos[i],2*max(RADII.values())):
            b=chosen[j]
            if j<=i or b.index in near: continue
            distance=float(np.linalg.norm(pos[i]-pos[j]))
            overlap=RADII[a.element.symbol]+RADII[b.element.symbol]-distance
            if overlap>=0.4:
                count+=1
                worst.append(dict(pair=[aid(a),aid(b)],distance_A=distance,overlap_A=overlap))
        if len(worst)>30: worst=sorted(worst,key=lambda x:-x["overlap_A"])[:15]
    return dict(heavy_atoms=len(chosen),unassessed_heavy_atoms=len(heavy)-len(chosen),
                excluded_bond_steps=3,threshold_A=0.4,overlaps=count,
                worst=sorted(worst,key=lambda x:-x["overlap_A"])[:15],
                note="Triagem por raios elementares sem correção para ligações de hidrogênio. Não é clashscore.")

def torsion(a,b,c,d):
    axis=c-b
    if np.linalg.norm(axis)<1e-9: raise ValueError("Eixo degenerado")
    axis=axis/np.linalg.norm(axis)
    u=a-b-np.dot(a-b,axis)*axis
    v=d-c-np.dot(d-c,axis)*axis
    if min(np.linalg.norm(u),np.linalg.norm(v))<1e-9: raise ValueError("Diedro indefinido")
    return math.degrees(math.atan2(np.dot(np.cross(axis,u),v),np.dot(u,v)))

def geometry(obj, aa):
    from MDAnalysis.analysis.data.filenames import Rama_ref, Janin_ref
    rama,janin=np.load(Rama_ref,allow_pickle=False),np.load(Janin_ref,allow_pickle=False)
    assert rama.shape==(90,90) and janin.shape==(60,60)
    xyz0=xyz(obj)
    errors=[]
    def flag(residue,issue,**kw):
        errors.append(dict(residue=rid(residue),issue=issue,**kw))
    def density(grid,x,y,offset,step):
        # Mesmo eixo e níveis do gráfico MDAnalysis. Aproximação pelo ponto de grade mais próximo.
        return float(grid[int(np.floor((y+offset)/step+.5))%len(grid),
                          int(np.floor((x+offset)/step+.5))%len(grid)])
    totals=Counter()
    bonded={frozenset((a.index,b.index)) for a,b in obj.topology.bonds()}
    for chain in obj.topology.chains():
        rs=[r for r in chain.residues() if r.name in aa]
        maps=[{a.name:a.index for a in r.atoms()} for r in rs]
        positions=[{k:xyz0[j] for k,j in m.items()} for m in maps]
        linked=[False]*len(rs)
        for i,r in enumerate(rs):
            m,p=maps[i],positions[i]
            if not {"N","CA","C","O"}.issubset(m):
                flag(r,"incomplete_backbone")
            for a,b,lo,hi in (("N","CA",1.30,1.60),("CA","C",1.36,1.69),("C","O",1.10,1.36)):
                if a in p and b in p:
                    length=float(np.linalg.norm(p[a]-p[b]))
                    totals["backbone_bonds"]+=1
                    if not lo<=length<=hi: flag(r,"backbone_length",bond=a+"-"+b,distance_A=length)
            if r.name!="GLY" and {"CA","N","C","CB"}.issubset(p):
                vol=float(np.linalg.det([p[k]-p["CA"] for k in ("N","C","CB")]))
                totals["chirality"]+=1
                if vol<=0.1: flag(r,"inverted_or_flat_CA",signed_volume_A3=vol)
            elif r.name!="GLY":
                flag(r,"chirality_unavailable")
            if i and "C" in maps[i-1] and "N" in m:
                prev=positions[i-1]
                distance=float(np.linalg.norm(prev["C"]-p["N"]))
                linked[i]=frozenset((maps[i-1]["C"],m["N"])) in bonded and 1.15<=distance<=1.55
                totals["peptide_links"]+=1
                if not linked[i]: flag(r,"peptide_link",distance_A=distance)
                elif "CA" in prev and "CA" in p:
                    omega=torsion(prev["CA"],prev["C"],p["N"],p["CA"])
                    totals["omega"]+=1
                    if abs(omega)<150: flag(r,"cis_or_twisted_peptide",omega_deg=omega)
            if r.name in CHI:
                third,fourth=CHI[r.name]
                if not {"N","CA","CB",third,fourth}.issubset(p):
                    flag(r,"chi_incomplete")
                else:
                    x=torsion(p["N"],p["CA"],p["CB"],p[third])%360
                    y=torsion(p["CA"],p["CB"],p[third],p[fourth])%360
                    score=density(janin,x,y,0,6)
                    totals["janin"]+=1
                    if score<1: flag(r,"janin_sparse_bin",chi1_deg=x,chi2_deg=y)
        for i in range(1,len(rs)-1):
            p=positions[i]
            if not linked[i] or not linked[i+1] or not {"N","CA","C"}.issubset(p): continue
            phi=torsion(positions[i-1]["C"],p["N"],p["CA"],p["C"])
            psi=torsion(p["N"],p["CA"],p["C"],positions[i+1]["N"])
            score=density(rama,phi,psi,180,4)
            totals["ramachandran"]+=1
            if score<1: flag(rs[i],"rama_sparse_bin",phi_deg=phi,psi_deg=psi)
    return {"assessed":dict(totals),"flag_counts":dict(Counter(x["issue"] for x in errors)),
            "flags":errors,"reference":"MDAnalysis Rama_ref / Janin_ref, nearest periodic bin; pooled populations"}

def protonation(obj, ph):
    """Compara previsão de pKa com os hidrogênios efetivos, sem mudar a estrutura."""
    import propka.run
    residues=list(obj.topology.residues())
    ids=[(r.chain.id,r.id) for r in residues]
    if len(set(ids))!=len(ids) or any(len(c)!=1 or not c.strip() or not n.isdigit() or int(n)>9999 for c,n in ids) or any(r.insertionCode.strip() for r in residues):
        raise ValueError("Mapeamento PDB de identificadores não inequívoco para PROPKA.")
    stream=io.StringIO()
    app.PDBFile.writeFile(obj.topology,obj.positions,stream,keepIds=True)
    stream.seek(0)
    reread=app.PDBFile(io.StringIO(stream.getvalue()))
    if [(r.chain.id,r.id,r.name) for r in reread.topology.residues()]!=[(r.chain.id,r.id,r.name) for r in residues]:
        raise ValueError("IDs alterados durante conversão para PROPKA.")
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        model=propka.run.single("local.pdb",stream=stream,write_pka=False)
    groups=model.conformations["AVR"].get_titratable_groups()
    by_id=dict(zip(ids,residues))
    definitions={"ASP":("HD1","HD2"),"GLU":("HE1","HE2"),"HIS":("HD1","HE2"),
                 "CYS":("HG",),"LYS":("HZ1","HZ2","HZ3"),"TYR":("HH",)}
    rows=[]
    histidines={}
    for r in residues:
        names={a.name for a in r.atoms()}
        if r.name=="HIS":
            histidines[rid(r)]={(True,True):"HIP",(True,False):"HID",(False,True):"HIE",
                               (False,False):"unknown"}["HD1" in names,"HE2" in names]
    for g in groups:
        value=float(g.pka_value)
        if not math.isfinite(value): raise ValueError("pKa não finito")
        r=by_id.get((g.atom.chain_id,str(g.atom.res_num)))
        if r is None: raise ValueError("Grupo de PROPKA não mapeado")
        state=None
        # O PROPKA representa também o carboxilato terminal como tipo COO.
        terminal=g.label.split()[0] in ("N+","C-")
        if not terminal and g.type not in ("N+","C-") and r.name in definitions:
            names={a.name for a in r.atoms()}
            present=sum(h in names for h in definitions[r.name])
            state=present>0 if r.name in ("ASP","GLU") else present==len(definitions[r.name])
        row=dict(group=g.label.strip(),residue=rid(r),terminal=terminal,pka=value,near_ph=abs(value-ph)<=1,
                 observed_protonated=state,discordant=(state!=(value>ph)) if state is not None else None)
        rows.append(row)
    return dict(ph=ph,groups=len(rows),compared=sum(r["discordant"] is not None for r in rows),
                near_ph=sum(r["near_ph"] for r in rows),discordant=sum(r["discordant"] is True for r in rows),
                histidines=histidines,sites=rows,mode="advisory_only")

def evaluate(obj, original_ss, ph, aa):
    ss=connectivity(obj,original_ss)
    reasons=[]
    if original_ss is None: reasons.append("original_disulfides_unknown")
    if suspicious(ss): reasons.append("disulfide_review")
    report={"disulfides":ss,"versions":{}}
    for package in ("MDAnalysis","scipy","propka","gemmi"):
        try: report["versions"][package]=importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: report["versions"][package]=None
    for name,func in (("vdw",lambda:overlaps(obj)),("geometry",lambda:geometry(obj,aa)),
                      ("protonation",lambda:protonation(obj,ph))):
        try:
            if name=="protonation" and (ph is None or not any(a.element==app.element.hydrogen for a in obj.topology.atoms())):
                raise ValueError("pH ou hidrogênios ausentes")
            item=func()
            report[name]={"status":"ok",**item}
            if name=="vdw" and (item["overlaps"] or item["unassessed_heavy_atoms"]): reasons.append("vdw_review")
            if name=="geometry" and (item["flags"] or not item["assessed"].get("ramachandran")): reasons.append("stereochemistry_review")
            if name=="protonation" and (not item["compared"] or item["discordant"] or item["near_ph"] or "unknown" in item["histidines"].values()): reasons.append("protonation_review")
        except Exception as exc:
            report[name]={"status":"unavailable","reason":str(exc)}
            reasons.append(name+"_unavailable")
    report["review_reasons"]=reasons
    return report

def attach(result,qc):
    result["structural_qc"]=qc
    reasons=result.setdefault("review_reasons",[])
    reasons.extend(qc["review_reasons"])
    result["quality_status"]="review_required" if reasons else "local_checks_passed"
    result["quality_gate_passed"]=not reasons
    if "eligible_for_minimization" in result and suspicious(qc["disulfides"]):
        result.update(eligible_for_minimization=False,recommend_minimization=False,recommended_minimization_mode=None)
