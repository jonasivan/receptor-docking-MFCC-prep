#!/usr/bin/env python3
"""Cria e lista demandas numeradas (AAAA-NNN - Descrição) da skill receptor-docking-mfcc-prep.

Subcomandos: nova, listar, info. Saída em JSON no stdout; erros em JSON no stderr, código 2.
Pasta de demandas: --demandas > chave "demandas" de config.local.json na raiz da skill.
"""
import argparse
import datetime
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "receptor-docking-mfcc-prep"
SUBPASTAS = ("01-entrada", "02-processamento", "03-resultados", "04-relatorios", "05-validacao")
PADRAO = re.compile(r"^(\d{4})-(\d{3}) - .+$")
PROIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class Erro(Exception):
    pass


def emitir(dados):
    print(json.dumps(dados, ensure_ascii=False, indent=2))


def pasta_demandas(arg):
    if arg:
        pasta, origem = Path(arg), "argumento"
    else:
        cfg = ROOT / "config.local.json"
        if not cfg.is_file():
            raise Erro("Pasta de demandas não definida. Informe --demandas ou crie config.local.json "
                       "na pasta da skill a partir de config.example.json.")
        try:
            valor = json.loads(cfg.read_text(encoding="utf-8"))["demandas"]
        except (ValueError, KeyError, TypeError) as exc:
            raise Erro(f"config.local.json inválido: falta a chave 'demandas' ({exc}).")
        pasta, origem = Path(valor), "config.local.json"
    pasta = pasta.expanduser().resolve()
    if pasta == ROOT or ROOT in pasta.parents:
        raise Erro("A pasta de demandas não pode ficar dentro da pasta da skill.")
    return pasta, origem


def sanear(texto):
    limpo = re.sub(r"\s+", " ", PROIBIDOS.sub("", texto)).strip()[:60].rstrip(" .")
    if not limpo:
        raise Erro("Descrição vazia depois de remover caracteres não permitidos.")
    return limpo


def existentes(pasta):
    if not pasta.is_dir():
        return []
    itens = []
    for p in pasta.iterdir():
        m = PADRAO.match(p.name)
        if p.is_dir() and m:
            itens.append((m.group(1), int(m.group(2)), p))
    return sorted(itens)


def commit():
    try:
        rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        if rev.returncode != 0:
            return "indisponível"
        sujo = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                              capture_output=True, text=True, timeout=10)
        return rev.stdout.strip() + (" (alterações locais)" if sujo.stdout.strip() else "")
    except Exception:
        return "indisponível"


def versao():
    arq = ROOT / "VERSION"
    return arq.read_text(encoding="utf-8").strip() if arq.is_file() else "desconhecida"


def leiame(ident, titulo):
    agora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    secoes = ("Arquivos de entrada", "Parâmetros", "Procedimentos executados", "Decisões", "Resultados",
              "Validações", "Limitações", "Pendências")
    linhas = [f"# {ident} - {titulo}", "",
              f"- Identificador: {ident}", f"- Título: {titulo}", "- Objetivo: —",
              f"- Criada em: {agora}", f"- Última atualização: {agora}", f"- Skill: {SKILL}",
              f"- Versão da skill: {versao()}", f"- Commit: {commit()}",
              f"- Ambiente de execução: Python {platform.python_version()}, {platform.platform()}",
              "- Estado: Planejada", ""]
    for s in secoes:
        linhas += [f"## {s}", "", "—", ""]
    return "\n".join(linhas)


def nova(args):
    pasta, _ = pasta_demandas(args.demandas)
    titulo = sanear(args.descricao)
    ano = args.ano or datetime.date.today().year
    if not 1000 <= ano <= 9999:
        raise Erro("Ano inválido.")
    ano = f"{ano:04d}"
    numero = max((n for a, n, _ in existentes(pasta) if a == ano), default=0) + 1
    if numero > 999:
        raise Erro(f"Numeração de {ano} esgotada.")
    ident = f"{ano}-{numero:03d}"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{ident} - {titulo}"
    try:
        destino.mkdir(exist_ok=False)
    except FileExistsError:
        raise Erro(f"A pasta já existe: {destino}")
    for sub in SUBPASTAS:
        (destino / sub).mkdir()
    (destino / "LEIAME.md").write_text(leiame(ident, titulo), encoding="utf-8")
    emitir({"id": ident, "pasta": str(destino)})


def listar(args):
    pasta, _ = pasta_demandas(args.demandas)
    saida = []
    for ano, n, p in existentes(pasta):
        estado = None
        arq = p / "LEIAME.md"
        if arq.is_file():
            m = re.search(r"^- Estado:\s*(.+?)\s*$", arq.read_text(encoding="utf-8"), re.M)
            estado = m.group(1) if m else None
        saida.append({"id": f"{ano}-{n:03d}", "titulo": p.name.split(" - ", 1)[1], "estado": estado, "pasta": str(p)})
    emitir(saida)


def info(args):
    pasta, origem = pasta_demandas(args.demandas)
    emitir({"demandas": str(pasta), "origem": origem})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True)
    p = sub.add_parser("nova", help="cria a próxima demanda")
    p.add_argument("--descricao", required=True)
    p.add_argument("--ano", type=int)
    p.set_defaults(func=nova)
    sub.add_parser("listar", help="lista as demandas").set_defaults(func=listar)
    sub.add_parser("info", help="mostra a pasta de demandas em uso").set_defaults(func=info)
    for nome in ("nova", "listar", "info"):
        sub.choices[nome].add_argument("--demandas", help="pasta de demandas")
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except Erro as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
