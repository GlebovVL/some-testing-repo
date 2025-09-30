import asyncio

import numpy
from PIL import Image
from rembg import remove as rembg_remove


class BackgroundRemover:
    """Removes the background from product images using the rembg library"""

    async def aremove(self, image_bytes: bytes) -> bytes:
        """
        Removes the background from the input image bytes.

        Args:
            image_bytes: The raw bytes of the input image.

        Returns:
            The bytes of the output image (PNG with transparent background).
        """
        output_bytes = await asyncio.to_thread(self.remove, image_bytes)
        return output_bytes

    def remove(self, image: bytes | Image.Image | numpy.ndarray) -> bytes:
        """
        Removes the background from the input image bytes.
        """
        if isinstance(image, bytes):
            return rembg_remove(image, force_return_bytes=True)
        else:
            return rembg_remove(image)
