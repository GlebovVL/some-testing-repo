from enum import Enum
from pydantic import Field, PrivateAttr
from pydantic.dataclasses import dataclass


class Orientation(Enum):
    VERTICAL = "VERTICAL"
    HORIZONTAL = "HORIZONTAL"


class Alignment(Enum):
    TOP_RIGHT = "TOP_RIGHT"
    TOP_LEFT = "TOP_LEFT"
    BOTTOM_LEFT = "BOTTOM_LEFT"
    BOTTOM_RIGHT = "BOTTOM_RIGHT"
    CENTER = "CENTER"
    TOP_CENTER = "TOP_CENTER"
    BOTTOM_CENTER = "BOTTOM_CENTER"


@dataclass
class PlacementMetadata:
    """Stores metadata about placed objects to track positions for subsequent placements."""
    placed_objects: list[tuple[int, int, int, int]] = None
    vertical_spacing: int = Field(20, description="Vertical spacing between objects")
    horizontal_spacing: int = Field(20, description="Horizontal spacing between objects")
    uniform_width: int = Field(0, description="Uniform width of objects")
    uniform_height: int = Field(0, description="Uniform height of objects")
    
    alignment: Alignment = Field(..., description="Alignment of objects")
    padding_from_edge: int = Field(50, description="Padding from edge of background")
    orientation: Orientation = Field(..., description="Fill orientation of objects")

    _effective_padding_top: int = PrivateAttr(None)
    _effective_padding_left: int = PrivateAttr(None)
    _effective_padding_right: int = PrivateAttr(None)
    _effective_padding_bottom: int = PrivateAttr(None)
    
    _calculated_total_block_width: int = PrivateAttr(default=0)
    _calculated_total_block_height: int = PrivateAttr(default=0)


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

    def set_effective_paddings(
        self, 
        top: int | None = None, 
        left: int | None = None, 
        right: int | None = None, 
        bottom: int | None = None
    ):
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

        max_x_coord, max_y_coord = 0, 0
        min_x_coord, min_y_coord = background_width, background_height

        temp_placed_objects = []

        sim_anchor_x, sim_anchor_y = self._effective_padding_left, self._effective_padding_top
        boundary_padding_right, boundary_padding_bottom = self._effective_padding_right, self._effective_padding_bottom

        
        if not temp_placed_objects: # First object
            current_x, current_y = sim_anchor_x, sim_anchor_y
            if self.alignment == Alignment.TOP_RIGHT: 
                 current_x = background_width - object_width - boundary_padding_right
            elif self.alignment == Alignment.BOTTOM_LEFT:
                 current_y = background_height - object_height - boundary_padding_bottom
            elif self.alignment == Alignment.BOTTOM_RIGHT:
                 current_x = background_width - object_width - boundary_padding_right
                 current_y = background_height - object_height - boundary_padding_bottom
            elif self.alignment == Alignment.TOP_CENTER:
                 current_x = (background_width - object_width) // 2
            elif self.alignment == Alignment.BOTTOM_CENTER:
                 current_x = (background_width - object_width) // 2
                 current_y = background_height - object_height - boundary_padding_bottom

        for _ in range(num_objects):
            if not temp_placed_objects: # First object
                current_x, current_y = 0, 0 
            else:
                last_x1, last_y1, last_x2, last_y2 = temp_placed_objects[-1]
                if self.orientation == Orientation.VERTICAL:
                    next_y_candidate = last_y2 + self.vertical_spacing
                    if next_y_candidate + object_height <= (background_height - boundary_padding_bottom - sim_anchor_y): # Max height within bounds
                        current_x, current_y = last_x1, next_y_candidate
                    else:
                        current_y = 0
                        current_x = last_x2 + self.horizontal_spacing
                else:
                    next_x_candidate = last_x2 + self.horizontal_spacing
                    if next_x_candidate + object_width <= (background_width - boundary_padding_right - sim_anchor_x): # Max width
                        current_x, current_y = next_x_candidate, last_y1
                    else:
                        current_x = 0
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
            self._calculated_total_block_width = max_x_coord 
            self._calculated_total_block_height = max_y_coord
        
        print(f"Pre-calculated block dimensions: W={self._calculated_total_block_width}, H={self._calculated_total_block_height}")


    def _get_anchor_position(self, background_width: int, background_height: int) -> tuple[int, int]:
        """Calculate the anchor position based on alignment."""
        if self.alignment == Alignment.TOP_LEFT:
            return self._effective_padding_left, self._effective_padding_top
        elif self.alignment == Alignment.TOP_RIGHT:
            return (
                background_width - self.uniform_width - self._effective_padding_right, 
                self._effective_padding_top
            )
        elif self.alignment == Alignment.BOTTOM_LEFT:
            return (
                self._effective_padding_left, 
                background_height - self.uniform_height - self._effective_padding_bottom
            )
        elif self.alignment == Alignment.BOTTOM_RIGHT:
            return (
                background_width - self.uniform_width - self._effective_padding_right,
                background_height - self.uniform_height - self._effective_padding_bottom
            )
        elif self.alignment == Alignment.CENTER:
            return (
                (background_width - self._calculated_total_block_width) // 2,
                (background_height - self._calculated_total_block_height) // 2
            )
        elif self.alignment == Alignment.TOP_CENTER:
            return (
                (background_width - self._calculated_total_block_width) // 2,
                self._effective_padding_top
            )
        elif self.alignment == Alignment.BOTTOM_CENTER:
            return (
                (background_width - self._calculated_total_block_width) // 2,
                # background_height - self._calculated_total_block_height - self._effective_padding_bottom
                background_height - self._calculated_total_block_height
            )

    def _is_top_aligned(self) -> bool:
        """Check if alignment is top-oriented."""
        return self.alignment in [Alignment.TOP_LEFT, Alignment.TOP_RIGHT, Alignment.CENTER, Alignment.TOP_CENTER]

    def _is_left_aligned(self) -> bool:
        """Check if alignment is left-oriented."""
        return self.alignment in [Alignment.TOP_LEFT, Alignment.BOTTOM_LEFT]

    def _is_center_aligned(self) -> bool:
        """Check if alignment is center-oriented horizontally."""
        return self.alignment in [Alignment.CENTER, Alignment.TOP_CENTER, Alignment.BOTTOM_CENTER]

    def _get_next_vertical_position(
        self, 
        last_obj: tuple[int, int, int, int], 
        background_height: int
    ) -> tuple[int, int]:
        """Calculate next position for vertical orientation."""
        last_x1, last_y1, last_x2, last_y2 = last_obj
        
        if self._is_top_aligned():
            next_y = last_y2 + self.vertical_spacing
            if next_y + self.uniform_height <= background_height - self._effective_padding_bottom:
                return last_x1, next_y

            if self._is_left_aligned():
                return last_x2 + self.horizontal_spacing, self._effective_padding_top
            else:
                return last_x1 - self.uniform_width - self.horizontal_spacing, self._effective_padding_top
        
        else:
            next_y = last_y1 - self.uniform_height - self.vertical_spacing
            if next_y >= self._effective_padding_top:
                return last_x1, next_y
            
            if self._is_left_aligned():
                return (last_x2 + self.horizontal_spacing, 
                       background_height - self.uniform_height - self._effective_padding_bottom)
            else:
                return (last_x1 - self.uniform_width - self.horizontal_spacing,
                       background_height - self.uniform_height - self._effective_padding_bottom)

    def _get_next_horizontal_position(
        self, 
        last_obj: tuple[int, int, int, int], 
        background_width: int,
        background_height: int
    ) -> tuple[int, int]:
        """Calculate next position for horizontal orientation."""
        last_x1, last_y1, last_x2, last_y2 = last_obj
        
        if self._is_center_aligned():
            if self.alignment == Alignment.CENTER:
                block_anchor_x = (background_width - self._calculated_total_block_width) // 2
                next_x = last_x2 + self.horizontal_spacing
                if next_x + self.uniform_width <= block_anchor_x + self._calculated_total_block_width:
                    return next_x, last_y1
                else:
                    return block_anchor_x, last_y2 + self.vertical_spacing
            
            elif self.alignment == Alignment.TOP_CENTER:
                block_anchor_x = (background_width - self._calculated_total_block_width) // 2
                next_x = last_x2 + self.horizontal_spacing
                if next_x + self.uniform_width <= block_anchor_x + self._calculated_total_block_width:
                    return next_x, last_y1
                else:
                    return block_anchor_x, last_y2 + self.vertical_spacing
            
            elif self.alignment == Alignment.BOTTOM_CENTER:
                block_anchor_x = (background_width - self._calculated_total_block_width) // 2
                next_x = last_x2 + self.horizontal_spacing
                if next_x + self.uniform_width <= block_anchor_x + self._calculated_total_block_width:
                    return next_x, last_y1
                else:
                    return block_anchor_x, last_y1 - self.uniform_height - self.vertical_spacing
        
        elif self._is_left_aligned():
            next_x = last_x2 + self.horizontal_spacing
            if next_x + self.uniform_width <= background_width - self._effective_padding_right:
                return next_x, last_y1
            
            if self._is_top_aligned():
                return self._effective_padding_left, last_y2 + self.vertical_spacing
            else:
                return self._effective_padding_left, last_y1 - self.uniform_height - self.vertical_spacing
        
        else:  # RIGHT aligned
            next_x = last_x1 - self.uniform_width - self.horizontal_spacing
            if next_x >= self._effective_padding_left:
                return next_x, last_y1
            
            anchor_x = background_width - self.uniform_width - self._effective_padding_right
            if self._is_top_aligned():
                return anchor_x, last_y2 + self.vertical_spacing
            else:
                return anchor_x, last_y1 - self.uniform_height - self.vertical_spacing

    def get_next_position(
        self, 
        background_width: int,
        background_height: int
    ) -> tuple[int, int]:
        """
        Returns the next position for a new object to be placed.
        """
        if not self.placed_objects:
            return self._get_anchor_position(background_width, background_height)
        
        last_obj = self.placed_objects[-1]
        
        if self.orientation == Orientation.VERTICAL:
            return self._get_next_vertical_position(
                last_obj, background_height=background_height
            )
        else:
            return self._get_next_horizontal_position(
                last_obj, background_width=background_width, background_height=background_height
            )
