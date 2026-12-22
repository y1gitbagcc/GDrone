# Strength, airflow and vibration analysis

Computer analysis of the GDrone V1 airframe, December 2026. Structures were calculated with CalculiX, airflow with
OpenFOAM.

**Nothing here has been confirmed by a physical test.** The strengths of the carbon and the printed parts are assumptions,
not supplier data. Use the numbers to compare designs and to find weak spots, not as proof that the drone is safe.

A *safety factor* says how many times the load can grow before damage starts. Above 1 is safe on paper.

## Which version was analysed

The design kept changing, so not every result belongs to the same version:

| Analysis | Version | Mass in the analysis |
|---|---|---|
| Strength of the carbon plates and bolt holes | current plates, as drawn for CNC cutting | 966.6 g |
| Leg joint at different bolt forces, natural frequencies, camera vibration, airflow, temperature | earlier version, before the telemetry module and the plate changes | 956.6 g |

The complete drone is 985.7 g in CAD. The results of the earlier version were not recalculated for it, except the hover
time.

## Strength of the carbon plates

![Safety factor map of the three carbon plates](analysis_strength.png)

*Lowest safety factor over all flight loads (top) and all 10 g landing and impact loads (bottom). Dark red is weak, grey is
12 or more. The rings around the standoff holes come from treating the standoffs as glued on. With real bolts the lowest
impact value is 0.8, not 0.6. The 3.2 in flight is also at such an edge; for those holes use the table under Bolts.*

In flight, with 1410 g of thrust per motor:

| Area | Lowest safety factor |
|---|---|
| Slots in the top plate | 6.8 |
| Small windows in the arms | 8.1 |
| Body corners | 10.6 |
| Motor mounts | 11.5 |

In a hard crash, 10 g on a single motor tip or a single leg:

| Area | Lowest safety factor |
|---|---|
| Standoff hole in the main plate, at the root of the arm that is hit | **0.8** |
| Small windows in the arms | 1.5 |
| Root of the arm | 1.7 |
| Body corners | 2.0 |
| Standoff hole in the middle plate | 2.0 |
| Motor mount | 3.7 |

The first row is the one weak spot: the carbon layers may separate there. After a hard crash, look around that hole for
whitening, bulging or cracks. 10 g is an assumed load, not a measured one.

## Bolts

Tightening the bolts loads the holes more than flying does.

| Hole | Clamping force | Safety factor of the carbon |
|---|---|---|
| M3, motor, overtightened | 585 N | 1.7 |
| M3, motor, recommended | 250 N | about 4 (scaled from the row above) |
| M3, standoff in the main plate | about 470 N | 1.9 to 2.3 |
| M3, leg | about 258 N | 4.4 (the PETG leg itself: about 1.8) |
| M2.5, Orange Pi | 250 N | 3.1 |
| M2, telemetry, MTF-02P and 5 V supply | 150 N | 3.3 to 3.6 |

Recommended torque: about **0.15 N·m for M3**, 0.12 N·m for M2.5 and 0.06 N·m for M2. The relation between torque and
clamping force is uncertain by about 40 %.

![Safety factor of the leg joint, and camera vibration](analysis_joint_camera.png)

*Left: the leg joint at full throttle for three clamping forces. Right: camera image motion for two stiffnesses of the TPU
mount. Both are from the earlier version.*

## Vibration

- The first natural frequency of the free-flying airframe is 32.6 Hz, far below the propeller speed in hover (207 to 241 Hz).
  The six rigid-body modes are at 0 Hz, as they should be without supports.
- With a soft TPU mount the camera image moves about 0.04 pixels in hover, with a stiffer one about 0.1. This assumes well
  balanced propellers (0.1 g·mm); five times the imbalance gives five times the motion.
- While the motors speed up they pass a resonance at 96 Hz, where the motion peaks at about 0.5 pixels.

## Airflow

![Air speed around the drone in hover and in forward flight](analysis_airflow.png)

*Calculated air speed in hover (left) and at 10 m/s (right). Orange lines are the propellers, black lines show the flow
direction within the cut, and dark grey shapes are parts of the drone. Both are from the earlier version.*

The propellers are modelled as discs that push air down, not as turning blades.

| Case | Mesh cells | Thrust lost by air hitting the airframe |
|---|---|---|
| Hover, coarse mesh | 1.46 million | 14.8 % |
| Hover, medium mesh | 6.54 million | 14.0 % |
| Hover, fine mesh | 9.41 million | **14.0 %** |
| Forward at 10 m/s, 8° nose down | 6.54 million | 6.3 % |

- The estimated mesh error in hover is 1 to 2 %.
- In the forward case the airframe drag is about 1.2 N. Thrust was about 28 % more than steady flight needs, so this case
  is only an estimate.
- The medium and fine meshes contain one badly shaped cell face each. Its effect is expected to be small.

## Flight time

Calculated hover time is about **12.8 minutes** at 985.7 g, using 80 % of the 4S 5000 mAh battery. Expect 9 to 10 minutes of
useful flight. Battery voltage sag and motor heating are not included.

## Temperature

Rough estimates from the calculated air speed and assumed heat output:

| Part | Estimate |
|---|---|
| Flight controller and ESC, flying | 41 to 68 °C; 100 to 110 °C in the worst case on a hot day |
| Orange Pi, flying | 45 to 65 °C |
| Orange Pi, on the ground without airflow | 72 to 99 °C |

Do not run the Orange Pi for long on the ground without a fan, and keep the sides of the electronics bays open.

## What is not covered

- Fatigue, temperature effects on strength, creep of the PETG, and real crash dynamics.
- Exact peak stresses at glued standoff edges: they keep changing as the mesh gets finer.
- The airflow, vibration and temperature of the current version.

Before relying on these results, weigh the finished drone, drop-test a leg, record vibration on the first flight and measure
the temperatures.
