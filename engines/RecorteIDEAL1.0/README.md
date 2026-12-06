<div align="center">
    <img src="./assets/recorteideal10_logo.png" alt="RecorteIDEAL 1.0 Logo" style="height: 64px;">
    <h2>RecorteIDEAL 1.0</h2>
    <p><em>Video matting prático com qualidade avaliada automaticamente</em></p>
</div>

<strong>RecorteIDEAL 1.0 é um framework prático de video matting humano que preserva detalhes finos evitando bordas de segmentação, e mostra robustez extra em condições reais difíceis.</strong>

---

## 📮 Update
- [2026.03] Release dos códigos de inferência, avaliação e demo Gradio.
- [2025.12] Repositório criado.


## 🔎 Overview
RecorteIDEAL 1.0 combina um modelo de matting temporal com um avaliador de qualidade aprendido, propagando memória consistente entre os quadros para produzir alfas estáveis de pessoas em vídeo.

## 🔧 Installation

### Conda
1. Clone Repo
    ```bash
    git clone https://github.com/recorteideal10/RecorteIDEAL1.0
    cd RecorteIDEAL1.0
    ```

2. Create Conda Environment and Install Dependencies
    ```bash
    # create new conda env
    conda create -n recorteideal10 python=3.10 -y
    conda activate recorteideal10

    # install python dependencies
    pip install -e .
    # [optional] install python dependencies for gradio demo
    pip3 install -r hugging_face/requirements.txt
    ```

### uv
You may also install via [uv](https://docs.astral.sh/uv/):
```bash
# create a new project and add recorteideal10
uv init my-matting-project && cd my-matting-project
uv add recorteideal10
```

## 🔥 Inference

### Download Model
Place the pretrained model `recorteideal10.pth` inside the `pretrained_models` folder. The model can also be loaded automatically from `pretrained_models/` during the first inference.

The directory structure will be arranged as:
```
pretrained_models
   |- recorteideal10.pth
```

### Quick Test
We provide some examples in the [`inputs`](./inputs) folder. **For each run, we take a video and its first-frame segmenatation mask as input.** <u>The segmenation mask could be obtained from interactive segmentation models such as [DougSam10 demo](https://huggingface.co/spaces/fffiloni/DougSam10-Image-Predictor)</u>. For example, the directory structure can be arranged as:
```
inputs
   |- video
      |- test-sample1          # folder containing all frames
      |- test-sample2.mp4      # .mp4, .mov, .avi
   |- mask
      |- test-sample1.png      # mask for targer person(s)
      |- test-sample2.png    
```
Run the following command to try it out:

```shell
# intput format: video folder
python inference_recorteideal10.py -i inputs/video/test-sample1 -m inputs/mask/test-sample1.png

# intput format: mp4
python inference_recorteideal10.py -i inputs/video/test-sample2.mp4 -m inputs/mask/test-sample2.png
```
- The results will be saved in the `results` folder, including the foreground output video and the alpha output video.
- If you want to save the results as per-frame images, you can set `--save-image`.
- If you want to set a limit for the maximum input resolution, you can set `--max-size`, and the video will be downsampled if min(w, h) exceeds. By default, we don't set the limit.

Or you may directly run via CLI command:
```shell
recorteideal10 -i inputs/video/test-sample1 -m inputs/mask/test-sample1.png
```
- Run `recorteideal10 --help` for a full list of options.

### Python API
You can load the model programmatically and run inference:

```python
from recorteideal10 import RecorteIDEAL10, InferenceCore

model = RecorteIDEAL10.from_pretrained("pretrained_models/recorteideal10.pth")
processor = InferenceCore(model, device="cuda:0")
processor.process_video(
    input_path="inputs/video/test-sample2.mp4",
    mask_path="inputs/mask/test-sample2.png",
    output_path="results",
)
``` 

## 🎪 Interactive Demo
To get rid of the preparation for first-frame segmentation mask, you can **launch the Gradio demo locally**. Just drop your video/image, assign the target masks with a few clicks, and get the matting results!

```shell
cd hugging_face

# install GUI dependencies
pip3 install -r requirements.txt # FFmpeg required

# launch the demo
python app.py
```

## 📊 Evaluation
Please refer to the [evaluation documentation](docs/EVAL.md) for details.
