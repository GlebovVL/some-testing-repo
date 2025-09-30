from enum import Enum
from typing import Literal, List, Tuple, Optional
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from pydantic.dataclasses import dataclass
import io
from PIL import Image, ImageDraw, ImageFont
import cairosvg

BASE_PATH = "./static"


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class Text:
    
    text: str = Field(..., description="Text to display")
    font: str | ImageFont.FreeTypeFont = Field(..., description="Font path")
    font_size: int = Field(..., description="Font size")
    line_spacing: int = Field(10, description="Line spacing")
    
    def __post_init__(self):
        if isinstance(self.font, str):
            self.font = ImageFont.truetype(
                f"{BASE_PATH}/font/{self.font}",
                self.font_size,
                encoding="utf-8",
            )
    

class TextData(BaseModel):
    color: tuple[int, int, int] = (0, 0, 0)
    anchor: Literal["lm", "rm", "mm"] = "lm"
    texts: list[Text] = Field(..., description="Text[s] to display")
    left_padding: int = Field(10, description="Left padding")
    right_padding: int = Field(10, description="Right padding")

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
        
        total_height = total_height - text.line_spacing if self.texts else 0
        
        return max_width, total_height
    
    class Config:
        arbitrary_types_allowed=True


@dataclass
class SVGData:
    svg_image: str = Field(..., description="Path to the SVG image")
    place_on_background: Literal["right_corner", "right_stack"] = Field("right_corner", description="Place on background")
    rect_color: tuple[int, int, int] = Field((214, 214, 214), description="Rectangle color")
    rect_outline_color: tuple[int, int, int] = Field((0, 0, 0), description="Rectangle outline color")
    rect_opacity: int = Field(255, description="Opacity of the rectangle (0-255)", ge=0, le=255)
    padding: int = Field(50, description="Padding from edge of background")
    scale_factor: float = Field(1.0, description="Scaling factor for the SVG image and associated text/padding")

    @staticmethod
    def load_svg_as_image(
        svg_path: str,
        target_size: tuple[int, int] | None = None,
        scale_factor: float = 1.0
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
        temp_png_data = io.BytesIO()
        cairosvg.svg2png(url=svg_path, write_to=temp_png_data)
        temp_png_data.seek(0)
        temp_svg_image = Image.open(temp_png_data)
        original_width, original_height = temp_svg_image.size
        
        scaled_width = int(original_width * scale_factor)
        scaled_height = int(original_height * scale_factor)
        
        png_data = io.BytesIO()
        cairosvg.svg2png(url=svg_path, output_width=scaled_width, output_height=scaled_height, write_to=png_data)
        png_data.seek(0)
        svg_image = Image.open(png_data)
        
        if target_size:
            svg_image = svg_image.resize(target_size, Image.LANCZOS)
            
        return svg_image

    def __post_init__(self):
        self.svg_image = self.load_svg_as_image(
            BASE_PATH + "/svg/" + self.svg_image,
            scale_factor=self.scale_factor
        )
        return self.svg_image

    class Config:
        arbitrary_types_allowed=True


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class TitleData:
    text: str
    font: str | ImageFont.FreeTypeFont
    font_size: int
    color: Tuple[int, int, int] = (0, 0, 0)
    position: Literal["TOP_LEFT", "TOP_RIGHT"] = "TOP_LEFT"
    padding_x: int = 20  # Padding for the whole title block from image edge
    padding_y: int = 20  # Padding for the whole title block from image edge
    line_spacing: int = Field(4, description="Line spacing for multiline text in the title")
    
    # Background rectangle properties (optional)
    rect_color: Optional[Tuple[int, int, int]] = None # e.g., (0, 0, 0)
    rect_opacity: Optional[int] = Field(default=128, ge=0, le=255) # Default semi-transparent if rect_color is set
    rect_outline_color: Optional[Tuple[int, int, int]] = None # e.g., (255, 255, 255)
    rect_outline_width: int = 0 # Default no outline
    rect_radius: int = 5
    text_padding_x: int = 10 # Padding of text from its own rectangle edge
    text_padding_y: int = 5  # Padding of text from its own rectangle edge
    
    _font_object: Optional[ImageFont.FreeTypeFont] = PrivateAttr(default=None)

    def __post_init__(self):
        if isinstance(self.font, str):
            self._font_object = ImageFont.truetype(
                f"{BASE_PATH}/font/{self.font}", self.font_size, encoding="utf-8"
            )
        else:
            self._font_object = self.font

    @property
    def font_object(self) -> ImageFont.FreeTypeFont:
        if self._font_object is None:
             if isinstance(self.font, str):
                self._font_object = ImageFont.truetype(f"{BASE_PATH}/font/{self.font}", self.font_size, encoding="utf-8")
             else:
                 raise ValueError("Font object not initialized and no font path string provided.")
        return self._font_object

    def get_dimensions(self) -> Tuple[int, int]:
        # font_object property will handle loading.
        text_width, text_height = self.get_text_only_dimensions()

        if self.rect_color:
            # If there's a rectangle, dimensions are of the rectangle
            total_width = text_width + 2 * self.text_padding_x
            total_height = text_height + 2 * self.text_padding_y
            return total_width, total_height
        else:
            # If no rectangle, dimensions are just of the text
            return text_width, text_height
    
    def get_text_only_dimensions(self) -> Tuple[int, int]:
        """Helper to get just the text's raw dimensions, accounting for multiline."""
        current_font = self.font_object # Ensures font is loaded via property

        # Create a dummy draw object to use multiline_textbbox
        # Using a 1x1 RGBA image for the dummy drawer
        dummy_image = Image.new("RGBA", (1, 1), (0,0,0,0)) 
        draw = ImageDraw.Draw(dummy_image)
        
        # Use multiline_textbbox for accurate dimensions with specified spacing
        text_bbox = draw.multiline_textbbox(
            (0, 0), 
            self.text, 
            font=current_font, 
            spacing=self.line_spacing
        )
        # text_bbox is (x1, y1, x2, y2)
        # If self.text is empty, Pillow's multiline_textbbox typically returns (0,0,0,0)
        # width = x2 - x1, height = y2 - y1
        return text_bbox[2] - text_bbox[0], text_bbox[3] - text_bbox[1]


def add_title_to_image(
    image: Image.Image, 
    title_data: TitleData
) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
    """
    Adds a title (with optional background rectangle) to the image.
    Returns the modified image and the bounding box of the title element (rect or text).
    """
    
    img_with_title = image.copy() # Work on a copy
    # Ensure the image is RGBA for alpha compositing
    if img_with_title.mode != 'RGBA':
        img_with_title = img_with_title.convert('RGBA')
        
    draw = ImageDraw.Draw(img_with_title)
    
    total_element_width, total_element_height = title_data.get_dimensions()

    # Determine top-left corner of the whole title element (rect or text)
    element_x, element_y = 0, 0
    if title_data.position == "TOP_LEFT":
        element_x = title_data.padding_x
        element_y = title_data.padding_y
    elif title_data.position == "TOP_RIGHT":
        element_x = img_with_title.width - total_element_width - title_data.padding_x
        element_y = title_data.padding_y

    title_element_bbox = (element_x, element_y, element_x + total_element_width, element_y + total_element_height)

    if title_data.rect_color:
        # Create a layer for the rectangle if color is specified
        rect_layer = Image.new('RGBA', img_with_title.size, (0,0,0,0))
        rect_draw = ImageDraw.Draw(rect_layer)

        rect_coords = [
            (element_x, element_y),
            (element_x + total_element_width, element_y + total_element_height)
        ]
        
        fill_color = title_data.rect_color + (title_data.rect_opacity,)
        
        outline_color = None
        if title_data.rect_outline_color and title_data.rect_outline_width > 0:
            outline_color = title_data.rect_outline_color + (title_data.rect_opacity,) # Apply same opacity to outline for now

        rect_draw.rounded_rectangle(
            rect_coords,
            radius=title_data.rect_radius,
            fill=fill_color,
            outline=outline_color,
            width=title_data.rect_outline_width
        )
        img_with_title = Image.alpha_composite(img_with_title, rect_layer)
        
        # Re-initialize draw object on the composited image for drawing text
        draw = ImageDraw.Draw(img_with_title)
        
        # Text position is relative to the rectangle's top-left corner + text_padding
        text_x = element_x + title_data.text_padding_x
        text_y = element_y + title_data.text_padding_y
        draw.text(
            (text_x, text_y), 
            title_data.text, 
            fill=title_data.color, 
            font=title_data.font_object, 
            spacing=title_data.line_spacing
        )
    else:
        # No rectangle, just draw text directly
        draw.text(
            (element_x, element_y), 
            title_data.text, 
            fill=title_data.color, 
            font=title_data.font_object,
            spacing=title_data.line_spacing
        )
        
    return img_with_title, title_element_bbox


class Quadrant(Enum):
    TOP_RIGHT = "TOP_RIGHT"
    TOP_LEFT = "TOP_LEFT"
    BOTTOM_LEFT = "BOTTOM_LEFT"
    BOTTOM_RIGHT = "BOTTOM_RIGHT"
    CENTER = "CENTER"


class FillOrientation(Enum):
    VERTICAL = "VERTICAL"
    HORIZONTAL = "HORIZONTAL"


@dataclass
class PlacementMetadata:
    """Stores metadata about placed objects to track positions for subsequent placements."""
    placed_objects: List[Tuple[int, int, int, int]] = None
    vertical_spacing: int = 20
    horizontal_spacing: int = 20
    uniform_width: int = 0
    uniform_height: int = 0
    
    quadrant: Quadrant = Quadrant.TOP_RIGHT
    padding_from_edge: int = 50
    fill_orientation: FillOrientation = FillOrientation.VERTICAL

    _effective_padding_top: Optional[int] = PrivateAttr(None)
    _effective_padding_left: Optional[int] = PrivateAttr(None)
    _effective_padding_right: Optional[int] = PrivateAttr(None)
    _effective_padding_bottom: Optional[int] = PrivateAttr(None)
    
    # For CENTER quadrant calculation
    _calculated_total_block_width: Optional[int] = PrivateAttr(default=0)
    _calculated_total_block_height: Optional[int] = PrivateAttr(default=0)


    def __post_init__(self):
        if self.placed_objects is None:
            self.placed_objects = []
        self._effective_padding_top = self.padding_from_edge
        self._effective_padding_left = self.padding_from_edge
        self._effective_padding_right = self.padding_from_edge
        self._effective_padding_bottom = self.padding_from_edge

    def register_object(self, x1: int, y1: int, x2: int, y2: int):
        """Register a placed object's boundaries."""
        self.placed_objects.append((x1, y1, x2, y2))

    def set_effective_paddings(self, top: Optional[int] = None, left: Optional[int] = None, right: Optional[int] = None, bottom: Optional[int] = None):
        """Allows updating effective paddings, e.g., after a title is placed."""
        if top is not None: self._effective_padding_top = top
        if left is not None: self._effective_padding_left = left
        if right is not None: self._effective_padding_right = right
        if bottom is not None: self._effective_padding_bottom = bottom

    def pre_calculate_total_block_dimensions(
        self, 
        num_objects: int, 
        object_width: int, 
        object_height: int, 
        background_width: int, 
        background_height: int
    ):
        """
        Simulates placement to determine the total width and height of the block of objects.
        This is crucial for true centering.
        Assumes uniform object sizes (self.uniform_width, self.uniform_height should be set).
        """
        if not num_objects or not object_width or not object_height:
            self._calculated_total_block_width = 0
            self._calculated_total_block_height = 0
            return

        max_x_coord = 0
        max_y_coord = 0
        min_x_coord = background_width 
        min_y_coord = background_height

        # Simulate placing objects to find extents
        # This is a simplified simulation. A more accurate one would use a temporary PlacementMetadata.
        
        # Store current placed_objects and restore later if this is a pure simulation method
        # For now, this calculation is done before actual placement starts, so placed_objects is empty.

        temp_placed_objects = [] # Use a temporary list for simulation

        current_padding_top = self._effective_padding_top
        current_padding_left = self._effective_padding_left
        boundary_padding_right = self._effective_padding_right
        boundary_padding_bottom = self._effective_padding_bottom

        # Determine initial anchor based on a non-CENTER quadrant to simulate flow,
        # as true anchor for CENTER depends on these calculated dimensions.
        # We use TOP_LEFT as a reference for simulation flow.
        sim_anchor_x = current_padding_left
        sim_anchor_y = current_padding_top
        
        # If the target quadrant for actual placement is one of the right or bottom ones,
        # the simulation's relative coordinates will be fine, but the absolute max/min might need thought.
        # However, we are interested in the span (width/height) of the block.

        if not temp_placed_objects: # First object
            current_x, current_y = sim_anchor_x, sim_anchor_y
            if self.quadrant == Quadrant.TOP_RIGHT: # Actual object placement quadrant
                 current_x = background_width - object_width - boundary_padding_right
            elif self.quadrant == Quadrant.BOTTOM_LEFT:
                 current_y = background_height - object_height - boundary_padding_bottom
            elif self.quadrant == Quadrant.BOTTOM_RIGHT:
                 current_x = background_width - object_width - boundary_padding_right
                 current_y = background_height - object_height - boundary_padding_bottom
            # For CENTER, the sim_anchor_x, sim_anchor_y is just a starting point for relative calculation.
            # The true anchor will be (bg_width - total_w) // 2, (bg_height - total_h) // 2

        for i in range(num_objects):
            if not temp_placed_objects: # First object
                # For simulation, we assume a starting point and calculate spread.
                # Let's use (0,0) as relative origin for the block for simplicity of spread calculation.
                # The absolute position will be handled by the main get_next_position.
                # This simulation calculates the *size* of the content block.
                current_x, current_y = 0, 0 
            else:
                last_x1, last_y1, last_x2, last_y2 = temp_placed_objects[-1]
                if self.fill_orientation == FillOrientation.VERTICAL:
                    next_y_candidate = last_y2 + self.vertical_spacing
                    if next_y_candidate + object_height <= (background_height - boundary_padding_bottom - sim_anchor_y): # Max height within bounds
                        current_x, current_y = last_x1, next_y_candidate
                    else: # New column
                        current_y = 0 # Reset to top of block for simulation
                        current_x = last_x2 + self.horizontal_spacing
                else: # HORIZONTAL
                    next_x_candidate = last_x2 + self.horizontal_spacing
                    if next_x_candidate + object_width <= (background_width - boundary_padding_right - sim_anchor_x): # Max width
                        current_x, current_y = next_x_candidate, last_y1
                    else: # New row
                        current_x = 0 # Reset to left of block
                        current_y = last_y2 + self.vertical_spacing
            
            temp_placed_objects.append((current_x, current_y, current_x + object_width, current_y + object_height))
            min_x_coord = min(min_x_coord, current_x)
            max_x_coord = max(max_x_coord, current_x + object_width)
            min_y_coord = min(min_y_coord, current_y)
            max_y_coord = max(max_y_coord, current_y + object_height)

        if not temp_placed_objects:
            self._calculated_total_block_width = 0
            self._calculated_total_block_height = 0
        else:
            # The simulation used relative (0,0) origin, so max_x_coord and max_y_coord are the width/height.
            self._calculated_total_block_width = max_x_coord 
            self._calculated_total_block_height = max_y_coord
        
        print(f"Pre-calculated block dimensions: W={self._calculated_total_block_width}, H={self._calculated_total_block_height}")


    def get_next_position(self, width: int, height: int, background_width: int, background_height: int) -> Tuple[int, int]:
        obj_width = self.uniform_width if self.uniform_width > 0 else width
        obj_height = self.uniform_height if self.uniform_height > 0 else height

        current_padding_top = self._effective_padding_top
        current_padding_left = self._effective_padding_left
        boundary_padding_right = self._effective_padding_right
        boundary_padding_bottom = self._effective_padding_bottom


        anchor_x, anchor_y = 0, 0
        
        if self.quadrant == Quadrant.TOP_LEFT:
            anchor_x = current_padding_left
            anchor_y = current_padding_top
        elif self.quadrant == Quadrant.TOP_RIGHT:
            anchor_x = background_width - obj_width - boundary_padding_right
            anchor_y = current_padding_top
        elif self.quadrant == Quadrant.BOTTOM_LEFT:
            anchor_x = current_padding_left
            anchor_y = background_height - obj_height - boundary_padding_bottom
        elif self.quadrant == Quadrant.BOTTOM_RIGHT:
            anchor_x = background_width - obj_width - boundary_padding_right
            anchor_y = background_height - obj_height - boundary_padding_bottom
        elif self.quadrant == Quadrant.CENTER:
            # Use pre-calculated total block dimensions for true centering
            anchor_x = (background_width - self._calculated_total_block_width) // 2
            anchor_y = (background_height - self._calculated_total_block_height) // 2
            # The rest of the logic within CENTER needs to place relative to this block's top-left
            # This means the 'current_padding_left/top' for CENTER should effectively be this anchor
            # when starting a new line/column *within the centered block*.
            
            # If this is the first object being placed in the CENTER block:
            if not self.placed_objects:
                 # The first object in the centered block starts at the calculated anchor.
                 # The subsequent objects will flow from this first one.
                 return anchor_x, anchor_y
            # else: fall through to existing logic for subsequent items, which now operates
            # relative to the first item placed at the true centered anchor.
            # The logic for new row/column in CENTER needs to respect this anchor as the block's 0,0.

        if not self.placed_objects:
            return anchor_x, anchor_y

        last_obj_x1, last_obj_y1, last_obj_x2, last_obj_y2 = self.placed_objects[-1]

        if self.fill_orientation == "VERTICAL":
            if self.quadrant in [Quadrant.TOP_LEFT, Quadrant.TOP_RIGHT, Quadrant.CENTER]:
                next_y = last_obj_y2 + self.vertical_spacing
                if next_y + obj_height <= background_height - boundary_padding_bottom:
                    return last_obj_x1, next_y
                else:
                    if self.quadrant in [Quadrant.TOP_LEFT, Quadrant.CENTER]:
                        next_x = last_obj_x2 + self.horizontal_spacing
                        return next_x, current_padding_top
                    else:
                        next_x = last_obj_x1 - obj_width - self.horizontal_spacing
                        return next_x, current_padding_top
            
            elif self.quadrant in [Quadrant.BOTTOM_LEFT, Quadrant.BOTTOM_RIGHT]: # Growing upwards
                next_y = last_obj_y1 - obj_height - self.vertical_spacing
                if next_y >= current_padding_top:
                    return last_obj_x1, next_y
                else:
                    if self.quadrant == Quadrant.BOTTOM_LEFT:
                        next_x = last_obj_x2 + self.horizontal_spacing
                        return next_x, background_height - obj_height - boundary_padding_bottom
                    else:
                        next_x = last_obj_x1 - obj_width - self.horizontal_spacing
                        return next_x, background_height - obj_height - boundary_padding_bottom

        elif self.fill_orientation == FillOrientation.HORIZONTAL:
            if self.quadrant in [Quadrant.TOP_LEFT, Quadrant.BOTTOM_LEFT]: # Removed Quadrant.CENTER from this line
                next_x = last_obj_x2 + self.horizontal_spacing
                if next_x + obj_width <= background_width - boundary_padding_right:
                    return next_x, last_obj_y1
                else:
                    if self.quadrant == Quadrant.TOP_LEFT: # New row below for TOP_LEFT
                        next_y = last_obj_y2 + self.vertical_spacing
                        return current_padding_left, next_y 
                    else: # BOTTOM_LEFT, new row above
                        next_y = last_obj_y1 - obj_height - self.vertical_spacing
                        return current_padding_left, next_y
            
            elif self.quadrant == Quadrant.CENTER: # Specific handling for CENTER + HORIZONTAL
                # anchor_x, anchor_y for CENTER are the top-left of the pre-calculated centered block.
                # We need to ensure new rows start at anchor_x.
                block_anchor_x = (background_width - self._calculated_total_block_width) // 2
                next_x = last_obj_x2 + self.horizontal_spacing
                # Check if it fits horizontally within the calculated block width from its starting anchor_x
                if next_x + obj_width <= block_anchor_x + self._calculated_total_block_width:
                    return next_x, last_obj_y1
                else: # New row below, starting at the block_anchor_x
                    next_y = last_obj_y2 + self.vertical_spacing
                    return block_anchor_x, next_y

            elif self.quadrant in [Quadrant.TOP_RIGHT, Quadrant.BOTTOM_RIGHT]:
                next_x = last_obj_x1 - obj_width - self.horizontal_spacing
                if next_x >= current_padding_left:
                    return next_x, last_obj_y1
                else:
                    if self.quadrant == Quadrant.TOP_RIGHT:
                        next_y = last_obj_y2 + self.vertical_spacing
                        return background_width - obj_width - boundary_padding_right, next_y
                    else:
                        next_y = last_obj_y1 - obj_height - self.vertical_spacing
                        return background_width - obj_width - boundary_padding_right, next_y
        
        print(f"Warning: Could not find a suitable next position for object size {obj_width}x{obj_height}. Returning default anchor.")
        return anchor_x, anchor_y


def calculate_combined_object_dimensions(svg_data: SVGData, text_data: TextData) -> tuple[int, int]:
    """
    Calculates the total dimensions of an object combining an SVG image and text with specified paddings.
    
    Args:
        svg_data: An SVGData object containing SVG image information and related properties.
        text_data: A TextData object containing text content, font information, and paddings.
        
    Returns:
        A tuple (total_width, total_height) representing the calculated dimensions.
    """
    scaled_texts = []
    for t in text_data.texts:
        scaled_font_size = int(t.font_size * svg_data.scale_factor)
        scaled_font_size = max(1, scaled_font_size)
        scaled_texts.append(
            Text(
                text=t.text,
                font=t.font,
                font_size=scaled_font_size,
                line_spacing=int(t.line_spacing * svg_data.scale_factor)
            )
        )
    
    scaled_text_data = TextData(
        texts=scaled_texts,
        left_padding=int(text_data.left_padding * svg_data.scale_factor),
        right_padding=int(text_data.right_padding * svg_data.scale_factor),
        color=text_data.color,
        anchor=text_data.anchor
    )
    
    max_text_width, max_text_height = scaled_text_data.calculate_text_dimensions()

    total_width = (
        svg_data.svg_image.width +  # Already scaled
        scaled_text_data.left_padding +
        max_text_width +
        scaled_text_data.right_padding
    )
    
    total_height = max(svg_data.svg_image.height, max_text_height) # SVG already scaled
    
    return total_width, total_height


def calculate_uniform_dimensions(svg_text_pairs: List[Tuple[SVGData, TextData]]) -> tuple[int, int]:
    """
    Calculate uniform dimensions for all objects based on the maximum width and height.
    
    Args:
        svg_text_pairs: List of SVGData and TextData pairs
        
    Returns:
        Tuple of (max_width, max_height) to be used for all objects
    """
    max_width = 0
    max_height = 0
    
    for svg_data, text_data in svg_text_pairs:
        width, height = calculate_combined_object_dimensions(svg_data, text_data)
        max_width = max(max_width, width)
        max_height = max(max_height, height)
    
    return max_width, max_height


def create_image_with_multiple_objects(
    background_image: Image.Image,
    svg_text_pairs: List[Tuple[SVGData, TextData]],
    title: Optional[TitleData] = None,
    output_filename: Optional[str] = "output.png",
    vertical_spacing: int = 20,
    horizontal_spacing: int = 20,
    use_uniform_size: bool = True,
    quadrant: Quadrant = Quadrant.TOP_RIGHT,
    padding_from_edge: int = 50,
    fill_orientation: FillOrientation = FillOrientation.VERTICAL
) -> Image.Image:
    """
    Creates an image with a background, an optional title, and places multiple SVG objects with text.
    
    Args:
        background_image: Background image to place the SVG images on
        svg_text_pairs: List of tuples containing (SVGData, TextData) pairs to place
        title: Optional TitleData object for the main title.
        output_filename: Output file name (None to not save)
        vertical_spacing: Spacing between vertically stacked objects
        horizontal_spacing: Spacing between horizontally stacked columns of objects
        use_uniform_size: Whether to use uniform size for all objects
        quadrant: The quadrant where the SVG objects should be placed.
        padding_from_edge: Padding from the edges of the chosen quadrant for the SVG objects.
        fill_orientation: "VERTICAL" or "HORIZONTAL" fill order for objects.
        
    Returns:
        Created image with all elements placed
    """
    if background_image.mode != 'RGBA':
        background_image = background_image.convert('RGBA')
        
    base_image_with_alpha = background_image.copy()

    title_bbox_area = (0,0,0,0) # Area occupied by title (x1,y1,x2,y2)

    # Initialize effective paddings for PlacementMetadata
    effective_padding_top = padding_from_edge
    effective_padding_left = padding_from_edge
    effective_padding_right = padding_from_edge # This is a distance from edge
    effective_padding_bottom = padding_from_edge # This is a distance from edge


    if title:
        base_image_with_alpha, title_bbox_area = add_title_to_image(base_image_with_alpha, title)
        print(f"Title added. Bounding box: {title_bbox_area}")
        
        title_bottom_y = title_bbox_area[3]
        title_right_x = title_bbox_area[2]

        if title.position == "TOP_LEFT":
            if quadrant == Quadrant.TOP_LEFT:
                effective_padding_top = max(effective_padding_top, title_bottom_y + vertical_spacing)
        
        elif title.position == "TOP_RIGHT":
            if quadrant == Quadrant.TOP_RIGHT:
                effective_padding_top = max(effective_padding_top, title_bottom_y + vertical_spacing)

    scaled_vertical_spacing = vertical_spacing
    scaled_horizontal_spacing = horizontal_spacing
    if svg_text_pairs:
        scale_ref = svg_text_pairs[0][0].scale_factor
        scaled_vertical_spacing = int(vertical_spacing * scale_ref)
        scaled_horizontal_spacing = int(horizontal_spacing * scale_ref)

    metadata = PlacementMetadata(
        vertical_spacing=scaled_vertical_spacing,
        horizontal_spacing=scaled_horizontal_spacing,
        quadrant=quadrant,
        padding_from_edge=padding_from_edge, # Base padding
        fill_orientation=fill_orientation
    )
    # Set the possibly adjusted effective paddings after title placement
    metadata.set_effective_paddings(
        top=effective_padding_top, 
        left=effective_padding_left, 
        right=effective_padding_right, 
        bottom=effective_padding_bottom
    )


    if use_uniform_size:
        uniform_width, uniform_height = calculate_uniform_dimensions(svg_text_pairs)
        metadata.uniform_width = uniform_width
        metadata.uniform_height = uniform_height
        print(f"Using uniform dimensions for all objects: {uniform_width}x{uniform_height}")

    if quadrant == Quadrant.CENTER and svg_text_pairs:
        if not metadata.uniform_width or not metadata.uniform_height:
            print("Warning: Uniform dimensions not set for CENTER pre-calculation. Results may be inaccurate.")
        metadata.pre_calculate_total_block_dimensions(
            num_objects=len(svg_text_pairs),
            object_width=metadata.uniform_width, 
            object_height=metadata.uniform_height,
            background_width=base_image_with_alpha.width,
            background_height=base_image_with_alpha.height
        )
    
    positions_and_scaled_data = []
    for svg_data, text_data in svg_text_pairs:
        obj_width, obj_height = calculate_combined_object_dimensions(svg_data, text_data)
        rect_x, rect_y = metadata.get_next_position(
            obj_width, obj_height, base_image_with_alpha.width, base_image_with_alpha.height
        )
        
        actual_width = metadata.uniform_width if use_uniform_size else obj_width
        actual_height = metadata.uniform_height if use_uniform_size else obj_height
        
        right_x = rect_x + actual_width
        bottom_y = rect_y + actual_height
        metadata.register_object(rect_x, rect_y, right_x, bottom_y)
        
        positions_and_scaled_data.append(
            ((rect_x, rect_y, obj_width, obj_height), (svg_data, text_data))
        )
    
    for (rect_x, rect_y, obj_width, obj_height), (svg_data, text_data) in positions_and_scaled_data:
        actual_width = metadata.uniform_width if use_uniform_size else obj_width
        actual_height = metadata.uniform_height if use_uniform_size else obj_height

        scaled_texts_render = []
        for t in text_data.texts:
            scaled_font_size_render = int(t.font_size * svg_data.scale_factor)
            scaled_font_size_render = max(1, scaled_font_size_render)
            scaled_texts_render.append(
                Text(
                    text=t.text,
                    font=t.font,
                    font_size=scaled_font_size_render,
                    line_spacing=int(t.line_spacing * svg_data.scale_factor)
                )
            )
        
        current_text_data = TextData(
            texts=scaled_texts_render,
            left_padding=int(text_data.left_padding * svg_data.scale_factor),
            right_padding=int(text_data.right_padding * svg_data.scale_factor),
            color=text_data.color,
            anchor=text_data.anchor
        )
        max_text_width, max_text_height = current_text_data.calculate_text_dimensions()
        
        # Create a temporary image for the semi-transparent rectangle
        rect_layer = Image.new('RGBA', base_image_with_alpha.size, (0,0,0,0))
        rect_draw = ImageDraw.Draw(rect_layer)

        left_upper_corner_xy = (rect_x, rect_y)
        # The width of the rectangle is actual_width, which is pre-calculated (uniform or object-specific)
        # It includes SVG width, text width, and all relevant paddings.
        right_lower_corner_xy = (rect_x + actual_width, rect_y + actual_height)
        
        fill_color_with_opacity = svg_data.rect_color + (svg_data.rect_opacity,)
        outline_color_with_opacity = svg_data.rect_outline_color + (svg_data.rect_opacity,)


        rect_draw.rounded_rectangle(
            [left_upper_corner_xy, right_lower_corner_xy],
            radius=max(1, int(10 * svg_data.scale_factor)),
            fill=fill_color_with_opacity,
            outline=outline_color_with_opacity, # Apply opacity to outline too
            width=max(1, int(2 * svg_data.scale_factor)),
        )
        
        # Composite the rectangle layer onto the base image
        base_image_with_alpha = Image.alpha_composite(base_image_with_alpha, rect_layer)
        
        # Now draw SVG and text on top of the composited image (which already includes title if any)
        final_draw = ImageDraw.Draw(base_image_with_alpha)

        svg_x = rect_x 
        svg_y = rect_y + (actual_height - svg_data.svg_image.height) // 2
        # Paste SVG onto the already composited image (base_image_with_alpha)
        # Ensure svg_data.svg_image is RGBA for proper alpha blending if it has transparency
        if svg_data.svg_image.mode != 'RGBA':
           svg_image_to_paste = svg_data.svg_image.convert('RGBA')
        else:
           svg_image_to_paste = svg_data.svg_image
        base_image_with_alpha.paste(
            svg_image_to_paste, 
            (svg_x, svg_y), 
            svg_image_to_paste # Use svg's own alpha as mask
        )
        
        text_x = svg_x + svg_data.svg_image.width + current_text_data.left_padding
        text_start_y = rect_y + (actual_height - max_text_height) // 2
        current_draw_text_y = text_start_y
        
        for t_item in current_text_data.texts:
            final_draw.text(
                (text_x, current_draw_text_y),
                t_item.text,
                fill=current_text_data.color, # Text color should not have opacity from rect
                font=t_item.font,
                anchor=current_text_data.anchor,
            )
            current_draw_text_y += t_item.font.getbbox(t_item.text)[3] - t_item.font.getbbox(t_item.text)[1] + t_item.line_spacing
    
    if output_filename:
        base_image_with_alpha.save(output_filename)
    
    return base_image_with_alpha


if __name__ == "__main__":
    # https://app.fabula-ai.com/
    # добавить возможность размещать фото горизонтально, по левому/правому краю
    # добавить полупрозрачную рамку для объекта
    # добавить размещение тайтла наверх
    # https://www.svgrepo.com/svg/478524/memory-1?edit=true

    # t = Text(text="Накопитель", font="roboto/Roboto-Thin.ttf", font_size=20)
    # print(
    #     type(t.font)
    # )
    # from sys import exit
    # exit()

    background_img = Image.open(
        # "./static/background/f5d3ffb9-ba80-4ce8-bd4e-c36e7367dd18.png"
        "./static/background/composite.png"
    )

    scale_factor = .75
    rect_opacity = 180 
    edge_padding = 30 
    
    current_quadrant: Quadrant = Quadrant.CENTER
    current_fill_orientation: FillOrientation = FillOrientation.HORIZONTAL


    main_title_data = TitleData(
        text="Ноутбук ASUS \nVivobook 15 Pro Max Ultra",
        font="roboto/Roboto-Bold.ttf",
        font_size=60, 
        color=(255, 255, 255),
        position="TOP_LEFT",
        padding_x=int(30 * scale_factor),
        padding_y=int(30 * scale_factor),
        rect_color=(0, 0, 0),
        rect_opacity=50,
        rect_radius=10,
        text_padding_x=int(15 * scale_factor),
        text_padding_y=int(10 * scale_factor),
        rect_outline_color=(255,255,255),
        rect_outline_width=max(1, int(2*scale_factor)),
        line_spacing=4
    )
    
    svg_text_pairs = [
        (
            SVGData(
                svg_image="cpu.svg",
                rect_color=(206, 206, 206),
                rect_outline_color=(0, 0, 0),
                rect_opacity=rect_opacity,
                padding=50,
                scale_factor=scale_factor
            ),
            TextData(
                texts=[
                    Text(text="CPU", font="roboto/Roboto-Thin.ttf", font_size=int(18*scale_factor)),
                    Text(text="i9-13900HX", font="roboto/Roboto-BlackItalic.ttf", font_size=int(18*scale_factor)),
                ],
                left_padding=10, right_padding=20, color=(0,0,0), anchor="lm"
            )
        ),
        (
            SVGData(
                svg_image="memory.svg",
                rect_color=(206, 206, 206), rect_outline_color=(0,0,0), rect_opacity=rect_opacity,
                padding=50, scale_factor=scale_factor
            ),
            TextData(
                texts=[
                    Text(text="RAM", font="roboto/Roboto-Thin.ttf", font_size=int(18*scale_factor)),
                    Text(text="32GB DDR5", font="roboto/Roboto-BlackItalic.ttf", font_size=int(18*scale_factor)),
                ],
                left_padding=10, right_padding=20, color=(0,0,0), anchor="lm"
            )
        ),
        (
            SVGData(
                svg_image="ssd.svg",
                rect_color=(206, 206, 206), rect_outline_color=(0,0,0), rect_opacity=rect_opacity,
                padding=50, scale_factor=scale_factor
            ),
            TextData(
                texts=[
                    Text(text="SSD", font="roboto/Roboto-Thin.ttf", font_size=int(18*scale_factor)),
                    Text(text="2TB NVMe Gen4", font="roboto/Roboto-BlackItalic.ttf", font_size=int(18*scale_factor)),
                ],
                left_padding=10, right_padding=20, color=(0,0,0), anchor="lm"
            )
        ),
        #  (
        #     SVGData(
        #         svg_image="gpu.svg",
        #         rect_color=(200, 200, 200), rect_outline_color=(0,0,0), rect_opacity=rect_opacity,
        #         padding=50, scale_factor=scale_factor
        #     ),
        #     TextData(
        #         texts=[
        #             Text(text="GPU", font="roboto/Roboto-Thin.ttf", font_size=int(18*scale_factor)),
        #             Text(text="RTX 4090", font="roboto/Roboto-BlackItalic.ttf", font_size=int(18*scale_factor)),
        #         ],
        #         left_padding=10, right_padding=20, color=(0,0,0), anchor="lm"
        #     )
        # ),
    ]
    
    result_image = create_image_with_multiple_objects(
        background_image=background_img,
        svg_text_pairs=svg_text_pairs,
        title=main_title_data,
        output_filename=None,
        vertical_spacing=10,
        horizontal_spacing=100,
        use_uniform_size=True,
        quadrant=current_quadrant,
        padding_from_edge=edge_padding,
        fill_orientation=current_fill_orientation
    )
    
    result_image.show()
