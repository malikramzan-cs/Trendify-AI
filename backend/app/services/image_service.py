"""
TrendifyAI — Product Image Pipeline
Background removal (rembg), upscaling (Real-ESRGAN), and image enhancement.

► Committee: Open this file to change image processing logic (background removal, upscaling, enhancement).
"""

import io
import os
import cv2
import numpy as np
from PIL import Image, ImageEnhance
from rembg import remove, new_session
import torch

from app.config import MODEL_DIR


class ProductImagePipeline:
    def __init__(self, device="cuda"):
        self.device = device if torch.cuda.is_available() else "cpu"
        self.esrgan_upsampler = None
        self.rembg_session = new_session("isnet-general-use")
        self._load_esrgan()

    def _load_esrgan(self):
        try:
            # Fix compatibility with torchvision >= 0.17
            import torchvision.transforms.functional
            import sys
            sys.modules['torchvision.transforms.functional_tensor'] = torchvision.transforms.functional

            from basicsr.archs.rrdbnet_arch import RRDBNet
            from realesrgan import RealESRGANer

            model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
            model_path = os.path.join(MODEL_DIR, "realesrgan", "RealESRGAN_x4plus.pth")

            if not os.path.exists(model_path):
                print(f"Warning: Real-ESRGAN model not found at {model_path}. Upscaling will be skipped.")
                return

            self.esrgan_upsampler = RealESRGANer(
                scale=4,
                model_path=model_path,
                model=model,
                tile=512,  # Use tiling to save VRAM
                tile_pad=10,
                pre_pad=0,
                half=(self.device == "cuda")
            )
            print("Real-ESRGAN loaded successfully.")
        except Exception as e:
            print(f"Failed to load Real-ESRGAN: {e}")

    def _enhance_pillow(self, img: Image.Image) -> Image.Image:
        """Apply basic auto-enhancements."""
        # 1. Enhance Color (Saturation)
        color_enhancer = ImageEnhance.Color(img)
        img = color_enhancer.enhance(1.15)  # +15% saturation

        # 2. Enhance Contrast
        contrast_enhancer = ImageEnhance.Contrast(img)
        img = contrast_enhancer.enhance(1.1)  # +10% contrast

        # 3. Enhance Sharpness
        sharpness_enhancer = ImageEnhance.Sharpness(img)
        img = sharpness_enhancer.enhance(1.2)  # +20% sharpness
        return img

    def process(self, image_bytes: bytes, target_size=(1500, 1500)) -> bytes:
        """
        Main pipeline:
        1. Remove background (rembg isnet)
        2. Auto crop
        3. Center on white canvas with padding
        4. Color/Contrast enhancement
        5. Upscale (Real-ESRGAN)
        6. Export as JPEG
        """
        # 1. Background removal
        subject_bytes = remove(image_bytes, session=self.rembg_session)
        img = Image.open(io.BytesIO(subject_bytes)).convert("RGBA")

        # 2. Crop to bounding box
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)

        # 3. Calculate target padding (15% padding on largest side)
        padding_factor = 0.85
        max_dim = max(img.width, img.height)

        # 4. Upscale if possible
        if self.esrgan_upsampler:
            # Convert PIL RGBA to OpenCV BGRA for ESRGAN
            cv_img = cv2.cvtColor(np.array(img), cv2.COLOR_RGBA2BGRA)
            try:
                upscaled, _ = self.esrgan_upsampler.enhance(cv_img, outscale=4)
                # Back to PIL RGBA
                img = Image.fromarray(cv2.cvtColor(upscaled, cv2.COLOR_BGRA2RGBA))
                max_dim = max(img.width, img.height)
            except Exception as e:
                print(f"Upscaling failed, continuing without: {e}")

        # Calculate new sizes for pasting onto the 1500x1500 canvas
        scale = (target_size[0] * padding_factor) / max_dim
        new_width = int(img.width * scale)
        new_height = int(img.height * scale)

        # Avoid upscaling via PIL if it's already larger, but we just 4x upscaled so we usually downscale here
        img = img.resize((new_width, new_height), Image.LANCZOS)

        # Enhance colors
        img = self._enhance_pillow(img)

        # 5. Create final white canvas and paste
        final_canvas = Image.new("RGBA", target_size, (255, 255, 255, 255))
        paste_x = (target_size[0] - new_width) // 2
        paste_y = (target_size[1] - new_height) // 2
        final_canvas.paste(img, (paste_x, paste_y), img)

        # 6. Save as RGB JPEG
        out_buffer = io.BytesIO()
        final_canvas.convert("RGB").save(out_buffer, format="JPEG", quality=95)
        return out_buffer.getvalue()
