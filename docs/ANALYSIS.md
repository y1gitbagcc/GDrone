# Strength, airflow and vibration analysis

Computer analysis of the GDrone V1 airframe, December 2026. Structures were calculated with CalculiX, airflow with
OpenFOAM.

**Status: structure in development.** The airframe structure is still being improved, so these results may change.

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

## Programs used

| Program | Version | Used for |
|---|---|---|
| FreeCAD | 26.3 | drone model; also supplies the CalculiX program |
| Gmsh | 4.15.2 | meshes for the strength and vibration models |
| CalculiX | 2.23 | strength, bolt joints and natural frequencies |
| OpenFOAM (openfoam.com) | v2512 | airflow: `snappyHexMesh` for the mesh, `simpleFoam` for the solution |
| ParaView | 5.11.2 | reading the airflow results |
| Python with NumPy, SciPy and Matplotlib | 3.12 | loads, safety factors, camera vibration and charts |

The settings that were changed or added for this drone are listed under [Settings](#settings).

## Strength of the carbon plates

![Safety factor map of the three carbon plates](analysis_strength.png)

*Lowest safety factor over all flight loads (top) and all 10 g landing and impact loads (bottom). Dark red is weak, grey is
12 or more. The rings around the standoff holes come from treating the standoffs as glued on. With real bolts the lowest
impact value is 0.8, not 0.6. The 3.2 in flight is also at such an edge; for those holes use the table under Bolts.*

- **Good:** large reserve in flight. Away from the standoff holes the lowest safety factor is 6.8.
- **Weak:** the standoff hole at the root of an arm in a hard crash (0.8). This is the first place to improve.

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

- **Good:** with a soft TPU mount the camera image moves only about 0.04 pixels in hover.
- **Weak:** tightening the leg bolt more lowers the safety factor, and a stiffer TPU mount shakes the image more (about 0.1
  pixels).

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

- **Good:** in forward flight the air is swept backwards and the loss falls to about 6 %.
- **Weak:** in hover the motors and the body stand in the airflow, which costs about 14 % of the thrust. No other layout was
  calculated for comparison, so this does not show whether 14 % is high for this kind of drone.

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

## Settings

### Strength (CalculiX)

- **Mesh:** second-order tetrahedra (C3D10), 2.6 mm in the carbon plates and 1.3 mm around holes and edges; 649,850 nodes in
  total. The most loaded spots were calculated again in small separate models with 1.0, 0.6 and 0.4 mm elements.
- **Carbon:** different stiffness along and through the layers. Assumed values: 60 GPa along the fibres, 8 GPa through the
  thickness; strength 600 MPa in tension, 500 MPa in compression, 90 MPa in shear and 55 MPa between the layers.
- **Other parts:** PETG 1.9 GPa, TPU camera mount 8 MPa, aluminium 68.9 GPa. Battery, camera and electronics are simple
  blocks with the right mass. The telemetry module is added as an 8 g mass.
- **Flight loads:** the drone is not held in place. The thrust is balanced by the inertia of every part (inertia relief), so
  no false support forces appear. Motor reaction torque is included.
- **Contact:** in the full model all parts are glued together. Real contact is used only in the bolt models.

### Bolts (CalculiX)

- Small models of each hole. The motor, standoff and leg models take their edge movement from the full model; the M2 and M2.5
  models contain only the clamping force.
- Contact with friction 0.3 and a contact stiffness of 20,000 N/mm³. Threads are treated as glued.
- **Clamping force:** made by cooling the bolt in the model so that it shrinks along its length. The built-in CalculiX
  command (`*PRE-TENSION SECTION`) passed on only about 2 % of the force with this mesh, so it was not used.

### Vibration (CalculiX and Python)

- Free-flying airframe without supports, 638,078 nodes, 70 modes. A coarser mesh (429,266 nodes) gave
  32.8 Hz instead of 32.6 Hz for the first mode. There is no result from a finer mesh.
- TPU mount calculated at 8 MPa and 16 MPa, because the real stiffness is not known.
- Assumed damping: 1 % for the structure, up to 12 % for modes that mainly bend the TPU.

### Airflow (OpenFOAM)

- Steady flow, k-omega SST turbulence model, air density 1.2 kg/m³, box of 1.92 × 1.92 × 2.4 m around the drone.
- **Propellers:** four discs of 127 mm diameter, 7 mm thick. The thrust is not spread evenly: 5, 30, 45 and 20 % on four rings
  from the centre to the tip. Swirl of the air is not included.
- **Thrust per propeller:** 3.19 N in hover, 3.3 N in forward flight.
- **Mesh:** refined around the airframe and in the air below it; smallest cells 3 mm (coarse) and 1.5 mm (medium and fine).
  No extra thin cell layers on the surfaces; wall functions are used instead.
- **Solution:** 900 iterations on 16 processor cores; the forces are the average of the last 300. Relaxation factors were set
  to 0.25 for pressure, 0.6 for velocity and 0.5 for turbulence.
- **Accuracy:** second-order scheme for velocity, first-order for turbulence.

## What is not covered

- Fatigue, temperature effects on strength, creep of the PETG, and real crash dynamics.
- Exact peak stresses at glued standoff edges: they keep changing as the mesh gets finer.
- The airflow, vibration and temperature of the current version.

Before relying on these results, weigh the finished drone, drop-test a leg, record vibration on the first flight and measure
the temperatures.
