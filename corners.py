"""Transfer the original bias to open SKY130 compact models."""
from pathlib import Path
import re, subprocess, os
import numpy as np

os.chdir(Path(__file__).parent)
local=Path(".tools/Library/bin/ngspice_con.exe")
exe=str(local.resolve()) if local.exists() else "ngspice"
out=Path("corners")
out.mkdir(exist_ok=True)
bias=np.loadtxt("mos/drift.csv",delimiter=",",skiprows=1)[1,0]
rows=[]
for corner in ("tt","ss","ff"):
    header=["SKY130 nominal geometry", ".option scale=1u reltol=1e-5"]
    for prefix in ("","p"):
        path=Path(f"models/{prefix}{corner}.spice")
        # Upstream nominal cards multiply mismatch coefficients by zero.
        names=set(re.findall(r"sky130_fd_pr__\w+__\w+_slope\d*",path.read_text()))
        header.extend(f".param {name}=0" for name in sorted(names))
        header.append(f".include ../{path.as_posix()}")
    deck="\n".join(header)+f"""
Vg g 0 {bias}
Vd d 0 1.8
Xtest d g 0 0 sky130_fd_pr__nfet_01v8 W=10 L=1
Vdd vdd 0 1.8
Vin a 0 pulse(0 1.8 1n 100p 100p 2n 5n)
Xn y a 0 0 sky130_fd_pr__nfet_01v8 W=.65 L=.15
Xp y a vdd vdd sky130_fd_pr__pfet_01v8_hvt W=1 L=.15
Cload y 0 20f
.temp 25
.control
set wr_singlescale
set numdgt=12
dc temp -20 100 1
wrdata {corner}_thermal.dat i(Vd)
dc Vin 0 1.8 .001
wrdata {corner}_vtc.dat v(y)
tran 1p 5n
wrdata {corner}_wave.dat v(a) v(y)
quit
.endc
.end
"""
    (out/f"{corner}.cir").write_text(deck)
    files=[out/f"{corner}_{name}.dat" for name in ("thermal","vtc","wave")]
    for f in files: f.unlink(missing_ok=True)
    result=subprocess.run([exe,"-b",corner+".cir"],cwd=out,capture_output=True,text=True)
    (out/f"{corner}.log").write_text(result.stdout+result.stderr)
    if result.returncode or not all(f.exists() for f in files):
        raise RuntimeError(result.stderr[:600])
    (t,current),(a,y),(time,vin,vout)=[np.loadtxt(f).T for f in files]
    current=-current*1e6
    np.testing.assert_array_equal(t,np.arange(-20,101))
    if not np.all(current>0) or len(a)!=1801: raise ValueError(corner)
    slope=np.gradient(y,a)
    lo,hi=np.where(slope<=-1)[0][[0,-1]]
    vm=np.interp(0,a-y,a)
    def cross(z):
        k, j=np.where(np.diff(z>.9))[0]
        return np.array([time[q]+(.9-z[q])*np.diff(time)[q]/np.diff(z)[q] for q in (k,j)])
    delay=(cross(vout)-cross(vin))*1e12
    rows.append([corner,current[45],100*np.ptp(current)/current[45],vm,a[lo]-y[hi],y[lo]-a[hi],*delay])
    print(rows[-1])
np.savetxt(out/"results.csv",rows,delimiter=",",fmt="%s",comments="",
           header="corner,I25_uA,span_pct,trip_V,NML_V,NMH_V,fall_ps,rise_ps")
