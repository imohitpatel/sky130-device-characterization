# Revision notebook

Both stages ran on 30 December 2026. The comparisons below use simulated data. Code, analysis and writing were prepared with AI assistance.

## Does low drift mean the right current?

### First pass

I picked 0.89937 V where the cold and hot currents matched. Across four temperatures the range was 1.053% of the 25 °C current. That comparison missed the minimum.

### Recheck

I held the gate voltage fixed and stepped from −20 to 100 °C in 1 °C increments. The minimum occurred at 33 °C and the span reached 1.075%. Raising the model threshold by 25 mV increased it to 3.84%.

### What changed

I then used three SKY130 NFET models with the same 10 µm width, 1 µm length and 1.8 V drain bias. At 25 °C the current was 116.5 µA at SS, 141.0 µA at TT and 168.6 µA at FF. The TT thermal span was just 0.37%, yet its current was far above the original 85.5 µA.

### Limits

The Level 1 fit checks the extraction equations. The second model tests transfer of the bias choice. Specify a current tolerance together with a drift limit. Three deterministic corners give no yield estimate.

## What did four readings miss?

### First pass

My first calibration joined the readings at −20 and 100 °C with a straight line. At 10 µA the two interior checks gave a largest error of 0.746 °C. I had only checked 25 and 60 °C.

### Recheck

Driving the diode directly with current and checking every degree put the largest error at 38 °C. The peak was 0.783 °C at 10 µA and 0.929 °C at 100 µA.

### What changed

I added a reading at 40 °C and fitted temperature as a quadratic in forward voltage. I excluded all three fit points from scoring. At 100 µA the maximum error over 118 remaining temperatures fell to 0.036 °C. With ±100 nA added after calibration it rose to 0.060 °C, compared with 0.262 °C at 10 µA.

### Limits

The quadratic removes much of the simulated curvature. The current offset is illustrative. All points come from one diode model, so this experiment cannot establish thermometer accuracy on real parts.

## How much load can the inverter drive?

### First pass

I started with the published SKY130 HD inverter and a 200 ps delay budget. At a 100 ps input transition, 15 fF passed every sampled corner. I had held the input transition fixed.

### Recheck

I repeated the table interpolation at 50, 100, 200 and 500 ps. The common limits were 18, 15, 10 and 2 fF on a 1 fF grid. The initial limit only applies to its original input condition.

### What changed

I also simulated a separate transistor schematic at 1.8 V and 25 °C. At TT its switching point was 0.790 V. The low and high noise margins were 0.642 and 0.885 V. At 20 fF with a 100 ps full ramp, falling and rising delays were 84.3 and 170.5 ps.

### Limits

The margins use the two unity-gain boundaries of the DC curve. Delay uses half-supply crossings. Library and schematic stimuli differ. The layout is an existing cell and no extracted parasitics or layout verification are claimed.
