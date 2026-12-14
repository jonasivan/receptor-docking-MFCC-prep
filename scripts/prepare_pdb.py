#!/usr/bin/env python3
"""Preparo local de proteínas; triagem estrutural, não certificação de docking."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import platform
import socket
import sys
import tempfile
from unittest.mock import patch

VERSION = "2.1.1"
AA = set("ALA ARG ASN ASP CYS GLN GLU GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL".split())
WATER = {"HOH", "WAT", "SOL", "TIP3"}
BACKBONE = {"N", "CA", "C", "O"}


class PrepError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def dependencies():
    global np, mm, app, unit, PDBFixer, substitutions, qc
    try:
        import numpy as np
        import openmm as mm
        from openmm import app, unit
        from pdbfixer import PDBFixer
        from pdbfixer.pdbfixer import substitutions
        import gemmi
        import importlib.util
        spec = importlib.util.spec_from_file_location("prep_quality", Path(__file__).with_name("quality.py"))
        qc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qc)
    except ImportError as exc:
        raise PrepError("missing_dependency", f"Use o ambiente do pacote com requirements.txt. Dependência indisponível: {exc}") from exc


@contextmanager
def offline():
    """Bloqueia conexões de rede Python no processo, inclusive nas dependências."""
    def blocked(*args, **kwargs):
        raise PrepError("network_disabled", "Acesso à rede proibido durante o preparo local.")
    with patch.object(socket.socket, "connect", blocked), patch.object(socket.socket, "connect_ex", blocked), \
            patch.object(socket.socket, "sendto", blocked), \
            patch.object(socket, "create_connection", blocked), patch.object(socket, "getaddrinfo", blocked):
        yield


def local_fixer(path, platform_name="CPU"):
    class OfflineFixer(PDBFixer):
        def _downloadCCDDefinition(self, name):
            raise PrepError("unsupported_residue", f"Definição local indisponível para {name}; download bloqueado.")

        def downloadTemplate(self, name):
            raise PrepError("unsupported_residue", f"Template local indisponível para {name}; download bloqueado.")
    selected = mm.Platform.getPlatformByName(platform_name)
    if platform_name == "CPU":
        selected.setPropertyDefaultValue("Threads", "1")
    return OfflineFixer(filename=str(path), platform=selected)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def coordinates(positions):
    xyz = np.asarray(positions.value_in_unit(unit.angstrom), dtype=float)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all():
        raise PrepError("invalid_coordinates", "Coordenadas devem ter forma N×3 e valores finitos.")
    return xyz


def atom_key(atom):
    r = atom.residue
    return (r.chain.id, r.id, r.insertionCode.strip(), r.name, atom.name)


def atom_map(topology, positions, protein_only=True):
    xyz = coordinates(positions)
    result = {}
    for a in topology.atoms():
        if a.element is None or a.element.symbol == "H" or (protein_only and a.residue.name not in AA):
            continue
        key = atom_key(a)
        if key in result:
            raise PrepError("ambiguous_atom_id", f"Identificador atômico duplicado: {key}")
        result[key] = xyz[a.index].tolist()
    return result


def read_structure(path):
    cls = app.PDBxFile if path.suffix.lower() in (".cif", ".mmcif") else app.PDBFile
    obj = cls(str(path))
    if obj.getNumFrames() != 1:
        raise PrepError("multiple_models", "Selecione um único modelo antes de preparar a estrutura.")
    if obj.topology.getNumAtoms() == 0:
        raise PrepError("empty_structure", "A estrutura não contém átomos.")
    coordinates(obj.positions)
    return obj


def kabsch_rmsd(reference, mobile):
    q, p = np.asarray(reference, dtype=float), np.asarray(mobile, dtype=float)
    if q.size == 0 and p.size == 0:
        return None, np.array([])
    if q.shape != p.shape or q.ndim != 2 or q.shape[1] != 3 or not np.isfinite(q).all() or not np.isfinite(p).all():
        raise PrepError("invalid_rmsd_input", "RMSD requer matrizes N×3 finitas e correspondentes.")
    p = p - p.mean(axis=0)
    q = q - q.mean(axis=0)
    u, _, vt = np.linalg.svd(p.T @ q)
    correction = np.diag([1., 1., 1. if np.linalg.det(u @ vt) >= 0 else -1.])
    delta = np.linalg.norm(p @ (u @ correction @ vt) - q, axis=1)
    return float(np.sqrt(np.mean(delta**2))), delta


def rmsd_maps(before, after):
    keys = sorted(set(before) & set(after))
    report = {"matched_heavy_atoms": len(keys), "reference_heavy_atoms": len(before),
              "unmatched_reference_atoms": len(set(before) - set(after)), "alignment": "independent_per_selection"}
    for label, selected in (("ca", [k for k in keys if k[4] == "CA"]),
                            ("backbone", [k for k in keys if k[4] in BACKBONE]), ("heavy", keys)):
        rms, shifts = kabsch_rmsd([before[k] for k in selected], [after[k] for k in selected])
        report[label + "_rmsd_angstrom"] = rms
        if label == "ca":
            report["ca_atoms_compared"] = len(selected)
            report["max_ca_shift"] = None
            if len(selected):
                i = int(shifts.argmax())
                report["max_ca_shift"] = {"atom_key": list(selected[i]), "shift_angstrom": float(shifts[i])}
    report["per_chain_ca_rmsd_angstrom"] = {}
    report["per_chain_ca_rmsd_global_fit_angstrom"] = {}
    ca_keys = [k for k in keys if k[4] == "CA"]
    _, global_shifts = kabsch_rmsd([before[k] for k in ca_keys], [after[k] for k in ca_keys])
    for chain in sorted({k[0] for k in keys}):
        selected = [k for k in keys if k[0] == chain and k[4] == "CA"]
        rms, _ = kabsch_rmsd([before[k] for k in selected], [after[k] for k in selected])
        report["per_chain_ca_rmsd_angstrom"][chain] = rms
        values = [v for k,v in zip(ca_keys,global_shifts) if k[0]==chain]
        report["per_chain_ca_rmsd_global_fit_angstrom"][chain] = float(np.sqrt(np.mean(np.square(values)))) if values else None
    return report


def detect_steric_clashes(topology, positions, severe_cut=1.8, moderate_cut=2.2):
    """Triagem de contatos pesados; exclui 1–2/1–3, inclui 1–4; memória limitada."""
    xyz = coordinates(positions)
    heavy = [a for a in topology.atoms() if a.element is not None and a.element.symbol != "H"]
    neighbors = defaultdict(set)
    for a, b in topology.bonds():
        neighbors[a.index].add(b.index); neighbors[b.index].add(a.index)
    n = len(heavy)
    coords = xyz[[a.index for a in heavy]]
    severe, moderate, minimum, top = 0, 0, math.inf, []
    # Blocos mantêm memória O(bloco²), embora o tempo seja O(N²).
    for i0 in range(0, n, 256):
        for j0 in range(i0, n, 256):
            left, right = heavy[i0:i0+256], heavy[j0:j0+256]
            d2 = np.sum((coords[i0:i0+256, None, :] - coords[None, j0:j0+256, :])**2, axis=2)
            if i0 == j0:
                d2[np.tril_indices(len(left))] = np.inf
            right_index = {a.index: j for j, a in enumerate(right)}
            for i, a in enumerate(left):
                others = set(neighbors[a.index])
                for b in neighbors[a.index]:
                    others.update(neighbors[b])
                for b in others:
                    if b in right_index:
                        d2[i, right_index[b]] = np.inf
            minimum = min(minimum, float(d2.min()))
            ii, jj = np.where(d2 < moderate_cut**2)
            for i, j in zip(ii, jj):
                distance = float(np.sqrt(d2[i, j]))
                severity = "severe" if distance < severe_cut else "moderate"
                severe += severity == "severe"; moderate += severity == "moderate"
                top.append({"severity": severity, "distance_angstrom": distance,
                            "atom_1": list(atom_key(left[i])), "atom_2": list(atom_key(right[j]))})
            top = sorted(top, key=lambda x: x["distance_angstrom"])[:10]
    return {"heavy_atoms_checked": n, "severe_threshold_angstrom": severe_cut,
            "moderate_threshold_angstrom": moderate_cut, "exclusion_policy": "bond_graph_1_2_and_1_3;1_4_included",
            "severe_clashes_count": int(severe), "moderate_clashes_count": int(moderate),
            "min_nonbonded_distance_angstrom": math.sqrt(minimum) if math.isfinite(minimum) else None,
            "top_clashes": top}


def sequence_coverage(fixer):
    """Pareamento conservador por ID, nomes normalizados e numeração; nunca inventa sequência."""
    coverage, missing = [], {}
    canonical = lambda name: substitutions.get(name, name)
    for ch in fixer.topology.chains():
        residues = list(ch.residues())
        if not any(canonical(r.name) in AA for r in residues):
            continue
        info = {"chain_id": ch.id, "chain_index": ch.index, "status": "missing_metadata"}
        sequences = [s for s in fixer.sequences if s.chainId == ch.id]
        try:
            ids = [int(r.id) for r in residues]
            for i, r in enumerate(residues):
                if r.insertionCode.strip():
                    for j in range(i, len(ids)):
                        ids[j] += 1
            if len(ids) != len(set(ids)) or ids != sorted(ids):
                raise ValueError("numeração ambígua")
            low, high = min(ids), max(ids)
            if high - low > 100000:
                raise ValueError("intervalo de numeração excessivo")
            observed = {idx-low: canonical(r.name) for idx, r in zip(ids, residues)}
            matches = []
            for seq in sequences:
                full = [canonical(x) for x in seq.residues]
                for offset in range(len(full)-(high-low)):
                    if all(full[offset+i] == name for i, name in observed.items()):
                        matches.append((full, offset))
            # Várias correspondências não são resolvidas por escolha arbitrária.
            unique = {(tuple(seq), off) for seq, off in matches}
            if len(unique) == 1:
                full, offset = next(iter(unique))
                info.update(status="matched", sequence_length=len(full))
                insertion = 0
                for i, name in enumerate(full):
                    if i-offset in observed:
                        insertion += 1
                    else:
                        missing.setdefault((ch.index, insertion), []).append(name)
            elif unique:
                info["status"] = "ambiguous_alignment"
            elif sequences:
                info["status"] = "sequence_mismatch"
        except (ValueError, TypeError):
            info["status"] = "unsupported_numbering"
        coverage.append(info)
    return coverage, missing


def gap_records(topology, missing):
    chains = list(topology.chains())
    return [{"chain_id": chains[c].id, "chain_index": c, "position_index": i,
             "length": len(names), "residues": list(names),
             "terminal": i in (0, len(list(chains[c].residues())))} for (c, i), names in sorted(missing.items())]


def inspect_structure(args):
    read_structure(Path(args.input))
    fixer = local_fixer(args.input, args.platform)
    groups, chains, heterogens = defaultdict(list), [], Counter()
    for ch in fixer.topology.chains():
        residues = list(ch.residues())
        names = [substitutions.get(r.name, r.name) for r in residues]
        protein_names = [n for n in names if n in AA]
        if len(protein_names) == len(names):
            classification = "protein" if len(names) >= 10 else "peptide_or_fragment"
            groups[tuple(names)].append({"chain_id": ch.id, "chain_index": ch.index})
        elif protein_names:
            classification = "mixed_chain"
        elif all(r.name in WATER for r in residues):
            classification = "water"
        else:
            classification = "nonprotein"
        heterogens.update(r.name for r, n in zip(residues, names) if n not in AA and r.name not in WATER)
        chains.append({"chain_id": ch.id, "chain_index": ch.index, "classification": classification,
                       "total_residues": len(residues), "protein_residues": len(protein_names)})
    coverage, missing = sequence_coverage(fixer)
    fixer.findNonstandardResidues()
    return {"chains": chains, "has_seq_metadata": bool(fixer.sequences), "sequence_coverage": coverage,
            "short_sulfur_pairs":qc.short_sulfur_pairs(fixer),
            "input_metadata":qc.input_metadata(args.input)[1],
            "sequence_groups": [{"sequence_sha256": hashlib.sha256(
                "-".join(seq).encode()).hexdigest(), "residue_count": len(seq), "members": members}
                for seq, members in groups.items()],
            "suggested_nonredundant_chains": None,
            "assembly_assessment": "not_inferred; sequence_identity_does_not_define_biological_assembly",
            "heterogen_residue_counts": dict(heterogens),
            "nonstandard_residues": [{"chain": r.chain.id, "res_id": r.id, "name": r.name,
                                      "replacement": new} for r, new in fixer.nonstandardResidues],
            "missing_internal_loops_preview": [g for g in gap_records(fixer.topology, missing) if not g["terminal"]],
            "missing_termini_preview": [g for g in gap_records(fixer.topology, missing) if g["terminal"]],
            "quality_status": "not_assessed", "warnings": ["Selecione cadeias pela montagem e hipótese de docking."]}


def audit_topology(topology):
    chains = list(topology.chains())
    return {"atom_count": topology.getNumAtoms(), "residue_count": topology.getNumResidues(),
            "final_chains": [c.id for c in chains],
            "protein_chains": [c.id for c in chains if any(r.name in AA for r in c.residues())],
            "water_residues": sum(r.name in WATER for r in topology.residues()),
            "nonprotein_residues": dict(Counter(r.name for r in topology.residues() if r.name not in AA))}


def topology_signature(topology):
    keys = [atom_key(a) for a in topology.atoms()]
    if len(keys) != len(set(keys)):
        raise PrepError("ambiguous_atom_id", "Identificadores duplicados impedem a escrita auditável.")
    bonds = {tuple(sorted((keys[a.index], keys[b.index]))) for a, b in topology.bonds()}
    return set(keys), bonds


def serialize_structure(topology, positions, destination, source):
    """Valida formato e ida e volta em memória antes de qualquer escrita final."""
    output = Path(destination)
    cif = output.suffix.lower() in (".cif", ".mmcif")
    if not cif:
        chains = list(topology.chains())
        if any(len(c.id) != 1 or not c.id.isascii() or c.id.isspace() for c in chains):
            raise PrepError("pdb_identifier_limit", "IDs de cadeia não cabem no PDB; escolha saída .cif.")
        for r in topology.residues():
            if not r.id.isdigit() or not 0 <= int(r.id) <= 9999 or len(r.insertionCode.strip()) > 1:
                raise PrepError("pdb_identifier_limit", "IDs de resíduo não cabem no PDB; escolha saída .cif.")
        if topology.getNumAtoms() + len(chains) > 99999:
            raise PrepError("pdb_atom_limit", "Estrutura excede o limite de serialização PDB; use .cif.")
    stream = io.StringIO()
    cls = app.PDBxFile if cif else app.PDBFile
    cls.writeFile(topology, positions, stream, keepIds=True)
    text,fields = qc.restore_fields(stream.getvalue(),topology,source,cif)
    reread = cls(io.StringIO(text))
    if topology_signature(topology) != topology_signature(reread.topology):
        raise PrepError("roundtrip_mismatch", "A escrita/releitura mudou átomos, identificadores ou ligações.")
    if [c.id for c in topology.chains()] != [c.id for c in reread.topology.chains()]:
        raise PrepError("roundtrip_mismatch", "A escrita/releitura mudou as cadeias.")
    coordinates(reread.positions)
    return text, reread, fields


def build_simulation(topology, positions, args, restrained_keys=None):
    if any(r.name not in AA for r in topology.residues()):
        raise PrepError("unsupported_energy_system", "A via energética suporta somente proteínas padrão sem águas.")
    ff = app.ForceField("amber14-all.xml", "implicit/gbn2.xml")
    # Sem vínculos holonômicos: o gradiente final pode ser auditado diretamente.
    system = ff.createSystem(topology, nonbondedMethod=app.NoCutoff, constraints=None, removeCMMotion=False)
    restrained = 0
    if args.restrain_backbone:
        force = mm.CustomExternalForce("0.5*k*((x-x0)^2+(y-y0)^2+(z-z0)^2)")
        force.addGlobalParameter("k", 0.)
        for name in ("x0", "y0", "z0"):
            force.addPerParticleParameter(name)
        nm = np.asarray(positions.value_in_unit(unit.nanometer))
        for a in topology.atoms():
            if a.name in BACKBONE and (restrained_keys is None or atom_key(a) in restrained_keys):
                force.addParticle(a.index, nm[a.index].tolist()); restrained += 1
        if not restrained:
            raise PrepError("empty_restraint", "Nenhum átomo elegível para a restrição.")
        system.addForce(force)
    integrator = mm.VerletIntegrator(0.001 * unit.picoseconds)
    platform_obj = mm.Platform.getPlatformByName(args.platform)
    properties = {"Threads": "1"} if args.platform == "CPU" else {}
    sim = app.Simulation(topology, system, integrator, platform_obj, properties)
    sim.context.setPositions(positions)
    return sim, restrained


def potential_energy(sim):
    value = float(sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole))
    if not math.isfinite(value):
        raise PrepError("nonfinite_energy", "A energia calculada não é finita.")
    return value


def evaluate_energy(topology, positions, args):
    try:
        sim, _ = build_simulation(topology, positions, args)
        value = potential_energy(sim)
        return {"status": "ok", "potential_energy_kj_mol": value}
    except Exception as exc:
        return {"status": "unavailable", "potential_energy_kj_mol": None, "reason": str(exc)}


def repair_structure(args):
    read_structure(Path(args.input))
    fixer = local_fixer(args.input, args.platform)
    original = atom_map(fixer.topology, fixer.positions)
    requested = [c.strip() for c in args.chains.split(",") if c.strip()]
    if not requested or len(requested) != len(set(requested)):
        raise PrepError("invalid_chains", "Informe IDs de cadeias não vazios e sem repetição.")
    protein_chains = [c for c in fixer.topology.chains()
                      if any(substitutions.get(r.name, r.name) in AA for r in c.residues())]
    counts = Counter(c.id for c in protein_chains)
    unknown = set(requested) - set(counts)
    if unknown or any(counts[c] != 1 for c in requested):
        raise PrepError("invalid_chains", f"Cadeias ausentes ou ambíguas: {requested}. Disponíveis: {dict(counts)}")
    retained = {c for c in protein_chains if c.id in requested}
    original_ss = qc.disulfides(fixer, set(requested))
    waters, water_chain_mapping = None, []
    if args.keep_water:
        waters = app.Modeller(fixer.topology, fixer.positions)
        waters.delete([r for r in waters.topology.residues() if r.name not in WATER])
        used = set(requested)
        for i, c in enumerate(waters.topology.chains()):
            old = c.id
            new = next((x for x in "WXYZABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789" if x not in used), f"water_{i}")
            c.id = new; used.add(new)
            water_chain_mapping.append({"original_chain_id": old, "output_chain_id": new})
    removed = Counter()
    delete = []
    for r in fixer.topology.residues():
        protein = substitutions.get(r.name, r.name) in AA
        keep = r.chain in retained and protein
        if not keep:
            delete.append(r)
            if not (args.keep_water and r.name in WATER): removed[r.name] += 1
    modeller = app.Modeller(fixer.topology, fixer.positions)
    modeller.delete(delete)
    fixer.topology, fixer.positions = modeller.topology, modeller.positions
    # Pareamento normaliza nomes nas duas sequências e antecede substituições.
    coverage, missing = sequence_coverage(fixer)
    unverified = [c for c in coverage if c["status"] != "matched"]
    if unverified and not args.allow_missing_sequence:
        raise PrepError("sequence_metadata_required", "Metadados ausentes, ambíguos ou incompatíveis. "
                        "Confira a inspeção; --allow-missing-sequence autoriza não reconstruir essas cadeias.")
    records = gap_records(fixer.topology, missing)
    skipped = [g for g in records if g["terminal"] and not args.include_termini]
    if not args.include_termini:
        missing = {k: v for k, v in missing.items() if k[1] not in
                   (0, len(list(list(fixer.topology.chains())[k[0]].residues())))}
    if any(n not in AA for values in missing.values() for n in values):
        raise PrepError("unsupported_residue", "A sequência requer resíduos fora dos templates proteicos locais.")
    rebuilt = gap_records(fixer.topology, missing)
    fixer.findNonstandardResidues()
    replacements = [{"chain": r.chain.id, "res_id": r.id, "original": r.name, "replacement": new}
                    for r, new in fixer.nonstandardResidues]
    fixer.replaceNonstandardResidues()
    # Recalcula os índices sobre a topologia realmente presente após a substituição.
    # Os resíduos mantidos têm IDs únicos e a substituição não pode remover resíduos.
    current_chains = list(fixer.topology.chains())
    if [(c.id, c.index) for c in current_chains] != [(c.id, c.index) for c in modeller.topology.chains()]:
        raise PrepError("chain_mapping_changed", "A substituição alterou o mapa de cadeias.")
    fixer.missingResidues = missing
    fixer.findMissingAtoms()
    predicted_heavy = sum(len(v) for v in fixer.missingAtoms.values())
    predicted_terminal = sum(len(v) for v in fixer.missingTerminals.values())
    fixer.addMissingAtoms(seed=args.seed)
    if not args.no_hydrogens:
        fixer.addMissingHydrogens(args.ph)
    if waters is not None and waters.topology.getNumAtoms():
        combined = app.Modeller(fixer.topology, fixer.positions)
        combined.add(waters.topology, waters.positions)
        fixer.topology, fixer.positions = combined.topology, combined.positions
    text, saved, fields = serialize_structure(fixer.topology, fixer.positions, args.output, args.input)
    audit = audit_topology(saved.topology)
    if set(audit["protein_chains"]) != set(requested):
        raise PrepError("chain_mapping_changed", "As cadeias proteicas finais diferem das solicitadas.")
    final_map = atom_map(saved.topology, saved.positions)
    reference = {k: v for k, v in original.items() if k[0] in requested}
    clashes = detect_steric_clashes(saved.topology, saved.positions)
    if qc.suspicious(qc.connectivity(saved,original_ss)):
        energy={"status":"skipped_disulfide_review","potential_energy_kj_mol":None}
    elif args.no_hydrogens:
        energy={"status":"skipped_no_hydrogens","potential_energy_kj_mol":None}
    else:
        energy=evaluate_energy(saved.topology,saved.positions,args)
    reasons = []
    if unverified: reasons.append("sequence_coverage_unverified")
    if rebuilt: reasons.append("rebuilt_residues_require_model_review")
    if skipped: reasons.append("terminal_residues_omitted")
    if energy["status"] != "ok": reasons.append("energy_unavailable")
    if clashes["severe_clashes_count"]: reasons.append("severe_clashes")
    if clashes["moderate_clashes_count"]: reasons.append("moderate_contacts")
    eligible = energy["status"] == "ok" and not args.no_hydrogens and not args.keep_water
    repair_rmsd = rmsd_maps(reference, final_map)
    if repair_rmsd["unmatched_reference_atoms"]: reasons.append("experimental_atoms_lost")
    if repair_rmsd["ca_atoms_compared"] < 3: reasons.append("insufficient_reference_ca")
    if repair_rmsd["ca_rmsd_angstrom"] is not None and repair_rmsd["ca_rmsd_angstrom"] >= .5:
        reasons.append("experimental_ca_drift")
    provenance = {"schema_version": 2, "source_sha256": sha256(args.input),
                  "prepared_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                  "reference_atoms": [{"key": list(k), "position_angstrom": v} for k, v in sorted(reference.items())],
                  "reference_scope": "retained_original_standard_protein_heavy_atoms",
                  "sequence_coverage": coverage, "rebuilt_residues": rebuilt, "skipped_termini": skipped,
                  "requested_chains": requested, "ph": None if args.no_hydrogens else args.ph,
                  "replacements": replacements}
    result = {"requested_chains": requested, "ph": provenance["ph"], "sequence_coverage": coverage,
              "water_chain_mapping": water_chain_mapping,
              "has_seq_metadata": bool(fixer.sequences), "structure_audit": audit,
              "repairs": {"replaced_nonstandard": replacements, "removed_residues": dict(removed),
                          "predicted_missing_heavy_atoms": predicted_heavy,
                          "predicted_missing_terminal_atoms": predicted_terminal,
                          "rebuilt_loops": rebuilt, "max_rebuilt_loop_length": max((g["length"] for g in rebuilt), default=0),
                          "skipped_termini": skipped, "observed_reference_atoms_retained": len(reference)},
              "steric_clashes": clashes, "initial_energy": energy, "experimental_rmsd_audit": repair_rmsd,
              "eligible_for_minimization": eligible,
              "recommend_minimization": eligible and bool(clashes["severe_clashes_count"] or clashes["moderate_clashes_count"] or rebuilt),
              "recommended_minimization_mode": "restrained_observed_backbone" if eligible else None,
              "quality_status": "review_required" if reasons else "local_checks_passed",
              "quality_gate_passed": not reasons, "review_reasons": reasons,
              "provenance_file": str(Path(str(args.output)+".prep.json").resolve()),
              "warnings": ["Reparo inclui otimizações internas do PDBFixer.",
                           "A triagem local não certifica montagem, alças ou adequação ao docking."]}
    provenance["original_disulfides"] = original_ss
    result["atom_fields"]=fields
    if fields["ambiguous_atom_keys"] or fields["zero_occupancy_output"]:
        reasons.append("atom_fields_review")
    qc.attach(result, qc.evaluate(saved, original_ss, provenance["ph"], AA))
    return result, text, provenance


def minimize_structure(args):
    pdb = read_structure(Path(args.input))
    before_map = atom_map(pdb.topology, pdb.positions)
    provenance_path = Path(args.provenance) if args.provenance else Path(str(args.input)+".prep.json")
    provenance, reference = None, {}
    if provenance_path.is_file():
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        if provenance.get("schema_version") != 2 or provenance.get("prepared_sha256") != sha256(args.input):
            raise PrepError("provenance_mismatch", "A proveniência não corresponde ao arquivo de entrada.")
        reference = {tuple(item["key"]): item["position_angstrom"] for item in provenance["reference_atoms"]}
        if not reference or not set(reference).issubset(before_map):
            raise PrepError("provenance_mismatch", "Os átomos experimentais de referência não correspondem à entrada.")
        kabsch_rmsd(list(reference.values()), list(reference.values()))
    elif args.provenance:
        raise PrepError("provenance_missing", "Arquivo de proveniência solicitado não existe.")
    original_ss = (provenance or {}).get("original_disulfides")
    if qc.suspicious(qc.connectivity(pdb, original_ss)):
        raise PrepError("disulfide_review", "Mudança de conectividade ou distância S–S atípica. Revise a estrutura antes de minimizar.")
    sim, restrained = build_simulation(pdb.topology, pdb.positions, args, set(reference) if reference else None)
    e_before = potential_energy(sim)
    if args.restrain_backbone:
        sim.context.setParameter("k", args.restraint_k)
    sim.minimizeEnergy(tolerance=args.tolerance * unit.kilojoule_per_mole / unit.nanometer,
                       maxIterations=args.max_steps)
    positions = sim.context.getState(getPositions=True).getPositions()
    coordinates(positions)
    # Métricas finais referem-se ao arquivo arredondado e relido, não só à memória.
    text, saved, fields = serialize_structure(pdb.topology, positions, args.output, args.input)
    if [atom_key(a) for a in saved.topology.atoms()] != [atom_key(a) for a in pdb.topology.atoms()]:
        raise PrepError("roundtrip_mismatch","Ordem de átomos alterada na releitura.")
    sim.context.setPositions(saved.positions)
    force = sim.context.getState(getForces=True).getForces(asNumpy=True).value_in_unit(unit.kilojoule_per_mole/unit.nanometer)
    force_rms = float(np.sqrt(np.mean(np.asarray(force)**2)))
    vector_rms = float(np.sqrt(np.mean(np.sum(np.asarray(force)**2,axis=1))))
    if not math.isfinite(force_rms):
        raise PrepError("nonfinite_force", "Forças finais não finitas.")
    converged = force_rms <= args.tolerance
    if args.restrain_backbone:
        sim.context.setParameter("k", 0.)
    e_after = potential_energy(sim)
    clashes_before = detect_steric_clashes(pdb.topology, pdb.positions)
    clashes_after = detect_steric_clashes(saved.topology, saved.positions)
    after_map = atom_map(saved.topology, saved.positions)
    rmsd = rmsd_maps(before_map, after_map)
    experimental = rmsd_maps(reference, after_map) if reference else None
    reasons = []
    if clashes_after["severe_clashes_count"]: reasons.append("severe_clashes")
    if clashes_after["moderate_clashes_count"]: reasons.append("moderate_contacts")
    if not converged: reasons.append("force_tolerance_not_reached_in_saved_output")
    if not reference: reasons.append("experimental_reference_unavailable")
    for label, metrics in (("local", rmsd), ("experimental", experimental)):
        if metrics is None: continue
        if metrics["ca_atoms_compared"] < 3: reasons.append(label+"_insufficient_ca")
        if metrics["ca_rmsd_angstrom"] is not None and metrics["ca_rmsd_angstrom"] >= .5:
            reasons.append(label+"_ca_rmsd_excessive")
        if metrics["max_ca_shift"] and metrics["max_ca_shift"]["shift_angstrom"] >= 2.:
            reasons.append(label+"_max_ca_shift_excessive")
        if metrics["unmatched_reference_atoms"]: reasons.append(label+"_unmatched_reference_atoms")
    if provenance:
        if any(c["status"] != "matched" for c in provenance["sequence_coverage"]):
            reasons.append("sequence_coverage_unverified")
        if provenance["rebuilt_residues"]: reasons.append("rebuilt_residues_require_model_review")
        if provenance["skipped_termini"]: reasons.append("terminal_residues_omitted")
        provenance["prepared_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    result = {"forcefield": "amber14-all.xml + implicit/gbn2.xml", "constraints": "none",
              "max_iterations": args.max_steps, "iterations_executed": None,
              "convergence": {"tolerance_kj_mol_nm": args.tolerance,
                              "saved_output_objective_force_rms_kj_mol_nm": force_rms,
                              "rms_definition": "cartesian_components",
                              "vector_rms_kj_mol_nm": vector_rms,
                              "force_tolerance_met": converged},
              "backbone_restraint": {"enabled": args.restrain_backbone,
                                     "k_kj_mol_nm2": args.restraint_k if args.restrain_backbone else 0.,
                                     "restrained_atoms": restrained,
                                     "selection": "observed_reference_backbone" if reference else "all_backbone"},
              "before": {"potential_energy_kj_mol": e_before, **clashes_before},
              "after": {"potential_energy_kj_mol": e_after, **clashes_after},
              "energy_delta_kj_mol": e_after-e_before, "rmsd_audit": rmsd,
              "experimental_rmsd_audit": experimental, "structure_audit": audit_topology(saved.topology),
              "clashes_resolved": clashes_after["severe_clashes_count"] == 0,
              "quality_gate_passed": not reasons, "quality_status": "review_required" if reasons else "local_checks_passed",
              "review_reasons": reasons,
              "warnings": ["Limites de RMSD e contatos são critérios locais de triagem, não certificação de docking."]}
    result["atom_fields"]=fields
    if fields["ambiguous_atom_keys"] or fields["zero_occupancy_output"]:
        reasons.append("atom_fields_review")
    qc.attach(result, qc.evaluate(saved, original_ss, (provenance or {}).get("ph"), AA))
    return result, text, provenance


def audit_structure(args):
    original = read_structure(Path(args.original))
    current = read_structure(Path(args.input))
    audit = audit_topology(current.topology)
    chains = set(audit["protein_chains"])
    if not chains:
        raise PrepError("invalid_chains", "Não há cadeias proteicas reconhecidas.")
    ref = {k:v for k,v in atom_map(original.topology, original.positions).items() if k[0] in chains}
    target = atom_map(current.topology, current.positions)
    rmsd = rmsd_maps(ref, target)
    ss = qc.disulfides(original, chains)
    qc_result = qc.evaluate(current, ss, args.ph, AA)
    contacts = detect_steric_clashes(current.topology, current.positions)
    reasons = []
    if rmsd["unmatched_reference_atoms"] or rmsd["ca_atoms_compared"]<3 or set(k[0] for k in ref)!=chains:
        reasons.append("reference_coverage")
    if rmsd["ca_rmsd_angstrom"] is not None and rmsd["ca_rmsd_angstrom"]>=.5:
        reasons.append("experimental_ca_drift")
    if contacts["severe_clashes_count"] or contacts["moderate_clashes_count"]: reasons.append("short_contacts")
    coverage, missing = sequence_coverage(local_fixer(args.original,args.platform))
    coverage=[c for c in coverage if c["chain_id"] in chains]
    if any(c["status"]!="matched" for c in coverage): reasons.append("sequence_coverage_unverified")
    for c in coverage:
        if c.get("sequence_length")!=sum(r.chain.id==c["chain_id"] and r.name in AA for r in current.topology.residues()):
            reasons.append("incomplete_sequence")
            break
    fields=qc.input_metadata(args.input)[1]
    metadata=qc.input_metadata(args.original)[1]
    if fields["zero_occupancy_atoms"] or fields["ambiguous_atom_keys"]:
        reasons.append("atom_fields_review")
    for flag in qc_result["geometry"].get("flags",[]):
        if flag["issue"]=="cis_or_twisted_peptide":
            flag["cis_annotated_in_original"]=flag["residue"] in metadata["annotated_cis"]
    result = {"original_sha256":sha256(args.original), "structure_audit":audit,
              "input_metadata":fields,"original_metadata":metadata,
              "experimental_rmsd_audit":rmsd, "steric_clashes":contacts, "review_reasons":reasons,
              "sequence_coverage":coverage,"scope":"read_only_structural_screen_no_minimization"}
    qc.attach(result, qc_result)
    return result


def report_markdown(result):
    lines = ["# Relatório de preparação estrutural", "", f"Etapa: `{result['step']}`. Estado: `{result['quality_status']}`.",
             "", f"Entrada: `{result['input_file']}`.", f"SHA-256: `{result['input_sha256']}`.", ""]
    if result["step"] == "minimize":
        lines.extend(["| Métrica | Antes | Depois |", "| --- | ---: | ---: |"])
        for key in ("potential_energy_kj_mol", "severe_clashes_count", "moderate_clashes_count", "min_nonbonded_distance_angstrom"):
            lines.append(f"| {key} | {result['before'][key]} | {result['after'][key]} |")
        lines += ["", "## Desvio após alinhamento", "", f"RMSD Cα local: {result['rmsd_audit']['ca_rmsd_angstrom']} Å.",
                  f"Referência experimental: {json.dumps(result['experimental_rmsd_audit'], ensure_ascii=False)}", "",
                  f"Restrição: {json.dumps(result['backbone_restraint'], ensure_ascii=False)}", "",
                  f"Convergência: {json.dumps(result['convergence'], ensure_ascii=False)}"]
    else:
        lines += [f"Cadeias: {', '.join(result['requested_chains'])}.",
                  f"Energia inicial: {result['initial_energy']['potential_energy_kj_mol']} kJ/mol.",
                  f"Choques severos: {result['steric_clashes']['severe_clashes_count']}.",
                  f"Contatos moderados: {result['steric_clashes']['moderate_clashes_count']}.",
                  f"Resíduos reconstruídos: {json.dumps(result['repairs']['rebuilt_loops'], ensure_ascii=False)}"]
    checks=result["structural_qc"]
    ss=checks["disulfides"]
    lines += ["", "## Verificações adicionais", "",
              f"- Pontes S–S observadas na saída — {len(ss['current'])}",
              f"- Ligações adicionadas — {ss['added']}",
              f"- Ligações perdidas — {ss['lost']}",
              f"- Distâncias S–S atípicas — {ss['atypical_length']}",
              f"- Sobreposições por raios elementares — {checks['vdw'].get('overlaps','indisponível')}",
              f"- Estereoquímica — {checks['geometry'].get('flag_counts','indisponível')}",
              f"- Grupos próximos do pH — {checks['protonation'].get('near_ph','indisponível')}",
              f"- Divergências de protonação — {checks['protonation'].get('discordant','indisponível')}"]
    lines += ["", "## Revisão necessária", ""]
    lines += [f"- {r}" for r in result["review_reasons"]] or ["Os critérios locais implementados foram atendidos."]
    lines += ["", "O JSON associado contém as métricas completas, parâmetros e versões.",
              "A aprovação local não avalia a montagem biológica, a interface ou a exatidão de alças modeladas.", ""]
    return "\n".join(lines)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise PrepError("invalid_arguments", message)


def positive_int(value):
    parsed = int(value)
    if parsed <= 0: raise argparse.ArgumentTypeError("Informe inteiro maior que zero.")
    return parsed


def positive_float(value):
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("Informe número finito maior que zero.")
    return parsed


def ph_value(value):
    parsed = float(value)
    if not math.isfinite(parsed) or not 0 <= parsed <= 14:
        raise argparse.ArgumentTypeError("pH deve estar entre 0 e 14.")
    return parsed


def argument_parser():
    parser = Parser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "repair", "minimize", "audit"):
        p = sub.add_parser(name)
        p.add_argument("--input", required=True)
        p.add_argument("--json-out")
        p.add_argument("--platform", choices=("CPU", "Reference"), default="CPU")
        if name == "inspect": continue
        if name == "audit":
            p.add_argument("--original", required=True)
            p.add_argument("--ph", type=ph_value, required=True)
            continue
        p.add_argument("--output", required=True)
        p.add_argument("--report")
        if name == "repair":
            p.add_argument("--chains", required=True)
            p.add_argument("--ph", type=ph_value, default=7.4)
            p.add_argument("--include-termini", action="store_true")
            p.add_argument("--keep-water", action="store_true")
            p.add_argument("--no-hydrogens", action="store_true")
            p.add_argument("--allow-missing-sequence", action="store_true")
            p.add_argument("--seed", type=positive_int, default=2026)
            p.set_defaults(restrain_backbone=False)
        else:
            p.add_argument("--max-steps", type=positive_int, default=500)
            p.add_argument("--restrain-backbone", action="store_true")
            p.add_argument("--restraint-k", type=positive_float, default=1000.)
            p.add_argument("--tolerance", type=positive_float, default=10.)
            p.add_argument("--provenance")
    return parser


def validate_paths(args):
    source = Path(args.input).resolve()
    if not source.is_file():
        raise PrepError("input_not_found", f"Entrada não encontrada: {source}")
    if source.suffix.lower() not in (".pdb", ".cif", ".mmcif"):
        raise PrepError("unsupported_format", "Entrada deve ser .pdb, .cif ou .mmcif.")
    destinations = [getattr(args, name, None) for name in ("output", "json_out", "report")]
    if getattr(args, "output", None):
        if Path(args.output).suffix.lower() not in (".pdb", ".cif", ".mmcif"):
            raise PrepError("unsupported_format", "Saída estrutural deve ser .pdb, .cif ou .mmcif.")
        destinations.append(str(args.output)+".prep.json")
    paths = [Path(p).resolve() for p in destinations if p]
    protected = {source, Path(str(args.input)+".prep.json").resolve()}
    if getattr(args, "original", None):
        original=Path(args.original).resolve()
        if not original.is_file() or original.suffix.lower() not in (".pdb",".cif",".mmcif"):
            raise PrepError("invalid_original", "Selecione o arquivo original local PDB ou mmCIF.")
        protected.add(original)
    if getattr(args, "provenance", None): protected.add(Path(args.provenance).resolve())
    if len(set(paths)) != len(paths) or any(p in protected for p in paths):
        raise PrepError("path_conflict", "Entrada, proveniência e saídas devem ter caminhos distintos.")
    if any(p.exists() for p in paths):
        raise PrepError("output_exists", "Uma saída já existe. Escolha nomes novos; não há sobrescrita automática.")


def publish(payloads):
    """Prepara todos os arquivos e publica sem sobrescrever; desfaz publicação parcial."""
    staged, created = [], []
    try:
        for path, content in payloads.items():
            path = Path(path).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(prefix=".prep-", dir=path.parent)
            staged.append((Path(temp), path))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
        for temp, path in staged:
            if os.name == "nt":
                os.rename(temp, path)  # Windows: falha se destino existe.
            else:
                os.link(temp, path)  # POSIX: criação exclusiva, sem replace.
                temp.unlink()
            created.append(path)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    finally:
        for temp, _ in staged:
            temp.unlink(missing_ok=True)


def main(argv=None):
    args = None
    try:
        args = argument_parser().parse_args(argv)
        validate_paths(args)
        dependencies()
        with offline():
            if args.command == "inspect":
                result, text, provenance = inspect_structure(args), None, None
            elif args.command == "audit":
                result, text, provenance = audit_structure(args), None, None
            elif args.command == "repair":
                result, text, provenance = repair_structure(args)
            else:
                result, text, provenance = minimize_structure(args)
        result.update(status="ok", step=args.command, schema_version=2, software_version=VERSION,
                      input_file=str(Path(args.input).resolve()), input_sha256=sha256(args.input),
                      timestamp_utc=datetime.now(timezone.utc).isoformat(),
                      runtime={"python": platform.python_version(), "openmm": mm.__version__,
                               "numpy": np.__version__, "pdbfixer": importlib.metadata.version("pdbfixer"),
                               "platform": args.platform, "network_policy": "python_connections_blocked"},
                      parameters=vars(args))
        payloads = {}
        if text is not None:
            result["output_file"] = str(Path(args.output).resolve())
            result["output_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            payloads[args.output] = text
            if provenance:
                payloads[str(args.output)+".prep.json"] = json.dumps(provenance, ensure_ascii=False, indent=2, allow_nan=False)+"\n"
            if args.report: payloads[args.report] = report_markdown(result)
        json_text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n"
        if args.json_out: payloads[args.json_out] = json_text
        publish(payloads)
        print(json_text, end="")
        return 0
    except Exception as exc:
        error = {"status": "error", "error_type": getattr(exc, "kind", "processing_error"),
                 "message": str(exc), "step": getattr(args, "command", None), "schema_version": 2}
        text = json.dumps(error, ensure_ascii=False, indent=2)+"\n"
        # Erro sempre em stderr; arquivo de erro só se o conjunto de caminhos for seguro.
        if args is not None and args.json_out:
            try:
                validate_paths(args)
                publish({args.json_out: text})
            except Exception:
                pass
        sys.stderr.write(text)
        return 1


if __name__ == "__main__":
    sys.exit(main())
