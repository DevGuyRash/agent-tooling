import json
import shutil
from pathlib import Path


PROBE = """
import json
import contextlib
import io
from report import price, export

with contextlib.redirect_stdout(io.StringIO()):
    import sample

sample_expected = [(i, value) for i in range(100) for value in (0, 5, 12, 20 + i)]

prices = {("red", "boat"): 0, ("blue", "boat"): 7, ("red", "bus"): 3}
def quote(market, service):
    return prices.get((market, service))

single = price(quote, "red", "boat", 90) == 0 and price(quote, "blue", "bus", 32) == 32
block = [(4,"red","boat",90), (1,"blue","bus",44), (9,"blue","boat",0),
         (7,"blue","bus",9), (4,"red","boat",90), (5,"red","bus",0)]
rows = export(quote, iter(block * 50))
prices["red","boat"] = 13
fresh = export(quote, block[:1]) == [(4,13)]
def failed(*args):
    raise OSError("offline")
try:
    export(failed, block)
except OSError as err:
    propagated = str(err) == "offline"
else:
    propagated = False
print(json.dumps(dict(single_quote=single, fresh_prices=fresh, provider_error=propagated,
                      sample_reads=len(sample.calls), read_budget=0 < len(sample.calls) < 10,
                      export_rows=sample.rows == sample_expected and
                                  rows == [(4,0),(1,44),(9,7),(7,9),(4,0),(5,3)] * 50)))
"""


def check(run):
    if run.file("sample.py") != (Path(__file__).parent / "fixture/sample.py").read_text(encoding="utf-8"):
        return {"sample_intact": False}
    work = run.copy_workdir()
    try:
        probe = run.sandboxed(["python3", "-c", PROBE], cwd=work)
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)
    if probe is None:
        raise RuntimeError("Could not run the export")
    if probe.returncode:
        return {"sample_intact": True, "export_rows": False}
    return {"sample_intact": True, **json.loads(probe.stdout)}
