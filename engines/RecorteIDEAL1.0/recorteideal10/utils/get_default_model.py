"""
A helper function to get a default model for quick testing
"""
from pathlib import Path

from hydra import compose, initialize_config_dir
from hydra.core.global_hydra import GlobalHydra
from omegaconf import open_dict

import torch
from recorteideal10.model.recorteideal10 import RecorteIDEAL10


def get_recorteideal10_model(ckpt_path, device=None) -> RecorteIDEAL10:
    GlobalHydra.instance().clear()
    config_dir = str(Path(__file__).resolve().parent.parent / "config")
    with initialize_config_dir(
        version_base="1.3.2",
        config_dir=config_dir,
        job_name="eval_our_config",
    ):
        cfg = compose(config_name="eval_recorteideal_config")

    with open_dict(cfg):
        cfg["weights"] = str(ckpt_path)

    # Load the network weights
    target_device = device if device is not None else torch.device("cuda")
    recorteideal10 = RecorteIDEAL10(cfg, single_object=True).to(target_device).eval()

    weights_path = str(cfg.weights)
    if weights_path.endswith(".safetensors"):
        from safetensors.torch import load_file
        model_weights = load_file(weights_path, device=str(target_device))
    else:
        try:
            model_weights = torch.load(weights_path, map_location=target_device, weights_only=False)
        except Exception:
            from safetensors.torch import load_file
            model_weights = load_file(weights_path, device=str(target_device))

    recorteideal10.load_weights(model_weights)

    return recorteideal10
