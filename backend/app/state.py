"""
TrendifyAI — Global Application State
Shared model references and runtime counters.
Loaded during application startup via load_models().

Open this file to change how AI models are loaded at startup.
"""

import os
import torch
from app.config import SD_MODEL_PATH, LLM_MODEL_PATH

# ── Device Detection ──────────────────────────────────────────────
device = "cuda" if torch.cuda.is_available() else "cpu"

# ── Model References (populated by load_models) ──────────────────
pipe = None                # SDXL Inpainting pipeline
product_pipeline = None    # ProductImagePipeline
llm_model = None           # Qwen2.5 SEO text model
llm_tokenizer = None       # Qwen2.5 tokenizer

# ── Usage Counters (reset on restart) ─────────────────────────────
usage_stats = {"posters_generated": 0, "descriptions_generated": 0}


def _log_gpu_memory(label: str):
    """Print current GPU VRAM usage for debugging."""
    if device == "cuda":
        allocated = torch.cuda.memory_allocated() / 1e9
        reserved = torch.cuda.memory_reserved() / 1e9
        total = torch.cuda.get_device_properties(0).total_memory / 1e9
        print(f"   [GPU] {label}: {allocated:.2f} GB allocated, {reserved:.2f} GB reserved, {total:.2f} GB total")


def load_models():
    """
    Load AI models into memory. Called once during app startup.
    """
    global pipe, product_pipeline, llm_model, llm_tokenizer
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from app.services.image_service import ProductImagePipeline

    _log_gpu_memory("Before loading")

    # ── Product Image Pipeline (rembg + Real-ESRGAN) ───────────────
    print("Loading Product Image Pipeline (rembg + Real-ESRGAN)...")
    try:
        product_pipeline = ProductImagePipeline(device=device)
        print("   [OK] Product Image Pipeline loaded.")
        _log_gpu_memory("After Product Pipeline")
    except Exception as e:
        print(f"⚠️  Failed to load Product Image Pipeline: {e}")

    # ── SDXL Inpainting Pipeline — SKIPPED ────────────────────────
    # NOTE: Poster routes use the Replicate API (FLUX), not the local
    # SDXL pipeline. Loading SDXL wastes ~6.5 GB VRAM on a GTX 1080,
    # leaving no room for Qwen 2.5 and causing generation to hang.
    print("⏭️  SDXL Inpainting Pipeline skipped (posters use Replicate API).")

    # Free any VRAM fragments before loading the LLM
    if device == "cuda":
        torch.cuda.empty_cache()

    # ── LLM (Qwen2.5 — local model for SEO descriptions) ─────────
    if os.path.exists(LLM_MODEL_PATH):
        print(f"Loading LLM from {LLM_MODEL_PATH}...")
        try:
            llm_tokenizer = AutoTokenizer.from_pretrained(LLM_MODEL_PATH, trust_remote_code=True)
            llm_model = AutoModelForCausalLM.from_pretrained(
                LLM_MODEL_PATH,
                torch_dtype=torch.float16 if device == "cuda" else torch.float32,
                device_map=device,
                trust_remote_code=True,
            )
            llm_model.eval()
            _log_gpu_memory("After LLM")
            print(f"   [OK] LLM loaded on {device}!")
        except Exception as e:
            print(f"⚠️  Failed to load LLM: {e}")
    else:
        print(f"⚠️  LLM weights not found at {LLM_MODEL_PATH}")
