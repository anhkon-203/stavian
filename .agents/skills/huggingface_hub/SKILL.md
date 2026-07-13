---
name: huggingface-hub-integration
description: Guidelines and instructions for AI agents to interact with the Hugging Face Hub, manage checkpoints, download models, and publish datasets.
---

# Hugging Face Hub Integration Skill

This skill equips the agent with guidelines and procedures to authenticate, search, download, and publish assets (models, datasets, spaces) on the Hugging Face Hub.

## Authentication

To perform write actions (e.g., uploading models or datasets), you need a Hugging Face Access Token with `write` permission.
1. Check if the environment variable `HF_TOKEN` is set.
2. If it is missing and the user requests an upload, prompt the user to add it to their `.env` file as:
   ```env
   HF_TOKEN=hf_...
   ```
3. In Python code, you can use the token by reading it from `os.environ["HF_TOKEN"]` or using the `huggingface_hub` login helper:
   ```python
   from huggingface_hub import login
   import os
   if "HF_TOKEN" in os.environ:
       login(token=os.environ["HF_TOKEN"])
   ```

## Model Downloads & Inference (Local)

When running zero-shot models locally (like `TimesFM` or other transformer models), always use the Hugging Face `transformers` library class for loading model checkpoints:
```python
import torch
from transformers import TimesFm2_5ModelForPrediction

# Load and prepare model on CPU/GPU
model = TimesFm2_5ModelForPrediction.from_pretrained(
    "google/timesfm-2.5-200m-transformers",
    low_cpu_mem_usage=True
)
model = model.to(torch.float32).eval()
```
*Note: This download runs offline once cached in `~/.cache/huggingface/hub/` and does not consume serverless API quotas.*

## Uploading Models or Checkpoints

To publish a model or checkpoint to the Hugging Face Hub:
```python
from huggingface_hub import HfApi
api = HfApi()

# Upload a single file
api.upload_file(
    path_or_fileobj="path/to/local/model.bin",
    path_in_repo="model.bin",
    repo_id="your-username/your-model-name",
    repo_type="model",
    token=os.environ.get("HF_TOKEN")
)

# Upload an entire folder
api.upload_folder(
    folder_path="path/to/local/folder",
    repo_id="your-username/your-model-name",
    repo_type="model",
    token=os.environ.get("HF_TOKEN")
)
```

## Creating and Uploading Datasets

To push structured data (like CSV/Excel price history) as a Hugging Face Dataset:
```python
import pandas as pd
from datasets import Dataset

# Load local data
df = pd.read_csv("data.csv")
dataset = Dataset.from_pandas(df)

# Push to Hub
dataset.push_to_hub(
    "your-username/your-dataset-name",
    token=os.environ.get("HF_TOKEN")
)
```
