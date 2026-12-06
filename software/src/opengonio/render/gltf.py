"""glTF 2.0 binary (.glb) writer and reader, no dependencies [T40].

One node, one mesh, one metallic-roughness material, optionally one base-colour picture (PNG, with a UV per vertex,
origin top-left as glTF wants). Geometry stays in the scanner's millimetres and Z-up frame;
the node's scale (0.001) and rotation (-90 deg about X) make it metres and Y-up, as glTF requires, so Blender,
Unity, Unreal and three.js place it right side up at its real size.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from .material import Material
from .mesh import Mesh

Z_UP_TO_Y_UP = [-math.sin(math.pi / 4), 0.0, 0.0, math.cos(math.pi / 4)]     # quaternion x y z w


def _pad(b: bytes, fill: bytes) -> bytes:
    return b + fill * ((4 - len(b) % 4) % 4)


def glb_bytes(mesh: Mesh, material: Material, extras: dict | None = None, uv: np.ndarray | None = None,
              png: bytes | None = None, mr_png: bytes | None = None) -> bytes:
    """png: the base colour picture. mr_png: a metallic-roughness picture (green: roughness, blue: metallic), for a
    roughness that varies over the surface; the material's roughness factor is then 1 so the picture's value stands."""
    pos = np.ascontiguousarray(mesh.positions, np.float32)
    nrm = np.ascontiguousarray(mesh.normals, np.float32)
    idx = np.ascontiguousarray(mesh.indices, np.uint32)
    blobs = [pos.tobytes(), nrm.tobytes(), idx.tobytes()]
    targets = [34962, 34962, 34963]                                  # ARRAY_BUFFER, ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER
    textured = uv is not None and png is not None
    if textured:
        blobs += [np.ascontiguousarray(uv, np.float32).tobytes(), png]
        targets += [34962, None]                                     # the picture is not vertex data: no target
        if mr_png is not None:
            blobs.append(mr_png)
            targets.append(None)
    views, offset = [], 0
    for b, target in zip(blobs, targets):
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(b), **({"target": target} if target else {})})
        offset += len(_pad(b, b"\x00"))
    binary = b"".join(_pad(b, b"\x00") for b in blobs)
    doc = {
        "asset": {"version": "2.0", "generator": "opengonio.render"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"name": mesh.name, "mesh": 0, "rotation": Z_UP_TO_Y_UP, "scale": [0.001] * 3}],
        "meshes": [{"name": mesh.name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2,
                                                       "material": 0, "mode": 4}]}],
        "materials": [material.to_gltf()],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3",
             "min": pos.min(0).tolist(), "max": pos.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(nrm), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": int(idx.size), "type": "SCALAR"}],
        "bufferViews": views,
        "buffers": [{"byteLength": len(binary)}],
    }
    if textured:
        doc["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_0"] = 3
        doc["accessors"].append({"bufferView": 3, "componentType": 5126, "count": len(uv), "type": "VEC2"})
        doc["images"] = [{"bufferView": 4, "mimeType": "image/png"}]
        doc["samplers"] = [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}]   # linear, clamp to edge
        doc["textures"] = [{"source": 0, "sampler": 0}]
        doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
        if mr_png is not None:
            doc["images"].append({"bufferView": 5, "mimeType": "image/png"})
            doc["textures"].append({"source": 1, "sampler": 0})
            doc["materials"][0]["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": 1}
            doc["materials"][0]["pbrMetallicRoughness"]["roughnessFactor"] = 1.0
    if extras:
        doc["asset"]["extras"] = extras
    js = _pad(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def glb_parts(parts: list[tuple[Mesh, Material]], name: str, extras: dict | None = None) -> bytes:
    """One object with a material slot per part: a mesh with one primitive per (mesh, material) pair."""
    blobs, targets, accessors, prims, mats = [], [], [], [], []
    for k, (mesh, material) in enumerate(parts):
        pos = np.ascontiguousarray(mesh.positions, np.float32)
        nrm = np.ascontiguousarray(mesh.normals, np.float32)
        idx = np.ascontiguousarray(mesh.indices, np.uint32)
        blobs += [pos.tobytes(), nrm.tobytes(), idx.tobytes()]
        targets += [34962, 34962, 34963]
        accessors += [{"bufferView": 3 * k, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": pos.min(0).tolist(), "max": pos.max(0).tolist()},
                      {"bufferView": 3 * k + 1, "componentType": 5126, "count": len(nrm), "type": "VEC3"},
                      {"bufferView": 3 * k + 2, "componentType": 5125, "count": int(idx.size), "type": "SCALAR"}]
        prims.append({"attributes": {"POSITION": 3 * k, "NORMAL": 3 * k + 1}, "indices": 3 * k + 2, "material": k, "mode": 4})
        mats.append(material.to_gltf())
    views, offset = [], 0
    for b, target in zip(blobs, targets):
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(b), "target": target})
        offset += len(_pad(b, b"\x00"))
    binary = b"".join(_pad(b, b"\x00") for b in blobs)
    doc = {"asset": {"version": "2.0", "generator": "opengonio.render"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"name": name, "mesh": 0, "rotation": Z_UP_TO_Y_UP, "scale": [0.001] * 3}],
           "meshes": [{"name": name, "primitives": prims}], "materials": mats, "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    if extras:
        doc["asset"]["extras"] = extras
    js = _pad(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def write_glb(path: str | Path, mesh: Mesh, material: Material, extras: dict | None = None, uv: np.ndarray | None = None,
              png: bytes | None = None, mr_png: bytes | None = None) -> Path:
    p = Path(path)
    p.write_bytes(glb_bytes(mesh, material, extras, uv, png, mr_png))
    return p


def read_glb(data: bytes | str | Path) -> tuple[dict, bytes]:
    """-> (glTF JSON, BIN chunk). Checks the header and chunk layout."""
    if not isinstance(data, (bytes, bytearray)):
        data = Path(data).read_bytes()
    magic, version, total = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or total != len(data):
        raise ValueError("not a glTF 2.0 binary")
    jl, jt = struct.unpack_from("<I4s", data, 12)
    if jt != b"JSON" or jl % 4:
        raise ValueError("first chunk must be 4-byte aligned JSON")
    doc = json.loads(data[20:20 + jl])
    bl, bt = struct.unpack_from("<I4s", data, 20 + jl)
    if bt != b"BIN\x00":
        raise ValueError("second chunk must be BIN")
    return doc, bytes(data[28 + jl:28 + jl + bl])


def mesh_from_glb(data: bytes | str | Path) -> tuple[Mesh, dict]:
    """First primitive of the first mesh -> Mesh (in the file's own units and axes) + its material JSON."""
    doc, binary = read_glb(data)
    prim = doc["meshes"][0]["primitives"][0]

    def acc(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        n = {"VEC3": 3, "SCALAR": 1}[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(binary, dt, a["count"] * n, start).reshape(-1, n) if n > 1 else \
            np.frombuffer(binary, dt, a["count"], start)
    pos = acc(prim["attributes"]["POSITION"]).astype(float)
    nrm = acc(prim["attributes"]["NORMAL"]).astype(float)
    idx = acc(prim["indices"]).astype(np.int64).reshape(-1, 3)
    mat = doc["materials"][prim["material"]] if "material" in prim else {}
    return Mesh(pos, nrm, idx, doc["meshes"][0].get("name", "mesh")), mat
