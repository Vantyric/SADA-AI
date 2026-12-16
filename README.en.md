# SADA AI | صدى

[العربية](README.md) · [Releases](https://github.com/Vantyric/SADA-AI/releases)

SADA is an open-source communication workbench for Iraqi Arabic speakers, Deaf people and hard-of-hearing people. It runs on a user's computer and supports a shared, two-person conversation. It can record Iraqi Arabic, show a transcript for correction, simplify supported meanings, and read confirmed replies aloud in Arabic.

![The visual translator with a text editor and a sign library status panel.](docs/assets/visual-translator.png)

The v0.6.0 preview includes a visual sign player backed by a local library. An operator can add whole-phrase Iraqi Sign Language videos with rights records. An independent Deaf reviewer and a specialist approve the exact clip and the associated meanings. The public release ships with zero reviewed human videos. Camera recognition for Iraqi Sign Language and evaluation with real signers are pending. The separate WebGL avatar lab previews joint calibration and reviewed local Blender files.

## Install and start

Install Git, Python 3.12, uv, curl and Make. Initial setup requires internet access. The default speech weights are approximately 484 MB. The tested runtime is macOS on Apple Silicon. The Linux and Windows via WSL instructions describe the intended CPU setup and its verification status. [Installation and troubleshooting](documentation/INSTALL.md)

```sh
git clone https://github.com/Vantyric/SADA-AI.git
cd SADA-AI
git checkout v0.6.0
make setup
make doctor
make demo
```

Open [the local application](http://127.0.0.1:8765/). Choose **Record audio** or type an Iraqi Arabic phrase. Correct and confirm the transcript before searching. The conversation and local Arabic playback are available with an empty sign library. After setup, the app can run with the computer disconnected. There are no inference API fees or required keys. Your device supplies the computation and electricity.

## Architecture and evidence

The browser interface uses JavaScript and a static-only service-worker cache. FastAPI serves loopback endpoints. Whisper Small uses CTranslate2 with optional MPS on Apple Silicon and a CPU fallback. SADA's dialect rules and integrity checks protect critical meaning. eSpeak NG provides a local Arabic voice when a suitable installed system voice is unavailable. SQLite stores the optional sign library outside Git. WebGL and Three.js render the experimental avatar separately. [Architecture](ARCHITECTURE.md) · [Visual sign lab](documentation/VISUAL-SIGN.md)

Run `make test`, `make e2e visual-e2e`, and on macOS run `make offline`. The v0.5 controlled comparison recorded **87.65% WER** for Small on 36 artificial recordings. Medium scored **89.29%** against **98.21%** for Small on 12 distinct longer synthetic prompts. Natural Iraqi speech quality and whether Deaf users understand the intended signed meaning require independent human evaluation. [Benchmarks](reports/v5/) · [Research methods](research/LOCAL-INTELLIGENCE.md) · [Release report](SADA-AI-FINAL-PROJECT-CLOSURE.md)

## Contribute and cite

Open an Issue with a synthetic example or submit a Pull Request with a regression check. Keep private content out of public reports. [Contribution guide](CONTRIBUTING.md) · [Issues](https://github.com/Vantyric/SADA-AI/issues) · [Security](SECURITY.md) · [Privacy](PRIVACY.md)

Original project materials use MIT. Outside components keep their own licenses. [License](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES.md) · [Data](DATA-LICENSES.md) · [Models](MODEL-LICENSES.md) · [Attribution](ATTRIBUTION.md) · [Citation](CITATION.cff)
