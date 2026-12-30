"""Produce the PDF, web narrative and revision notes from the same simulation data."""
from pathlib import Path
import os, textwrap, json, hashlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import diagrams

os.chdir(Path(__file__).parent)
def read(name):
    return np.loadtxt(name+".csv",delimiter=",",skiprows=1)
plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":9,
    "axes.prop_cycle":plt.cycler(color=["#106780","#c24a25","#158363","#6e5091"])})
def figure():
    return plt.subplots(1,2,figsize=(10,3.7),layout="constrained")
def save(folder):
    for ax in axes:
        ax.grid(alpha=.16)
        ax.legend(frameon=False,fontsize=8)
    fig.savefig(folder+"/revision.png",dpi=170)
    plt.close(fig)

data=read("audit/temperature")
t=data[:,0]
bias=read("mos/drift")[1]
nom=data[:,8]
span=100*np.ptp(nom)/nom[45]
pvt=np.loadtxt("corners/results.csv",delimiter=",",skiprows=1,dtype=str)
values=pvt[:,1:].astype(float)
fig,axes=figure()
for j,col in enumerate(data[:,7:].T):
    axes[0].plot(t,col,label=["−25 mV","Original bias","+25 mV"][j])
axes[0].set(xlabel="Temperature (°C)",ylabel="Level 1 current (µA)")
for corner in pvt[:,0]:
    temp,amps=np.loadtxt(f"corners/{corner}_thermal.dat").T
    axes[1].plot(temp,-amps*1e6,label=corner.upper())
axes[1].set(xlabel="Temperature (°C)",ylabel="SKY130 current (µA)")
save("mos")
q=read("audit/quadratic")
valid=q[:,1]==0
peak=abs(data[:,4:7]).max(axis=0)
corrected=abs(q[valid,2:5]).max(axis=0)
offset=abs(q[valid,5:]).max(axis=0).reshape(2,3).max(axis=0)
fig,axes=figure()
for k,label in enumerate(["10 µA","100 µA","1 mA"]):
    axes[0].plot(t,data[:,4+k],label=label)
    axes[1].plot(t,q[:,2+k],label=label)
    axes[1].scatter(t[~valid],q[~valid,2+k],color="black",s=12)
for ax,title in zip(axes,["Two-point fit","Three-point fit • dots mark calibration"]):
    ax.set(xlabel="Temperature (°C)",ylabel="Error (°C)",title=title)
save("diode")
slew=np.loadtxt("audit/slew.csv",skiprows=1,delimiter=",",dtype=str)
limits=slew[:,3].astype(int).reshape(-1,4).min(axis=0)
fig,axes=figure()
for row in pvt:
    a,y=np.loadtxt(f"corners/{row[0]}_vtc.dat").T
    axes[0].plot(a,y,label=row[0].upper())
axes[0].set(xlabel="Input (V)",ylabel="Output (V)",title="Schematic • 1.8 V, 25 °C")
for name in np.unique(slew[:,0]):
    d=slew[slew[:,0]==name,1:].astype(float)
    axes[1].plot(d[:,0],d[:,2],"o-",label=name)
axes[1].set(xlabel="Input transition (ps)",ylabel="Maximum passing load (fF)",title="Library • 200 ps budget")
save("inverter")

old=abs(read("diode/calibration")[:,4]).max()
stress=read("audit/threshold")
notes=[
("mos","Does low drift mean the right current?",
f"I picked {bias[0]:.5f} V where the cold and hot currents matched. Across four temperatures the range was {bias[-1]:.3f}% of the 25 °C current. That comparison missed the minimum.",
f"I held the gate voltage fixed and stepped from −20 to 100 °C in 1 °C increments. The minimum occurred at {t[nom.argmin()]:.0f} °C and the span reached {span:.3f}%. Raising the model threshold by 25 mV increased it to {stress[-1,2]:.2f}%.",
f"I then used three SKY130 NFET models with the same 10 µm width, 1 µm length and 1.8 V drain bias. At 25 °C the current was {values[1,0]:.1f} µA at SS, {values[0,0]:.1f} µA at TT and {values[2,0]:.1f} µA at FF. The TT thermal span was just {values[0,1]:.2f}%, yet its current was far above the original {nom[45]:.1f} µA.",
"The Level 1 fit checks the extraction equations. The second model tests transfer of the bias choice. Specify a current tolerance together with a drift limit. Three deterministic corners give no yield estimate.","corners/results.csv"),
("diode","What did four readings miss?",
f"My first calibration joined the readings at −20 and 100 °C with a straight line. At 10 µA the two interior checks gave a largest error of {old:.3f} °C. I had only checked 25 and 60 °C.",
f"Driving the diode directly with current and checking every degree put the largest error at {t[abs(data[:,4]).argmax()]:.0f} °C. The peak was {peak[0]:.3f} °C at 10 µA and {peak[1]:.3f} °C at 100 µA.",
f"I added a reading at 40 °C and fitted temperature as a quadratic in forward voltage. I excluded all three fit points from scoring. At 100 µA the maximum error over {valid.sum()} remaining temperatures fell to {corrected[1]:.3f} °C. With ±100 nA added after calibration it rose to {offset[1]:.3f} °C, compared with {offset[0]:.3f} °C at 10 µA.",
"The quadratic removes much of the simulated curvature. The current offset is illustrative. All points come from one diode model, so this experiment cannot establish thermometer accuracy on real parts.","audit/quadratic.csv"),
("inverter","How much load can the inverter drive?",
f"I started with the published SKY130 HD inverter and a 200 ps delay budget. At a 100 ps input transition, {limits[1]} fF passed every sampled corner. I had held the input transition fixed.",
f"I repeated the table interpolation at 50, 100, 200 and 500 ps. The common limits were {', '.join(map(str,limits[:-1]))} and {limits[-1]} fF on a 1 fF grid. The initial limit only applies to its original input condition.",
f"I also simulated a separate transistor schematic at 1.8 V and 25 °C. At TT its switching point was {values[0,2]:.3f} V. The low and high noise margins were {values[0,3]:.3f} and {values[0,4]:.3f} V. At 20 fF with a 100 ps full ramp, falling and rising delays were {values[0,5]:.1f} and {values[0,6]:.1f} ps.",
"The margins use the two unity-gain boundaries of the DC curve. Delay uses half-supply crossings. Library and schematic stimuli differ. The layout is an existing cell and no extracted parasitics or layout verification are claimed.","audit/slew.csv")]
history=["# Revision notebook","Both stages ran on 30 December 2026. The comparisons below use simulated data. Code, analysis and writing were prepared with AI assistance."]
web=[]
with PdfPages("device-study.pdf") as pdf:
    for index,(folder,title,*parts) in enumerate(notes,1):
        fig=plt.figure(figsize=(8.27,11.69))
        def line(x,y,s,size=10,color="#18354a",weight="normal"):
            fig.text(x,y,s,fontsize=size,color=color,weight=weight,va="top",linespacing=1.35)
        line(.07,.955,f"MOHIT PATEL    /    JEC JABALPUR                 DEVICE STUDIES   •   REVISION 02     /     0{index}",9,"#096f62","bold")
        line(.07,.91,title,18,weight="bold")
        history.append("## "+title)
        snippet=""
        for j,(heading,para) in enumerate(zip(["First pass","Recheck","What changed","Limits"],parts)):
            y=[.85,.72,.335,.155][j]
            line(.07,y,heading,11,"#096f62","bold")
            wrapped=textwrap.fill(para,69 if j==0 else 94)
            line(.07,y-.026,wrapped,10)
            history.extend(["### "+heading,para])
            snippet+=f"<h3>{heading}</h3><p>{para}</p>"
            if j==1: snippet+=f'<img src="{folder}/revision.png" alt="{title}">'
        for name,box in [("circuit",[.74,.74,.18,.125]),("revision",[.045,.353,.91,.26])]:
            ax=fig.add_axes(box)
            ax.imshow(plt.imread(folder+"/"+name+".png"))
            ax.axis("off")
        line(.07,.043,"30 DEC 2026    /    SIMULATION ONLY      •      "+parts[-1],8)
        fig.savefig(folder+"/report.pdf")
        pdf.savefig(fig)
        plt.close(fig)
        web.append(f'<section id="{folder}"><small>0{index} / {folder.upper()}</small><h2>{title}</h2>{snippet}<a href="{folder}/report.pdf">Report</a> <a href="{parts[-1]}">Data</a> <a href="{folder}/graph.png">Initial graph</a></section>')
Path("HISTORY.md").write_text("\n\n".join(history)+"\n",encoding="utf8")
Path("notes.js").write_text("document.getElementById('studies').innerHTML="+json.dumps("".join(web))+";")
curves=np.column_stack([np.loadtxt(f"mos/transfer_{c}.dat")[:,1]*1e6 for c in [-20,25,60,100]])
points=[[j*.002,*curves[j]] for j in range(375,551)]
points.insert(75,[bias[0],*bias[1:5]])
Path("bias.js").write_text("const curves = "+json.dumps(points)+";")
inputs=sorted([*Path("sky").glob("*"),*Path("models").glob("*.spice")])
Path("inputs.json").write_text(json.dumps({p.as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},indent=2))

