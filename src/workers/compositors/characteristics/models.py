from typing import Literal
from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass
from PIL import Image, ImageFont

from utils import load_svg

BASE_PATH = "./static"


@dataclass
class SubstrateImageCommonProperties:
    color: tuple[int, int, int] = Field((214, 214, 214), description="Rectangle color")
    outline_color: tuple[int, int, int] = Field((0, 0, 0), description="Rectangle outline color")
    opacity: int = Field(255, description="Opacity of the rectangle (0-255)", ge=0, le=255)
    padding: int = Field(50, description="Padding from edge of background")
    

@dataclass
class SubstrateRectangle(SubstrateImageCommonProperties):
    ...


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class Text:
    text: str = Field(..., description="Text to display")
    font: str | ImageFont.FreeTypeFont = Field(..., description="Font path")
    font_size: int = Field(..., description="Font size")
    line_spacing: int = Field(10, description="Line spacing")
    color: tuple[int, int, int] = Field((0, 0, 0), description="Text color")

    def __post_init__(self):
        if isinstance(self.font, str):
            self.font = ImageFont.truetype(
                f"{BASE_PATH}/font/{self.font}",
                self.font_size,
                encoding="utf-8",
            )


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class TextData:
    anchor: Literal["lm", "rm", "mm"] = "lm"
    texts: list[Text] = Field(..., description="Text[s] to display")
    left_padding: int = Field(10, description="Left padding from edge of background")
    right_padding: int = Field(10, description="Right padding from edge of background")

    def calculate_text_dimensions(self) -> tuple[int, int]:
        """
        Calculate the maximum width and total height for a list of texts.
        
        Args:
            texts: List of texts
        
        Returns:
            (max_width, total_height) - maximum width and total height
        """
        max_width = 0
        total_height = 0
        
        for text in self.texts:
            bbox = text.font.getbbox(text.text)
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            
            max_width = max(max_width, width)
            total_height += height + text.line_spacing
        
        # убираем лишний line_spacing у последнего текста
        total_height = total_height - self.texts[-1].line_spacing if self.texts else 0


        return max_width, total_height


@dataclass
class SVGData:
    svg_image: str | None = Field(..., description="Path to the SVG image")
    width: int = Field(0, description="Width of the SVG image")
    height: int = Field(0, description="Height of the SVG image")

    @staticmethod
    def load_svg_as_image(
        svg_path: str | None,
        target_size: tuple[int, int] | None = None,
    ) -> Image.Image:
        """
        Loads an SVG file and converts it to a PIL Image.
        
        Args:
            svg_path: Path to the SVG file
            target_size: Optional tuple (width, height) to resize the image
            scale_factor: Factor by which to scale the image
        
        Returns:
            PIL Image object
        """
        if svg_path is None:
            return None
        
        png_image = load_svg(svg_path)

        if target_size:
            png_image = png_image.resize(target_size, Image.LANCZOS)
            
        return png_image

    def __post_init__(self):
        if self.svg_image is not None:
            self.svg_image = self.load_svg_as_image(BASE_PATH + "/svg/" + self.svg_image)
            self.width = self.svg_image.width
            self.height = self.svg_image.height
        else:
            self.width = 0
            self.height = 0
        
        return self.svg_image

    class Config:
        arbitrary_types_allowed=True
