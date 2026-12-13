"""Read the editable indexed obstacle timelines at their native camera positions."""

from functools import lru_cache
from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parents[1] / "art" / "obstacles"
FAR, NEAR, STEP = 156, -20, 4
FULL_DISTANCES = tuple(range(FAR, NEAR-1, -STEP))
PARTIAL_DISTANCES = (*range(FAR,60,-12), *range(60,20,-6), *range(20,NEAR-1,-4))
SHEETS = {
    "rift": ("Faults", 12, 291, (160, 88), 4),
    "creeper": ("Low vines", 10, 97, (160, 88), 3),
    "vine": ("High vines", 9, 45, (160, 88), 3),
    "bat": ("Bat flight", 2, 14, (32, 16), 6),
    "glide": ("Bat glide", 7, 7, (32, 16), 6),
}


@lru_cache(None)
def sheet(kind):
    name, columns, frames, (w, h), inks = SHEETS[kind]
    folder = ART if kind in ("bat", "glide") else ART.parent / "storm"
    im = Image.open(folder / (name + ".png"))
    if (im.mode != "P" or im.size != (w*columns, h*((frames+columns-1)//columns))
            or im.info.get("transparency") != 0 or im.getextrema() != (0, inks)):
        raise ValueError(f"Invalid native atlas for {name}")
    raw = im.getpalette()
    return im, tuple(tuple(raw[3*i:3*i+3]) for i in range(1, inks+1))


def cel(kind, index):
    _, columns, frames, (w, h), _ = SHEETS[kind]
    if not 0 <= index < frames:
        raise ValueError(f"{kind} has no cel {index}")
    row, col = divmod(index, columns)
    return sheet(kind)[0].crop((col*w, row*h, (col+1)*w, (row+1)*h))


def hazard_mask(kind, ahead, lanes=7, length=1):
    if kind not in ("rift", "vine", "creeper") or lanes not in (3, 6, 7):
        raise ValueError(f"Invalid obstacle layout: {kind}, lanes {lanes}")
    if kind == "vine" and lanes != 7 or length not in ((1, 2, 3) if kind == "rift" else (1,)):
        raise ValueError(f"Invalid span or depth for {kind}")
    distances = FULL_DISTANCES if lanes == 7 else PARTIAL_DISTANCES
    index = distances.index(ahead)
    if kind != "vine":
        partial = len(PARTIAL_DISTANCES)
        index += {3: 0, 6: partial, 7: 2*partial}[lanes]
        index += (length-1)*(2*partial+len(FULL_DISTANCES))
    frame = cel(kind, index)
    # The composite uses the palette indices, independent of their luminance.
    return Image.frombytes("L", frame.size, frame.tobytes())
