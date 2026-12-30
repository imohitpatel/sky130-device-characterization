"""Independent checks. Run from project root after run.py."""
from pathlib import Path
import subprocess, tempfile, json
import numpy as np

exe = Path(".tools/Library/bin/ngspice_con.exe")
spice = str(exe.resolve()) if exe.exists() else "ngspice"
out = Path("audit")
out.mkdir(exist_ok=True)
bias = np.loadtxt("mos/drift.csv",delimiter=",",skiprows=1)[1,0]
deck = ["Direct temperature sweep",Path("diode/iv_25.cir").read_text().splitlines()[3],
        Path("mos/transfer_25.cir").read_text().splitlines()[4]]
signals = []
for n,current in enumerate(["10u","100u","1m"]):
    deck.extend([f"I{n} 0 a{n} {current}",f"D{n} a{n} 0 junction"])
    signals.append(f"v(a{n})")
for n,v in enumerate([bias-.025,bias,bias+.025]):
    deck.extend([f"Vg{n} g{n} 0 {v}",f"Vd{n} d{n} 0 1.8",
                 f"M{n} d{n} g{n} 0 0 nch W=10u L=1u"])
    signals.append(f"i(Vd{n})")
deck.extend([".options reltol=1e-8 abstol=1e-15 vntol=1e-10",".dc temp -20 100 1",
             ".control","set numdgt=14","set wr_singlescale","run",
             "wrdata test.dat "+" ".join(signals),"quit",".endc",".end"])
(out/"direct.cir").write_text("\n".join(deck)+"\n")
with tempfile.TemporaryDirectory(dir=out) as tmp:
    subprocess.run([spice,"-b",str((out/"direct.cir").resolve())],cwd=tmp,check=True,capture_output=True)
    data = np.loadtxt(Path(tmp)/"test.dat")
t = data[:,0]
np.testing.assert_allclose(t,np.arange(-20,101))
v = data[:,1:4]
i = -data[:,4:]*1e6
err = -20+120*(v-v[0])/(v[-1]-v[0])-t[:,None]
np.savetxt(out/"temperature.csv",np.c_[t,v,err,i],delimiter=",",comments="",
           header="C,V10u,V100u,V1m,err10u_C,err100u_C,err1m_C,low_uA,nom_uA,high_uA")
print("peak abs error and T",abs(err).max(axis=0),t[abs(err).argmax(axis=0)])
print("span %, T min",100*np.ptp(i,axis=0)/i[45],t[i.argmin(axis=0)])
print("max discrepancy V",abs(v[[0,45,80,120]]-np.loadtxt("diode/calibration.csv",delimiter=",",skiprows=1)[:,1:4]).max())
print("current min",i.min(axis=0))
# Use successive 1D interpolations rather than SciPy.
rows=[]
for path in sorted(Path("sky").glob("*.json")):
    pin = json.loads(path.read_text())["pin,Y"]
    for slew in [50,100,200,500]:
        load = np.arange(1,81)
        def delay(edge):
            tab=pin["timing"]["cell_"+edge+",del_1_7_7"]
            x,y = tab["index_1"],tab["index_2"]
            if not (x[0]<=slew/1000<=x[-1] and y[0]<=.001 and y[-1]>=.08): raise ValueError("Extrapolation")
            values=[np.interp(slew/1000,x,z) for z in np.array(tab["values"]).T]
            return 1000*np.interp(load/1000,y,values)
        worst=np.maximum(delay("rise"),delay("fall"))
        if slew==100:
            original=np.loadtxt("inverter/timing.csv",delimiter=",",skiprows=1,dtype=str)
            np.testing.assert_allclose(worst,original[original[:,0]==path.stem,4].astype(float))
        rows.append([path.stem,slew,worst[19],max(load[worst<=200],default=0)])
np.savetxt(out/"slew.csv",rows,delimiter=",",fmt="%s",comments="",header="corner,slew_ps,worst20fF_ps,limit_fF")
print(*rows,sep="\n")

# One factor at a time. These offsets are illustrative, not process statistics.
def simulate(text,filename):
    with tempfile.TemporaryDirectory(dir=out) as work:
        result=subprocess.run([spice,"-b"],input=text,cwd=work,text=True,capture_output=True,check=True)
        if "Error" in result.stderr:
            raise RuntimeError(result.stderr)
        return np.loadtxt(Path(work)/filename)

base=(out/"direct.cir").read_text()
stress=[]
for vt in [.475,.5,.525]:
    raw=simulate(base.replace("vto=.5",f"vto={vt}"),"test.dat")
    y=-raw[:,5]*1e6
    stress.append([vt,y[45],100*np.ptp(y)/y[45],t[y.argmin()]])
np.savetxt(out/"threshold.csv",stress,delimiter=",",header="VTO_V,I25_uA,span_pct,min_C",comments="")
print("VTO",stress)
# Freeze the nominal calibration. Add an unknown signed current offset afterwards.
for sign in [-1,1]:
    trial=base
    for n in range(3):
        trial=trial.replace(f"D{n} a",f"Ierr{n} 0 a{n} {sign*100}n\nD{n} a")
    x=simulate(trial,"test.dat")[:,1:4]
    errors=-20+120*(x-v[0])/(v[-1]-v[0])-t[:,None]
    np.savetxt(out/f"offset_{sign}.csv",np.c_[t,errors],delimiter=",",header="C,err10u_C,err100u_C,err1m_C",comments="")
    print("100nA sign",sign,abs(errors).max(axis=0))
steps=[]
for step in [1,.5,.25]:
    text=Path("inverter/example.cir").read_text().replace(".tran 1p 5n",f".tran {step}p 5n 0 {step}p")
    ts,a,y=simulate(text,"wave.dat").T
    def cross(trace):
        ids=np.where(np.diff(trace>.9))[0]
        return [np.interp(.9,trace[k:k+2][::s],ts[k:k+2][::s]) for k in ids for s in [1 if trace[k]<trace[k+1] else -1]]
    steps.append([step,*((np.array(cross(y))-cross(a))*1e12)])
print("step",steps)
np.savetxt(out/"step.csv",steps,delimiter=",",header="max_step_ps,fall_ps,rise_ps",comments="")


# Use one additional calibration reading at 40 C. Evaluate only unseen temperatures.
train=np.isin(t,[-20,40,100])
def calibration(volts):
    return np.column_stack([np.polyval(np.polyfit(v[train,k],t[train],2),volts[:,k])-t for k in range(3)])
quad=calibration(v)
stress=[]
for sign in [-1,1]:
    old=np.loadtxt(out/f"offset_{sign}.csv",delimiter=",",skiprows=1)[:,1:]
    shifted=v[0]+(old+t[:,None]+20)*(v[-1]-v[0])/120
    stress.append(calibration(shifted))
np.savetxt(out/"quadratic.csv",np.c_[t,train,quad,*stress],delimiter=",",comments="",
           header="C,fit,nom10,nom100,nom1000,minus10,minus100,minus1000,plus10,plus100,plus1000")
