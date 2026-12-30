# Temperature drift in semiconductor devices

I started with a simple question. If a transistor draws the same current at −20 and 100 °C, how much can it drift in between? The four original samples missed the minimum. A second check with SKY130 models exposed a different problem. A device can have low thermal drift and still deliver the wrong current.

[Read the revision notebook](HISTORY.md) · [Revised report](device-study.pdf) · [Verification tests](verify.py)

![Level 1 and SKY130 temperature sweeps](mos/revision.png)

| Study | First pass | Revision |
|---|---|---|
| [MOSFET](mos/report.pdf) | Extract parameters and match endpoint currents | [Freeze the bias across three process models](corners/results.csv) |
| [Diode](diode/report.pdf) | Fit a line using two temperatures | [Score a quadratic on 118 held-out readings](audit/quadratic.csv) |
| [Inverter](inverter/report.pdf) | Check a single input transition | [Sweep slew and load](audit/slew.csv) and simulate transistor switching |

Open index.html offline to explore the original bias sweep. The studies were prepared on 30 December 2026 with AI assistance for code, analysis and writing. These are simulations and published cell data. No silicon measurements or custom layout verification are claimed.

## Reproduce

Use Python 3.12 with ngspice 38 on PATH. Run these commands from the repository root.

```
python -m pip install -r requirements.txt
python run.py
python audit.py
python corners.py
python reports.py
python verify.py
```

Run with assertions enabled. run.py rewrites the netlists and results. audit.py checks thermal sampling, offsets and timing. corners.py runs three SKY130 compact model pairs. reports.py refreshes the PDFs, notebook and web data from the results. The tests capture the reference configuration. Review the interpretation before changing model parameters.

- diode/iv_*.dat contains applied volts and forward amperes. Open the corresponding .cir in LTspice for an independent run and plot -I(V1). Only ngspice was run here.
- mos/transfer_*.dat contains gate volts and drain amperes. output_*.dat contains drain volts, gate volts and drain amperes. The output fit uses 0.9 V gate bias. The 1.5 V trace tests prediction. The model parameters are illustrative. The bias slider reads saved samples.
- inverter/wave.dat contains seconds, input volts and output volts. The separate Level 1 example gives 75.91 ps falling and 104.62 ps rising at half supply. Its devices have no SKY130 calibration. The 100 ps pulse ramp and the library transition specification are separate inputs.
- inverter/timing.csv uses published tables with axes in ns and pF. TT is typical, SS slow and FF fast. Corner filenames encode temperature and voltage. The common limit only covers the sampled conditions.

## Layout and attribution

[SkyWater HD inverter source](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd/tree/main/cells/inv) from the SkyWater PDK Authors, Apache 2.0, see sky/LICENSE. sky/inv.gds and sky/inv.spice are the upstream sky130_fd_sc_hd__inv_1 files. The JSON files retain the corner suffix from sky130_fd_sc_hd__inv_1__CORNER.lib.json. All inputs are bundled. The layout view omits contacts, implants and labels for readability.

The GDS was read with gdstk. No layout signoff or physical measurements were performed.

## Model provenance and limits

The [NFET](https://github.com/google/skywater-pdk-libs-sky130_fd_pr/tree/main/cells/nfet_01v8) and [high-threshold PFET](https://github.com/google/skywater-pdk-libs-sky130_fd_pr/tree/main/cells/pfet_01v8_hvt) Level 54 cards come from the SkyWater PDK Authors under Apache 2.0. Files in models retain the upstream text, shortened to the corner name with a p prefix for PMOS. See sky/LICENSE and inputs.json for license and input checksums. Compare checksums against the committed manifest before regeneration.

The isolated cards use micrometre geometry scaling and zero mismatch multipliers. These are deterministic model checks outside a full PDK flow. The gate bias was selected on Level 1 and then frozen. The inverter uses explicit source-body ties, ideal supplies, default junction geometry and a 20 fF load. Static margins use the first and last grid points with gain magnitude at least one. The separate library analysis covers four operating conditions. The generic example, transistor schematic and published cell have different assumptions.

Next test the same parts on a bench with an independent temperature reference. For layout work, verify body connections independently because the library bias metadata and transistor netlist differ and compare extracted and schematic circuits after DRC and LVS.

