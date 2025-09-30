from dataclasses import dataclass
from PIL import Image, ImageDraw
from models import SubstrateRectangle, TextData, SVGData, Text
from position import Alignment, Orientation, PlacementMetadata


@dataclass
class CompositionConfig:
    """Configuration for composition layout."""
    vertical_spacing: int = 10
    horizontal_spacing: int = 10
    padding_from_edge: int = 50
    rectangle_radius: int = 15
    rectangle_outline_width: int = 2
    title_spacing: int = 30
    
    title_min_height: int = 120
    title_vertical_padding: int = 30
    
    shadow_enabled: bool = True
    shadow_offset: tuple[int, int] = (3, 3)
    shadow_blur: int = 5
    shadow_color: tuple[int, int, int, int] = (0, 0, 0, 80)


@dataclass
class ElementData:
    """Element data for characteristics (with or without SVG)."""
    text_data: TextData
    substrate: SubstrateRectangle
    svg_data: SVGData | None = None
    
    @property
    def has_svg(self) -> bool:
        """Check if element has valid SVG data."""
        return self.svg_data is not None and self.svg_data.svg_image is not None


@dataclass
class TitleData:
    """Separate title data that gets placed independently."""
    text_data: TextData
    substrate: SubstrateRectangle | None = None
    alignment: Alignment = Alignment.CENTER
    
    @property
    def has_background(self) -> bool:
        """Check if title has background substrate."""
        return self.substrate is not None

    @property
    def has_svg(self) -> bool:
        """Check if element has valid SVG data."""
        return False



def calculate_element_dimensions(element: ElementData) -> tuple[int, int]:
    """Calculate dimensions for a single characteristic element."""
    text_width, text_height = element.text_data.calculate_text_dimensions()
    
    if element.has_svg:
        total_width = (
            element.svg_data.width +
            element.text_data.left_padding +
            text_width +
            element.text_data.right_padding
        )
        total_height = max(element.svg_data.height, text_height)
    else:
        total_width = (
            element.text_data.left_padding +
            text_width +
            element.text_data.right_padding
        )
        total_height = text_height
    
    return total_width, total_height


def calculate_title_dimensions(title: TitleData, config: CompositionConfig) -> tuple[int, int]:
    """Calculate dimensions for title with minimum height."""
    text_width, text_height = title.text_data.calculate_text_dimensions()

    total_width = (
        title.text_data.left_padding +
        text_width +
        title.text_data.right_padding
    )
    
    calculated_height = text_height + (2 * config.title_vertical_padding)
    total_height = max(calculated_height, config.title_min_height)
    
    return total_width, total_height


def place_title(
    image: Image.Image,
    title: TitleData,
    config: CompositionConfig
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """
    Place title on image and return updated image with title's bounding box.
    """
    title_width, title_height = calculate_title_dimensions(title, config)
    
    if title.alignment == Alignment.CENTER:
        title_x = max(0, (image.width - title_width) // 2)
        title_y = config.padding_from_edge
    elif title.alignment == Alignment.TOP_LEFT:
        title_x = config.padding_from_edge
        title_y = config.padding_from_edge
    elif title.alignment == Alignment.TOP_RIGHT:
        title_x = image.width - title_width - config.padding_from_edge
        title_y = config.padding_from_edge
    else:
        title_x = (image.width - title_width) // 2
        title_y = config.padding_from_edge
    
    if title.has_background:
        image = draw_shadow(image, (title_x, title_y), (title_width, title_height), config)

    if title.has_background:
        rect_layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
        rect_draw = ImageDraw.Draw(rect_layer)
        
        fill_color = title.substrate.color + (title.substrate.opacity,)
        outline_color = title.substrate.outline_color + (title.substrate.opacity,)
        
        rect_draw.rounded_rectangle(
            [(title_x, title_y), (title_x + title_width, title_y + title_height)],
            radius=config.rectangle_radius,
            fill=fill_color,
            outline=outline_color,
            width=config.rectangle_outline_width,
        )
        
        image = Image.alpha_composite(image, rect_layer)
    
    draw = ImageDraw.Draw(image)

    # Вычисляем доступную ширину для текста (без учета padding)
    available_text_width = title_width - title.text_data.left_padding - title.text_data.right_padding
    text_width, text_height = title.text_data.calculate_text_dimensions()
    text_start_y = title_y + (title_height - text_height) // 2
    current_y = text_start_y

    for text_item in title.text_data.texts:
        # Рассчитываем ширину текущей строки
        text_bbox = text_item.font.getbbox(text_item.text)
        line_width = text_bbox[2] - text_bbox[0]
        
        # Центрируем каждую строку по горизонтали
        text_x = title_x + title.text_data.left_padding + (available_text_width - line_width) // 2
        
        draw.text(
            (text_x, current_y),
            text_item.text,
            fill=text_item.color,
            font=text_item.font,
            anchor="lm",  # Оставляем lm, так как уже рассчитали правильную позицию
        )
        
        line_height = text_bbox[3] - text_bbox[1]
        current_y += line_height + text_item.line_spacing
    
    title_bbox = (title_x, title_y, title_x + title_width, title_y + title_height)
    return image, title_bbox


def calculate_effective_paddings_after_title(
    title_bbox: tuple[int, int, int, int],
    config: CompositionConfig,
    characteristics_alignment: Alignment
) -> dict[str, int]:
    """Calculate effective paddings for characteristics block after title placement."""
    _, _, _, title_y2 = title_bbox
    
    effective_paddings = {
        'top': config.padding_from_edge,
        'left': config.padding_from_edge,
        'right': config.padding_from_edge,
        'bottom': config.padding_from_edge
    }
    
    if characteristics_alignment in [Alignment.TOP_LEFT, Alignment.TOP_RIGHT, Alignment.CENTER, Alignment.TOP_CENTER]:
        effective_paddings['top'] = title_y2 + config.title_spacing
    
    return effective_paddings


def render_characteristics_block(
    image: Image.Image,
    elements: list[ElementData | TitleData],
    orientation: Orientation,
    alignment: Alignment,
    effective_paddings: dict[str, int],
    config: CompositionConfig
) -> Image.Image:
    """Render the characteristics block as a unified group."""
    if not elements:
        return image
    
    max_width, max_height = 0, 0
    for element in elements:
        width, height = calculate_element_dimensions(element)
        max_width = max(max_width, width)
        max_height = max(max_height, height)
    
    metadata = PlacementMetadata(
        vertical_spacing=config.vertical_spacing,
        horizontal_spacing=config.horizontal_spacing,
        uniform_height=max_height,
        uniform_width=max_width,
        padding_from_edge=config.padding_from_edge,
        orientation=orientation,
        alignment=alignment,
    )

    metadata.set_effective_paddings(
        top=effective_paddings['top'],
        left=effective_paddings['left'],
        right=effective_paddings['right'],
        bottom=effective_paddings['bottom']
    )
    
    metadata.pre_calculate_total_block_dimensions(
        num_objects=len(elements),
        object_width=metadata.uniform_width, 
        object_height=metadata.uniform_height,
        background_width=image.width,
        background_height=image.height
    )
    
    element_positions = []
    for element in elements:
        position = metadata.get_next_position(image.width, image.height)
        x, y = position
        size = (metadata.uniform_width, metadata.uniform_height)
        width, height = size

        element_positions.append((element, position, size))        
        metadata.register_object(x, y, x + width, y + height)
    
    for element, position, size in element_positions:
        image = render_characteristic_element(image, element, position, size, config)
    
    return image


def render_characteristic_element(
    image: Image.Image,
    element: ElementData,
    position: tuple[int, int],
    size: tuple[int, int],
    config: CompositionConfig
) -> Image.Image:
    """Render a single characteristic element."""
    image = draw_substrate_layer(
        image, 
        element.substrate, 
        position,
        size, 
        config
    )
    
    x, y = position
    _, height = size
    
    svg_width = 0
    if element.has_svg:
        svg_width = draw_svg_content(image, element.svg_data, (x, y), height)
    
    text_x = x + svg_width + element.text_data.left_padding
    text_draw = ImageDraw.Draw(image)
    draw_text_content(text_draw, element.text_data, (text_x, y), height)
    
    return image


def prepare_text_data(text_data: TextData) -> TextData:
    """Prepare and scale text data for rendering."""
    scaled_texts = []
    for text in text_data.texts:
        scaled_texts.append(
                Text(
                text=text.text,
                font=text.font,
                font_size=max(1, int(text.font_size)),
                line_spacing=int(text.line_spacing)
            )
        )
    
    return TextData(
        texts=scaled_texts,
            left_padding=int(text_data.left_padding),
            right_padding=int(text_data.right_padding),
            color=text_data.color,
            anchor=text_data.anchor
        )


def draw_svg_content(
    image: Image.Image,
    svg_data: SVGData,
    position: tuple[int, int],
    container_height: int
) -> int:
    """Draw SVG content and return its width."""
    if not svg_data or not svg_data.svg_image:
        return 0
    
    x, y = position
    svg_y = y + (container_height - svg_data.height) // 2
    
    svg_image = svg_data.svg_image
    if svg_image.mode != 'RGBA':
        svg_image = svg_image.convert('RGBA')
    
    image.paste(svg_image, (x, svg_y), svg_image)
    return svg_data.width


def draw_text_content(
    draw: ImageDraw.ImageDraw,
    text_data: TextData,
    position: tuple[int, int],
    container_height: int
) -> None:
    """Draw text content."""
    text_width, text_height = text_data.calculate_text_dimensions()
    x, y = position
    
    text_start_y = y + (container_height - text_height) // 2
    current_y = text_start_y
    
    for text_item in text_data.texts:
        draw.text(
            (x, current_y),
            text_item.text,
            fill=text_item.color,
            font=text_item.font,
            anchor=text_data.anchor,
        )
        
        text_bbox = text_item.font.getbbox(text_item.text)
        line_height = text_bbox[3] - text_bbox[1]
        current_y += line_height + text_item.line_spacing


def draw_shadow(
    image: Image.Image,
    position: tuple[int, int],
    size: tuple[int, int],
    config: CompositionConfig
) -> Image.Image:
    """Draw shadow effect for rectangles."""
    if not config.shadow_enabled:
        return image
    
    x, y = position
    width, height = size
    shadow_x = x + config.shadow_offset[0]
    shadow_y = y + config.shadow_offset[1]
    
    shadow_layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)

    shadow_draw.rounded_rectangle(
        [(shadow_x, shadow_y), (shadow_x + width, shadow_y + height)],
        radius=max(1, config.rectangle_radius),
        fill=config.shadow_color,
        outline=None
    )
    
    if config.shadow_blur > 0:
        try:
            from PIL import ImageFilter
            shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=config.shadow_blur))
        except ImportError:
            pass
    
    return Image.alpha_composite(image, shadow_layer)


def draw_substrate_layer(
    image: Image.Image,
    substrate: SubstrateRectangle,
    position: tuple[int, int],
    size: tuple[int, int],
    config: CompositionConfig,
    with_shadow: bool = True
) -> Image.Image:
    """Universal function for drawing substrate rectangles with optional shadow."""
    result_image = image.copy()
    x, y = position
    width, height = size
    # height -= 30
    
    if with_shadow:
        result_image = draw_shadow(result_image, (x, y), (width, height), config)
    
    rect_layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    rect_draw = ImageDraw.Draw(rect_layer)
    
    fill_color = substrate.color + (substrate.opacity,)
    outline_color = substrate.outline_color + (substrate.opacity,)
    
    rect_draw.rounded_rectangle(
        [(x, y - height), (x + width, y + height)],
        # [(x, y), (x + width, y + height)],
        radius=max(1, config.rectangle_radius),
        fill=fill_color,
        outline=outline_color,
        width=max(1, config.rectangle_outline_width),
    )
    
    return Image.alpha_composite(result_image, rect_layer)


def compose_with_title_and_characteristics(
    background_img: Image.Image,
    title: TitleData | None = None,
    characteristics: list[ElementData] | None = None,
    characteristics_orientation: Orientation = Orientation.VERTICAL,
    characteristics_alignment: Alignment = Alignment.BOTTOM_LEFT,
    config: CompositionConfig | None = None
) -> Image.Image:
    """
    Main composition function that handles title and characteristics separately.
    """
    if background_img.mode != 'RGBA':
        background_img = background_img.convert('RGBA')
    
    title_bbox = (0, 0, 0, 0)
    
    if title:
        background_img, title_bbox = place_title(background_img, title, config)
    
    if characteristics:
        effective_paddings = calculate_effective_paddings_after_title(
            title_bbox,
            config,
            characteristics_alignment
        )
        
        background_img = render_characteristics_block(
            background_img,
            characteristics,
            characteristics_orientation,
            characteristics_alignment,
            effective_paddings,
            config
        )
    
    return background_img


def create_characteristic(
    texts: list[tuple[str, str, int]],
    svg_path: str | None = None,
    background_color: tuple[int, int, int] = (200, 200, 200),
    text_color: tuple[int, int, int] = (0, 0, 0),
    opacity: int = 150
) -> ElementData:
    """Create a characteristic element."""
    text_objects = [
        Text(text=text, font=font_path, font_size=font_size)
        for text, font_path, font_size in texts
    ]
    
    svg_data = None
    if svg_path:
        svg_data = SVGData(svg_image=svg_path)
    
    return ElementData(
        substrate=SubstrateRectangle(
            color=background_color,
            outline_color=(0, 0, 0),
            opacity=opacity
        ),
        text_data=TextData(
            texts=text_objects,
            left_padding=10,
            right_padding=10,
            color=text_color,
            anchor="lm"
        ),
        svg_data=svg_data
    )


def draw_text_block(
    image: Image.Image,
    text_data: TextData,
    position: tuple[int, int],
    container_size: tuple[int, int],
    vertical_align: str = "center"
) -> Image.Image:
    """Universal function for drawing text blocks with alignment."""
    draw = ImageDraw.Draw(image)
    text_width, text_height = text_data.calculate_text_dimensions()
    x, y = position
    container_width, container_height = container_size
    
    if vertical_align == "center":
        text_start_y = y + (container_height - text_height) // 2
    elif vertical_align == "top":
        text_start_y = y
    else:
        text_start_y = y + container_height - text_height
    
    current_y = text_start_y
    
    for text_item in text_data.texts:
        draw.text(
            (x, current_y),
            text_item.text,
            fill=text_item.color,
            font=text_item.font,
            anchor=text_item.anchor,
        )
        
        text_bbox = text_item.font.getbbox(text_item.text)
        line_height = text_bbox[3] - text_bbox[1]
        current_y += line_height + text_item.line_spacing
    
    return image


def compose_single_element(
    image: Image.Image,
    element_data: ElementData | TitleData,
    position: tuple[int, int],
    size: tuple[int, int],
    config: CompositionConfig
) -> Image.Image:
    """Universal function for composing any element (title or characteristic)."""
    result_image = image.copy()
    
    if hasattr(element_data, 'substrate') and element_data.substrate:
        result_image = draw_substrate_layer(
            result_image, 
            element_data.substrate, 
            position, 
            size, 
            config
        )
    
    x, y = position
    width, height = size
    
    svg_width = 0
    if hasattr(element_data, 'svg_data') and element_data.has_svg:
        svg_width = draw_svg_content(result_image, element_data.svg_data, (x, y), height)
    
    text_x = x + svg_width + element_data.text_data.left_padding
    result_image = draw_text_block(
        result_image,
        element_data.text_data,
        (text_x, y),
        (width - svg_width - element_data.text_data.left_padding, height)
    )
    
    return result_image


if __name__ == "__main__":

    background_img = Image.open("./static/background/composite.png")

    title = TitleData(
        text_data=TextData(
            texts=[
                Text(text="УЛЬТРАСОВРЕМЕННЫЙ", font="roboto/Roboto-ExtraBold.ttf", font_size=30, color=(200, 50, 255), line_spacing=25),
                Text(text="НОУТБУК PRO X5", font="roboto/Roboto-Bold.ttf", font_size=60, color=(255, 255, 255)),
            ],
            left_padding=150,
            right_padding=150,
            anchor="mm"
        ),
        substrate=SubstrateRectangle(
            color=(45, 45, 45),
            outline_color=(0, 0, 0),
            opacity=100
        ),
        alignment=Alignment.CENTER
    )

    # cpu_element = ElementData(
    cpu_element = TitleData(
        substrate=SubstrateRectangle(color=(255,255,255), opacity=50),
        # svg_data=SVGData(svg_image="cpu.svg"),
        text_data=TextData(
            texts=[
                Text(text="CPU i7-12700H", font="roboto/Roboto-Bold.ttf", font_size=50, color=(255,255,255)),
                # Text(text="", font="roboto/Roboto-Bold.ttf", font_size=16)
            ]
        )
    )

    gpu_element = TitleData(
        substrate=SubstrateRectangle(color=(255,255,255), opacity=50),
        # svg_data=SVGData(svg_image="gpu.svg"),
        text_data=TextData(
                    texts=[
                Text(text="GPU RTX 4060", font="roboto/Roboto-Bold.ttf", font_size=50, color=(255,255,255))
            ]
        )
    )

    elements = [cpu_element, gpu_element]
    config = CompositionConfig(
        vertical_spacing=15,
        horizontal_spacing=20,
        padding_from_edge=40,
        rectangle_radius=20,
        title_spacing=40,
        title_min_height=140,
        title_vertical_padding=35,
        shadow_enabled=True,
        shadow_offset=(4, 4),
        shadow_blur=6,
        shadow_color=(0, 0, 0, 60)
    )

    result = compose_with_title_and_characteristics(
        background_img=background_img,
        title=title,
        characteristics=elements,
        characteristics_orientation=Orientation.HORIZONTAL,
        characteristics_alignment=Alignment.TOP_CENTER,
        config=config
    )

    result.show()
