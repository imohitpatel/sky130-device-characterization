"""DC sweeps and independent checks. All currents in A and voltages in V."""
from pathlib import Path
import os, subprocess, json
import numpy as np
import gdstk
from scipy.interpolate import RegularGridInterpolator
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.chdir(Path(__file__).parent)
local = Path(".tools/Library/bin/ngspice_con.exe")
spice = str(local.resolve()) if local.exists() else "ngspice"
plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,
    "axes.prop_cycle":plt.cycler(color=["#145576","#c44926","#17836e","#805090"]),
    "font.size":9,"axes.grid":True,"grid.alpha":.18})
for folder in ["diode","mos","inverter"]:
    Path(folder).mkdir(exist_ok=True)

def sweep(name, circuit, dc, signals, temp):
    path = Path(name)
    deck = f"{path.stem} at {temp} C\n{circuit}\n.temp {temp}\n.dc {dc}\n"
    path.with_suffix(".cir").write_text(deck+".end\n")
    batch = deck+f""".control
set numdgt=12
set wr_singlescale
run
wrdata {path.stem}.dat {signals}
quit
.endc
.end
"""
    Path(name+".dat").unlink(missing_ok=True)
    result = subprocess.run([spice,"-b"],input=batch,cwd=path.parent,
                            capture_output=True,text=True,check=True)
    if "Error" in result.stderr: raise RuntimeError(result.stderr)
    data = np.loadtxt(name+".dat").T
    if not np.isfinite(data).all(): raise ValueError(name)
    return data

def save(name, header, rows):
    np.savetxt(name+".csv", rows,delimiter=",",header=header,comments="",fmt="%.10g")

def plot(folder, labels):
    for axis,(x,y) in zip(axes,labels):
        axis.set(xlabel=x,ylabel=y)
        axis.legend(frameon=False,fontsize=8)
    fig.tight_layout()
    fig.savefig(folder+"/graph.png",dpi=210)
    plt.close(fig)

temps = [-20,25,60,100]
fig,axes = plt.subplots(1,2,figsize=(9,3.5))
currents = np.array([1e-5,1e-4,1e-3])
vf = []
for t in temps:
    v,i = sweep(f"diode/iv_{t}", """V1 a 0 0
D1 a 0 junction
.model junction D(Is=1e-12 N=1.5 Rs=4 Eg=1.11 Xti=3 Tnom=25)""",
                "V1 0 1 .0005","-i(V1)",t)
    np.testing.assert_allclose(v,np.linspace(0,1,2001),atol=1e-10)
    if np.any(np.diff(i)<=0): raise ValueError("Invalid diode sweep")
    vf.append(np.interp(currents,i,v))
    axes[0].semilogy(v[1:],i[1:]*1000,label=f"{t} °C")
vf = np.array(vf)
if np.any(np.diff(vf,axis=0)>=0): raise ValueError("Unexpected thermal slope")
slope = (vf[-1]-vf[0])/120
err = (vf-vf[0])/slope-20-np.array(temps)[:,None]
for j,current in enumerate(currents):
    axes[1].plot(temps,err[:,j],"o-",label=f"{current*1e6:g} µA")
save("diode/calibration","C,V10u,V100u,V1m,error10u_C,error100u_C,error1m_C",np.c_[temps,vf,err])
print("mV/C",slope*1000,"peak C",abs(err).max(axis=0))
plot("diode",[("Forward bias (V)","Current (mA)"),("Temperature (°C)","Two-point calibration error (°C)")])

fig,axes = plt.subplots(1,2,figsize=(9,3.5))
rows=[]
for t in temps:
    device = """Vg g 0 0
Vd d 0 1.8
M1 d g 0 0 nch W=10u L=1u
.model nch NMOS(level=1 vto=.5 kp=100u lambda=.04 tnom=25)"""
    g,i = sweep(f"mos/transfer_{t}",device,"Vg 0 1.8 .002","-i(Vd)",t)
    d,gate,ids = sweep(f"mos/output_{t}",device,"Vd 0 1.8 .005 Vg .9 1.5 .3","v(g) (-i(Vd))",t)
    fit = (g>.85)&(g<1.25)
    m,b = np.polyfit(g[fit],np.sqrt(i[fit]),1)
    vt = -b/m
    sat = (gate<1)&(d>1)
    a,c = np.polyfit(d[sat],ids[sat],1)
    lam = a/c
    beta = 2*m*m/(1+1.8*lam)
    test = gate>1.4
    x = np.minimum(d[test],1.5-vt)
    predicted = beta*((1.5-vt)*x-x*x/2)*(1+lam*d[test])
    rms = np.mean((predicted-ids[test])**2)**.5
    np.testing.assert_allclose(g,np.linspace(0,1.8,901),atol=1e-10)
    np.testing.assert_allclose(d,np.tile(np.linspace(0,1.8,361),3),atol=1e-10)
    if rms>=1e-8: raise ValueError("Extraction regression")
    rows.append([t,vt,beta,lam,rms])
    axes[0].plot(g,i*1e3,label=f"{t} °C")
    if t==25:
        for vg in [.9,1.2,1.5]:
            mask = np.isclose(gate,vg)
            axes[1].plot(d[mask],ids[mask]*1e3,label=f"{vg} V")
        axes[1].plot(d[test][::24],predicted[::24]*1000,"ko",ms=3,label="Prediction")
save("mos/extraction","C,Vth_V,beta_A_V2,lambda_per_V,test_RMSE_A",rows)
print(rows)
plot("mos",[("Gate bias (V)","Drain current at 1.8 V (mA)"),("Drain bias (V)","Drain current at 25 °C (mA)")])

fig,axes = plt.subplots(1,2,figsize=(9,3.5))
cell = gdstk.read_gds("sky/inv.gds").cells[0]
for layer,color,label in [(64,"#b7c9ee","Well"),(65,"#55bd90","Diffusion"),(66,"#ec7455","Poly"),(67,"#375877","Local wire"),(68,"#cdac3b","M1 pins")]:
    for p in cell.polygons:
        if p.layer==layer and p.datatype==(16 if layer==68 else 20):
            axes[0].fill(*p.points.T,color=color,alpha=.72,label=label)
            label=None
axes[0].set_aspect("equal")
axes[0].legend(frameon=False,fontsize=7)
boundary = next(p for p in cell.polygons if p.layer==81)
rows=[]
for path in sorted(Path("sky").glob("*.json")):
    lib = json.loads(path.read_text())
    np.testing.assert_allclose(boundary.area(),lib["area"])
    timing = lib["pin,Y"]["timing"]
    loads = np.arange(1,81)
    delays=[]
    for edge in ["rise","fall"]:
        table = timing[f"cell_{edge},del_1_7_7"]
        lookup = RegularGridInterpolator((table["index_1"],table["index_2"]),table["values"])
        delays.append(1000*lookup((.1,loads/1000)))
    worst = np.maximum(*delays)
    if np.any(np.diff(worst)<=0): raise ValueError("Check load table")
    rows.extend(zip([path.stem]*len(loads),loads,*delays,worst))
    print(path.stem,worst[19],loads[worst<=200][-1:] )
    axes[1].plot(loads,worst,label=path.stem)
axes[1].axhline(200,color="black",ls="--",lw=.8)
np.savetxt("inverter/timing.csv",rows,fmt="%s",delimiter=",",header="corner,load_fF,rise_ps,fall_ps,worst_ps",comments="")
plot("inverter",[("x (µm)","y (µm)"),("Load (fF)","Slower edge delay (ps)")])


# Pick a gate bias using the two extreme temperatures only.
curves = np.array([np.loadtxt(f"mos/transfer_{t}.dat")[:,1] for t in temps])
diff = curves[0]-curves[-1]
k, = np.where((g[:-1]>.65)&(diff[:-1]*diff[1:]<=0))[0]
bias = g[k]-diff[k]*(g[k+1]-g[k])/(diff[k+1]-diff[k])
def span(x):
    values = [np.interp(x,g,y)*1e6 for y in curves]
    return [x,*values,100*np.ptp(values)/values[1]]
checks = [span(x) for x in [bias-.025,bias,bias+.025,1.8]]
save("mos/drift","Vg_V,uA_cold,uA_25,uA_60,uA_hot,span_percent",checks)
print(np.array(checks))
fig,ax = plt.subplots(figsize=(7,3.4))
for t,y in zip(temps,curves):
    ax.plot(g,100*(y/curves[1]-1),label=f"{t} °C")
ax.axvline(bias,ls=":",color="black")
ax.set(xlim=(.75,1.2),ylim=(-24,24),xlabel="Gate bias (V)",ylabel="Current change from 25 °C (%)")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig("mos/crossover.png",dpi=200)

# Illustrate the 50% crossing method with generic devices.
bench = """Generic inverter, separate from SKY130
Vdd vdd 0 1.8
Vin a 0 pulse(0 1.8 1n 100p 100p 2n 5n)
Mp y a vdd vdd pm W=1u L=.15u
Mn y a 0 0 nm W=.65u L=.15u
.model pm pmos(level=1 vto=-.55 kp=45u)
.model nm nmos(level=1 vto=.5 kp=100u)
Cload y 0 20f
.tran 1p 5n
.control
set wr_singlescale
run
wrdata wave.dat v(a) v(y)
quit
.endc
.end
"""
Path("inverter/example.cir").write_text(bench)
Path("inverter/wave.dat").unlink(missing_ok=True)
subprocess.run([spice,"-b","example.cir"],cwd="inverter",check=True,capture_output=True)
time,vin,vout = np.loadtxt("inverter/wave.dat").T
def crossings(v):
    k = np.where(np.diff(v>.9))[0]
    return time[k]+(.9-v[k])*np.diff(time)[k]/np.diff(v)[k]
delay = (crossings(vout)-crossings(vin))*1e12
if len(delay)!=2 or min(delay)<=0: raise ValueError("Check transient")
save("inverter/example","fall_ps,rise_ps",[delay])
fig,ax=plt.subplots(figsize=(7,3))
ax.plot(time*1e9,vin,label="A")
ax.plot(time*1e9,vout,label="Y")
ax.axhline(.9,color="grey",ls=":")
ax.set(xlabel="Time (ns)",ylabel="Voltage (V)",title="Generic Level 1 inverter at 20 fF")
ax.legend()
fig.tight_layout()
fig.savefig("inverter/wave.png",dpi=180)

