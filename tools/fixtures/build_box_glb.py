import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET_DIRECTORY = ROOT / "tests" / "fixtures" / "media"
TARGET = TARGET_DIRECTORY / "box.glb"
MANIFEST = TARGET_DIRECTORY / "MANIFEST.sha256"
HALF = 0.5
GLB_MAGIC = b"glTF"
GLB_VERSION = 2
JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942
ALIGNMENT = 4
FLOAT_COMPONENT = 5126
USHORT_COMPONENT = 5123
ARRAY_BUFFER = 34962
ELEMENT_ARRAY_BUFFER = 34963
VERTICES = tuple(
    (x * HALF, y * HALF, z * HALF) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)
)
TRIANGLES = (
    (4, 5, 7), (4, 7, 6),
    (0, 2, 3), (0, 3, 1),
    (1, 3, 7), (1, 7, 5),
    (0, 4, 6), (0, 6, 2),
    (2, 6, 7), (2, 7, 3),
    (0, 1, 5), (0, 5, 4),
)


def _padded(data: bytes, filler: bytes) -> bytes:
    return data + filler * (-len(data) % ALIGNMENT)


def _binary_buffer() -> tuple[bytes, int, int]:
    positions = b"".join(struct.pack("<3f", *vertex) for vertex in VERTICES)
    indices = _padded(b"".join(struct.pack("<3H", *triangle) for triangle in TRIANGLES), b"\0")
    return positions + indices, len(positions), len(indices)


def _description(total: int, position_bytes: int, index_bytes: int) -> dict[str, object]:
    return {
        "asset": {"version": "2.0", "generator": "organon build_box_glb"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "buffers": [{"byteLength": total}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": position_bytes, "target": ARRAY_BUFFER},
            {"buffer": 0, "byteOffset": position_bytes, "byteLength": index_bytes, "target": ELEMENT_ARRAY_BUFFER},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": FLOAT_COMPONENT, "count": len(VERTICES), "type": "VEC3",
             "min": [-HALF] * 3, "max": [HALF] * 3},
            {"bufferView": 1, "componentType": USHORT_COMPONENT, "count": len(TRIANGLES) * 3, "type": "SCALAR"},
        ],
    }


def _chunk(kind: int, data: bytes) -> bytes:
    return struct.pack("<II", len(data), kind) + data


def build() -> bytes:
    binary, position_bytes, index_bytes = _binary_buffer()
    description = json.dumps(_description(len(binary), position_bytes, index_bytes), separators=(",", ":"))
    chunks = _chunk(JSON_CHUNK, _padded(description.encode(), b" ")) + _chunk(BIN_CHUNK, binary)
    return GLB_MAGIC + struct.pack("<II", GLB_VERSION, 12 + len(chunks)) + chunks


if __name__ == "__main__":
    content = build()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(content)
    MANIFEST.write_text(f"{hashlib.sha256(content).hexdigest()}  {TARGET.name}\n")
