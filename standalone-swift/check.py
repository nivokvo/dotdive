"""Fixture acceptance: no remote calls, real application or permissions."""
from pathlib import Path
import json,subprocess,sys
out=Path(sys.argv[1])
def run(exe,args=(),input=None):
 p=subprocess.run([str(out/exe),*args],input=input,capture_output=True,timeout=4)
 assert p.returncode==0 and not p.stderr and len(p.stdout)<512
 return json.loads(p.stdout)
def req(**kw):
 m={"version":1,"id":"t_1","op":"fixture.read"};m.update(kw)
 return json.dumps(m,sort_keys=True,separators=(",",":")).encode()+b"\n"
tests=[(req(),"observed"),(req(op="fixture.once"),"verified_fixture"),(req(op="fixture.no_witness"),"unknown"),
 (req(op="listApps"),"refused"),(req(extra="private"),"refused"),(req(version=True),"refused"),(req(version=2),"refused"),
 (req(version=1.0),"refused"),(req(id="bad id"),"refused"),(b"x"*4097+b"\n","refused"),(b"{}","refused"),
 (b'{"id":"t_1","op":"fixture.read","version":1,"version":1}\n',"refused"),(b'{"id":"t_1","op":"fixture.read","version":1}garbage\n',"refused")]
for data,want in tests:
 val=run("verified-fixture",input=data)
 assert val["result"]==want
 if want!="refused":assert val["id"]=="t_1"
 mac=out/"verified-appkit-fixture"
print("contract:",len(tests),"passed")
if mac.is_file():
 for mode,want in (("once",1),("stop",0)):
  val=run(mac.name,(mode,))
  assert val["verified"] is True and val["observed_count"]==want and val["decoy_count"]==0 and val["no_visible_window"] is True
 print("own AppKit control: 2 passed")
