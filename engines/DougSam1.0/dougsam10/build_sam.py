

import logging
import os

import torch
from hydra import compose
from hydra.utils import instantiate
from omegaconf import OmegaConf

import dougsam10

# Check if the user is running Python from the parent directory of the dougsam10 repo
# (i.e. the directory where this repo is cloned into) -- this is not supported since
# it could shadow the dougsam10 package and cause issues.
if os.path.isdir(os.path.join(dougsam10.__path__[0], "dougsam10")):
    # If the user has "dougsam10/dougsam10" in their path, they are likey importing the repo itself
    # as "dougsam10" rather than importing the "dougsam10" python package (i.e. "dougsam10/dougsam10" directory).
    # This typically happens because the user is running Python from the parent directory
    # that contains the dougsam10 repo they cloned.
    raise RuntimeError(
        "You're likely running Python from the parent directory of the dougsam10 repository "
        "(i.e. the directory where https://github.com/dougsam10/dougsam10 is cloned into). "
        "This is not supported since the `dougsam10` Python package could be shadowed by the "
        "repository name (the repository is also named `dougsam10` and contains the Python package "
        "in `dougsam10/dougsam10`). Please run Python from another directory (e.g. from the repo dir "
        "rather than its parent dir, or from your home directory) after installing DougSam 1.0."
    )


HF_MODEL_ID_TO_FILENAMES = {
    "recorteideal/dougsam10-hiera-tiny": (
        "configs/dougsam10/dougsam10_hiera_t.yaml",
        "dougsam10_hiera_tiny.pt",
    ),
    "recorteideal/dougsam10-hiera-small": (
        "configs/dougsam10/dougsam10_hiera_s.yaml",
        "dougsam10_hiera_small.pt",
    ),
    "recorteideal/dougsam10-hiera-base-plus": (
        "configs/dougsam10/dougsam10_hiera_b+.yaml",
        "dougsam10_hiera_base_plus.pt",
    ),
    "recorteideal/dougsam10-hiera-large": (
        "configs/dougsam10/dougsam10_hiera_l.yaml",
        "dougsam10_hiera_large.pt",
    ),
    "recorteideal/dougsam10-hiera-tiny": (
        "configs/dougsam10/dougsam10_hiera_t.yaml",
        "dougsam10_hiera_tiny.pt",
    ),
    "recorteideal/dougsam10-hiera-small": (
        "configs/dougsam10/dougsam10_hiera_s.yaml",
        "dougsam10_hiera_small.pt",
    ),
    "recorteideal/dougsam10-hiera-base-plus": (
        "configs/dougsam10/dougsam10_hiera_b+.yaml",
        "dougsam10_hiera_base_plus.pt",
    ),
    "recorteideal/dougsam10-hiera-large": (
        "configs/dougsam10/dougsam10_hiera_l.yaml",
        "dougsam10_hiera_large.pt",
    ),
}


def build_dougsam10(
    config_file,
    ckpt_path=None,
    device="cuda",
    mode="eval",
    hydra_overrides_extra=[],
    apply_postprocessing=True,
    **kwargs,
):

    if apply_postprocessing:
        hydra_overrides_extra = hydra_overrides_extra.copy()
        hydra_overrides_extra += [
            # dynamically fall back to multi-mask if the single mask is not stable
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_via_stability=true",
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_stability_delta=0.05",
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_stability_thresh=0.98",
        ]
    # Read config and init model
    cfg = compose(config_name=config_file, overrides=hydra_overrides_extra)
    OmegaConf.resolve(cfg)
    model = instantiate(cfg.model, _recursive_=True)
    _load_checkpoint(model, ckpt_path)
    model = model.to(device)
    if mode == "eval":
        model.eval()
    return model


def build_dougsam10_video_predictor(
    config_file,
    ckpt_path=None,
    device="cuda",
    mode="eval",
    hydra_overrides_extra=[],
    apply_postprocessing=True,
    vos_optimized=False,
    **kwargs,
):
    hydra_overrides = [
        "++model._target_=dougsam10.dougsam10_video_predictor.DougSam10VideoPredictor",
    ]
    if vos_optimized:
        hydra_overrides = [
            "++model._target_=dougsam10.dougsam10_video_predictor.DougSam10VideoPredictorVOS",
            "++model.compile_image_encoder=True",  # Let dougsam10_base handle this
        ]

    if apply_postprocessing:
        hydra_overrides_extra = hydra_overrides_extra.copy()
        hydra_overrides_extra += [
            # dynamically fall back to multi-mask if the single mask is not stable
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_via_stability=true",
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_stability_delta=0.05",
            "++model.sam_mask_decoder_extra_args.dynamic_multimask_stability_thresh=0.98",
            # the sigmoid mask logits on interacted frames with clicks in the memory encoder so that the encoded masks are exactly as what users see from clicking
            "++model.binarize_mask_from_pts_for_mem_enc=true",
            # fill small holes in the low-res masks up to `fill_hole_area` (before resizing them to the original video resolution)
            "++model.fill_hole_area=8",
        ]
    hydra_overrides.extend(hydra_overrides_extra)

    # Read config and init model
    cfg = compose(config_name=config_file, overrides=hydra_overrides)
    OmegaConf.resolve(cfg)
    model = instantiate(cfg.model, _recursive_=True)
    _load_checkpoint(model, ckpt_path)
    model = model.to(device)
    if mode == "eval":
        model.eval()
    return model


def _hf_download(model_id):
    from huggingface_hub import hf_hub_download

    config_name, checkpoint_name = HF_MODEL_ID_TO_FILENAMES[model_id]
    ckpt_path = hf_hub_download(repo_id=model_id, filename=checkpoint_name)
    return config_name, ckpt_path


def build_dougsam10_hf(model_id, **kwargs):
    config_name, ckpt_path = _hf_download(model_id)
    return build_dougsam10(config_file=config_name, ckpt_path=ckpt_path, **kwargs)


def build_dougsam10_video_predictor_hf(model_id, **kwargs):
    config_name, ckpt_path = _hf_download(model_id)
    return build_dougsam10_video_predictor(
        config_file=config_name, ckpt_path=ckpt_path, **kwargs
    )


def _load_checkpoint(model, ckpt_path):
    if ckpt_path is not None:
        sd = torch.load(ckpt_path, map_location="cpu", weights_only=True)["model"]
        missing_keys, unexpected_keys = model.load_state_dict(sd)
        if missing_keys:
            logging.error(missing_keys)
            raise RuntimeError()
        if unexpected_keys:
            logging.error(unexpected_keys)
            raise RuntimeError()
        logging.info("Loaded checkpoint sucessfully")
