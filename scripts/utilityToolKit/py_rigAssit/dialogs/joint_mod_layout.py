# -*- coding: utf-8 -*-

# .FileName:joint_mod_layout.py
# .@Author : Yolanda Ping (You P)
# .@Email : yolandaping1224@gmail.com
# .Date....: 2026/4/8 19:52
# .Finish time:
# -*- coding: utf-8 -*-
# Joint Mod Dialog - Professional Refactor UI
# Maya 2018 - 2026
# PySide2 / PySide6 compatible
from functools import partial
import json
import os
import sys

from py_rigAssit import QtWidgets, QtCore, QtGui, Widgets, PyouPersistentWindow
from py_rigAssit.dialogs import base_dir, Help, mayaPrint
from ui_framework.widgets.button import GridButtons, BTN_CFG
from ui_framework.widgets import button_lang
from py_rigAssit.dialogs.skin_inverseMatrix_dialog import SkinInvertMatrixDialog
from py_rigAssit.dialogs.ikfk_system_layout import IKFKWidget
from py_rigAssit.common.loader import SelectionLoader
from py_rigAssit.common.command_dispatcher import CommandDispatcher
from Utils.undo import undo
import py_rigAssit.common.commands
import JointEdit.exp_inp_skinClusterIO as exp_inp_skinClusterIO

import maya.cmds as cmds, maya.mel as mel

_widgest = Widgets()

# 模块级常量（原 PYJointEditLayout 类属性，供各 Page 通过类属性别名引用）
MIRROR_MAP = {0: [("Search :", ""), ("Replace :", "")],
              1: [("Search Prefix:", "L_"), ("Replace Prefix:", "R_")],
              2: [("Search Middle:", "_L_"), ("Replace Middle:", "_R_")],
              3: [("Search Suffix:", "_L"), ("Replace Suffix:", "_R")]}

OPTIMIZE_HINT_TEXT = {1: u'自动计算飘带（条状物）模型权重，参与权重的关节必须是有序选择参与蒙皮',
                      2: u'自动拆分关节权重，有序选择需要拆分权重的关节+mesh(且将需要拆的权重刷给第一个)',
                      3: u'变形器转权重，先添权重模型加DeltaMush/Tension变形器,设置好内部值',
                      4: u'选择拷贝源+需要拷贝的对象,此功能会直接将拷贝源提高细分来优化权重'}

# ---- 模块级控件工厂（原类内辅助方法，去掉 self 后由各 Page 共用）----
def _add_action_row(layout, specs, help_btn=None):
    """按行创建动作按钮。specs: [(文本, 槽函数, 拉伸, 样式), ...]"""
    buttons = []
    for text, slot, stretch, style in specs:
        btn = QtWidgets.QPushButton(text)
        if style:
            btn.setProperty(style, True)
        btn.clicked.connect(slot)
        layout.addWidget(btn, stretch)
        buttons.append(btn)
    if help_btn is not None:
        layout.addWidget(help_btn)
    return buttons


# 雕刻权重按钮的两种显示状态（英文命令名，中文由 button_config.xml 的 label_zh 提供）
SCULPT_BTN_IDLE = "Sculpting Weights"
SCULPT_BTN_ACTIVE = "Exit Sculpt Mode"


def _i18n_text(en_label):
    """按当前界面语言返回显示文字；英文模式原样返回，中文模式取 label_zh。"""
    if button_lang.get_language() == button_lang.LANG_ZH:
        return BTN_CFG.get_zh_label(en_label)
    return en_label


def _i18n_button(category, en_label, slot=None):
    """用 button_config.xml 的 tooltip/color 创建单个可中英切换的按钮。

    说明：GridButtons 会按 category 一次性建出全部按钮，而雕刻权重是一个按钮
    对应两种状态，所以这里单独建 QPushButton，文字仍走同一套 label_zh 映射。
    """
    tip, color = "", ""
    for label, tooltip, btn_color in BTN_CFG.get_buttons(category):
        if label == en_label:
            tip, color = tooltip, btn_color
            break
    btn = QtWidgets.QPushButton(_i18n_text(en_label))
    if tip:
        btn.setToolTip(tip)
    if color:
        btn.setProperty(color, True)
    if slot is not None:
        btn.clicked.connect(slot)
    return btn


def _QLineEdit_row(label_text, default_text="", label_width=60):
    layout = QtWidgets.QHBoxLayout()

    label = QtWidgets.QLabel(label_text)
    label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
    label.setFixedWidth(label_width)
    line_edit = QtWidgets.QLineEdit(default_text)
    line_edit.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
    layout.addWidget(label)
    layout.addWidget(line_edit)
    layout.addStretch()
    return layout, line_edit


def _create_search_replace_widgets(callback, default_search="L_", default_replace="R_", zero=False):
    """
    创建包含 radiogroup（prefix/middle/suffix）和两个行编辑的控件组
    返回:
        group:  radiogroup 控件
        search_layout: 搜索行编辑所在的布局（包含标签）
        search_le: 搜索行编辑控件
        replace_layout: 替换行编辑所在的布局（包含标签）
        replace_le: 替换行编辑控件
    """
    group = _widgest.create_radiogroup(
        "Mirror:",
        [("no", 0, "noMirror"), ("prefix", 1, None), ("middle", 2, None), ("suffix", 3, None)],
        default_id=1
    )
    if zero:
        group.setEnabledByIds([0, 1, 2, 3], True)
    else:
        group.setEnabledByIds([0], False)

    search_layout, search_le = _QLineEdit_row("Search:", default_search)
    replace_layout, replace_le = _QLineEdit_row("Replace:", default_replace)
    group.idClicked.connect(callback)
    return group, search_layout, search_le, replace_layout, replace_le


def _add_button_rows(host, parent_layout, rows):
    """按行批量创建按钮并挂到宿主对象上（如 self.exp_btn）。
    rows: ((("attr_name", "text", "style"), ...), ...)
          每个内层元组是一行，行内按钮放入一个 QHBoxLayout。
    style: 按钮 property 名，None 表示不设置。
    """
    created = {}
    for row in rows:
        row_layout = QtWidgets.QHBoxLayout()
        for attr_name, text, style in row:
            btn = QtWidgets.QPushButton(text)
            if style:
                btn.setProperty(style, True)
            row_layout.addWidget(btn)
            setattr(host, attr_name, btn)
            created[attr_name] = btn
        parent_layout.addLayout(row_layout)
    return created


class JointPage(QtWidgets.QWidget):
    """Quick 页：关节/约束镜像、体积驱动系统、关节显示比例。

    自带控件创建与 create_connection，不依赖外层窗口的 self 属性。
    """
    MAP = MIRROR_MAP

    def __init__(self, parent=None):
        super(JointPage, self).__init__(parent)
        self.dispatcher = CommandDispatcher()
        self._build_ui()
        self.create_connection()

    def _build_ui(self):

        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(6)
        lay.setContentsMargins(0, 0, 0, 0)

        # Quick
        joint_size_layout = QtWidgets.QHBoxLayout()
        joint_size_layout.setContentsMargins(4, 0, 8, 0)
        self.joint_size = _widgest.create_floatSlider("Joint Size:")
        self.joint_size.setValue(0.25)
        self.joint_size.setRange(0.01, 100.0)

        self.joint_spinbox = QtWidgets.QDoubleSpinBox()
        self.joint_spinbox.setRange(0.01, 10.0)
        self.joint_spinbox.setSingleStep(0.01)
        self.joint_spinbox.setDecimals(2)
        self.joint_reset_btn = QtWidgets.QPushButton("reset 1.0")

        joint_size_layout.addWidget(self.joint_size, 1)
        joint_size_layout.addWidget(self.joint_reset_btn)

        sec1 = _widgest.create_section("Quick Actions")
        self._add_action_grids(sec1, [("joint_quick", 3), ("joint_edit", 2), ("joint_skin", 3)])
        # Create
        sec2 = _widgest.create_section("Create / Edit")
        self._add_action_grids(sec2, [("center_create", 3), ("joint_create", 3), ("joint_Make", 3)])
        # Mirror
        sec3 = _widgest.create_section("Mirror Joints/ Constraints")
        sec3.addWidget(self.mirror_joint_lay())
        sec3.addWidget(self.mirror_constraints())
        sec4 = _widgest.create_section("Volume Joint system")
        sec4.addWidget(self.vector_driver_system())
        _widgest.separator(lay, True)
        lay.addLayout(joint_size_layout)
        lay.addWidget(sec1)
        lay.addWidget(sec2)
        lay.addWidget(sec3)
        lay.addWidget(sec4)
        lay.addStretch()

        return lay

    def mirror_joint_lay(self):
        frame = _widgest.create_collapsible_frame(" Mirror Joints")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 2, 4, 2)
        main_layout.setSpacing(6)
        search_replace_layout = QtWidgets.QHBoxLayout()
        self.across_block = _widgest.create_radiogroup(
            "Mirror across:",
            [(" XY ", 1, None), (" YZ ", 2, None), (" XZ ", 3, None),],
            default_id=2
        )

        self.function_block = _widgest.create_radiogroup(
            "Mirror function:",
            [("Behavior      ", 1, None), ("Orientation", 2, None),],
            default_id=1
        )
        (self.search_joint_group,
         search_layout,
         self.mir_jnt_search_filed,
         replace_layout,
         self.mir_jnt_replace_filed) = _create_search_replace_widgets(
            lambda btn_id: self._on_mirror_type_changed(
                btn_id, self.mir_jnt_search_filed, self.mir_jnt_replace_filed))

        self.mir_jnt_apple_btn = QtWidgets.QPushButton(" Apply ")
        self.mir_jnt_apple_btn.setProperty("main", True)
        main_layout.addWidget(self.across_block)
        main_layout.addWidget(self.function_block)
        main_layout.addWidget(self.search_joint_group)
        search_replace_layout.addLayout(search_layout)
        search_replace_layout.addLayout(replace_layout)
        main_layout.addLayout(search_replace_layout)
        main_layout.addWidget(self.mir_jnt_apple_btn)
        main_layout.addStretch()
        frame.addLayout(main_layout)
        return frame
    def mirror_constraints(self):
        frame = _widgest.create_collapsible_frame(" Mirror Constraints")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 2, 4, 2)
        main_layout.setSpacing(2)
        layout = QtWidgets.QVBoxLayout()

        group, _, search_le, _, replace_le = _create_search_replace_widgets(
            lambda btn_id: self._on_mirror_type_changed(btn_id, search_le, replace_le)
        )
        self.search_type_group = group
        self.search_le = search_le
        self.replace_le = replace_le

        search_layout = QtWidgets.QHBoxLayout()
        search_layout.addWidget(self.search_type_group)
        layout.addLayout(search_layout)

        prefix_layout = QtWidgets.QHBoxLayout()
        self.search_label = QtWidgets.QLabel("Search:")
        self.replace_label = QtWidgets.QLabel("Replace:")
        prefix_layout.addWidget(self.search_label)
        prefix_layout.addWidget(self.search_le)
        prefix_layout.addWidget(self.replace_label)
        prefix_layout.addWidget(self.replace_le)

        button_layout, self.mirror_constraint_btn, help_btn = _widgest.create_Qbuttons(" Apply ")
        help_btn.clicked.connect(partial(Help.HelpImage, "", "mirror_constraints"))

        main_layout.addLayout(layout)
        layout.addLayout(prefix_layout)
        layout.addWidget(_widgest.create_text("选择需要创建镜像的约束节点"))
        layout.addLayout(button_layout)
        frame.addLayout(main_layout)
        return frame
    def vector_driver_system(self):
        frame = _widgest.create_collapsible_frame(" Volume/Vector system")
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)
        pos_layout = QtWidgets.QFormLayout()
        self.vol_pos_value = _widgest.create_floatSlider("")
        self.vol_pos_value.setRange(0.1, 100.0)
        self.vol_pos_value.setValue(2.00)
        pos_layout.addRow(u"骨骼偏移距离: ", self.vol_pos_value)
        sec1 = _widgest.create_section("Fingers")
        sec2 = _widgest.create_section("Limbs and trunk")
        finger_lay, self.adv_finger_vol, help_btn1 = _widgest.create_Qbuttons(" Add ")
        self.vector_axis_menu = QtWidgets.QComboBox()
        self.vector_axis_menu.addItems(['x', 'y', 'z', '-x', 'y', 'z'])
        self.vector_axis_menu.setFixedWidth(60)
        self.vector_constrain = QtWidgets.QCheckBox(' constrain Vector system')
        self.vector_vol_joint = QtWidgets.QCheckBox(' add Volume Joint')
        axis_layout = QtWidgets.QFormLayout()
        axis_layout.addRow('Axis:', self.vector_axis_menu)
        axis_layout.addRow('Joint:', self.vector_vol_joint)
        axis_layout.addRow('Constrain:', self.vector_constrain)
        self.vector_constrain.setChecked(True)
        self.vector_vol_joint.setChecked(True)
        self.vector_constrain.setEnabled(False)

        search_replace_layout = QtWidgets.QHBoxLayout()
        (self.search_vector_block,
         search_layout,
         self.mir_vec_search_filed,
         replace_layout,
         self.mir_vec_replace_filed) = _create_search_replace_widgets(
            lambda btn_id: self._on_mirror_type_changed(
                btn_id, self.mir_vec_search_filed, self.mir_vec_replace_filed), zero=True)
        search_replace_layout.addLayout(search_layout)
        search_replace_layout.addLayout(replace_layout)
        button_layout, self.vector_system_btn, help_btn2 = _widgest.create_Qbuttons(" Apply ")

        layout.addLayout(pos_layout)
        layout.addWidget(sec1)
        _widgest.separator(layout, False)
        layout.addWidget(sec2)
        sec1.addWidget(_widgest.create_text(u"添加adv手指的修型骨骼"))
        sec1.addLayout(finger_lay)

        sec2.addWidget(_widgest.create_text(u"选择运动关节，加父对象 创建"))
        sec2.addLayout(axis_layout)
        sec2.addWidget(self.search_vector_block)
        sec2.addLayout(search_replace_layout)
        sec2.addLayout(button_layout)
        frame.addLayout(layout)
        help_btn1.clicked.connect(partial(self.show_help, u"ADV Fingers Volume \n一键添加adv系统手指修型骨骼"))
        help_btn2.clicked.connect(partial(self.show_help, u"Vector Driver \n添加驱动系统 \n勾选add Volume Joint 添加带驱动的修型骨骼\n不勾选Constrain自行将system grp做约束或者parent进父级"))
        return frame
    def _add_action_grids(self, section, specs):
        """批量创建 GridButtons，统一连接到 run_action。
        specs: [(group_id, columns), ...]
        """
        for group_id, columns in specs:
            grid = GridButtons(group_id, columns)
            grid.clicked.connect(self.run_action)
            section.addWidget(grid)
    def load_current_scale(self):
        try:
            current = cmds.jointDisplayScale(q=True)
        except:
            current = 1.0

        self.joint_size.blockSignals(True)
        self.joint_size.setValue(int(current * 100))
        self.joint_size.blockSignals(False)
    def apply_joint_scale(self, value):
        try:
            cmds.jointDisplayScale(value)
        except Exception as e:
            cmds.warning(u"设置关节显示比例失败: {}".format(str(e)))
    def on_joint_slider_changed(self, slider_val):
        # real_val = slider_val / 100.0
        self.apply_joint_scale(slider_val)
    def on_spinbox_joint_changed(self, real_val):
        slider_val = int(round(real_val * 100))
        slider_val = max(1, min(1000, slider_val))
        self.joint_size.blockSignals(True)
        self.joint_size.setValue(slider_val)
        self.joint_size.blockSignals(False)
        self.apply_joint_scale(real_val)
    def reset_joint_to_default(self):
        self.joint_size.setValue(1.0)
    def _on_mirror_type_changed(self, btn_id, search_le, replace_le):
        """镜像类型切换时，同步搜索/替换文本与可用状态。"""
        search_le.setText(self.MAP[btn_id][0][1])
        replace_le.setText(self.MAP[btn_id][1][1])
        enabled = btn_id != 0
        search_le.setEnabled(enabled)
        replace_le.setEnabled(enabled)
    def load_field(self, field, list=False):
        objs = cmds.ls(sl=1)
        if objs is None:
            QtWidgets.QMessageBox.warning(self, u"警告", u"请先选择一个对象")
            return
        if list:
            field.setText(objs)
        else:
            field.setText(objs[0])
    def mirror_build(self):
        from JointEdit.JointEditFun import EditJnt
        EditJnt = EditJnt()
        EditJnt.mirror_joints_build(self.mir_jnt_search_filed.text(), self.mir_jnt_replace_filed.text(),
                                    self.across_block.checkedId(), self.function_block.checkedId())
    def apply_mirror_constraints(self):
        search = self.search_le.text().strip()
        replace = self.replace_le.text().strip()
        if not search or not replace:
            cmds.warning("Search / Replace cannot be empty.")
            return
        replace_type = self.search_type_group.checkedId()
        mapping = {
            search: replace
        }
        datas = {
            "mapping": mapping,
            "replace_type": replace_type
        }
        self.dispatcher.execute("mirror constraints", datas)
    @undo
    def create_vector_driver(self, func=1):
        pos_value = self.vol_pos_value.value()
        if func == 1:
            replace_type = self.search_vector_block.checkedId()
            mapping = {self.mir_vec_search_filed.text().strip(): self.mir_vec_replace_filed.text().strip()}
            self.dispatcher.execute("Vector Driver System", [self.vector_axis_menu.currentText(), self.vector_vol_joint.isChecked(), self.vector_constrain.isChecked(), mapping, replace_type, pos_value])
        else:
            from JointEdit.adv_fingers_volume import add_volume
            add_volume(pos_value)
    def show_help(self, text="", *args):
        QtWidgets.QMessageBox.information(self, "帮助", text)
    def run_action(self, text):
        print("Run:", text)
        if hasattr(self, "status"):
            self.status.setText("Run: {}".format(text))
        if hasattr(self, "dispatcher"):
            self.dispatcher.execute(text)

    def create_connection(self):
        """Quick 页按钮信号。"""
        self.joint_size.valueChange.connect(self.on_joint_slider_changed)
        self.joint_reset_btn.clicked.connect(self.reset_joint_to_default)
        # self.joint_spinbox.valueChanged.connect(self.on_spinbox_joint_changed)
        self.mir_jnt_apple_btn.clicked.connect(self.mirror_build)
        self.mirror_constraint_btn.clicked.connect(self.apply_mirror_constraints)
        self.vector_system_btn.clicked.connect(partial(self.create_vector_driver, 1))
        self.adv_finger_vol.clicked.connect(partial(self.create_vector_driver, 2))

class SkinPage(QtWidgets.QWidget):
    """Skin 页：权重镜像/拷贝/优化/平滑/导入导出、雕刻模式定时器。

    自带控件创建与 create_connection，不依赖外层窗口的 self 属性。
    """
    OPTIMIZE_HINT = OPTIMIZE_HINT_TEXT

    def __init__(self, parent=None):
        super(SkinPage, self).__init__(parent)
        self.dispatcher = CommandDispatcher()
        self._sculpt_active = None
        self.no_stand_joint = []
        self._build_ui()
        self.create_connection()
        # 注册到语言开关：切换中英时刷新雕刻按钮文字
        button_lang.register(self)

    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(2)
        lay.setContentsMargins(0, 0, 0, 0)

        frame5 = self.ex_im_skin_wigets_lay()
        frame2 = self.mirror_skin_lay()
        frame1 = self.copy_skin_lay()
        frame3 = self.optimize_skin_lay()
        frame6 = self.smooth_skin_lay()
        frame4 = self.skin_inverse_lay()

        sec1 = _widgest.create_section("Skin Option")
        # 雕刻权重
        sculpt_row = QtWidgets.QHBoxLayout()
        self.sculpt_weight_btn = _i18n_button(
            "sculpt_weight", SCULPT_BTN_IDLE, self.toggle_sculpt_weight)
        sculpt_row.addWidget(self.sculpt_weight_btn, 1)
        sec1.addLayout(sculpt_row)
        _widgest.separator(sec1, True)
        for frame in (frame1, frame2, frame3, frame6, frame5, frame4):
            sec1.addWidget(frame)
            sec1.main_layout.setAlignment(frame, QtCore.Qt.AlignTop)
        lay.addWidget(sec1)
        lay.addStretch()
        return lay

    def mirror_skin_lay(self):
        frame = _widgest.create_collapsible_frame(" Mirror Skin")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 2, 4, 2)
        main_layout.setSpacing(4)
        left_layout, self.skin_left_filed = _QLineEdit_row("Left side:", "L_/_L/l_")
        right_layout, self.skin_right_filed = _QLineEdit_row("Right side:", "R_/_R/r_")
        middle_layout, self.skin_middle_filed = _QLineEdit_row("Mid side:", "M_/_M/m_")

        other_layout = QtWidgets.QHBoxLayout()
        self.skin_label_hint = _widgest.create_text(u"     如有报错提示,可选择报错提示的关节 >>> ")
        self.skin_other_select_btn = QtWidgets.QPushButton(" select ")
        self.skin_other_select_btn.setProperty("danger", True)

        other_layout.addWidget(self.skin_label_hint, 4)
        other_layout.addWidget(self.skin_other_select_btn)
        self.skin_other_select_btn.setEnabled(False)

        other_middle_layout, self.skin_other_middle_filed, self.skin_other_middle_btn = _widgest.create_QLineEdit_row("  Other Mid:")
        self.skin_other_middle_filed.setEnabled(False)
        self.skin_other_middle_btn.setEnabled(False)
        self.skin_other_middle_filed.setPlaceholderText("Unavailable")

        self.skin_direction_block = _widgest.create_radiogroup(
            "Mirror direction:",
            [("-x to x    ", 0, None), ("x to -x    ", 1, None)], default_id=2)
        btn_layout, self.sk_mirror_btn, mir_help_btn = _widgest.create_Qbuttons(" Mirror ")
        mir_help_btn.clicked.connect(lambda: Help.HelpImage("", "special_mirror_tool"))
        main_layout.addWidget(_widgest.create_text(u"设置查询关节的左中右"))
        main_layout.addLayout(left_layout)
        main_layout.addLayout(right_layout)
        main_layout.addLayout(middle_layout)
        main_layout.addLayout(other_layout)
        main_layout.addLayout(other_middle_layout)
        main_layout.addWidget(self.skin_direction_block)
        _widgest.separator(main_layout, True)
        main_layout.addLayout(btn_layout)
        frame.addLayout(main_layout)
        return frame
    def copy_skin_lay(self):
        frame = _widgest.create_collapsible_frame(" Copy Skin Weight Options")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 2, 4, 2)
        main_layout.setSpacing(4)

        layout, self.sk_source_filed, self.sk_source_btn = _widgest.create_QLineEdit_row("Source:")

        self.sk_copy_block = _widgest.create_radiogroup(
            "Type:",
            [
                ("Closest joint", 1, None),
                ("One by one", 2, None),
                ("Label", 3, None)
            ],
            default_id=2
        )

        btn_layout, self.sk_copy_btn, sk_copy_help_btn = _widgest.create_Qbuttons(" Copy ")
        sk_copy_help_btn.clicked.connect(lambda: Help.HelpImage("", "special_copy_tool"))
        main_layout.addWidget(
            _widgest.create_text(u"载入拷贝源Source, 选择copy方式, 选择需要拷贝的对象或点\n>>>如需要大量组需要拷贝，前往Copy模块里的copy skinWeight"))

        main_layout.addLayout(layout)
        main_layout.addWidget(self.sk_copy_block)
        _widgest.separator(main_layout, True)

        main_layout.addLayout(btn_layout)
        frame.addLayout(main_layout)
        return frame
    def optimize_skin_lay(self):
        frame = _widgest.create_collapsible_frame(u" Optimize Skin Weight Options 自动优化权重")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 0, 4, 0)
        main_layout.setSpacing(4)
        group = QtWidgets.QGroupBox(u"自动优化/拆分权重类型:")
        layout = QtWidgets.QVBoxLayout(group)
        self.sk_optimize_block = _widgest.create_radiogroup(
            title="",
            items=[
                ("Ribbon", 1, u"飘带自动计算权重（ik类型）"),
                ("Split ", 2, u"拆分关节权重"),
                ("DeltaMush", 3, u"DeltaMush/Tension变形器优化权重"),
                ("Divisions", 4, u"自动细分优化拷贝权重")
            ], default_id=1
        )
        self.sk_optimize_hint = _widgest.create_text(self.OPTIMIZE_HINT[1])
        self.sk_optimize_block.idClicked.connect(self._on_copy_type_toggled)
        btn_layout, self.sk_optimize_btn, sk_optimize_help_btn = _widgest.create_Qbuttons(" Apply ")
        sk_optimize_help_btn.clicked.connect(partial(self.show_optimize_skinImage))
        group2 = QtWidgets.QGroupBox(u"Curve计算权重(Maya 2022 and above):")
        layout2 = QtWidgets.QVBoxLayout(group2)
        self.sk_mesh_block = _widgest.create_radiogroup(
            title="Mesh type:",
            items=[("Linear(条\柱状)", 1, u"可（勾选自选顺序）计算手臂；如果手臂不是直的，可以分为为上下两部分计算"), ("Circular(环形，闭合) ", 2)],
            default_id=1)
        self.sk_curve_type_block = _widgest.create_radiogroup(
            title="Degree:",
            items=[("1", 1, u"1线性"), ("2", 2), ("3", 3, u"3立方")],
            default_id=3)
        self.cus_cbx = _widgest.add_checkbox(u'自选顺序(按序选择权重关节 + skin mesh)')
        btn_layout2, self.sk_curve_convert_btn, sk_convert_help_btn = _widgest.create_Qbuttons(" Apply ")
        sk_convert_help_btn.clicked.connect(partial(Help.HelpImage,"", "optimize_skin_tool"))

        layout.addWidget(self.sk_optimize_hint)
        layout.addWidget(self.sk_optimize_block)
        _widgest.separator(layout, True)
        layout.addLayout(btn_layout)
        main_layout.addWidget(group)
        layout2.addWidget(_widgest.create_text(u"参与权重的关节必须是有序选择参与蒙皮"))
        layout2.addWidget(self.sk_mesh_block)
        layout2.addWidget(self.sk_curve_type_block)
        layout2.addWidget(self.cus_cbx)
        _widgest.separator(layout2, True)
        layout2.addLayout(btn_layout2)
        main_layout.addWidget(group2)
        frame.addLayout(main_layout)
        return frame
    def smooth_skin_lay(self):
        frame = _widgest.create_collapsible_frame(u" Smooth Skin Weight 平滑权重")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(2, 0, 2, 0)
        main_layout.setSpacing(2)
        group = QtWidgets.QGroupBox(u"平滑权重:")
        layout = QtWidgets.QVBoxLayout(group)
        fre_layout = QtWidgets.QGridLayout()
        fre_layout.setHorizontalSpacing(4)
        fre_layout.setVerticalSpacing(6)
        self.sm_frequency = QtWidgets.QSpinBox()
        self.sm_frequency.setMinimum(1)
        self.sm_frequency.setValue(6)
        self.sm_frequency.setFixedWidth(30)
        self.sm_value = _widgest.create_floatSlider("")
        self.sm_value.setRange(0.01, 1.0)
        self.sm_value.setValue(0.25)
        fre_layout.addWidget(_widgest.create_text(u"Frequency 次数: "), 0, 0)
        fre_layout.addWidget(self.sm_frequency, 0, 1)
        fre_layout.addWidget(_widgest.create_text(u"Value 值: "), 0, 2)
        fre_layout.addWidget(self.sm_value, 0, 3)
        fre_layout.setColumnStretch(4, 1)
        self.sm_cbx = _widgest.add_checkbox(u'Limit the current range 限制当前范围')
        btn_layout, self.sm_btn, sm_help_btn = _widgest.create_Qbuttons(" Apply ")
        sm_help_btn.clicked.connect(partial(Help.HelpImage,"", "smooth_skinWeight"))
        layout.addWidget(_widgest.create_text(u"可以选择对象或对象顶点"))
        layout.addLayout(fre_layout)
        layout.addWidget(self.sm_cbx)
        layout.addLayout(btn_layout)
        main_layout.addWidget(group)
        frame.addLayout(main_layout)
        return frame
    def skin_inverse_lay(self):
        frame = _widgest.create_collapsible_frame(" Skin Inverse")
        group = QtWidgets.QGroupBox(u"Skin Inverse:")
        main_layout = QtWidgets.QVBoxLayout(group)
        main_layout.setContentsMargins(4, 0, 4, 0)
        main_layout.setSpacing(4)
        skinInverse_lay = SkinInvertMatrixDialog()
        main_layout.addWidget(skinInverse_lay.init_ui())
        frame.addWidget(group)
        return frame
    def ex_im_skin_wigets_lay(self):
        try:
            import numpy
            _num = True
        except:
            _num = False

        frame = _widgest.create_collapsible_frame(" Api Export/Import skinWeight 权重导入导出")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 0, 4, 0)
        main_layout.setSpacing(4)
        # 由 button_config.xml 生成，可随 Options 一键切中/英；
        # self.xxx_btn 仍指向同一个按钮，create_connection() 的连接方式不变。
        group1 = QtWidgets.QGroupBox(u"mesh/surface/curve/ffd:")
        layout1 = QtWidgets.QVBoxLayout(group1)
        json_grid = GridButtons("skin_io_json", 2)
        layout1.addWidget(json_grid)
        self.exp_btn = json_grid.buttons["Export"]
        self.imp_btn = json_grid.buttons["Import"]
        self.batch_exp_btn = json_grid.buttons["Batch Export"]
        self.batch_imp_btn = json_grid.buttons["Batch Import"]

        group2 = QtWidgets.QGroupBox(u"mesh (numpy版):")
        layout2 = QtWidgets.QVBoxLayout(group2)
        self.numpy_widget = QtWidgets.QWidget()
        numpy_layout = QtWidgets.QVBoxLayout(self.numpy_widget)
        numpy_grid = GridButtons("skin_io_numpy", 2)
        numpy_layout.addWidget(numpy_grid)
        self.numpy_exp_btn = numpy_grid.buttons["np Export"]
        self.numpy_imp_btn = numpy_grid.buttons["np Import"]
        self.numpy_batch_exp_btn = numpy_grid.buttons["np Batch Export"]
        self.numpy_batch_imp_btn = numpy_grid.buttons["np Batch Import"]
        layout2.addWidget(self.numpy_widget)

        main_layout.addWidget(group1)
        main_layout.addWidget(group2)
        frame.addLayout(main_layout)
        self.numpy_widget.setVisible(_num)
        return frame
    @staticmethod
    def _sculpt_core():
        try:
            import JointEdit.sculpt_weight_core as sculpt_weight_core
        except ImportError as exc:
            mayaPrint.warning(u"[雕刻权重] 找不到 sculpt_weight_core.py: %s" % ( exc))
            return None
        return sculpt_weight_core
    def _sculpt_text(self, active):
        """雕刻按钮按状态 + 当前语言取显示文字。"""
        return _i18n_text(SCULPT_BTN_ACTIVE if active else SCULPT_BTN_IDLE)
    def _set_sculpt_btn_state(self, active):
        active = bool(active)
        if active == self._sculpt_active:
            return
        self._sculpt_active = active
        self.sculpt_weight_btn.setText(self._sculpt_text(active))
        self.sculpt_weight_btn.setStyleSheet(
            u"QPushButton{background-color:#C0392B; color:#FFFFFF;"
            u" font-weight:bold; border:1px solid #D8503F;}" if active else u"")
    def refresh_language(self):
        """由 button_lang 通知调用：只刷新文字，保留当前雕刻开启/结束状态。"""
        try:
            self.sculpt_weight_btn.setText(self._sculpt_text(bool(self._sculpt_active)))
        except Exception:
            pass
    def _sync_sculpt_btn(self):
        core = sys.modules.get("sculpt_weight_core")
        if core is not None:
            self._set_sculpt_btn_state(core.is_active())
    def toggle_sculpt_weight(self):
        core = self._sculpt_core()
        if core is None:
            return
        ok, active, msg = core.toggle()
        if not ok:
            mayaPrint.warning(msg)
        else:
            mayaPrint.log(u"[雕刻权重] " + msg)
        self._set_sculpt_btn_state(active)
    def _on_copy_type_toggled(self, btn_id):
        self.sk_optimize_hint.setText(self.OPTIMIZE_HINT[btn_id])
    def _select_no_stand_joint(self):
        if self.no_stand_joint:
            self.no_stand_joint = list(filter(None, self.no_stand_joint))
            cmds.select(self.no_stand_joint, r=1)
    def mirror_skin_build(self):
        chunk_opened = False
        try:
            cmds.undoInfo(openChunk=True)
            chunk_opened = True
            side_file = os.path.join(base_dir, "scripts", "mel", "pyFindOtherSide.mel")
            mirror_file = os.path.join(base_dir, "scripts", "mel", "pyPoseMirrorSkin.mel")
            mel.eval('source ' + json.dumps(side_file))
            mel.eval('source ' + json.dumps(mirror_file))

            left_prex = self.skin_left_filed.text()
            right_prex = self.skin_right_filed.text()
            mid_prex = self.skin_middle_filed.text()
            no_mirror = self.skin_other_middle_filed.text()
            left_to_right = self.skin_direction_block.checkedId()

            objects = cmds.ls(sl=True)

            if not objects:
                mayaPrint.warning("Nothing selected.")
                return

            mel_cmd = 'pyPoseMirrorSkin({}, {}, {}, {}, {});'.format(json.dumps(left_prex), json.dumps(right_prex), json.dumps(mid_prex), json.dumps(no_mirror), left_to_right)
            failed_objects = []

            for obj in objects:
                try:
                    cmds.select(obj, r=True)
                    result = mel.eval(mel_cmd)

                    if result == "PoseMirrorSkin completed successfully.":
                        mayaPrint.log("{} : {}".format(obj, result))
                    elif result == "Error retrieving string, please check!!!":
                        mayaPrint.error("{} : {}".format(obj, result))
                        failed_objects.append(obj)
                    elif result == "No skinCluster found on selected object.":
                        mayaPrint.error("{} : {}".format(obj, result))
                        failed_objects.append(obj)
                    else:
                        result_list = result.split('\n')
                        self.no_stand_joint = result_list
                        self.skin_other_select_btn.setEnabled(True)
                        self.skin_other_middle_filed.setEnabled(True)
                        self.skin_other_middle_btn.setEnabled(False)
                        print("# Error: ----------------------------------------------------------------")
                        for msg in result_list:
                            mayaPrint.warning(msg)
                        print("# Error: ----------------------------------------------------------------")
                        mayaPrint.error("Non-standard joints detected on {}.".format(obj))
                        failed_objects.append(obj)

                except Exception as e:
                    mayaPrint.error("{} : {}".format(obj, e))
                    failed_objects.append(obj)

        finally:
            if cmds.objExists("PoseMirrorSkin_Temp_grp"):
                cmds.delete("PoseMirrorSkin_Temp_grp")
            if chunk_opened:
                cmds.undoInfo(closeChunk=True)
        if failed_objects:
            mayaPrint.warning("Mirror completed with errors:\n{}".format("\n".join(failed_objects)))
    def execute_optimize_weight(self):
        map = {1: "IK Weight", 2: "Split Weight", 3: "DeltaMush Weight", 4: "Divisions Weight"}
        if hasattr(self, "dispatcher"):
            self.dispatcher.execute(map[self.sk_optimize_block.checkedId()])
    def curve_split_weight(self):
        if hasattr(self, "dispatcher"):
            self.dispatcher.execute("Curve Split",
                                    [self.sk_mesh_block.checkedId(), self.sk_curve_type_block.checkedId(), self.cus_cbx.isChecked()])
    def run_batch_copy_skin(self):
        from JointEdit.JointEditFun import EditJnt
        EditJnt = EditJnt()
        source_field = self.sk_source_filed.text()
        type = self.sk_copy_block.checkedId()
        new_sc = False
        if source_field:
            if not cmds.objExists(source_field):
                mayaPrint.error(u"请载入源权重对象不存在!")
            source = True
        else:
            source_field = ""
            source = False

        if type == 1:
            EditJnt.create_copySkinWeight(new_sc, True, False, False, source, source_field)
        elif type == 2:
            EditJnt.create_copySkinWeight(new_sc, False, True, False, source, source_field)
        elif type == 3:
            EditJnt.create_copySkinWeight(new_sc, False, False, True, source, source_field)
        else:
            EditJnt.create_copySkinWeight(new_sc, False, False, True, source, source_field)
    def smooth_skin(self):
        from JointEdit.smoothWeight import smooth_weight
        objs = cmds.ls(sl=True)
        if objs:
            smooth_weight(objs, self.sm_frequency.value(), self.sm_value.value(), self.sm_cbx.isChecked())
    def show_optimize_skinImage(self):
        id = self.sk_optimize_block.checkedId()
        if id == 1:
            Help.HelpImage("", "auto_ik_skin")
        elif id == 2:
            Help.HelpImage("", "split_ik_skin")
        elif id == 3:
            Help.HelpImage("", "deltaMush_smooth_skin")
        else:
            Help.HelpImage("", "divisions_smooth_skin")

    def create_connection(self):
        """Skin 页按钮信号与雕刻状态同步定时器。"""
        self.sk_mirror_btn.clicked.connect(self.mirror_skin_build)
        self.skin_other_select_btn.clicked.connect(self._select_no_stand_joint)
        self.exp_btn.clicked.connect(exp_inp_skinClusterIO.devSave_json)
        self.imp_btn.clicked.connect(exp_inp_skinClusterIO.devLoad_json)
        self.batch_exp_btn.clicked.connect(exp_inp_skinClusterIO.batch_save_json)
        self.batch_imp_btn.clicked.connect(exp_inp_skinClusterIO.batch_load_json)
        self.numpy_exp_btn.clicked.connect(exp_inp_skinClusterIO.devSave)
        self.numpy_imp_btn.clicked.connect(exp_inp_skinClusterIO.devLoad)
        self.numpy_batch_exp_btn.clicked.connect(exp_inp_skinClusterIO.batch_save)
        self.numpy_batch_imp_btn.clicked.connect(exp_inp_skinClusterIO.batch_load)
        self.sk_optimize_btn.clicked.connect(self.execute_optimize_weight)
        self.sk_curve_convert_btn.clicked.connect(self.curve_split_weight)
        self.sk_copy_btn.clicked.connect(self.run_batch_copy_skin)
        self.sk_source_btn.clicked.connect(partial(SelectionLoader.load_lineedit, self, self.sk_source_filed, "mesh"))
        self.skin_other_middle_btn.clicked.connect(partial(SelectionLoader.load_lineedit, self, self.skin_other_middle_filed, "joint"))
        self.sm_btn.clicked.connect(self.smooth_skin)
        # 场景里手动删掉雕刻组时，按钮也能自动复原
        self._sculpt_timer = QtCore.QTimer(self)
        self._sculpt_timer.timeout.connect(self._sync_sculpt_btn)
        self._sculpt_timer.start(1500)

class RiggingPage(QtWidgets.QWidget):
    """Rigging 页：内嵌 IKFKWidget，本身无独立信号连接。"""

    def __init__(self, parent=None):
        super(RiggingPage, self).__init__(parent)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(2)
        lay.setContentsMargins(0, 0, 0, 0)
        ikfk = IKFKWidget(parent=self)
        lay.addWidget(ikfk.init_ui(False))
        lay.addStretch()

class PYJointEditLayout(PyouPersistentWindow):

    MAP = MIRROR_MAP
    OPTIMIZE_HINT = OPTIMIZE_HINT_TEXT

    def __init__(self, parent=None):
        super(PYJointEditLayout, self).__init__("PYJointEditLayout", "PYJointEditDialog", parent)

        self.setWindowTitle("Joint Mod Dialog")
        self.resize(360, 800)
        self.init_ui(True)

    def init_ui(self, copyright=False):
        self.dispatcher = CommandDispatcher()
        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(2, 2, 2, 2)
        main.setSpacing(4)
        main.addWidget(_widgest.create_title("Rigging Dialog", 15, None))

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setContentsMargins(0, 0, 0, 0)

        cld_widget = QtWidgets.QWidget()
        scroll_layout = QtWidgets.QVBoxLayout(cld_widget)
        scroll_layout.setContentsMargins(6, 0, 6, 0)
        scroll_layout.setSpacing(4)

        scroll.setWidget(cld_widget)
        main.addWidget(scroll)
        scroll_layout.addWidget(_widgest.create_text(u"You can see how to use it on the button\n阁下可以在按钮上停留片刻看如何使用"))
        scroll_layout.addWidget(self.build_tabs())
        scroll_layout.addStretch()

        if copyright:
            _widgest.create_copyrightText(main, "2026")

        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setFocus()
        self.create_connection()
        return main

    def build_tabs(self):
        frame = QtWidgets.QFrame()
        frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        frame.setFrameShape(QtWidgets.QFrame.NoFrame)
        layout = QtWidgets.QVBoxLayout(frame)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)
        self.rigging_tab_block = _widgest.create_radiogroup(
            "Module:",
            [(" Quick ", 1, None), (" Skin ", 2, None), (" Rigging ", 3, None), (" All ", 4, None),
            ], default_id=1 )
        layout.addWidget(self.rigging_tab_block)
        layout.addWidget(self.build_joint_tab())
        layout.addWidget(self.build_skin_tab())
        layout.addWidget(self.build_rig_tab())
        return frame

    def build_joint_tab(self):
        self.py_joint_page = JointPage()
        return self.py_joint_page

    def build_skin_tab(self):
        self.py_skin_page = SkinPage()
        self.py_skin_page.setVisible(False)
        return self.py_skin_page

    def build_rig_tab(self):
        self.py_rigging_page = RiggingPage()
        self.py_rigging_page.setVisible(False)
        return self.py_rigging_page

    def create_connection(self):
        self.rigging_tab_block.idClicked.connect(self._on_rigging_tab_block_toggled)

    def _on_rigging_tab_block_toggled(self, btn_id):
        pages = ((1, self.py_joint_page), (2, self.py_skin_page), (3, self.py_rigging_page))
        visible_ids = (btn_id,) if btn_id in (1, 2, 3) else (1, 2, 3)
        for page_id, page in pages:
            if page_id in visible_ids:
                page.show()
            else:
                page.hide()

def main():
    global py_joint_mod_dialog
    try:
        py_joint_mod_dialog.close()  # pylint: disable=E0601
        py_joint_mod_dialog.deleteLater()
    except:
        pass

    py_joint_mod_dialog = PYJointEditLayout()
    py_joint_mod_dialog.show()


if __name__ == '__main__':
    main()
