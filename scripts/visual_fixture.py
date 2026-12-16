"""Generate an abstract test video. No participant or gesture is depicted."""

import av
import numpy as np

from visualsign.library import Library
from visualsign.schema import Entry


def make_video(path):
    with av.open(str(path), "w") as video:
        track = video.add_stream("libx264", rate=20)
        track.cctx.width, track.cctx.height, track.cctx.pix_fmt = 192, 128, "yuv420p"
        for i in range(48):
            pixels = np.full((128, 192, 3), [24, 39, 70], dtype=np.uint8)
            pixels[30:89, 12 + 2 * i : 49 + 2 * i] = [67, 212, 177]
            for packet in track.encode(av.VideoFrame.from_ndarray(pixels, format="rgb24")):
                video.mux(packet)
        for packet in track.encode():
            video.mux(packet)


def technical_entry(**changes):
    return Entry.model_validate(
        dict(
            phrase_id="test-only",
            kind="human-video",
            language="iraqi-sign",
            meaning="لا أستطيع الحضور",
            category="general",
            variant="test-fixture",
            label="فيديو لاختبار التشغيل",
            aliases=[{"text": "ما أگدر أجي"}],
            rights={
                "signer_ref": "fixture-signer",
                "consent_ref": "fixture-consent",
                "rights_ref": "fixture-rights",
                "download": False,
                "local_playback": True,
            },
        )
        | changes
    )


def approve(library, clip):
    library.review(clip, "deaf", "fixture-deaf", True)
    library.review(clip, "specialist", "fixture-specialist", True)


def make_library(path, fixture):
    library = Library(path)
    clip = library.add(fixture, technical_entry())
    approve(library, clip)
    return library, clip
