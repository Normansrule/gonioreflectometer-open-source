/* Written by tools/site_nav.py (make build): the pages and sections the site search looks through. */
window.OG_INDEX = [
{
"t": "Start",
"u": "./",
"g": "Learn",
"k": "page",
"x": "OpenGonio is a printable, low-cost gonioreflectometer: it measures how a material reflects light at every angle (the BRDF). Design stage: no machine has been built or measured yet."
},
{
"t": "How light reflects",
"u": "light.html",
"g": "Learn",
"k": "page",
"x": "Follow one beam of light through the OpenGonio gonioreflectometer in slow motion: lamp, angle of incidence, reflection, camera, counts, BRDF, with the numbers of each step. Then every equation the software uses, derived step by step."
},
{
"t": "Lab",
"u": "lab.html",
"g": "Learn",
"k": "page",
"x": "OpenGonio lab: the machine simulator, BRDF explorer, calibration lab and 3D scan planner, computed in your browser. Design stage: nothing here is a measurement."
},
{
"t": "Neural network, step by step",
"u": "network.html",
"g": "Learn",
"k": "page",
"x": "How small neural networks turn a gonioreflectometer run into a material passport, and every step of the mathematics with real numbers: inputs, weights, biases, activation functions, hidden layers, output, error, backpropagation, gradient descent and stochastic gradient descent."
},
{
"t": "The whole calculation, one page",
"u": "derivation.html",
"g": "Learn",
"k": "page",
"x": "Every equation of a small neural network from the inputs to the weight update, derived step by step, then worked with numbers for several rounds of forward pass and backward pass in a row. One page, printable."
},
{
"t": "Measurement to passport, every step",
"u": "pipeline.html",
"g": "Learn",
"k": "page",
"x": "One row of a run followed through the whole model: the angles, the encoding you choose, five small networks forward and backward, the logarithm undone to a reflectance, then every later stage up to the passport. Every equation, every number."
},
{
"t": "The guide: ask, and see every step",
"u": "guide.html",
"g": "Learn",
"k": "page",
"x": "Ask about the project and see everything that happens: a network solving XOR with the activation you choose, the full matrix algebra forward and backward, the reader that turns a question into log-probabilities over the documentation, and the agent around it with its context, tools and rules."
},
{
"t": "Inside the project",
"u": "inside.html",
"g": "Learn",
"k": "page",
"x": "Inside OpenGonio: the control app running in your browser, every software module and test, both firmwares, the wiring and the full roadmap, read from the repository's own sources."
},
{
"t": "Build book",
"u": "build.html",
"g": "Build",
"k": "page",
"x": "Put the OpenGonio machine together one step at a time, like a toy-brick instruction book: every printed and bought part from the CAD model, in order, with the screws for each step. Generated from docs/assembly.yaml."
},
{
"t": "Wiring guide",
"u": "wiring.html",
"g": "Build",
"k": "page",
"x": "Every wire in the OpenGonio machine, one at a time: from the 24 V wall adapter through the e-stop and limit switch to the motor board, the motors, the switches, the lamp and the hub. Generated from docs/wiring.yaml."
},
{
"t": "Power wiring",
"u": "power.html",
"g": "Build",
"k": "page",
"x": "The OpenGonio motor power, wired step by step as the parts sit on the bench: wall adapter, jack, e-stop, over-travel switch, lever connectors, SKR Pico and the PC817 power sense. Text from docs/wiring.yaml."
},
{
"t": "Controller wiring",
"u": "controller.html",
"g": "Build",
"k": "page",
"x": "The OpenGonio controller wired step by step as the parts sit on the bench: USB to the laptop, the bench motor, the X endstop, both keypads and the power sense, with the flashing and test commands at each check. Text from docs/wiring.yaml."
},
{
"t": "Machine wiring",
"u": "machine.html",
"g": "Build",
"k": "page",
"x": "The rest of the OpenGonio electronics wired and tested on the bench, step by step: table, tilt and spin motors, their endstops, the lamp, the camera and the optional fan, ending with a whole-machine test. Text from docs/wiring.yaml."
},
{
"t": "Hub add-ons",
"u": "addons.html",
"g": "Build",
"k": "page",
"x": "The OpenGonio hub add-ons wired and tested on the bench, step by step: the AS7341 spectral sensor and the 2 in status screen that shows the machine state without the laptop app. Text from docs/wiring.yaml."
},
{
"t": "Control app",
"u": "app/",
"g": "Use",
"k": "page"
},
{
"t": "Render",
"u": "render.html",
"g": "Use",
"k": "page",
"x": "From the gonioreflectometer and 3D scanner to realistic computer graphics: the fitted material on the scanned shape, rendered live with the same equations as Blender, Unity and Unreal. Simulated data: no machine has been built yet."
},
{
"t": "AR and VR",
"u": "xr.html",
"g": "Use",
"k": "page",
"x": "Augmented and virtual reality training for the OpenGonio gonioreflectometer: the axis arcs and their limits, the light path and the BRDF lobe, in a headset or in this page. Not yet run on a headset."
},
{
"t": "Project map",
"u": "explore/",
"g": "Project",
"k": "page"
},
{
"t": "Paper (PDF)",
"u": "https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/paper/build/opengonio.pdf",
"g": "Project",
"k": "page"
},
{
"t": "Wiki",
"u": "https://github.com/Normansrule/Gonioreflectometer-Open-Source/wiki",
"g": "Project",
"k": "page"
},
{
"t": "GitHub",
"u": "https://github.com/Normansrule/Gonioreflectometer-Open-Source",
"g": "Project",
"k": "page"
},
{
"t": "Where to start",
"u": "./#h-paths",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "The machine, assembled and moving",
"u": "./#h-story",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Now drive it yourself",
"u": "./#h-drive",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "How a measurement happens",
"u": "./#h-how",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "What a run gives you, on the simulator for now",
"u": "./#h-results",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Every part of the project",
"u": "./#h-whole",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Nothing here is measured yet",
"u": "./#h-evidence",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Built in eighteen stages",
"u": "./#h-build",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Questions people ask",
"u": "./#h-q",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "The machine, assembled and moving",
"u": "./#machine",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Now drive it yourself",
"u": "./#drive",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "How a measurement happens",
"u": "./#how",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "What a run gives you, on the simulator for now",
"u": "./#results",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Every part of the project",
"u": "./#whole",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Nothing here is measured yet",
"u": "./#evidence",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Built in eighteen stages",
"u": "./#build",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Questions people ask",
"u": "./#questions",
"g": "Learn",
"k": "section",
"p": "Start"
},
{
"t": "Slow motion",
"u": "light.html#slow",
"g": "Learn",
"k": "section",
"p": "How light reflects"
},
{
"t": "Ray tracing",
"u": "light.html#trace",
"g": "Learn",
"k": "section",
"p": "How light reflects"
},
{
"t": "Equations",
"u": "light.html#equations",
"g": "Learn",
"k": "section",
"p": "How light reflects"
},
{
"t": "Limits",
"u": "light.html#limits",
"g": "Learn",
"k": "section",
"p": "How light reflects"
},
{
"t": "Machine",
"u": "lab.html#machine",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "BRDF",
"u": "lab.html#brdf",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "Calibrate",
"u": "lab.html#calibrate",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "Slip",
"u": "lab.html#slip",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "3D scan",
"u": "lab.html#scanner",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "Equations",
"u": "lab.html#equations",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "Build",
"u": "lab.html#build",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "Budget",
"u": "lab.html#budget",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "References",
"u": "lab.html#refs",
"g": "Learn",
"k": "section",
"p": "Lab"
},
{
"t": "The maths, step by step",
"u": "network.html#learn",
"g": "Learn",
"k": "section",
"p": "Neural network, step by step"
},
{
"t": "Material passport",
"u": "network.html#passport",
"g": "Learn",
"k": "section",
"p": "Neural network, step by step"
},
{
"t": "Measuring where it matters",
"u": "network.html#loop",
"g": "Learn",
"k": "section",
"p": "Neural network, step by step"
},
{
"t": "Commands",
"u": "network.html#use",
"g": "Learn",
"k": "section",
"p": "Neural network, step by step"
},
{
"t": "Limits",
"u": "network.html#limits",
"g": "Learn",
"k": "section",
"p": "Neural network, step by step"
},
{
"t": "Every equation",
"u": "derivation.html#general",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "Round 1",
"u": "derivation.html#round-1",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "Round 2",
"u": "derivation.html#round-2",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "Round 3",
"u": "derivation.html#round-3",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "Side by side",
"u": "derivation.html#summary",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "Two samples in one step",
"u": "derivation.html#batch",
"g": "Learn",
"k": "section",
"p": "The whole calculation, one page"
},
{
"t": "The run",
"u": "pipeline.html#p-data",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Encode",
"u": "pipeline.html#p-encode",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Forward",
"u": "pipeline.html#p-forward",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Backward",
"u": "pipeline.html#p-backward",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Training",
"u": "pipeline.html#p-train",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Decode",
"u": "pipeline.html#p-decode",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Planner",
"u": "pipeline.html#p-planner",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Lobes",
"u": "pipeline.html#p-lobes",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Finish",
"u": "pipeline.html#p-finish",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Parameters",
"u": "pipeline.html#p-params",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Passport",
"u": "pipeline.html#p-passport",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Compare encodings",
"u": "pipeline.html#compare",
"g": "Learn",
"k": "section",
"p": "Measurement to passport, every step"
},
{
"t": "Ask",
"u": "guide.html#ask",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The whole model",
"u": "guide.html#whole",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "A network by hand",
"u": "guide.html#xor",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The reader",
"u": "guide.html#reader",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The agent",
"u": "guide.html#agent",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "Limits",
"u": "guide.html#limits",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "Ask",
"u": "guide.html#ask-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The whole model at once",
"u": "guide.html#whole-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "A network by hand: XOR",
"u": "guide.html#xor-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The reader: your question, step by step",
"u": "guide.html#reader-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "The agent: what is around the reader",
"u": "guide.html#agent-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "What this is, and is not",
"u": "guide.html#limits-h",
"g": "Learn",
"k": "section",
"p": "The guide: ask, and see every step"
},
{
"t": "Control app, live",
"u": "inside.html#h-app",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "How the pieces fit",
"u": "inside.html#h-how",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Software",
"u": "inside.html#h-sw",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Tests",
"u": "inside.html#h-tests",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Firmware",
"u": "inside.html#h-fw",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Wiring",
"u": "inside.html#h-w",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Roadmap",
"u": "inside.html#h-r",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Control app, live",
"u": "inside.html#app",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "How the pieces fit",
"u": "inside.html#how",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Software",
"u": "inside.html#software",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Tests",
"u": "inside.html#tests",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Firmware",
"u": "inside.html#firmware",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Wiring",
"u": "inside.html#wiring",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Roadmap",
"u": "inside.html#roadmap",
"g": "Learn",
"k": "section",
"p": "Inside the project"
},
{
"t": "Every step, in order",
"u": "build.html#h-every",
"g": "Build",
"k": "section",
"p": "Build book"
},
{
"t": "Every step, in order",
"u": "build.html#every",
"g": "Build",
"k": "section",
"p": "Build book"
},
{
"t": "Path",
"u": "render.html#path",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Viewer",
"u": "render.html#viewer",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Measured vs fitted",
"u": "render.html#fit",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Scan",
"u": "render.html#scan",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Two renderers",
"u": "render.html#two",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Engines",
"u": "render.html#engines",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Your files",
"u": "render.html#yours",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Limits",
"u": "render.html#limits",
"g": "Use",
"k": "section",
"p": "Render"
},
{
"t": "Trainer",
"u": "xr.html#trainer",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Materials",
"u": "xr.html#materials",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Headset",
"u": "xr.html#headset",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Quiz",
"u": "xr.html#quiz",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Compare",
"u": "xr.html#compare",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Graphics",
"u": "xr.html#graphics",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Limits",
"u": "xr.html#limits",
"g": "Use",
"k": "section",
"p": "AR and VR"
},
{
"t": "Bolt the deck together",
"u": "build.html#step-1",
"g": "Build",
"k": "section",
"p": "Build step 1 of 25",
"x": "Tiles upside down (top face on the table, ribs up), in their places as seen from below: east and west swap, so E tiles lie on your left when N points away. Butt neighbouring walls; M2 × 10 through each pair of seam holes (3 per edge), washer and nut on the other side. Finger-tight everywhere first, then tighten from the centre tile outward. Turn the deck over, onto the table where it will live (+X, east, toward where the camera goes; leave 450 mm free beyond that edge for the outrigger)."
},
{
"t": "Outrigger saddles",
"u": "build.html#step-2",
"g": "Build",
"k": "section",
"p": "Build step 2 of 25",
"x": "Saddles on their pilots in the east tile (x = 237 and 278, on the +X line): 4 × M2 × 12 each."
},
{
"t": "Outrigger and end foot",
"u": "build.html#step-3",
"g": "Build",
"k": "section",
"p": "Build step 3 of 25",
"x": "Outrigger: bars 1 and 2 butted inside a coupler, M2 × 16 through the coupler into each bar's pilots. Lay it in the saddles, inner end at x = 215, the far end on the end foot (standing on the table at x = 628). Every clamp's hole now lines up with a pilot in the bar: M2 × 16 through each saddle cheek and the end foot."
},
{
"t": "Camera pillar and scan post",
"u": "build.html#step-4",
"g": "Build",
"k": "section",
"p": "Build step 4 of 25",
"x": "Camera pillar (FRM-09h) over the outrigger at its pilot (x = 391.8); post socket over the pilot at x = 674.4, M2 × 16 each. Scan post: bar 1 into the socket (M2 × 16), bar 2 on top through the second coupler. No tall post at the measuring camera: it would stand in the scan camera's view."
},
{
"t": "Power plate",
"u": "build.html#step-5",
"g": "Build",
"k": "section",
"p": "Build step 5 of 25",
"x": "Power plate: 4 × M2 × 12 through its counterbored holes into the SE tile's pilots (centre 220, −220), jack socket toward the +X edge. Lift the e-stop box off its tape to reach the two holes under it, then press it back."
},
{
"t": "Jack and e-stop box",
"u": "build.html#step-6",
"g": "Build",
"k": "section",
"p": "Build step 6 of 25",
"x": "Jack into its frame on the plate, round socket toward the +X edge, screws toward the e-stop. E-stop box into its rim on double-sided tape, button up. Lid off for wiring."
},
{
"t": "Controller tray",
"u": "build.html#step-7",
"g": "Build",
"k": "section",
"p": "Build step 7 of 25",
"x": "Controller tray: 4 × M2 × 12 through its corner bosses into the NW tile's pilots (centre −200, 220)."
},
{
"t": "Boards on the tray",
"u": "build.html#step-8",
"g": "Build",
"k": "section",
"p": "Build step 8 of 25",
"x": "Drive M2 × 8 into the 4 SKR Pico standoffs once; mount the board (holes 58 × 49 mm), USB-C toward the tray edge, a washer under each head. ESP32-S3 (flashed in M09.1): a square of foam tape on the pedestal, then the board upside down (module can on the tape, header pins up), USB end at the opening. Opto module (PWR-10) into the long frame, double-sided tape under it, terminals up. The short frame is for the LED driver (M18.1). Keypads: peel and stick into the panel recesses, tails through the slots. Lever connectors: MOT+ and MOT− (from M05.2) and a third 221-413 for the keypad GND (M09) slide"
},
{
"t": "Lazy Susan and ring scale",
"u": "build.html#step-9",
"g": "Build",
"k": "section",
"p": "Build step 9 of 25",
"x": "Lazy Susan on the deck centre, its bottom plate inside the ring of 8 pilot holes (r 163). Ring-scale segments end to end from 20° to 340° (0° = +X, toward the camera; the gap is the M4 motor): each inner wall against the bottom plate's edge, its lip over the plate; 2 × M2 × 10 + washer into the deck pilots. The lazy Susan needs no screws of its own."
},
{
"t": "Rim and arm segment",
"u": "build.html#step-10",
"g": "Build",
"k": "section",
"p": "Build step 10 of 25",
"x": "Rim segments + the arm segment on the top plate, closed ring: turn the ring so an arm-segment slot lands on a plate hole; M2 × 12 + wide printed washer + nut through every slot that lands on a hole; CA-glue the rest (the arm segment's whole underside). CA-glue the GT2 belt teeth-out on the 6 mm band, its edges flush with the band's edges, ends butted, no gap; it ties the segments together."
},
{
"t": "Ring motor",
"u": "build.html#step-11",
"g": "Build",
"k": "section",
"p": "Build step 11 of 25",
"x": "E-stop pressed. This is the bench motor from M08.3: unplug it from the SKR Pico X socket only now, mount it, then plug it back into X with its cable along the deck edge. Motor on the mount plate (shaft down through the slot, 4 × M3 × 8); 20T pulley on the shaft, grub on the D flat, teeth level with the rim belt (its flanges pass above and below the band). Mount at 0° (+X), base outside the lazy Susan, its two slots over the two deck pilots; slide it in until the pulley meshes the rim belt fully, then M2 × 12 + washer through each slot."
},
{
"t": "Arm",
"u": "build.html#step-12",
"g": "Build",
"k": "section",
"p": "Build step 12 of 25",
"x": "The upright stands in the arm segment's socket, 36 mm beside the lamp's beam line (so it never shades the sample). Upright bar in the socket, M2 × 16 through the socket wall into its lower pilot. Cross clamp down the upright until its screw meets the upper pilot (M2 × 16). Arm bar through the clamp's side channel, parallel to the beam line, pointing outward, its inner pilot under the clamp's top screw (M2 × 16). The lamp's clamp takes the outer pilot (M18.1), so the beam centre passes through the zero point, 300 mm out, at 150 mm."
},
{
"t": "Table post and axle bolt",
"u": "build.html#step-13",
"g": "Build",
"k": "section",
"p": "Build step 13 of 25",
"x": "Bolt up through the post from below, head into the hex pocket. Post on its 4 pilots at the deck centre; 4 × M2 × 12 (the bolt is now trapped and can't turn)."
},
{
"t": "Drum on its bearings",
"u": "build.html#step-14",
"g": "Build",
"k": "section",
"p": "Build step 14 of 25",
"x": "Press the lower 608 into the drum's underside and the upper 608 into its top hole, down to the seat. Onto the bolt: 1 mm shim (sits on the post top), the drum (lower 608 onto the bolt), 6 mm spacer down the drum's top hole, M8 nut. Tighten the nut with the ring end of the spanner (the nut sits in the drum's 22.8 mm top hole; [TBD: check on the bench that the ring end fits, an open end does not]) until the drum has no up-down play but still turns freely (the nut presses only the inner races)."
},
{
"t": "Table motor and belt",
"u": "build.html#step-15",
"g": "Build",
"k": "section",
"p": "Build step 15 of 25",
"x": "Motor face up, bracket top plate on its face (4 × M3 × 8); 20T pulley on the shaft, teeth level with the drum's teeth. E-stop pressed: its cable into the SKR Pico Y socket, run along the deck edge (never plug or unplug a motor with motor power on). Belt on the motor pulley and the drum's teeth; bracket rails' slots over their 2 deck pilots (inside the lazy Susan, at 180°); pull it outward until the belt deflects ~3 mm under a finger; M2 × 12 + washer through each slot."
},
{
"t": "Table home switch",
"u": "build.html#step-16",
"g": "Build",
"k": "section",
"p": "Build step 16 of 25",
"x": "Riser on the three deck pilots at x = 40 (y = −40, 0, +40; +X side, inside the lazy Susan opening), 3 × M2 × 10 + washer, post outward. Endstop on its pad: slot over the pad's middle, header end outward, 2 × M2 × 8 self-tap. Flag on the drum top's two flag holes (the close pair outside the four yoke pilots), 2 × M2 × 8 self-tap, fin hanging down outside the drum. Turn the table by hand: at −180° (fin on +X) the fin passes through the slot without touching either side."
},
{
"t": "Measuring camera",
"u": "build.html#step-17",
"g": "Build",
"k": "section",
"p": "Build step 17 of 25",
"x": "Camera board on the plate: 4 × M2 × 8 (FRM-06) self-tap into the 6 mm standoffs. Plate on the camera pillar: slide its clamp down to the pilot hole, M2 × 16 self-taps into it; aperture stop in front of the lens."
},
{
"t": "Lamp",
"u": "build.html#step-18",
"g": "Build",
"k": "section",
"p": "Build step 18 of 25",
"x": "Holder face-down in the body's round seat, wire entries toward the lead groove (the side away from the clamp), leads along the groove. COB into the holder's square seat, light-emitting face down through the window. Thermal tape (LSR-04) on the COB's back; heatsink on top, fins out. Cap on with 4 × M2 × 12, leads through its slot; tighten evenly until the heatsink no longer turns. Lamp clamp onto the arm bar's outer pilot (M2 × 16), aperture facing the zero point."
},
{
"t": "LED driver",
"u": "build.html#step-19",
"g": "Build",
"k": "section",
"p": "Build step 19 of 25",
"x": "E-stop pressed, adapter unplugged (HE + carries motor-power voltage). Driver (LSR-02, NLDD-350HW) into the short frame on the controller tray (double-sided tape). Read which lead colour is which on its label. +Vin lead (bare 5 mm end) under the SKR Pico HE + screw (terminal marked 12/24V); −Vin lead under HE − (terminal marked IO23; output port from M08.2, normally M62 P4)."
},
{
"t": "Tilt yoke",
"u": "build.html#step-20",
"g": "Build",
"k": "section",
"p": "Build step 20 of 25",
"x": "Yoke on the drum (4 × M2 × 12 self-tap into the OG-40 pilots) with its arms along ±Y: at M3 = 0 the tilt axis is square to the camera direction (+X) and the flag holes on the drum stay clear. The pulley-side arm is +Y."
},
{
"t": "Cradle, spin motor and platter",
"u": "build.html#step-21",
"g": "Build",
"k": "section",
"p": "Build step 21 of 25",
"x": "Pancake motor under the cradle floor (shaft up through it, 4 × M3 × 8). Platter on the shaft: M2 nut in its slot, M2 × 8 through the hub onto the D flat; platter top level with the stub-bolt axis (the end blocks stand 10 mm higher)."
},
{
"t": "Stub axles and bearings",
"u": "build.html#step-22",
"g": "Build",
"k": "section",
"p": "Build step 22 of 25",
"x": "Pulley side: bolt through 60T pulley → 1 mm shim → 608 (outer face of the arm) → 6.8 mm spacer → cradle nut. Other side: the same with the 9.4 mm spacer instead of the pulley. Hold each bolt head with the spanner; snug, not tight."
},
{
"t": "Tilt motor",
"u": "build.html#step-23",
"g": "Build",
"k": "section",
"p": "Build step 23 of 25",
"x": "E-stop pressed: motor cable into the SKR Pico Z1 socket first, along the yoke arm with slack for the table's ±180°. Motor on the inner face of the pulley-side arm above the axis, shaft out through the arm slot (4 × M3 × 8 in the counterbored slots of the 46 mm motor pad); 20T pulley outside, level with the 60T; belt on; slide the motor up to tension (~3 mm deflection); tighten."
},
{
"t": "Scan camera",
"u": "build.html#step-24",
"g": "Build",
"k": "section",
"p": "Build step 24 of 25",
"x": "Camera board on the scan plate's standoffs (4 × M2 × 8); plate on the post, M2 × 16 into its pilot: lens centre 168 mm above the zero point (318 mm above the deck), looking 15° down."
},
{
"t": "Status screen (optional)",
"u": "build.html#step-25",
"g": "Build",
"k": "section",
"p": "Build step 25 of 25",
"x": "Module into the stand's pocket, display outward, cable socket through the window behind it; bezel on, 4 × M2 × 8 snug (it presses only the two short ends: stop when the module no longer moves). Stand onto its 4 deck pilots on the NW tile beside the controller tray (M2 × 12), face toward the laptop side; cable out of the open back to the hub."
}
];
