import os
from diffusers import AutoPipelineForInpainting
import torch

def download_sdxl():
    model_id = "diffusers/stable-diffusion-xl-1.0-inpainting-0.1"
    save_path = os.path.join(os.path.dirname(__file__), "models", "sdxl-inpainting")
    
    print(f"Downloading {model_id} to {save_path}...")
    pipeline = AutoPipelineForInpainting.from_pretrained(
        model_id, 
        torch_dtype=torch.float16,
        variant="fp16"
    )
    
    pipeline.save_pretrained(save_path)
    print("Download complete and saved to local models folder!")

if __name__ == "__main__":
    download_sdxl()
