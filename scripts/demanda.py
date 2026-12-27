#!/usr/bin/env python3
"""Cria e lista demandas numeradas (AAAA-NNN - Descrição) da skill receptor-docking-mfcc-prep.

Subcomandos: nova, listar, info. Saída em JSON no stdout; erros em JSON no stderr, código 2.
Pasta de demandas, na ordem: --demandas; chave "demandas" de
~/.claude/skill-config/receptor-docking-mfcc-prep.json; chave "demandas" de config.local.json
na raiz da skill. O arquivo fora da pasta da skill vale também para a cópia instalada como plugin.
"""
import argparse
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "receptor-docking-mfcc-prep"
SUBPASTAS = ("01-entrada", "02-processamento", "03-resultados", "04-relatorios", "05-validacao")
PADRAO = re.compile(r"^(\d{4})-(\d{3}) - .+$")
PROIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
TRAVA = ".demanda.lock"


class Erro(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Erro(f"Argumentos inválidos: {message}")


def emitir(dados):
    print(json.dumps(dados, ensure_ascii=False, indent=2))


def configuracoes():
    """Arquivos de configuração existentes, em ordem de prioridade: (arquivo, rótulo, origem)."""
    achados = []
    try:
        externa = Path.home() / ".claude" / "skill-config" / f"{SKILL}.json"
        if externa.is_file():
            achados.append((externa, f"skill-config/{SKILL}.json", "skill-config"))
    except RuntimeError:
        pass
    local = ROOT / "config.local.json"
    if local.is_file():
        achados.append((local, "config.local.json", "config.local.json"))
    return achados


def pasta_configurada():
    """Lê a chave 'demandas' do primeiro arquivo de configuração que a tiver."""
    sem_chave = None
    for cfg, rotulo, origem in configuracoes():
        try:
            dados = json.loads(cfg.read_text(encoding="utf-8-sig"))
        except OSError as exc:
            raise Erro(f"Não foi possível ler {rotulo}: {exc}")
        except ValueError as exc:
            raise Erro(f"{rotulo} não é JSON válido: {exc}")
        if not isinstance(dados, dict) or "demandas" not in dados:
            sem_chave = rotulo
            continue
        valor = dados["demandas"]
        if not isinstance(valor, str) or not valor.strip():
            raise Erro(f"{rotulo} precisa da chave 'demandas' com um caminho não vazio.")
        return Path(valor), origem
    if sem_chave:
        raise Erro(f"{sem_chave} precisa da chave 'demandas' com um caminho não vazio.")
    raise Erro("Pasta de demandas não definida. Informe --demandas ou crie "
               f"~/.claude/skill-config/{SKILL}.json a partir de config.example.json.")


def pasta_demandas(arg):
    if arg is not None:
        if not arg.strip():
            raise Erro("--demandas não pode ser vazio.")
        pasta, origem = Path(arg), "argumento"
    else:
        pasta, origem = pasta_configurada()
    pasta = pasta.expanduser().resolve()
    if pasta == ROOT or ROOT in pasta.parents:
        raise Erro("A pasta de demandas não pode ficar dentro da pasta da skill.")
    if pasta.exists() and not pasta.is_dir():
        raise Erro(f"O caminho de demandas não é uma pasta: {pasta}")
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


class Trava:
    """Trava exclusiva na pasta de demandas, para que duas chamadas não recebam o mesmo número."""

    def __init__(self, pasta, espera=15.0, validade=120.0):
        self.arq, self.espera, self.validade = pasta / TRAVA, espera, validade

    def __enter__(self):
        limite = time.monotonic() + self.espera
        while True:
            try:
                fd = os.open(self.arq, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.arq.stat().st_mtime > self.validade:
                        self.arq.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > limite:
                    raise Erro(f"Outra criação de demanda está em andamento ({self.arq}). Tente de novo.")
                time.sleep(0.1)

    def __exit__(self, *exc):
        try:
            self.arq.unlink()
        except FileNotFoundError:
            pass


def nova(args):
    pasta, _ = pasta_demandas(args.demandas)
    titulo = sanear(args.descricao)
    ano = datetime.date.today().year if args.ano is None else args.ano
    if not 1000 <= ano <= 9999:
        raise Erro("Ano inválido: use quatro dígitos.")
    ano = f"{ano:04d}"
    pasta.mkdir(parents=True, exist_ok=True)
    with Trava(pasta):
        numero = max((n for a, n, _ in existentes(pasta) if a == ano), default=0) + 1
        if numero > 999:
            raise Erro(f"Numeração de {ano} esgotada.")
        ident = f"{ano}-{numero:03d}"
        destino = pasta / f"{ident} - {titulo}"
        if destino.exists():
            raise Erro(f"A pasta já existe: {destino}")
        temp = pasta / f".criando-{ident}-{os.getpid()}"
        try:
            temp.mkdir()
            for sub in SUBPASTAS:
                (temp / sub).mkdir()
            (temp / "LEIAME.md").write_text(leiame(ident, titulo), encoding="utf-8")
            temp.rename(destino)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise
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
    parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True, parser_class=Parser)
    p = sub.add_parser("nova", help="cria a próxima demanda")
    p.add_argument("--descricao", required=True)
    p.add_argument("--ano", type=int)
    p.set_defaults(func=nova)
    sub.add_parser("listar", help="lista as demandas").set_defaults(func=listar)
    sub.add_parser("info", help="mostra a pasta de demandas em uso").set_defaults(func=info)
    for nome in ("nova", "listar", "info"):
        sub.choices[nome].add_argument("--demandas", help="pasta de demandas")
    try:
        args = parser.parse_args(argv)
        args.func(args)
    except Erro as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except OSError as exc:
        print(json.dumps({"erro": f"Falha de arquivo: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
