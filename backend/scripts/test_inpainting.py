import io
import os
import sys
import torch
from PIL import Image, ImageFilter
import numpy as np

# Add the parent directory to sys.path to import app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import state
from app.database import init_db

def test_inpainting():
    print("Initializing DB...")
    init_db()
    
    # Overwrite config's SD_MODEL_PATH for testing
    from app import config
    config.SD_MODEL_PATH = os.path.join(config.MODEL_DIR, "sd-inpainting-finetuned")
    print(f"Overriding SD_MODEL_PATH to: {config.SD_MODEL_PATH}")
    
    print("Loading models...")
    state.load_models()
    
    if state.pipe is None:
        print("ERROR: state.pipe is None. Stable Diffusion model not loaded!")
        return
        
    print(f"Model loaded on device: {state.device}")
    
    # Load input image
    image_path = "d:\\trend\\download (1).png"
    if not os.path.exists(image_path):
        print(f"ERROR: Test image not found at {image_path}")
        return
        
    input_image = Image.open(image_path).convert("RGB")
    print(f"Loaded input image size: {input_image.size}")
    
    # Resize if too large
    max_size = 1024
    if max(input_image.size) > max_size:
        ratio = max_size / max(input_image.size)
        new_size = (int(input_image.width * ratio), int(input_image.height * ratio))
        input_image = input_image.resize(new_size, Image.LANCZOS)
        print(f"Resized image size: {input_image.size}")
        
    # Run rembg
    from rembg import remove
    print("Running rembg...")
    rgba_foreground = remove(input_image)
    
    bbox = rgba_foreground.getbbox()
    if bbox:
        rgba_foreground = rgba_foreground.crop(bbox)
        
    canvas_size = 512
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (255, 255, 255, 0))
    
    target_size = int(canvas_size * 0.75)
    ratio = target_size / max(rgba_foreground.size)
    new_size = (int(rgba_foreground.width * ratio), int(rgba_foreground.height * ratio))
    rgba_foreground = rgba_foreground.resize(new_size, Image.LANCZOS)
    
    paste_x = (canvas_size - new_size[0]) // 2
    paste_y = (canvas_size - new_size[1]) // 2 + int(canvas_size * 0.05)
    canvas.paste(rgba_foreground, (paste_x, paste_y), rgba_foreground)
    
    alpha_channel = canvas.split()[-1]
    mask_arr = 255 - np.array(alpha_channel)
    mask_image = Image.fromarray(mask_arr).convert("L")
    mask_image = mask_image.filter(ImageFilter.MaxFilter(21))
    mask_image = mask_image.filter(ImageFilter.GaussianBlur(7))
    
    init_image = Image.new("RGB", canvas.size, (255, 255, 255))
    init_image.paste(canvas, (0, 0), canvas)
    
    bg_prompts = {
        "studio": "product sitting on a pristine white table, soft natural drop shadow, professional product photography, studio lighting, clean white background, 8k resolution, photorealistic",
        "cyberpunk": "product sitting on a wet asphalt street, dark cyberpunk city background, neon pink and blue lights reflecting on the ground, futuristic, cinematic",
    }
    
    for style in ["studio", "cyberpunk"]:
        prompt = bg_prompts[style]
        negative_prompt = "color on product, deformation, text, watermark, messy, low quality, bad anatomy, floating, ungrounded"
        generator = torch.Generator(state.device).manual_seed(42)
        
        print(f"\n--- Testing style: {style} ---")
        print(f"Prompt: {prompt}")
        
        try:
            output = state.pipe(
                prompt=prompt, negative_prompt=negative_prompt,
                image=init_image, mask_image=mask_image,
                num_inference_steps=25, guidance_scale=8.0, strength=0.99, generator=generator
            ).images[0]
            
            final_output = output.convert("RGBA")
            final_output.paste(canvas, (0, 0), canvas)
            final_output = final_output.convert("RGB")
            
            output_filename = f"test_result_{style}.jpg"
            final_output.save(output_filename, format="JPEG", quality=90)
            print(f"Saved result to {output_filename}")
        except Exception as e:
            print(f"Error during generation for style {style}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_inpainting()
