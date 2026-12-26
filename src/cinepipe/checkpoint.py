"""Pinned checkpoint download, integrity check and model loading."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass
class LoadedModel:
    model: Any
    weights_path: Path
    weights_sha256: str
    upstream_config: dict
    labels: dict[int, str]


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def load_model_config(path: Path) -> dict:
    with Path(path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_segmentation_model(cfg: dict) -> LoadedModel:
    """Download (revision-pinned) and load a fine-tuned ConvUNetR.

    Raises if the checksum, input contract or label definition differs from
    what our config records, so a different model can never be used silently.
    """
    import cinema
    from cinema import ConvUNetR
    from huggingface_hub import hf_hub_download
    from omegaconf import OmegaConf

    ck = cfg["checkpoint"]
    view = cfg["view"]

    weights_path = Path(hf_hub_download(ck["repo_id"], ck["model_filename"], revision=ck["revision"]))
    digest = sha256_file(weights_path)
    if digest != ck["sha256"]:
        raise RuntimeError(f"Checkpoint sha256 mismatch: expected {ck['sha256']}, got {digest}")

    model = ConvUNetR.from_finetuned(
        repo_id=ck["repo_id"],
        model_filename=ck["model_filename"],
        config_filename=ck["config_filename"],
        revision=ck["revision"],
    )
    model.eval()

    upstream_cfg_path = hf_hub_download(ck["repo_id"], ck["config_filename"], revision=ck["revision"])
    upstream = OmegaConf.to_container(OmegaConf.load(upstream_cfg_path), resolve=True)

    # Cross-check the input contract against the config shipped with the weights.
    up_view = upstream["data"][view]
    expected = cfg["input"]
    problems = []
    if [float(v) for v in up_view["spacing"]] != [float(v) for v in expected["spacing_mm"]]:
        problems.append(f"spacing {up_view['spacing']} != {expected['spacing_mm']}")
    if [int(v) for v in up_view["patch_size"]] != [int(v) for v in expected["patch_size"]]:
        problems.append(f"patch_size {up_view['patch_size']} != {expected['patch_size']}")
    if int(up_view["in_chans"]) != int(expected["in_chans"]):
        problems.append(f"in_chans {up_view['in_chans']} != {expected['in_chans']}")
    labels = {int(k): str(v) for k, v in cfg["labels"].items()}
    if int(upstream["model"]["out_chans"]) != len(labels):
        problems.append(f"out_chans {upstream['model']['out_chans']} != {len(labels)} labels")
    upstream_labels = {0: "background", **cinema.LABEL_TO_NAME}
    if upstream_labels != labels:
        problems.append(f"labels {labels} != upstream {upstream_labels}")
    if problems:
        raise RuntimeError("Checkpoint/config mismatch: " + "; ".join(problems))

    return LoadedModel(model, weights_path, digest, upstream, labels)
