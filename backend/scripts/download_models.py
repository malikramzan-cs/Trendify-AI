import os
import urllib.request
from huggingface_hub import snapshot_download

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")

# Define the models and their HuggingFace Repo IDs
HF_MODELS = {
    # Using the 1.5B Instruct model as a fast, VRAM-friendly default for Qwen 2.5
    "qwen2.5-seo-finetuned": "Qwen/Qwen2.5-1.5B-Instruct", 
    "sdxl-inpainting": "diffusers/stable-diffusion-xl-1.0-inpainting-0.1"
}

def download_huggingface_models():
    print("Starting HuggingFace model downloads...")
    for local_folder_name, repo_id in HF_MODELS.items():
        save_path = os.path.join(MODELS_DIR, local_folder_name)
        print(f"\nDownloading {repo_id} to {local_folder_name}...")
        
        # We exclude flax, onnx, and coreml weights to save bandwidth and disk space
        snapshot_download(
            repo_id=repo_id,
            local_dir=save_path,
            local_dir_use_symlinks=False,
            ignore_patterns=["*.msgpack", "*.onnx", "*.h5", "*.coreml", "*.flax"]
        )
        print(f"Successfully downloaded {local_folder_name}!")

def download_realesrgan():
    realesrgan_dir = os.path.join(MODELS_DIR, "realesrgan")
    os.makedirs(realesrgan_dir, exist_ok=True)
    
    file_path = os.path.join(realesrgan_dir, "RealESRGAN_x4plus.pth")
    if os.path.exists(file_path):
        print("\nRealESRGAN already exists. Skipping download.")
        return

    url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
    print(f"\nDownloading RealESRGAN from {url}...")
    
    # Download with a simple progress reporter
    def report(blocknum, blocksize, totalsize):
        readsofar = blocknum * blocksize
        if totalsize > 0:
            percent = readsofar * 1e2 / totalsize
            print(f"\rDownloading RealESRGAN: {percent:.1f}%", end="")

    urllib.request.urlretrieve(url, file_path, reporthook=report)
    print("\nSuccessfully downloaded RealESRGAN!")

if __name__ == "__main__":
    os.makedirs(MODELS_DIR, exist_ok=True)
    try:
        download_realesrgan()
        download_huggingface_models()
        print("\n🎉 All models have been downloaded successfully!")
    except Exception as e:
        print(f"\n❌ Error downloading models: {e}")
