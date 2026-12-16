# Model licenses

Model files are fetched from their pinned source using `python -m scripts.fetch`. `models/manifest.json` records revisions and verified hashes for individual files. Release archives contain the downloader and manifest.

| Model or conversion | Licensing and scope |
|---|---|
| Whisper Small, Base and Medium | MIT. Small is the default runtime. [OpenAI Whisper](https://github.com/openai/whisper/blob/main/LICENSE) · [CTranslate2 Small](https://huggingface.co/Systran/faster-whisper-small) · [Medium](https://huggingface.co/Systran/faster-whisper-medium) |
| Large-v3 and Turbo with MLX, and whisper.cpp Small Q5 | Whisper-derived weights with MIT upstream. The selected files are pinned to their publishing revisions. [Turbo Q4](https://huggingface.co/mlx-community/whisper-large-v3-turbo-q4) · [Large-v3 Q4](https://huggingface.co/mlx-community/whisper-large-v3-mlx-4bit) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) |
| Iraqi Small research candidate | Publisher marks it Apache-2.0. The manifest and conversion experiment record the separate MIT tokenizer and limited information about training-set provenance. [Candidate](https://huggingface.co/otozz/whisper-small-finetune_iraqi) · [Methods](research/LOCAL-INTELLIGENCE.md) |
| Qwen2.5-1.5B-Instruct MLX 4-bit | Apache-2.0. Optional research with local LoRA over SADA-authored text. [Model card](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit) |
| Optional YAMNet ONNX | The downloaded bundle includes the publisher's notice. Validate applicability before distributing any re-bundled weight. [Pinned model source](https://huggingface.co/mydubber-org/yamnet-onnx) |
| Iraqi Sign Language recognition/translation | The release includes tools and synthetic temporal experiments. Iraqi sign recognition checkpoint and human clip approvals are pending |

The artifacts describe experimental comparisons, including weak synthetic speech results. See the [model card](MODEL-CARD.md) and [provenance record](research/LOCAL-INTELLIGENCE.md).
