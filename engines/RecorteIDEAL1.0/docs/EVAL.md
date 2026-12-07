# Evaluation Documentation

This document shows the way to reproduce the quantitative results below on three public benchmarks: **YouTubeMatte**, **VideoMatte** (synthetic) and **CRGNN** (real-world).

## YouTubeMatte

### Preparation
Download the YouTubeMatte dataset and its first-frame segmentation masks from their original distribution channels:
* `YouTubeMatte.zip (6.24G)`
* `YouTubeMatte_first_frame_seg_mask.zip (310K)`

To run the inference scripts, your files should be arranged as:
```
data
   |- YouTubeMatte_first_frame_seg_mask   # for inference only
   |- YouTubeMatte
        |- youtubematte_512x288
        |- youtubematte_1920x1080
```

### Batch Inference
Empirically, for low-resolution (`youtubematte_512x288`) and high-resolution (`youtubematte_1920x1080`) data, we set **different** hyperparameter values for `--warmup`, `--erode_kernel`, and `--dilate_kernel`.

```shell
# lr: youtubematte_512x288
bash evaluation/infer_batch_lr_yt.sh

# hr: youtubematte_1920x1080
bash evaluation/infer_batch_hr_yt.sh
```

### Evaluation
To run the evaluation scripts, your files should be arranged as:

```
data
   |- YouTubeMatte
        |- youtubematte_512x288
        |- youtubematte_1920x1080

   |- results
        |- youtubematte_512x288
        |- youtubematte_1920x1080
```

```shell
# lr: youtubematte_512x288
python evaluation/eval_lr.py \
    --pred-dir ./data/results/youtubematte_512x288 \
    --true-dir ./data/YouTubeMatte/youtubematte_512x288 

# hr: youtubematte_1920x1080
python evaluation/eval_hr.py \
    --pred-dir ./data/results/youtubematte_1920x1080 \
    --true-dir ./data/YouTubeMatte/youtubematte_1920x1080 
```

## VideoMatte

### Preparation
Baixe os conjuntos `videomatte_512x512.tar (1.8G)`, `videomatte_1920x1080.tar (2.2G)` e `VideoMatte_first_frame_seg_mask.zip (416K)` nos canais oficiais de distribuição do dataset.

To run the inference scripts, your files should be arranged as:
```
data
   |- VideoMatte_first_frame_seg_mask   # for inference only
   |- VideoMatte
        |- videomatte_512x288
        |- videomatte_1920x1080
```

### Batch Inference
Empirically, for low-resolution (`videomatte_512x288`) and high-resolution (`videomatte_1920x1080`) data, we set **different** hyperparameter values for `--warmup`, `--erode_kernel`, and `--dilate_kernel`.

```shell
# lr: videomatte_512x288
bash evaluation/infer_batch_lr_vm.sh

# hr: videomatte_1920x1080
bash evaluation/infer_batch_hr_vm.sh
```

### Evaluation
To run the evaluation scripts, your files should be arranged as:

```
data
   |- VideoMatte
        |- videomatte_512x288
        |- videomatte_1920x1080

   |- results
        |- videomatte_512x288
        |- videomatte_512x288
```

```shell
# lr: videomatte_512x288
python evaluation/eval_lr.py \
    --pred-dir ./data/results/videomatte_512x288 \
    --true-dir ./data/VideoMatte/videomatte_512x288 

# hr: videomatte_1920x1080
python evaluation/eval_hr.py \
    --pred-dir ./data/results/videomatte_1920x1080 \
    --true-dir ./data/VideoMatte/videomatte_1920x1080 
```

## CRGNN

### Preparation
Baixe `real_human_data` e `CRGNN_first_frame_seg_mask.zip (151K)` nos canais oficiais de distribuição do dataset.

To run the inference scripts, your files should be arranged as:
```
data
   |- crgnn   
     |- alpha
     |- image_allframe
     |- mask              # first frame seg mask
```

### Batch Inference

```shell
bash evaluation/infer_batch_crgnn.sh
```

### Evaluation
To run the evaluation scripts, your files should be arranged as:

```
data
   |- crgnn
        |- alpha

   |- results
        |- crgnn
```

```shell
python evaluation/eval_crgnn.py \
    --pred-dir ./data/results/crgnn \
    --true-dir ./data/crgnn/alpha 
```
