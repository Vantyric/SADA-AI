"""Bounded keyframes for a distinct, non-linguistic 3D research lab."""

from itertools import pairwise
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .schema import Record, Reference

FINGERS = ("thumb", "index", "middle", "ring", "little")
SIDES = ("L", "R")
BONES = ("hips", "spine", "chest", "neck", "head") + tuple(
    side + "_" + name
    for side in SIDES
    for name in (
        "shoulder",
        "upperArm",
        "forearm",
        "hand",
        *(f"{finger}{number}" for finger in FINGERS for number in range(1, 4)),
    )
)
FACE = ("mouthOpen", "browUp", "blink")
COMPONENT = Annotated[float, Field(ge=-1, le=1, allow_inf_nan=False)]
WEIGHT = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
MAX_MOTION = 3 * 1024 * 1024


class Frame(Record):
    t: float = Field(ge=0, le=30, allow_inf_nan=False)
    joints: dict[str, tuple[COMPONENT, COMPONENT, COMPONENT, COMPONENT]]
    face: dict[str, WEIGHT] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_pose(self):
        if not self.joints or set(self.joints) - set(BONES) or set(self.face) - set(FACE):
            raise ValueError("Unknown or missing rig channels")
        if any(not 0.98 <= sum(v * v for v in q) <= 1.02 for q in self.joints.values()):
            raise ValueError("Expected normalized joint quaternions")
        return self


class Motion(Record):
    schema_version: Literal["sada-rig-1"]
    consent_ref: Reference
    rights_ref: Reference
    reviewer_ref: Reference
    frames: list[Frame] = Field(min_length=2, max_length=450)

    @model_validator(mode="after")
    def validate_timeline(self):
        times = [f.t for f in self.frames]
        if times[0] != 0 or times[-1] < 0.1 or any(b <= a for a, b in pairwise(times)):
            raise ValueError("Keyframes must begin at 0 and advance in seconds")
        return self


def read_motion(file):
    if file.is_symlink() or not file.is_file() or not 0 < file.stat().st_size <= MAX_MOTION:
        raise ValueError("Choose a local motion file up to 3 MiB")
    return Motion.model_validate_json(file.read_bytes())
