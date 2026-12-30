from pathlib import Path
import os, json, textwrap
import schemdraw
import schemdraw.elements as e
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

os.chdir(Path(__file__).parent)
for folder in ["mos","diode","inverter"]:
    with schemdraw.Drawing(show=False) as d:
        d.config(color="#17354a",fontsize=12)
        if folder=="diode":
            d += e.Ground()
            d += e.SourceV().up().label("V1")
            d += e.Line().right()
            d += e.Diode().down().label("D1")
            d += e.Line().left()
        elif folder=="mos":
            d += (n:=e.NFet().reverse().label("M1",loc="right"))
            d += e.Ground().at(n.source)
            d += e.Line().at(n.drain).up(1).label("Vd",loc="top")
            d += e.Line().at(n.gate).left(1).label("Vg")
        else:
            d += (p:=e.PFet().reverse().label("P",loc="right"))
            d += (n:=e.NFet().reverse().at(p.drain).label("N",loc="right"))
            d += e.Ground().at(n.source)
            d += e.Line().at(p.source).up(.6).label("VPWR",loc="top")
            d += e.Line().at(p.gate).to(n.gate)
            d += e.Line().at((p.gate.x,p.drain.y)).left(1).label("A")
            d += e.Line().at(p.drain).right(1.3).label("Y")
        d.save(folder+"/circuit.png",dpi=170)
