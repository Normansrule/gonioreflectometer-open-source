// Written by tools/make_assets.py (`make build`) from software/src/opengonio/render/gallery.py: do not edit by hand.
window.OG_MATERIALS = [
 {
  "id": "plastic",
  "name": "Glossy plastic",
  "base_color": [
   0.2,
   0.2,
   0.2
  ],
  "roughness": 0.3,
  "metallic": 0.0,
  "base_source": "simulated sample (sim.py)",
  "roughness_source": "simulated sample (sim.py)",
  "games": "Props, casings, toys, interface panels: a clear highlight on a coloured body.",
  "srgb": [
   0.4845,
   0.4845,
   0.4845
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.4845f, 0.4845f, 0.4845f));   // sRGB of linear (0.2, 0.2, 0.2)\nm.SetFloat(\"_Smoothness\", 0.7f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 0f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.2f, 0.2f, 0.2f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.3f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 0f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.4845, 0.4845, 0.4845)   # sRGB of linear (0.2, 0.2, 0.2)\nm.roughness = 0.3\nm.metallic = 0\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.2, 0.2, 0.2), roughness: 0.3, metalness: 0 });",
   "glTF 2.0": "{\n \"name\": \"Glossy plastic\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.2, 0.2, 0.2, 1], \"metallicFactor\": 0, \"roughnessFactor\": 0.3 }\n}"
  }
 },
 {
  "id": "paper",
  "name": "Paper",
  "base_color": [
   0.8,
   0.8,
   0.8
  ],
  "roughness": 0.9,
  "metallic": 0.0,
  "base_source": "simulated sample (sim.py)",
  "roughness_source": "simulated sample (sim.py)",
  "games": "Posters, books, cardboard: almost no highlight, so the texture carries the look.",
  "srgb": [
   0.9063,
   0.9063,
   0.9063
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.9063f, 0.9063f, 0.9063f));   // sRGB of linear (0.8, 0.8, 0.8)\nm.SetFloat(\"_Smoothness\", 0.1f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 0f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.8f, 0.8f, 0.8f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.9f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 0f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.9063, 0.9063, 0.9063)   # sRGB of linear (0.8, 0.8, 0.8)\nm.roughness = 0.9\nm.metallic = 0\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.8, 0.8, 0.8), roughness: 0.9, metalness: 0 });",
   "glTF 2.0": "{\n \"name\": \"Paper\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.8, 0.8, 0.8, 1], \"metallicFactor\": 0, \"roughnessFactor\": 0.9 }\n}"
  }
 },
 {
  "id": "matte",
  "name": "Matte grey",
  "base_color": [
   0.5,
   0.5,
   0.5
  ],
  "roughness": 1.0,
  "metallic": 0.0,
  "base_source": "simulated sample (sim.py)",
  "roughness_source": "simulated sample (sim.py)",
  "games": "A neutral ball for checking a scene's lighting and exposure before the art goes in.",
  "srgb": [
   0.7354,
   0.7354,
   0.7354
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.7354f, 0.7354f, 0.7354f));   // sRGB of linear (0.5, 0.5, 0.5)\nm.SetFloat(\"_Smoothness\", 0f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 0f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.5f, 0.5f, 0.5f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 1f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 0f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.7354, 0.7354, 0.7354)   # sRGB of linear (0.5, 0.5, 0.5)\nm.roughness = 1\nm.metallic = 0\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.5, 0.5, 0.5), roughness: 1, metalness: 0 });",
   "glTF 2.0": "{\n \"name\": \"Matte grey\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.5, 0.5, 0.5, 1], \"metallicFactor\": 0, \"roughnessFactor\": 1 }\n}"
  }
 },
 {
  "id": "gold",
  "name": "Gold",
  "base_color": [
   1.0,
   0.766,
   0.336
  ],
  "roughness": 0.25,
  "metallic": 1.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Coins, jewellery, trim: the colour is in the reflection, there is no diffuse part.",
  "srgb": [
   1.0,
   0.8891,
   0.6147
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(1f, 0.8891f, 0.6147f));   // sRGB of linear (1, 0.766, 0.336)\nm.SetFloat(\"_Smoothness\", 0.75f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 1f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(1f, 0.766f, 0.336f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.25f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 1f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(1, 0.8891, 0.6147)   # sRGB of linear (1, 0.766, 0.336)\nm.roughness = 0.25\nm.metallic = 1\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(1, 0.766, 0.336), roughness: 0.25, metalness: 1 });",
   "glTF 2.0": "{\n \"name\": \"Gold\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [1, 0.766, 0.336, 1], \"metallicFactor\": 1, \"roughnessFactor\": 0.25 }\n}"
  }
 },
 {
  "id": "copper",
  "name": "Copper",
  "base_color": [
   0.955,
   0.637,
   0.538
  ],
  "roughness": 0.35,
  "metallic": 1.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Pipes, wiring, cookware; raise the roughness and darken the base colour for an aged surface.",
  "srgb": [
   0.98,
   0.8193,
   0.7599
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.98f, 0.8193f, 0.7599f));   // sRGB of linear (0.955, 0.637, 0.538)\nm.SetFloat(\"_Smoothness\", 0.65f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 1f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.955f, 0.637f, 0.538f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.35f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 1f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.98, 0.8193, 0.7599)   # sRGB of linear (0.955, 0.637, 0.538)\nm.roughness = 0.35\nm.metallic = 1\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.955, 0.637, 0.538), roughness: 0.35, metalness: 1 });",
   "glTF 2.0": "{\n \"name\": \"Copper\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.955, 0.637, 0.538, 1], \"metallicFactor\": 1, \"roughnessFactor\": 0.35 }\n}"
  }
 },
 {
  "id": "iron",
  "name": "Iron",
  "base_color": [
   0.56,
   0.57,
   0.58
  ],
  "roughness": 0.5,
  "metallic": 1.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Weapons, tools, machinery: a broad, soft highlight.",
  "srgb": [
   0.7736,
   0.7797,
   0.7858
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.7736f, 0.7797f, 0.7858f));   // sRGB of linear (0.56, 0.57, 0.58)\nm.SetFloat(\"_Smoothness\", 0.5f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 1f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.56f, 0.57f, 0.58f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.5f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 1f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.7736, 0.7797, 0.7858)   # sRGB of linear (0.56, 0.57, 0.58)\nm.roughness = 0.5\nm.metallic = 1\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.56, 0.57, 0.58), roughness: 0.5, metalness: 1 });",
   "glTF 2.0": "{\n \"name\": \"Iron\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.56, 0.57, 0.58, 1], \"metallicFactor\": 1, \"roughnessFactor\": 0.5 }\n}"
  }
 },
 {
  "id": "aluminium",
  "name": "Aluminium",
  "base_color": [
   0.913,
   0.921,
   0.925
  ],
  "roughness": 0.3,
  "metallic": 1.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Vehicle and aircraft panels, laptop bodies.",
  "srgb": [
   0.9607,
   0.9644,
   0.9663
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.9607f, 0.9644f, 0.9663f));   // sRGB of linear (0.913, 0.921, 0.925)\nm.SetFloat(\"_Smoothness\", 0.7f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 1f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.913f, 0.921f, 0.925f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.3f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 1f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.9607, 0.9644, 0.9663)   # sRGB of linear (0.913, 0.921, 0.925)\nm.roughness = 0.3\nm.metallic = 1\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.913, 0.921, 0.925), roughness: 0.3, metalness: 1 });",
   "glTF 2.0": "{\n \"name\": \"Aluminium\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.913, 0.921, 0.925, 1], \"metallicFactor\": 1, \"roughnessFactor\": 0.3 }\n}"
  }
 },
 {
  "id": "chromium",
  "name": "Polished chrome",
  "base_color": [
   0.55,
   0.556,
   0.554
  ],
  "roughness": 0.08,
  "metallic": 1.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Car trim, taps, mirror balls: needs reflections of the scene (probes or ray tracing) to read as metal.",
  "srgb": [
   0.7674,
   0.7711,
   0.7699
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.7674f, 0.7711f, 0.7699f));   // sRGB of linear (0.55, 0.556, 0.554)\nm.SetFloat(\"_Smoothness\", 0.92f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 1f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.55f, 0.556f, 0.554f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.08f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 1f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.7674, 0.7711, 0.7699)   # sRGB of linear (0.55, 0.556, 0.554)\nm.roughness = 0.08\nm.metallic = 1\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.55, 0.556, 0.554), roughness: 0.08, metalness: 1 });",
   "glTF 2.0": "{\n \"name\": \"Polished chrome\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.55, 0.556, 0.554, 1], \"metallicFactor\": 1, \"roughnessFactor\": 0.08 }\n}"
  }
 },
 {
  "id": "concrete",
  "name": "Fresh concrete",
  "base_color": [
   0.51,
   0.51,
   0.51
  ],
  "roughness": 0.9,
  "metallic": 0.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "Buildings, pavements: large rough surfaces that set a level's overall brightness.",
  "srgb": [
   0.7419,
   0.7419,
   0.7419
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.7419f, 0.7419f, 0.7419f));   // sRGB of linear (0.51, 0.51, 0.51)\nm.SetFloat(\"_Smoothness\", 0.1f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 0f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.51f, 0.51f, 0.51f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 0.9f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 0f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.7419, 0.7419, 0.7419)   # sRGB of linear (0.51, 0.51, 0.51)\nm.roughness = 0.9\nm.metallic = 0\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.51, 0.51, 0.51), roughness: 0.9, metalness: 0 });",
   "glTF 2.0": "{\n \"name\": \"Fresh concrete\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.51, 0.51, 0.51, 1], \"metallicFactor\": 0, \"roughnessFactor\": 0.9 }\n}"
  }
 },
 {
  "id": "charcoal",
  "name": "Charcoal",
  "base_color": [
   0.02,
   0.02,
   0.02
  ],
  "roughness": 1.0,
  "metallic": 0.0,
  "base_source": "measured base colour, Epic Games [T46]",
  "roughness_source": "example value, not a measurement",
  "games": "The darkest base colour a real surface has: a floor for dark materials, below it they stop receiving light.",
  "srgb": [
   0.1517,
   0.1517,
   0.1517
  ],
  "snippets": {
   "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\nm.SetColor(\"_BaseColor\", new Color(0.1517f, 0.1517f, 0.1517f));   // sRGB of linear (0.02, 0.02, 0.02)\nm.SetFloat(\"_Smoothness\", 0f);                   // 1 - roughness\nm.SetFloat(\"_Metallic\", 0f);",
   "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\nUMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\nM->SetVectorParameterValue(TEXT(\"BaseColor\"), FLinearColor(0.02f, 0.02f, 0.02f));   // linear\nM->SetScalarParameterValue(TEXT(\"Roughness\"), 1f);\nM->SetScalarParameterValue(TEXT(\"Metallic\"), 0f);",
   "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\nm.albedo_color = Color(0.1517, 0.1517, 0.1517)   # sRGB of linear (0.02, 0.02, 0.02)\nm.roughness = 1\nm.metallic = 0\n$MeshInstance3D.material_override = m",
   "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n  color: new THREE.Color().setRGB(0.02, 0.02, 0.02), roughness: 1, metalness: 0 });",
   "glTF 2.0": "{\n \"name\": \"Charcoal\",\n \"pbrMetallicRoughness\": { \"baseColorFactor\": [0.02, 0.02, 0.02, 1], \"metallicFactor\": 0, \"roughnessFactor\": 1 }\n}"
  }
 }
];
