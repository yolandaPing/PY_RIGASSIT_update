# -*- coding: utf-8 -*-
# FileName: MarkingMenuLite.py
import math
from py_rigAssit import QtWidgets, QtCore, QtGui


class PYMarkingMenuLite(QtWidgets.QWidget):
    RADIUS = 200
    VERTICAL_SCALE = 0.6  # 垂直压缩比例

    VARIANT_COLORS = {
        "normal": "rgb(230, 230, 230)",  # 米白
        "ctrl": "rgb(140, 255, 140)",  # 淡绿
        "shift": "rgb(255, 235, 130)",  # 淡黄
    }

    def __init__(self, items, parent=None, variant="normal"):
        super(PYMarkingMenuLite, self).__init__(parent)

        self.items = items
        self.buttons = []
        self.hovered_button = None
        self.variant = str(variant).lower()
        self._default_color = self.VARIANT_COLORS.get(self.variant, "white")

        # Maya风格方向线
        self.center_pos = QtCore.QPoint()
        self.mouse_pos = QtCore.QPoint()

        self.setWindowFlags(
            QtCore.Qt.Popup |
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.NoDropShadowWindowHint  # 去除阴影
        )
        # 透明背景关键属性
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground, True)  # 避免系统背景绘制
        self.setAutoFillBackground(False)
        # 全局样式表强制透明无边框
        self.setStyleSheet("QWidget { background: transparent; border: none; }")

        self.setMouseTracking(True)
        self._build_ui()

    def _build_ui(self):
        # 根据 variant 决定默认文字颜色；hover / checked 统一黑字加粗
        qss = """
            QPushButton {{
                background: rgb(70, 70, 70);
                border: 1px solid rgb(120, 180, 230);
                border-radius: 3px;
                color: {default_color};
                padding: 3px 8px;
            }}
            QPushButton:hover {{
                background: rgb(0, 204, 204);
                color: black;
                font-weight: bold;
                border: 1px solid rgb(120, 180, 230);
            }}
            QPushButton:checked {{
                background: rgb(0, 204, 204);
                color: black;
                font-weight: bold;
                border: 1px solid rgb(180, 220, 255);
            }}
        """.format(default_color=self._default_color)

        for label, cb in self.items:
            btn = QtWidgets.QPushButton(label, self)
            btn.setCheckable(True)
            btn.setStyleSheet(qss)
            btn.adjustSize()  # 先确定尺寸，布局时才能按真实宽度居中
            self.buttons.append(btn)

    def _layout_buttons(self):
        count = len(self.buttons)
        if count == 0:
            return

        center = QtCore.QPoint(self.RADIUS, self.RADIUS)
        # 稍微收一点水平半径，保证长标签按钮不会被父窗口裁掉
        h_distance = self.RADIUS * 0.6
        v_distance = h_distance * self.VERTICAL_SCALE

        for i, btn in enumerate(self.buttons):
            if count >= 4 and count % 2 == 0:
                # 从上顶点顺时针走，把 -v ~ +v 的垂直范围等分成若干层，
                # 每层在椭圆上左右对称取点。
                # 之前固定 45° 等角 + 垂直压缩，会让上/下按钮和斜向按钮
                # 几乎贴在一起，而斜向与左右按钮之间又特别空；
                # 按垂直距离等分后相邻按钮的间距完全一致。
                half = count // 2
                step = i if i <= half else count - i
                ratio_y = -1.0 + 2.0 * step / float(half)
                ratio_x = math.sqrt(max(0.0, 1.0 - ratio_y * ratio_y))
                if i > half:
                    ratio_x = -ratio_x
            else:
                # 按钮数为奇数时退化为等角分布
                angle = math.radians(-90 + i * 360.0 / count)
                ratio_x = math.cos(angle)
                ratio_y = math.sin(angle)

            x = center.x() + ratio_x * h_distance
            y = center.y() + ratio_y * v_distance
            btn.move(
                int(x - btn.width() / 2),
                int(y - btn.height() / 2)
            )

    def start(self, global_pos):

        self.center_pos = QtCore.QPoint(self.RADIUS, self.RADIUS)
        self.mouse_pos = self.center_pos

        self.setGeometry(
            global_pos.x() - self.RADIUS,
            global_pos.y() - self.RADIUS,
            self.RADIUS * 2,
            self.RADIUS * 2
        )
        self._layout_buttons()
        self.show()

        self._update_hover(QtGui.QCursor.pos())
        self.update()

    def _update_hover(self, global_pos):
        """根据鼠标全局坐标，高亮命中的按钮，清除其他按钮的高亮"""
        pos = self.mapFromGlobal(global_pos)
        hit_button = None
        for btn in self.buttons:
            if btn.geometry().contains(pos):
                hit_button = btn
                break

        if hit_button != self.hovered_button:
            # 清除旧高亮
            if self.hovered_button:
                self.hovered_button.setChecked(False)
            # 设置新高亮
            if hit_button:
                hit_button.setChecked(True)
            self.hovered_button = hit_button

    def mouseMoveEvent(self, event):
        # 实时更新高亮 + Maya方向线
        self.mouse_pos = event.pos()

        self._update_hover(event.globalPos())
        self.update()

        super(PYMarkingMenuLite, self).mouseMoveEvent(event)

    def paintEvent(self, event):

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # 方向线
        pen = QtGui.QPen(
            QtGui.QColor(0, 220, 220, 220),
            2
        )
        painter.setPen(pen)

        painter.drawLine(
            self.center_pos,
            self.mouse_pos
        )

        # 中心点
        painter.setBrush(QtGui.QColor(0, 220, 220))
        painter.setPen(QtCore.Qt.NoPen)
        painter.drawEllipse(self.center_pos, 4, 4)

        painter.end()

    def mouseReleaseEvent(self, event):
        # 执行当前高亮按钮的命令
        if self.hovered_button:
            # 找到对应的回调函数
            idx = self.buttons.index(self.hovered_button)
            _, cb = self.items[idx]
            if cb:
                cb()
        self.close()   # 无论是否有高亮，释放后关闭菜单

    def mousePressEvent(self, event):
        # 点击菜单外部区域时关闭菜单（不执行命令）
        if not self.rect().contains(event.pos()):
            self.close()