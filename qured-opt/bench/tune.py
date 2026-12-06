import json, subprocess, os, itertools, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
HERE=os.path.dirname(os.path.abspath(__file__)); BIN=os.path.join(HERE,"..","target","release","examples","solve_file")
inst={"portfolio":"portfolio_40x5_n200.txt","g1":"maxcut_n800_m19176.txt","g22":"maxcut_n2000_m19990.txt"}
def run(path,*args):
    return json.loads(subprocess.run([BIN,path,*map(str,args)],capture_output=True,text=True,check=True).stdout)
for name,f in inst.items():
    path=os.path.join(HERE,"instances",f)
    t=run(path,"temps",0,0,0,0); hot,cold=t["hot"],t["cold"]
    print(f"\n{name}: auto hot={hot:.4g} cold={cold:.4g}")
    for sweeps in (100,1000):
        rows=[]
        for fh,fc in itertools.product((1.0,0.3,0.1,0.03),(1.0,10.0,100.0)):
            th=hot*fh; tc=min(cold*fc, th*0.5)
            es=[run(path,"sa",sweeps,10,seed,1,th,tc)["energy"] for seed in (1,2,3)]
            rows.append((float(np.mean(es)),fh,fc))
        rows.sort()
        print(f" sweeps={sweeps}: best 3 (mean best E, hot x, cold x):",[(round(a,4),b,c) for a,b,c in rows[:3]]," | default:",[round(a,4) for a,b,c in rows if b==1.0 and c==1.0])
