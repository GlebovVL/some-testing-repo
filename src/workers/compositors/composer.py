from typing import Any

from PIL import Image, ImageDraw, ImageFont

from src.services.base import BaseLLMClient


class ImageCompositor(BaseLLMClient):
    """Composes product images with backgrounds and adds characteristic text"""

    title_size = 36
    text_size = 24
    stroke_width = 1

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._init_fonts()

    def _init_fonts(self, font_name: str = "arial.ttf") -> None:
        try:
            self.title_font = ImageFont.truetype(font_name, size=self.title_size)
            self.text_font = ImageFont.truetype(font_name, size=self.text_size)
        except IOError:
            self.title_font = ImageFont.load_default(size=self.title_size)
            self.text_font = ImageFont.load_default(size=self.text_size)

    def _extract_key_specs(
        self,
        specs: dict[str, Any],
        max_specs: int = 4,
    ) -> dict[str, str]:
        """
        Extract the most important specs to display on the image.

        Args:
            specs: Dictionary of product specifications
            max_specs: Maximum number of specs to extract

        Returns:
            Dictionary of key specs to display
        """
        skip_keys = set(
            "name",
            "title",
            "description",
            "product_id",
            "product_type",
            "price",
            "brand",
            "image_url",
        )

        eligible_specs = {}
        for key, value in specs.items():
            if key.lower() not in skip_keys and value:
                eligible_specs[key] = str(value)

        if len(eligible_specs) <= max_specs:
            return eligible_specs

        priority_keywords = [
            "cpu",
            "processor",
            "ram",
            "memory",
            "storage",
            "ssd",
            "hdd",
            "screen",
            "display",
            "resolution",
            "battery",
            "camera",
            "weight",
            "os",
            "operating system",
            "gpu",
            "graphics",
        ]

        prioritized_specs = {}
        for keyword in priority_keywords:
            if len(prioritized_specs) >= max_specs:
                break

            for key, value in eligible_specs.items():
                if keyword in key.lower() and key not in prioritized_specs:
                    prioritized_specs[key] = value
                    if len(prioritized_specs) >= max_specs:
                        break

        remaining_keys = [k for k in eligible_specs if k not in prioritized_specs]
        for key in remaining_keys:
            if len(prioritized_specs) >= max_specs:
                break
            prioritized_specs[key] = eligible_specs[key]

        return prioritized_specs

    async def compose_image(
        self,
        product_image: Image.Image,
        background: Image.Image,
        specs: dict[str, Any],
    ) -> Image.Image:
        """
        Compose the final image with product, background, and key specs.

        Args:
            product_image: The product image with transparent background
            background: The background image
            specs: The product specifications

        Returns:
            The composed image
        """
        key_specs = self._extract_key_specs(specs, max_specs=4)

        result = background.copy()

        max_product_width = int(result.width * 0.7)
        max_product_height = int(result.height * 0.7)

        product_width, product_height = product_image.size
        if product_width > max_product_width or product_height > max_product_height:
            width_ratio = max_product_width / product_width
            height_ratio = max_product_height / product_height
            scale_factor = min(width_ratio, height_ratio)

            new_width = int(product_width * scale_factor)
            new_height = int(product_height * scale_factor)
            product_image = product_image.resize((new_width, new_height), Image.LANCZOS)

        product_pos = (
            (result.width - product_image.width) // 2,
            (result.height - product_image.height) // 2,
        )

        if product_image.mode == "RGBA":
            result.paste(product_image, product_pos, product_image)
        else:
            result.paste(product_image, product_pos)

        draw = ImageDraw.Draw(result)

        text_color = (255, 255, 255)
        outline_color = (0, 0, 0)

        product_name = specs.get("name", "")
        if product_name:
            text_width = self.title_font.getlength(product_name)
            x_position = (result.width - text_width) // 2
            y_position = 30

            draw.text(
                (x_position, y_position),
                product_name,
                fill=text_color,
                font=self.title_font,
                stroke_width=self.stroke_width,
                stroke_fill=outline_color,
            )

        corner_positions = [
            (30, 30),
            (result.width - 30, 30),
            (30, result.height - 30),
            (result.width - 30, result.height - 30),
        ]

        if product_name:
            corner_positions[0] = (30, 80)
            corner_positions[1] = (result.width - 30, 80)

        for (key, value), (x, y) in zip(key_specs.items(), corner_positions):
            spec_text = f"{key}: {value}"

            if x > result.width // 2:
                text_width = self.text_font.getlength(spec_text)
                x = x - text_width

            if y > result.height // 2:
                y = y - self.text_size

            draw.text(
                (x, y),
                spec_text,
                fill=text_color,
                font=self.text_font,
                stroke_width=self.stroke_width,
                stroke_fill=outline_color,
            )

        return result

    def _get_image_bytes(self, image: Image.Image, format: str = "PNG") -> bytes:
        """Convert PIL Image to bytes."""
        import io

        output = io.BytesIO()
        image.save(output, format=format)
        return output.getvalue()
