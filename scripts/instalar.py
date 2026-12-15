"""Instalador local da skill no Windows.

Cria ou reutiliza o ambiente Python isolado fora da pasta da skill, em
%LOCALAPPDATA%\\skill-envs\\receptor-docking-mfcc-prep, e verifica as dependências.
Use --venv para escolher outro local e --wheels para instalar sem rede a partir
de uma pasta de wheels Win64 CPython 3.11.
"""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
import venv

SKILL = "receptor-docking-mfcc-prep"


def default_env() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise SystemExit("LOCALAPPDATA nao definido; informe --venv com o caminho do ambiente.")
    return Path(base) / "skill-envs" / SKILL


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--venv", type=Path, help="pasta do ambiente Python (padrao: %%LOCALAPPDATA%%\\skill-envs\\" + SKILL + ")")
    parser.add_argument("--wheels", type=Path, help="pasta de wheels para instalacao sem rede")
    args = parser.parse_args()
    if os.name != "nt" or sys.version_info[:2] != (3, 11) or struct.calcsize("P") != 8:
        raise SystemExit("Use py -3.11 de 64 bits no Windows.")
    root = Path(__file__).resolve().parents[1]
    env = (args.venv or default_env()).resolve()
    if env == root or root in env.parents:
        raise SystemExit("O ambiente deve ficar fora da pasta da skill.")
    python = env / "Scripts" / "python.exe"
    if not env.exists():
        env.parent.mkdir(parents=True, exist_ok=True)
        venv.create(env, with_pip=True)
    if not python.is_file() or not (env / "pyvenv.cfg").is_file():
        raise SystemExit(f"A pasta {env} existe, mas nao e um ambiente Python completo (talvez uma instalacao "
                         "interrompida). Renomeie ou remova essa pasta e rode o instalador de novo.")

    environ = None
    if args.wheels:
        wheels = args.wheels.resolve()
        if not wheels.is_dir() or not any(wheels.glob("*.whl")):
            raise SystemExit(f"Pasta de wheels inexistente ou sem arquivos .whl: {wheels}")
        # Modo sem rede: ignora configuracoes e variaveis do pip que poderiam apontar para indices remotos.
        environ = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
        environ.update(PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1")

    def run(etapa, *cmd):
        try:
            subprocess.run([str(python), "-I", "-X", "utf8", *cmd], cwd=root, check=True, env=environ)
        except subprocess.CalledProcessError as exc:
            raise SystemExit(f"Falha na etapa '{etapa}' (codigo {exc.returncode}) com {python}.")

    run("verificar Python 3.11 64 bits em ambiente isolado",
        "-c", "import sys, struct; sys.exit(0 if sys.version_info[:2]==(3,11) "
        "and struct.calcsize('P')==8 and sys.prefix != sys.base_prefix else 1)")
    if subprocess.run([str(python), "-I", "-m", "pip", "--version"], capture_output=True).returncode != 0:
        # Ambiente criado sem pip (por exemplo, instalacao interrompida): recupera com o ensurepip local.
        run("recuperar o pip do ambiente", "-m", "ensurepip", "--upgrade")
    pip = ["-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt"]
    if args.wheels:
        pip += ["--no-index", "--find-links", str(wheels)]
    run("instalar dependencias", *pip)
    run("verificar dependencias (pip check)", "-m", "pip", "check")
    run("importar bibliotecas", "-c", "import numpy, openmm, pdbfixer, propka, scipy, MDAnalysis, gemmi")
    run("executar o programa", "scripts/prepare_pdb.py", "--version")
    print(f"Ambiente: {python}")
    print(f"Dependencias verificadas. Abra o Claude Code e use /{SKILL}.")


if __name__ == "__main__":
    main()
