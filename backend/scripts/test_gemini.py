from google import genai
from google.genai import types
from PIL import Image
import io

client = genai.Client(api_key="AIzaSyBkncKNwTZV8rKE0MccSRA8d6tR9klIGj8")

img = Image.new("RGB", (1024, 1024), color="white")
mask = Image.new("L", (1024, 1024), color=255)

img_bytes = io.BytesIO()
img.save(img_bytes, format="JPEG")
img_bytes = img_bytes.getvalue()

mask_bytes = io.BytesIO()
mask.save(mask_bytes, format="JPEG")
mask_bytes = mask_bytes.getvalue()

try:
    result = client.models.edit_image(
        model='imagen-3.0-capability-001',
        prompt="A car on a clean floor",
        reference_images=[
            types.RawReferenceImage(referenceId=1, referenceImage=types.Image(image_bytes=img_bytes, mime_type="image/jpeg")),
            types.MaskReferenceImage(referenceId=1, referenceImage=types.Image(image_bytes=mask_bytes, mime_type="image/jpeg"))
        ],
        config=types.EditImageConfig(
            editMode="EDIT_MODE_INPAINT_INSERTION",
            outputMimeType="image/jpeg",
        )
    )
    for generated_image in result.generated_images:
        print("Success! image length:", len(generated_image.image.image_bytes))
except Exception as e:
    print("API Error:", e)
