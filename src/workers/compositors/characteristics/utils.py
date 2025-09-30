import io
from PIL import Image
import cairosvg


def load_svg(svg_path: str) -> Image.Image:
    temp_png_data = io.BytesIO()
    cairosvg.svg2png(url=svg_path, write_to=temp_png_data)
    temp_png_data.seek(0)
    svg_image = Image.open(temp_png_data)
    return svg_image