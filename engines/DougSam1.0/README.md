# DougSam 1.0

**DougSam 1.0** — segmentação visual promptável em imagens e vídeos, com memória em streaming para processamento de vídeo em tempo real.

<div align="center">

| Modelo | Porte | Uso |
|---|---|---|
| `dougsam10_hiera_tiny`  | menor  | rápido, experimentos |
| `dougsam10_hiera_small` | médio  | bom equilíbrio |
| `dougsam10_hiera_base_plus` | grande | alta qualidade |
| `dougsam10_hiera_large` | maior | máxima qualidade |

</div>

## 🔧 Instalação

```bash
git clone https://github.com/dougsam10/DougSam1.0
cd DougSam1.0

conda create -n dougsam10 python=3.10 -y
conda activate dougsam10

pip install -e .
# opcional: notebooks
pip install -e ".[notebooks]"
# opcional: demo interativa
pip install -e ".[interactive-demo]"
```

Detalhes adicionais (CUDA extensão, solução de problemas): veja [INSTALL.md](INSTALL.md).

## 🧠 Checkpoints

Este projeto **não faz download automático**. Coloque os checkpoints em `checkpoints/` com os nomes:

```
checkpoints
   |- dougsam10_hiera_tiny.pt
   |- dougsam10_hiera_small.pt
   |- dougsam10_hiera_base_plus.pt
   |- dougsam10_hiera_large.pt
```

(Se você já possui os pesos, basta renomear os arquivos `.pt` para os nomes acima.)

Ou rode `bash checkpoints/download_ckpts.sh` para validar o que falta.

## 🖼️ Predição de Máscaras em Imagens

```python
import torch
from dougsam10.build_sam import build_dougsam10
from dougsam10.dougsam10_image_predictor import DougSam10ImagePredictor

checkpoint = "./checkpoints/dougsam10_hiera_tiny.pt"
model_cfg = "configs/dougsam10/dougsam10_hiera_t.yaml"
dougsam10 = build_dougsam10(model_cfg, checkpoint)
predictor = DougSam10ImagePredictor(dougsam10)

predictor.set_image("<your_image>")
masks, _, _ = predictor.predict(point_coords="<input_prompts>", point_labels=True)
```

## 🎬 Predição de Máscaras em Vídeos

```python
import torch
from dougsam10.build_sam import build_dougsam10_video_predictor

checkpoint = "./checkpoints/dougsam10_hiera_tiny.pt"
model_cfg = "configs/dougsam10/dougsam10_hiera_t.yaml"
predictor = build_dougsam10_video_predictor(model_cfg, checkpoint)

# inicialize o estado com o video
inference_state = predictor.init_state(video_path="./notebooks/videos/bedroom.mp4")
```

Exemplos completos nos notebooks da pasta [`notebooks/`](./notebooks).

## 🎪 Demo Interativa (opcional)

```bash
cd demo
# backend
pip install -e "..[interactive-demo]"
python backend/server.py
# frontend
cd frontend && npm install && npm run dev
```

## 📦 Estrutura

```
dougsam10/           # biblioteca principal (modelagem, configs, utils)
notebooks/           # exemplos de uso
demo/                # demo interativa (frontend React + backend Flask)
training/            # infraestrutura de treinamento
sav_dataset/         # utilidades para o dataset SA-V
checkpoints/         # coloque os pesos aqui
tools/               # scripts utilitários
```
