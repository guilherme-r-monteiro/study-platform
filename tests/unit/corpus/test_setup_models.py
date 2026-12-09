import hashlib
from pathlib import Path

import pytest

from organon.setup_models import ModelCheckFailed, ModelFiles, ModelRole, install_model, snapshot_dir

CONTENT = b"model bytes"


def model(files: dict[str, str]) -> ModelFiles:
    return ModelFiles(name="fake/model", role=ModelRole.EMBEDDING, repo="fake/model-onnx", revision="abc", files=files)


def write_files(target: ModelFiles, models_dir: Path) -> None:
    folder = snapshot_dir(models_dir, target)
    folder.mkdir(parents=True)
    (folder / "model.onnx").write_bytes(CONTENT)


def test_install_checks_the_file_hashes(tmp_path: Path) -> None:
    good = model({"model.onnx": hashlib.sha256(CONTENT).hexdigest()})
    assert install_model(tmp_path / "a", good, write_files) == tmp_path / "a" / "models--fake--model-onnx" / "snapshots" / "abc"
    with pytest.raises(ModelCheckFailed, match="model.onnx"):
        install_model(tmp_path / "b", model({"model.onnx": "0" * 64}), write_files)
