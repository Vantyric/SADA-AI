"""Local, foreground-only MediaPipe pipeline. Never opens a camera at import."""

import json
import time

import numpy as np

from .store import identifier, save, validate


def pipeline(backend):
    if backend == "cpu":
        from .cpu import CPU

        return CPU()
    if backend == "holistic":
        import mediapipe as mp

        return mp.solutions.holistic.Holistic(model_complexity=1)
    raise ValueError(backend)


def extract(engine, image, ms):
    if hasattr(engine, "extract"):
        return engine.extract(image, ms)

    import cv2

    result = engine.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

    def points(group):
        return [[p.x, p.y, p.z] for p in group.landmark] if group else None

    return {
        "ms": ms,
        "left": points(result.left_hand_landmarks),
        "right": points(result.right_hand_landmarks),
        "body": points(result.pose_landmarks),
        "face": points(result.face_landmarks),
    }


def capture(con, meta, raw_ok=False, confirm=False, backend="cpu"):
    validate(meta)
    if not confirm or raw_ok is not meta["raw"]:
        raise PermissionError("Explicit capture and matching raw-video choice required")
    import cv2

    frames = []
    raw = []
    with pipeline(backend) as engine:
        camera = cv2.VideoCapture(0)
        try:
            if not camera.isOpened():
                raise RuntimeError("Camera unavailable")
            start = time.monotonic()
            while len(frames) < 120:
                ok, image = camera.read()
                if not ok:
                    raise RuntimeError("Camera interrupted. Discarded capture.")
                ms = int((time.monotonic() - start) * 1000)
                if ms > 10000:
                    break
                if not frames or ms - frames[-1]["ms"] >= 80:
                    frames.append(extract(engine, image, ms))
                    if raw_ok:
                        ok, jpeg = cv2.imencode(".jpg", image)
                        if not ok:
                            raise RuntimeError("Encoding failed")
                        raw.append(jpeg.tobytes())
                cv2.putText(
                    image,
                    f"REC {ms / 1000:.1f}/10s | SPACE finish | ESC discard | video {raw_ok}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 200, 250),
                    2,
                )
                cv2.imshow("SADA | capture", image)
                key = cv2.waitKey(15)
                if key == 27 or cv2.getWindowProperty("SADA | capture", cv2.WND_PROP_VISIBLE) < 1:
                    return None
                if key == 32:
                    break
        finally:
            camera.release()
            cv2.destroyAllWindows()
    if input("Keep this capture locally? Type SAVE to retain: ") == "SAVE":
        return save(con, meta, frames, raw)
    return None


def preview(con, clip):
    import cv2

    meta, sequence = con.execute(
        "SELECT meta,frames FROM clips WHERE id=?", (identifier(clip),)
    ).fetchone()
    frames = json.loads(sequence)
    try:
        for index, f in enumerate(frames):
            record = con.execute(
                "SELECT data FROM preview WHERE clip=? AND idx=?", (clip, index)
            ).fetchone()
            if record:
                pic = cv2.imdecode(np.frombuffer(record[0], np.uint8), cv2.IMREAD_COLOR)
            else:
                pic = np.zeros((540, 960, 3), np.uint8)
                for key, color in [
                    ("body", (180, 180, 180)),
                    ("face", (140, 150, 125)),
                    ("left", (255, 200, 80)),
                    ("right", (100, 210, 255)),
                ]:
                    for x, y, _ in f[key] or []:
                        cv2.circle(
                            pic, (int(x * 960), int(y * 540)), 1 if key == "face" else 3, color, -1
                        )
            cv2.imshow("SADA | private review", pic)
            delay = frames[index + 1]["ms"] - f["ms"] if index + 1 < len(frames) else 500
            if (
                cv2.waitKey(delay) == 27
                or cv2.getWindowProperty("SADA | private review", cv2.WND_PROP_VISIBLE) < 1
            ):
                return False
    finally:
        cv2.destroyAllWindows()
    print(json.loads(meta)["meaning"], json.loads(meta)["variant"])
    return True


def smoke(backend="cpu"):
    """In-memory synthetic probe. Does not request device permissions."""
    import cv2
    import mediapipe as mp

    a = np.zeros((320, 240, 3), np.uint8)
    b = a.copy()
    cv2.circle(b, (80, 90), 40, (255, 255, 255), -1)
    print(
        "OpenCV",
        cv2.__version__,
        "changed pixels:",
        cv2.countNonZero(cv2.cvtColor(cv2.absdiff(a, b), cv2.COLOR_BGR2GRAY)),
    )
    print("MediaPipe", mp.__version__)
    try:
        with pipeline(backend) as engine:
            f = extract(engine, a, 0)
            g = extract(engine, b, 100)
            if any(g[k] for k in ("left", "right", "body")):
                raise ValueError("Unexpected detection on circle")
            if f["left"] or f["right"]:
                raise ValueError("Unexpected detections on blank image")
            print("Blank and circle frames processed. No hand detected.")
    except RuntimeError as exc:
        raise SystemExit(f"Landmark engine unavailable. Do not collect. {exc}") from exc
