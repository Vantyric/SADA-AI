"""Export a reviewed motion already retargeted onto the local SADA rig in Blender.

Run from the repository with Blender --background session.blend --python
visualsign/blender_export.py -- ARMATURE output.json CONSENT RIGHTS REVIEW.
The three references are opaque IDs for separate offline records.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import bpy

FINGERS = ("thumb", "index", "middle", "ring", "little")
BONES = ("hips", "spine", "chest", "neck", "head") + tuple(
    side + "_" + name
    for side in ("L", "R")
    for name in (
        "shoulder",
        "upperArm",
        "forearm",
        "hand",
        *(f"{finger}{number}" for finger in FINGERS for number in range(1, 4)),
    )
)
FACE = ("mouthOpen", "browUp", "blink")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("armature")
    parser.add_argument("output", type=Path)
    parser.add_argument("consent")
    parser.add_argument("rights")
    parser.add_argument("review")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    refs = (args.consent, args.rights, args.review)
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,63}", ref) for ref in refs):
        raise ValueError("Use opaque reference IDs")
    obj = bpy.data.objects.get(args.armature)
    if not obj or obj.type != "ARMATURE" or any(b not in obj.pose.bones for b in BONES):
        raise ValueError("Retarget the motion onto an armature with all documented SADA bones first")
    scene = bpy.context.scene
    start = scene.frame_start
    fps = scene.render.fps / scene.render.fps_base
    duration = (scene.frame_end - start) / fps
    if not 0.1 <= duration <= 30:
        raise ValueError("Motion must be 0.1–30 seconds")
    samples = min(450, int(duration * 15) + 2)
    frames = []
    for i in range(samples):
        elapsed = duration * i / (samples - 1)
        index = start + fps * elapsed
        scene.frame_set(int(index), subframe=index % 1)
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        joints = {}
        for name in BONES:
            q = evaluated.pose.bones[name].matrix_basis.to_quaternion().normalized()
            joints[name] = [q.x, q.y, q.z, q.w]
        face = {name: min(1, max(0, float(evaluated.get(name, 0)))) for name in FACE}
        frames.append({"t": elapsed, "joints": joints, "face": face})
    result = dict(
        schema_version="sada-rig-1",
        consent_ref=args.consent,
        rights_ref=args.rights,
        reviewer_ref=args.review,
        frames=frames,
    )
    # Exclusive, owner-only output. Motion may still identify a participant.
    import os

    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as output:
        json.dump(result, output, allow_nan=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
