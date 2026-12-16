# Third-party notices

SADA's original code and materials use the [MIT license](LICENSE). External components keep the following rights and notices. Standard installation fetches dependencies from `uv.lock` and the selected model from `models/manifest.json`.

| Component | License or source |
|---|---|
| Vendored Three.js r180 | MIT. The exact two browser modules and [license text](apps/web/vendor/three.LICENSE.txt) accompany the release. [Upstream](https://github.com/mrdoob/three.js/tree/r180) |
| FastAPI / Starlette | MIT / BSD-3-Clause. [FastAPI](https://github.com/fastapi/fastapi/blob/master/LICENSE) · [Starlette](https://github.com/Kludex/starlette/blob/main/LICENSE.md) |
| faster-whisper, CTranslate2 | MIT. [faster-whisper](https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE) · [CTranslate2](https://github.com/OpenNMT/CTranslate2/blob/master/LICENSE) |
| PyAV / FFmpeg | BSD-3-Clause wrapper. The user's package distribution supplies the FFmpeg libraries and their matching notices. Source archives here contain neither executable. [PyAV](https://github.com/PyAV-Org/PyAV/blob/main/LICENSE.txt) · [FFmpeg terms](https://ffmpeg.org/legal.html) |
| eSpeak NG | GPL-3.0-or-later. The separately installed loader and voice runtime retain their notices. SADA's source archive contains no eSpeak binaries. [eSpeak NG](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING) |
| Optional PyTorch, MediaPipe, OpenCV, ONNX Runtime | Keep the licenses supplied by the package installers. [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE) · [MediaPipe](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE) · [OpenCV](https://github.com/opencv/opencv/blob/4.x/LICENSE) · [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) |
| DejaVu and Liberation fonts in competition PDFs | The PDFs include embedded glyph subsets. Font copyrights and licenses are documented in [Attribution](ATTRIBUTION.md). Browser typography uses system fonts |
| Playwright and axe-core | Local testing tools. [Playwright Apache-2.0](https://github.com/microsoft/playwright/blob/main/LICENSE) · [axe-core MPL-2.0](https://github.com/dequelabs/axe-core/blob/develop/LICENSE) |

Model terms are in [MODEL-LICENSES.md](MODEL-LICENSES.md). SADA's download scripts verify selected public files against their pinned upstream hashes. Component providers set the terms for installing and redistributing their software or models.
