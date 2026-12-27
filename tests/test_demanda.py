"""Testes de scripts/demanda.py com caminhos contendo espaços, acentos, # e colchetes."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "demanda.py"


def rodar(script, *args, casa=None):
    """Executa o script. Com `casa`, a pasta do usuário passa a ser essa (isola ~/.claude/skill-config)."""
    env = dict(os.environ, HOME=str(casa), USERPROFILE=str(casa)) if casa else None
    r = subprocess.run([sys.executable, "-X", "utf8", str(script), *args],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    saida = json.loads(r.stdout) if r.returncode == 0 else json.loads(r.stderr)
    return r.returncode, saida


class Demandas(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name) / "# Projetos [skill] ação teste"
        self.dem = self.base / "demandas"

    def tearDown(self):
        self._tmp.cleanup()

    def nova(self, descricao, *extra, pasta=None):
        return rodar(SCRIPT, "nova", "--descricao", descricao, "--demandas", str(pasta or self.dem), *extra)

    def test_numeracao_sequencial(self):
        c1, s1 = self.nova("Primeira", "--ano", "2026")
        c2, s2 = self.nova("Segunda", "--ano", "2026")
        self.assertEqual((c1, c2), (0, 0))
        self.assertEqual((s1["id"], s2["id"]), ("2026-001", "2026-002"))

    def test_anos_independentes(self):
        self.nova("A", "--ano", "2026")
        self.nova("B", "--ano", "2026")
        _, s = self.nova("C", "--ano", "2027")
        self.assertEqual(s["id"], "2027-001")

    def test_ignora_pastas_fora_do_padrao(self):
        self.dem.mkdir(parents=True)
        for nome in ("2026-007 - x", "rascunho", "2026-9 - errado", "2026-010"):
            (self.dem / nome).mkdir()
        _, s = self.nova("Nova", "--ano", "2026")
        self.assertEqual(s["id"], "2026-008")

    def test_estrutura_criada(self):
        _, s = self.nova("Receptor ação", "--ano", "2026")
        p = Path(s["pasta"])
        self.assertEqual(p.name, "2026-001 - Receptor ação")
        for sub in ("01-entrada", "02-processamento", "03-resultados", "04-relatorios", "05-validacao"):
            self.assertTrue((p / sub).is_dir(), sub)
        texto = (p / "LEIAME.md").read_text(encoding="utf-8")
        self.assertIn("- Estado: Planejada", texto)
        self.assertIn("- Skill: receptor-docking-mfcc-prep", texto)

    def test_saneamento(self):
        _, s = self.nova("a/b:c*?", "--ano", "2026")
        self.assertTrue(Path(s["pasta"]).name.endswith(" - abc"))
        codigo, erro = self.nova('/:*?"<>|', "--ano", "2026")
        self.assertEqual(codigo, 2)
        self.assertIn("erro", erro)

    def test_recusa_pasta_dentro_da_skill(self):
        alvo = ROOT / "demandas-teste"
        codigo, erro = self.nova("X", pasta=alvo)
        self.assertEqual(codigo, 2)
        self.assertFalse(alvo.exists())

    def copia_isolada(self):
        """Cópia do script em outra pasta, com uma pasta de usuário vazia (sem skill-config)."""
        skill = self.base / "skill"
        (skill / "scripts").mkdir(parents=True)
        shutil.copy2(SCRIPT, skill / "scripts" / "demanda.py")
        self.casa = self.base / "casa ção"
        self.casa.mkdir()
        return skill, skill / "scripts" / "demanda.py"

    def config_externa(self, conteudo, encoding="utf-8"):
        pasta = self.casa / ".claude" / "skill-config"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "receptor-docking-mfcc-prep.json").write_text(conteudo, encoding=encoding)

    def test_sem_config(self):
        _, script = self.copia_isolada()
        codigo, erro = rodar(script, "nova", "--descricao", "X", casa=self.casa)
        self.assertEqual(codigo, 2)
        self.assertIn("config.example.json", erro["erro"])
        self.assertIn("skill-config", erro["erro"])

    def test_config_local(self):
        skill, script = self.copia_isolada()
        (skill / "config.local.json").write_text(json.dumps({"demandas": str(self.dem)}), encoding="utf-8")
        codigo, s = rodar(script, "info", casa=self.casa)
        self.assertEqual(codigo, 0)
        self.assertEqual(s["origem"], "config.local.json")
        self.assertEqual(Path(s["demandas"]), self.dem.resolve())
        codigo, s = rodar(script, "nova", "--descricao", "Via config", "--ano", "2026", casa=self.casa)
        self.assertEqual((codigo, s["id"]), (0, "2026-001"))

    def test_config_externa(self):
        """O arquivo de ~/.claude/skill-config vale sem config.local.json e tem prioridade sobre ele."""
        skill, script = self.copia_isolada()
        self.config_externa(json.dumps({"demandas": str(self.dem)}), encoding="utf-8-sig")
        codigo, s = rodar(script, "info", casa=self.casa)
        self.assertEqual((codigo, s["origem"]), (0, "skill-config"))
        self.assertEqual(Path(s["demandas"]), self.dem.resolve())
        outra = self.base / "outra [local]" / "demandas"
        (skill / "config.local.json").write_text(json.dumps({"demandas": str(outra)}), encoding="utf-8")
        codigo, s = rodar(script, "nova", "--descricao", "Via skill-config", "--ano", "2026", casa=self.casa)
        self.assertEqual((codigo, s["id"]), (0, "2026-001"))
        self.assertEqual(Path(s["pasta"]).parent, self.dem.resolve())
        self.assertFalse(outra.exists())
        codigo, s = rodar(script, "info", "--demandas", str(outra), casa=self.casa)
        self.assertEqual((codigo, s["origem"]), (0, "argumento"))

    def test_config_externa_sem_demandas_usa_local(self):
        skill, script = self.copia_isolada()
        self.config_externa(json.dumps({"python": "C:\\env\\Scripts\\python.exe"}))
        codigo, erro = rodar(script, "info", casa=self.casa)
        self.assertEqual(codigo, 2)
        self.assertIn("skill-config", erro["erro"])
        self.assertIn("'demandas'", erro["erro"])
        (skill / "config.local.json").write_text(json.dumps({"demandas": str(self.dem)}), encoding="utf-8")
        codigo, s = rodar(script, "info", casa=self.casa)
        self.assertEqual((codigo, s["origem"]), (0, "config.local.json"))

    def test_config_externa_invalida(self):
        skill, script = self.copia_isolada()
        (skill / "config.local.json").write_text(json.dumps({"demandas": str(self.dem)}), encoding="utf-8")
        for conteudo, trecho in (("{ruim", "JSON válido"), ('{"demandas": ""}', "'demandas'")):
            self.config_externa(conteudo)
            codigo, erro = rodar(script, "info", casa=self.casa)
            self.assertEqual(codigo, 2, conteudo)
            self.assertIn(trecho, erro["erro"])
            self.assertIn("skill-config", erro["erro"])

    def test_listar(self):
        self.nova("Um", "--ano", "2026")
        _, s2 = self.nova("Dois", "--ano", "2026")
        leiame = Path(s2["pasta"]) / "LEIAME.md"
        leiame.write_text(leiame.read_text(encoding="utf-8").replace("Estado: Planejada", "Estado: Concluída"),
                          encoding="utf-8")
        _, lista = rodar(SCRIPT, "listar", "--demandas", str(self.dem))
        self.assertEqual([d["id"] for d in lista], ["2026-001", "2026-002"])
        self.assertEqual([d["estado"] for d in lista], ["Planejada", "Concluída"])
        self.assertEqual(lista[1]["titulo"], "Dois")

    def test_concorrencia_ids_unicos(self):
        procs = [subprocess.Popen([sys.executable, "-X", "utf8", str(SCRIPT), "nova", "--descricao", f"Paralela {i}",
                                   "--demandas", str(self.dem), "--ano", "2026"],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(6)]
        ids = []
        for p in procs:
            out, _ = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0)
            ids.append(json.loads(out.decode("utf-8"))["id"])
        self.assertEqual(sorted(ids), [f"2026-{n:03d}" for n in range(1, 7)])
        self.assertFalse(any(p.name.startswith(".") for p in self.dem.iterdir()))

    def test_ano_invalido_e_argumentos(self):
        codigo, erro = self.nova("X", "--ano", "0")
        self.assertEqual(codigo, 2)
        self.assertIn("Ano", erro["erro"])
        codigo, erro = rodar(SCRIPT, "nova")
        self.assertEqual(codigo, 2)
        self.assertIn("Argumentos inválidos", erro["erro"])

    def test_config_invalida(self):
        skill, script = self.copia_isolada()
        cfg = skill / "config.local.json"
        for conteudo, trecho in (("{ruim", "JSON válido"), ('{"demandas": null}', "'demandas'"), ('{"demandas": ""}', "'demandas'")):
            cfg.write_text(conteudo, encoding="utf-8")
            codigo, erro = rodar(script, "info", casa=self.casa)
            self.assertEqual(codigo, 2, conteudo)
            self.assertIn(trecho, erro["erro"])

    def test_demandas_aponta_para_arquivo(self):
        self.base.mkdir(parents=True)
        arquivo = self.base / "nao-e-pasta.txt"
        arquivo.write_text("x", encoding="utf-8")
        codigo, erro = self.nova("X", pasta=arquivo)
        self.assertEqual(codigo, 2)
        self.assertIn("não é uma pasta", erro["erro"])

    def test_pastas_independentes(self):
        outra = self.base / "outra pasta [b]" / "demandas"
        self.nova("A1", "--ano", "2026")
        self.nova("A2", "--ano", "2026")
        _, b = self.nova("B1", "--ano", "2026", pasta=outra)
        self.assertEqual(b["id"], "2026-001")
        self.assertEqual(sorted(p.name for p in outra.iterdir()), ["2026-001 - B1"])
        self.assertEqual(len(list(self.dem.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
