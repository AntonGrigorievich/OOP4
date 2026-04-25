from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF


class ShapeKind(str, Enum):
    CIRCLE = "circle"
    SQUARE = "square"
    TRIANGLE = "triangle"
    LINE = "line"


@dataclass
class Bounds:
    width: float
    height: float


class Shape:
    MIN_SIZE = 12.0

    def __init__(self, center: QPointF, width: float, height: float, color: QColor) -> None:
        self._center = QPointF(center)
        self._width = max(self.MIN_SIZE, float(width))
        self._height = max(self.MIN_SIZE, float(height))
        self._color = QColor(color)
        self._selected = False

    def draw(self, painter: QPainter) -> None:
        pen_color = QColor("#d35400") if self._selected else QColor("#243447")
        pen_width = 3 if self._selected else 2
        painter.setPen(QPen(pen_color, pen_width))
        painter.setBrush(QColor(self._color))
        self._draw_geometry(painter)

    def contains(self, point: QPointF) -> bool:
        return self._hit_test(point)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected

    def is_selected(self) -> bool:
        return self._selected

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)

    def color(self) -> QColor:
        return QColor(self._color)

    def move_by(self, dx: float, dy: float, bounds: Bounds) -> None:
        new_center = QPointF(self._center.x() + dx, self._center.y() + dy)
        self._center = self._clamp_center_to_bounds(new_center, self._width, self._height, bounds)

    def resize_by(self, dw: float, dh: float, bounds: Bounds) -> None:
        new_w = max(self.MIN_SIZE, self._width + dw)
        new_h = max(self.MIN_SIZE, self._height + dh)
        max_w, max_h = self._max_size_for_center(bounds)

        # Если увеличение по любой оси невозможно, отменяем увеличение целиком.
        if (dw > 0 and new_w > max_w) or (dh > 0 and new_h > max_h):
            return

        new_w = min(new_w, max_w)
        new_h = min(new_h, max_h)
        self._width = new_w
        self._height = new_h
        self._center = self._clamp_center_to_bounds(self._center, self._width, self._height, bounds)

    def _max_size_for_center(self, bounds: Bounds) -> tuple[float, float]:
        cx = self._center.x()
        cy = self._center.y()
        max_w = max(self.MIN_SIZE, 2.0 * min(cx, bounds.width - cx))
        max_h = max(self.MIN_SIZE, 2.0 * min(cy, bounds.height - cy))
        return max_w, max_h

    def _clamp_size_to_bounds(self, width: float, height: float, bounds: Bounds) -> tuple[float, float]:
        max_w = max(self.MIN_SIZE, bounds.width)
        max_h = max(self.MIN_SIZE, bounds.height)
        return min(width, max_w), min(height, max_h)

    def _clamp_center_to_bounds(self, center: QPointF, width: float, height: float, bounds: Bounds) -> QPointF:
        half_w = width / 2.0
        half_h = height / 2.0

        min_x = half_w
        max_x = max(half_w, bounds.width - half_w)
        min_y = half_h
        max_y = max(half_h, bounds.height - half_h)

        clamped_x = min(max(center.x(), min_x), max_x)
        clamped_y = min(max(center.y(), min_y), max_y)
        return QPointF(clamped_x, clamped_y)

    def _rect(self) -> QRectF:
        return QRectF(
            self._center.x() - self._width / 2.0,
            self._center.y() - self._height / 2.0,
            self._width,
            self._height,
        )

    def required_canvas_size(self) -> tuple[float, float]:
        return (
            self._center.x() + self._width / 2.0,
            self._center.y() + self._height / 2.0,
        )

    def _draw_geometry(self, painter: QPainter) -> None:
        raise NotImplementedError

    def _hit_test(self, point: QPointF) -> bool:
        raise NotImplementedError


class CircleShape(Shape):
    def __init__(self, center: QPointF, diameter: float, color: QColor) -> None:
        super().__init__(center, diameter, diameter, color)

    def resize_by(self, dw: float, dh: float, bounds: Bounds) -> None:
        d = max(dw, dh)
        super().resize_by(d, d, bounds)
        d2 = min(self._width, self._height)
        self._width = d2
        self._height = d2
        self._center = self._clamp_center_to_bounds(self._center, d2, d2, bounds)

    def _draw_geometry(self, painter: QPainter) -> None:
        painter.drawEllipse(self._rect())

    def _hit_test(self, point: QPointF) -> bool:
        radius = self._width / 2.0
        dx = point.x() - self._center.x()
        dy = point.y() - self._center.y()
        return dx * dx + dy * dy <= radius * radius


class SquareShape(Shape):
    def __init__(self, center: QPointF, size: float, color: QColor) -> None:
        super().__init__(center, size, size, color)

    def resize_by(self, dw: float, dh: float, bounds: Bounds) -> None:
        d = max(dw, dh)
        super().resize_by(d, d, bounds)
        size = min(self._width, self._height)
        self._width = size
        self._height = size

    def _draw_geometry(self, painter: QPainter) -> None:
        painter.drawRect(self._rect())

    def _hit_test(self, point: QPointF) -> bool:
        return self._rect().contains(point)


class TriangleShape(Shape):
    def _points(self) -> QPolygonF:
        rect = self._rect()
        top = QPointF(rect.center().x(), rect.top())
        left = QPointF(rect.left(), rect.bottom())
        right = QPointF(rect.right(), rect.bottom())
        return QPolygonF([top, right, left])

    def _draw_geometry(self, painter: QPainter) -> None:
        painter.drawPolygon(self._points())

    def _hit_test(self, point: QPointF) -> bool:
        poly = self._points()
        a, b, c = poly[0], poly[1], poly[2]

        def area(p1: QPointF, p2: QPointF, p3: QPointF) -> float:
            return abs((p1.x() * (p2.y() - p3.y()) + p2.x() * (p3.y() - p1.y()) + p3.x() * (p1.y() - p2.y())) / 2.0)

        abc = area(a, b, c)
        pbc = area(point, b, c)
        apc = area(a, point, c)
        abp = area(a, b, point)
        return abs(abc - (pbc + apc + abp)) <= 1.0


class LineShape(Shape):
    def __init__(self, center: QPointF, length: float, color: QColor) -> None:
        super().__init__(center, length, Shape.MIN_SIZE, color)

    def _line_points(self) -> tuple[QPointF, QPointF]:
        half = self._width / 2.0
        return (
            QPointF(self._center.x() - half, self._center.y()),
            QPointF(self._center.x() + half, self._center.y()),
        )

    def _draw_geometry(self, painter: QPainter) -> None:
        p1, p2 = self._line_points()
        painter.drawLine(p1, p2)

    def _hit_test(self, point: QPointF) -> bool:
        p1, p2 = self._line_points()
        x0, y0 = point.x(), point.y()
        x1, y1 = p1.x(), p1.y()
        x2, y2 = p2.x(), p2.y()

        dx = x2 - x1
        dy = y2 - y1
        if dx == 0 and dy == 0:
            return False

        t = ((x0 - x1) * dx + (y0 - y1) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        dist = math.hypot(x0 - proj_x, y0 - proj_y)
        return dist <= 6.0

    def resize_by(self, dw: float, dh: float, bounds: Bounds) -> None:
        super().resize_by(dw, 0.0, bounds)
        self._height = self.MIN_SIZE


class ShapeFactory:
    DEFAULT_W = 80.0
    DEFAULT_H = 80.0

    @staticmethod
    def create(kind: ShapeKind, center: QPointF) -> Shape:
        color = QColor("#7fb3ff")
        if kind == ShapeKind.CIRCLE:
            return CircleShape(center, 90.0, color)
        if kind == ShapeKind.SQUARE:
            return SquareShape(center, ShapeFactory.DEFAULT_W, color)
        if kind == ShapeKind.TRIANGLE:
            return TriangleShape(center, ShapeFactory.DEFAULT_W, ShapeFactory.DEFAULT_H, color)
        return LineShape(center, 130.0, color)


class ShapeStorage:
    def __init__(self) -> None:
        self.__items: list[Shape] = []

    def add(self, shape: Shape) -> None:
        self.__items.append(shape)

    def all(self) -> list[Shape]:
        return self.__items

    def clear_selection(self) -> None:
        for shape in self.__items:
            shape.set_selected(False)

    def selected(self) -> list[Shape]:
        return [shape for shape in self.__items if shape.is_selected()]

    def selected_count(self) -> int:
        return len(self.selected())

    def remove_selected(self) -> int:
        before = len(self.__items)
        self.__items = [shape for shape in self.__items if not shape.is_selected()]
        return before - len(self.__items)

    def select_all(self) -> None:
        for shape in self.__items:
            shape.set_selected(True)

    def hit_test_topmost(self, point: QPointF) -> list[Shape]:
        hits: list[Shape] = []
        for shape in reversed(self.__items):
            if shape.contains(point):
                hits.append(shape)
        return hits

    def required_canvas_size(self) -> tuple[int, int]:
        if not self.__items:
            return (0, 0)

        req_w = 0.0
        req_h = 0.0
        for shape in self.__items:
            w, h = shape.required_canvas_size()
            req_w = max(req_w, w)
            req_h = max(req_h, h)
        return (int(req_w + 0.999), int(req_h + 0.999))
