import sys

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QAction, QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PyQt6.QtWidgets import (
    QApplication,
    QColorDialog,
    QLabel,
    QMainWindow,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from model import Bounds, ShapeFactory, ShapeKind, ShapeStorage


class CanvasWidget(QWidget):
    MOVE_STEP = 10.0
    RESIZE_STEP = 10.0

    def __init__(self, storage: ShapeStorage, status_label: QLabel) -> None:
        super().__init__()
        self._storage = storage
        self._status_label = status_label
        self._selected_tool = ShapeKind.SQUARE
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(200, 140)
        self._update_status()

    def set_tool(self, kind: ShapeKind) -> None:
        self._selected_tool = kind
        self._update_status()

    def set_selected_color(self, color: QColor) -> int:
        selected = self._storage.selected()
        for shape in selected:
            shape.set_color(color)
        if selected:
            self.update()
            self._update_status()
        return len(selected)

    def remove_selected(self) -> int:
        removed = self._storage.remove_selected()
        if removed:
            self._update_minimum_size_constraint()
            self.update()
            self._update_status()
        return removed

    def select_all(self) -> None:
        self._storage.select_all()
        self.update()
        self._update_status()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#f8f9fb"))

        for shape in self._storage.all():
            shape.draw(painter)

        painter.end()
        super().paintEvent(event)

    def resizeEvent(self, event) -> None:
        self._update_status()
        super().resizeEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        point = event.position()
        ctrl_pressed = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        hits = self._storage.hit_test_topmost(point)

        if not hits:
            self._create_shape_at(point, ctrl_pressed)
        else:
            self._toggle_or_select_hits(hits, ctrl_pressed)

        self.setFocus()
        self.update()
        self._update_status()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()

        if key == Qt.Key.Key_Delete:
            self.remove_selected()
            event.accept()
            return

        if key == Qt.Key.Key_A and mods & Qt.KeyboardModifier.ControlModifier:
            self.select_all()
            event.accept()
            return

        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            if mods & Qt.KeyboardModifier.ShiftModifier:
                self._resize_selected(key)
            else:
                self._move_selected(key)
            event.accept()
            return

        super().keyPressEvent(event)

    def _create_shape_at(self, point: QPointF, ctrl_pressed: bool) -> None:
        if not ctrl_pressed:
            self._storage.clear_selection()

        shape = ShapeFactory.create(self._selected_tool, point)
        shape.move_by(0.0, 0.0, self._bounds())
        shape.set_selected(True)
        self._storage.add(shape)
        self._update_minimum_size_constraint()

    def _toggle_or_select_hits(self, hits, ctrl_pressed: bool) -> None:
        if ctrl_pressed:
            for shape in hits:
                shape.set_selected(not shape.is_selected())
            return

        self._storage.clear_selection()
        hits[0].set_selected(True)

    def _bounds(self) -> Bounds:
        return Bounds(width=float(self.width()), height=float(self.height()))

    def _move_selected(self, key: int) -> None:
        dx, dy = 0.0, 0.0
        if key == Qt.Key.Key_Left:
            dx = -self.MOVE_STEP
        elif key == Qt.Key.Key_Right:
            dx = self.MOVE_STEP
        elif key == Qt.Key.Key_Up:
            dy = -self.MOVE_STEP
        elif key == Qt.Key.Key_Down:
            dy = self.MOVE_STEP

        selected = self._storage.selected()
        if not selected:
            return

        bounds = self._bounds()
        for shape in selected:
            shape.move_by(dx, dy, bounds)

        self._update_minimum_size_constraint()
        self.update()
        self._update_status()

    def _resize_selected(self, key: int) -> None:
        dw, dh = 0.0, 0.0
        if key == Qt.Key.Key_Left:
            dw = -self.RESIZE_STEP
            dh = -self.RESIZE_STEP
        elif key == Qt.Key.Key_Right:
            dw = self.RESIZE_STEP
            dh = self.RESIZE_STEP
        elif key == Qt.Key.Key_Up:
            dw = -self.RESIZE_STEP
            dh = -self.RESIZE_STEP
        elif key == Qt.Key.Key_Down:
            dw = self.RESIZE_STEP
            dh = self.RESIZE_STEP

        selected = self._storage.selected()
        if not selected:
            return

        bounds = self._bounds()
        for shape in selected:
            shape.resize_by(dw, dh, bounds)

        self._update_minimum_size_constraint()
        self.update()
        self._update_status()

    def _clamp_all_to_bounds(self) -> None:
        bounds = self._bounds()
        for shape in self._storage.all():
            shape.move_by(0.0, 0.0, bounds)
            shape.resize_by(0.0, 0.0, bounds)

    def _update_minimum_size_constraint(self) -> None:
        req_w, req_h = self._storage.required_canvas_size()
        min_w = max(200, req_w)
        min_h = max(140, req_h)
        self.setMinimumSize(min_w, min_h)

    def _update_status(self) -> None:
        self._status_label.setText(
            f"Инструмент: {self._selected_tool.value} | "
            f"Фигур: {len(self._storage.all())} | "
            f"Выделено: {self._storage.selected_count()} | "
            f"Размер области: {self.width()}x{self.height()}"
        )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ЛР4 - Визуальный редактор")
        self.resize(1100, 700)

        self._status_label = QLabel()
        self._storage = ShapeStorage()
        self._canvas = CanvasWidget(self._storage, self._status_label)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.addWidget(self._status_label)
        layout.addWidget(self._canvas, stretch=1)
        self.setCentralWidget(root)

        self._tool_actions: dict[ShapeKind, QAction] = {}
        self._build_menu()
        self._build_toolbar()

        self.statusBar().showMessage(
            "ЛКМ: создать/выделить | Ctrl+ЛКМ: мультивыделение | Стрелки: перемещение | Shift+Стрелки: размер | Delete: удалить"
        )

    def _build_menu(self) -> None:
        menu_bar = self.menuBar()

        insert_menu = menu_bar.addMenu("Добавить")
        for kind, title in self._tool_titles().items():
            action = QAction(title, self)
            action.triggered.connect(lambda _checked=False, k=kind: self._set_tool(k))
            insert_menu.addAction(action)

        edit_menu = menu_bar.addMenu("Правка")

        color_action = QAction("Цвет выделенных...", self)
        color_action.setShortcut("C")
        color_action.triggered.connect(self._pick_color)
        edit_menu.addAction(color_action)

        delete_action = QAction("Удалить выделенные", self)
        delete_action.setShortcut("Delete")
        delete_action.triggered.connect(self._canvas.remove_selected)
        edit_menu.addAction(delete_action)

        select_all_action = QAction("Выделить всё", self)
        select_all_action.setShortcut("Ctrl+A")
        select_all_action.triggered.connect(self._canvas.select_all)
        edit_menu.addAction(select_all_action)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Инструменты", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        for kind, title in self._tool_titles().items():
            action = QAction(title, self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, k=kind: self._set_tool(k))
            self._tool_actions[kind] = action
            toolbar.addAction(action)

        toolbar.addSeparator()

        color_action = QAction("Цвет", self)
        color_action.triggered.connect(self._pick_color)
        toolbar.addAction(color_action)

        delete_action = QAction("Удалить", self)
        delete_action.triggered.connect(self._canvas.remove_selected)
        toolbar.addAction(delete_action)

        self._set_tool(ShapeKind.SQUARE)

    def _tool_titles(self) -> dict[ShapeKind, str]:
        return {
            ShapeKind.SQUARE: "Квадрат",
            ShapeKind.CIRCLE: "Круг",
            ShapeKind.TRIANGLE: "Треугольник",
            ShapeKind.LINE: "Линия",
        }

    def _set_tool(self, kind: ShapeKind) -> None:
        self._canvas.set_tool(kind)
        for k, action in self._tool_actions.items():
            action.setChecked(k == kind)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(parent=self, title="Выберите цвет выделенных фигур")
        if not color.isValid():
            return

        changed = self._canvas.set_selected_color(color)
        if changed == 0:
            self.statusBar().showMessage("Нет выделенных фигур для изменения цвета", 2500)
        else:
            self.statusBar().showMessage(f"Изменён цвет у фигур: {changed}", 2500)


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
