"""Instalador local para a distribuição Git da skill no Windows."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import venv


def main():
    if os.name != "nt" or sys.version_info[:2] != (3, 11) or struct.calcsize("P") != 8:
        raise SystemExit("Use py -3.11 de 64 bits no Windows.")
    root = Path(__file__).resolve().parents[1]
    env = root / ".venv"
    python = env / "Scripts" / "python.exe"
    if not env.exists():
        venv.create(env, with_pip=True)
    if not python.is_file() or not (env / "pyvenv.cfg").is_file():
        raise SystemExit("A pasta .venv existente precisa ser revisada.")

    def run(*args):
        subprocess.run([str(python), "-I", "-X", "utf8", *args], cwd=root, check=True)

    run("-c", "import sys, struct; sys.exit(0 if sys.version_info[:2]==(3,11) "
        "and struct.calcsize('P')==8 and sys.prefix != sys.base_prefix else 1)")
    run("-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt")
    run("-m", "pip", "check")
    run("-c", "import numpy, openmm, pdbfixer, propka, scipy, MDAnalysis, gemmi")
    run("scripts/prepare_pdb.py", "--version")
    print("Dependencias verificadas. Abra o Claude Code e use /receptor-docking/MFCC-prep.")


if __name__ == "__main__":
    main()
