"""Registra o resultado observado do unittest e hashes de arquivos da versão."""
from pathlib import Path
import json,datetime,importlib.metadata as md,platform,sys,unittest,hashlib,time,io
base=Path(__file__).resolve().parents[1]
suite=unittest.defaultTestLoader.discover(str(base/'tests'))
class Results(unittest.TextTestResult):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        self.passed=[]
    def addSuccess(self,test):
        self.passed.append(test.id())
        super().addSuccess(test)
start=time.monotonic()
log=io.StringIO()
r=unittest.TextTestRunner(stream=log,verbosity=2,resultclass=Results).run(suite)
out=base/'validation'
out.mkdir(exist_ok=True)
(out/'tests.txt').write_text(log.getvalue(),encoding='utf-8')
result=dict(tests_run=r.testsRun,failures=len(r.failures),errors=len(r.errors),skipped=len(r.skipped),
            passed=r.passed,duration_seconds=round(time.monotonic()-start,3),
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            python=platform.python_version(),versions={n:md.version(n) for n in ('numpy','openmm','pdbfixer','scipy','MDAnalysis','propka')},
            sha256={f.relative_to(base).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
                    for folder in ('scripts','tests') for f in (base/folder).glob('*.py')})
(out/'results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(log.getvalue()[-1500:])
sys.exit(0 if r.wasSuccessful() and r.testsRun and not r.skipped else 1)
