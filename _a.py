import numpy as np,time,sys
from snapsim import DECKS,Brain
from snapsim.decks import JUDGE
from snapsim.model import load,export
B={k:Brain(list(export(load(f"pretrained/{k}.pt")[0],None))) for k in("v11","v8")}
no=(9.0,-9.0);A=list(JUDGE.values());N=[d for k,d in DECKS.items() if k not in JUDGE];ALL=list(DECKS.values())
def r(x):x=(np.sign(np.array(x))+1)/2;return "%.1f %% ±%.1f"%(100*x.mean(),196*x.std()/len(x)**.5)
def pr(x):
    m=((np.sign(np.array(x))+1)/2).reshape(-1,2).mean(1);return "%.1f %% ±%.1f"%(100*m.mean(),196*m.std()/len(m)**.5)
b=B["v8"]
for k,d in JUDGE.items():
    print("force du deck",k,r(b.cubes(b,no,b,b,no,[d],ALL,300,changed=0,seed=1,foes=N)),flush=True)
K={"normal":N,"arishem":A}
for name,d in K.items():
    t=time.time();print("réflexion plus large (48 mondes contre 16),",name,pr(b.cubes(b,no,b,b,no,d,ALL,400,changed=0,seed=5,mine=(16,48,1,6),back=True)),"%.0f s"%(time.time()-t),flush=True)
    print("réflexion faible (4 mondes, 6 plans),",name,pr(b.cubes(b,no,b,b,no,d,ALL,400,changed=0,seed=6,mine=(6,4,1,6),back=True)),flush=True)
    print("v11 contre v8,",name,pr(B["v11"].cubes(B["v11"],no,b,b,no,d,ALL,400,changed=0,seed=7,back=True)),flush=True)
print("FINI")
