"""Convert the licensed Iraqi Small checkpoint using a verified base tokenizer."""

import shutil
from pathlib import Path

from ctranslate2.converters import TransformersConverter

from scripts.fetch import MANIFEST, ROOT, matches


def main():
    target = Path("private/iraqi-transformers").resolve()
    target.mkdir(exist_ok=True, parents=True)
    for name in ("iraqi-small-weights", "small-tokenizer"):
        for filename, expected in MANIFEST[name]["files"].items():
            source = ROOT / name / filename
            if not matches(source, expected):
                raise RuntimeError(f"Missing or invalid {name}/{filename}")
            if filename != "model.safetensors":
                shutil.copyfile(source, target / filename)
            elif not (target / filename).exists():
                (target / filename).hardlink_to(source)
    converter = TransformersConverter(
        str(target), copy_files=["tokenizer.json", "preprocessor_config.json"], load_as_float16=True
    )
    converter.convert(str(Path("private/iraqi-ct2").resolve()), quantization="float16", force=True)


if __name__ == "__main__":
    main()
