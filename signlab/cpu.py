"""Experimental CPU decoder for the exact TFLite assets bundled with MediaPipe 0.10.21.

Input is unmirrored BGR. All geometric crops and thresholds are engineering
heuristics requiring real-world validation. No asset downloads.
"""

from pathlib import Path

import cv2
import mediapipe
import numpy as np


def load(asset):
    path = Path(mediapipe.__file__).parent / "modules" / (asset + ".tflite")
    net = cv2.dnn.readNetFromTFLite(str(path))
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    return net


def run(net, frame):
    net.setInput(cv2.dnn.blobFromImage(frame, scalefactor=1 / 255.0, swapRB=True))
    names = net.getUnconnectedOutLayersNames()
    return dict(zip(names, net.forward(names), strict=True))


def region(frame, centre, span, angle, size):
    mat = cv2.getRotationMatrix2D(tuple(map(float, centre)), angle, size / span)
    mat[:, 2] += size / 2 - centre
    return cv2.warpAffine(frame, mat, (size, size)), cv2.invertAffineTransform(mat)


def unproject(data, inverse, w, h):
    xy = cv2.transform(data[:, :2].reshape(-1, 1, 2), inverse).reshape(-1, 2)
    depth = data[:, 2:3] * np.linalg.norm(inverse[0, :2])
    return (np.hstack([xy, depth]) / [w, h, w]).tolist()


class CPU:
    def __init__(self):
        self.palm = load("palm_detection/palm_detection_full")
        self.hand = load("hand_landmark/hand_landmark_full")
        self.pose = load("pose_landmark/pose_landmark_full")
        self.face = load("face_landmark/face_landmark")
        self.anchors = np.array(
            [
                [(x + 0.5) * stride, (y + 0.5) * stride]
                for stride, n in [(8, 2), (16, 6)]
                for y in range(192 // stride)
                for x in range(192 // stride)
                for _ in range(n)
            ]
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def extract(self, image, ms):
        h, w = image.shape[:2]
        centre = np.array([w / 2, h / 2])
        span = max(w, h)
        out = dict(ms=ms, left=None, right=None, face=None, body=None)
        crop, inv = region(image, centre, span, 0, 256)
        pose = run(self.pose, crop)
        if pose["Identity_1"].item() > 0.65:
            joints = pose["Identity"].reshape(39, 5)[:33]
            out["body"] = unproject(joints, inv, w, h)
            pts = np.array(out["body"])[:, :2] * [w, h]
            ear_dist = np.linalg.norm(pts[7] - pts[8])
            if ear_dist > 10:
                patch, local = region(image, pts[0], ear_dist * 2.2, 0, 192)
                face = run(self.face, patch)
                if face["conv2d_31"].item() > 1:
                    out["face"] = unproject(face["conv2d_21"].reshape(468, 3), local, w, h)
        crop, inv = region(image, centre, span, 0, 192)
        palms = run(self.palm, crop)
        scores = palms["Identity_1"].ravel()
        accepted = []
        for idx in scores.argsort()[::-1][:50]:
            if scores[idx] < 1 or len(accepted) >= 2:
                break
            v = palms["Identity"][0, idx]
            palm = (v[:2] + self.anchors[idx] - 96) * (span / 192) + centre
            width = max(v[2:4]) * (span / 192)
            if width < 6 or any(np.linalg.norm(palm - c) < 0.65 * width for c in accepted):
                continue
            direction = v[8:10] - v[4:6]
            direction = direction / max(0.001, float(np.linalg.norm(direction)))
            angle = np.degrees(np.arctan2(direction[1], direction[0])) + 90
            patch, local = region(image, palm + direction * width * 0.45, width * 2.6, angle, 224)
            pred = run(self.hand, patch)
            if pred["Identity_1"].item() > 0.65:
                key = "left" if pred["Identity_2"].item() > 0.5 else "right"
                if out[key] is None:
                    out[key] = unproject(pred["Identity"].reshape(21, 3), local, w, h)
                    accepted.append(palm)
        # A standalone landmark estimator assumes a person crop. Discard
        # body/face guesses with no positive palm+hand evidence.
        if not accepted:
            out["body"] = out["face"] = None
        return out
