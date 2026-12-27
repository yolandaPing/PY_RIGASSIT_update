# -*- coding: utf-8 -*-

# .FileName:general_mod.py
# .@Author : Yolanda Ping (You P)
# .@Email : yolandaping1224@gmail.com
# .Date....: 2026/4/15 21:59
# .Finish time:
from functools import partial
import os
import sys
from py_rigAssit import QtWidgets, QtCore, QtGui, Widgets
from py_rigAssit.dialogs import base_dir, Help, decorator, mayaPrint
from ui_framework.widgets.button import GridButtons
from GeneralTools import split_blendshape_target as split_blendshape_target
from py_rigAssit.dialogs.rename_dialog import PYRenameQWidget
from py_rigAssit.dialogs.convert_drivenkeys_ui import PYConvertQtWidgets
from py_rigAssit.common.command_dispatcher import CommandDispatcher
# import py_rigAssit.common.commands,img_commands
import maya.cmds as cmds, maya.mel as mel

py_widgets = Widgets()


class PYQDoubleSpinBox(QtWidgets.QDoubleSpinBox):
    def __init__(self, value_=0.0, min_=-999999, max_=999999, decimals=2):
        super(PYQDoubleSpinBox, self).__init__()
        self.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        self.setRange(min_, max_)
        self.setDecimals(decimals)
        self.setValue(value_)


class PYBoxLimitInformation(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super(PYBoxLimitInformation, self).__init__(parent)

        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.main_layout.setContentsMargins(2, 2, 2, 2)
        self.main_layout.setSpacing(2)

        self.ctrl_map = {}

        self._build()

    def _build(self):
        self._build_group("Translate", "t", -1, 1)
        self._build_group("Rotate", "r", -45, 45)
        self._build_group("Scale", "s", -1, 1)

    def _build_group(self, title, prefix, dmin, dmax):
        grp = QtWidgets.QGroupBox(title)
        self.main_layout.addWidget(grp)

        vbox = QtWidgets.QVBoxLayout(grp)
        vbox.setContentsMargins(2, 2, 2, 2)

        form = QtWidgets.QFormLayout()
        vbox.addLayout(form)

        for axis in "xyz":
            self._create_row(form, axis, prefix + axis, dmin, dmax)

    def _create_row(self, form, label, attr, dmin, dmax):

        min_spin = PYQDoubleSpinBox(dmin)
        max_spin = PYQDoubleSpinBox(dmax)

        min_chk = QtWidgets.QCheckBox()
        max_chk = QtWidgets.QCheckBox()

        min_spin.setEnabled(False)
        max_spin.setEnabled(False)

        min_chk.stateChanged.connect(min_spin.setEnabled)
        max_chk.stateChanged.connect(max_spin.setEnabled)

        btn = QtWidgets.QPushButton("apply")
        btn.clicked.connect(partial(self.apply, attr))

        row = QtWidgets.QHBoxLayout()
        row.addWidget(min_chk, 6)
        row.addWidget(min_spin, 30)
        row.addWidget(max_spin, 30)
        row.addWidget(max_chk, 6)
        row.addWidget(QtWidgets.QLabel(""), 4)
        row.addWidget(btn, 20)

        form.addRow(label, row)

        self.ctrl_map[attr] = {
            "min": min_spin,
            "max": max_spin,
            "min_chk": min_chk,
            "max_chk": max_chk
        }

    def limitInformation(self, objects, attr, data, enable_flags):
        if not objects:
            return

        for obj in objects:
            try:
                cmds.transformLimits(
                    obj,
                    **{
                        attr: data,
                        "e{}".format(attr): enable_flags
                    }
                )
            except Exception as e:
                mayaPrint.warning("{} failed: {}".format(obj, e))

    def apply(self, attr):
        if attr not in self.ctrl_map:
            return

        ui = self.ctrl_map[attr]

        data = [ui["min"].value(), ui["max"].value()]
        enable = [ui["min_chk"].isChecked(), ui["max_chk"].isChecked()]

        self.limitInformation(cmds.ls(sl=True), attr, data, enable)


class PYGeneralLayout(QtWidgets.QDialog):

    def __init__(self, parent=None):
        super(PYGeneralLayout, self).__init__(parent)
        self.setWindowTitle("General_mod")
        self.resize(420, 720)
        self.dispatcher = CommandDispatcher()
        self.init_ui()

    def _add_action_grids(self, section, specs):
        """批量创建 GridButtons，统一连接到 run_action。
        specs: [(group_id, columns), ...]
        """
        for group_id, columns in specs:
            grid = GridButtons(group_id, columns)
            grid.clicked.connect(self.run_action)
            section.addWidget(grid)

    @staticmethod
    def _add_action_row(layout, specs, help_btn=None):
        """按行创建动作按钮。specs: [(文本, 槽函数, 拉伸因子, 样式), ...]"""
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

    def _embedded_frame(self, title, widget, margins=(0, 0, 0, 0)):
        """把已构建好的子控件包进一个可折叠面板。"""
        frame = py_widgets.create_collapsible_frame(title)
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(*margins)
        layout.addWidget(widget)
        frame.addLayout(layout)
        return frame

    def init_ui(self):
        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(4, 2, 4, 2)
        main.addWidget(py_widgets.create_title("General Dialog", 15, 30))
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        container = QtWidgets.QWidget()
        scroll_layout = QtWidgets.QVBoxLayout(container)
        scroll_layout.setContentsMargins(6, 0, 6, 0)
        scroll.setWidget(container)
        main.addWidget(scroll)
        scroll_layout.addWidget(py_widgets.create_text(u"You can see how to use it on the button\n阁下可以在按钮上停留片刻看如何使用"))
        scroll_layout.addWidget(self.build_tabs())
        scroll_layout.addStretch()
        self.create_connection()

        return main

    def build_tabs(self):
        frame = QtWidgets.QFrame()
        layout = QtWidgets.QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tab_block = py_widgets.create_radiogroup(
            "",
            [(" General ", 1, None), (" Mesh ", 2, None), (" All Module", 3, None)],
            default_id=1
        )
        layout.addWidget(self.tab_block)
        layout.addWidget(self.build_attribute_tab())
        layout.addWidget(self.build_mesh_tab())

        self.tab_block.idClicked.connect(self._on_general_tab_block_toggled)

        return frame

    def build_attribute_tab(self):
        self.attribute_page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(self.attribute_page)
        lay.setSpacing(2)
        lay.setContentsMargins(0, 0, 4, 0)
        sec0 = py_widgets.create_section("Quick")
        self._add_action_grids(sec0, [("global_vis", 3), ("node_edit", 3)])

        sec2 = py_widgets.create_section("Attribute Edit")
        self._add_action_grids(sec2, [("attribute_edit", 3)])
        sec3 = py_widgets.create_section("Data Import/Export")
        sec4 = py_widgets.create_section("Box")
        self._add_action_grids(sec3, [("data_edit", 3)])
        set_frame = py_widgets.create_collapsible_frame(u"Attribute Display/RotateOrder")
        layout = QtWidgets.QHBoxLayout()
        sec_vlock = py_widgets.create_section("Display and Lock:")
        sec_lh_vis = py_widgets.create_section(" ")
        vlovk_layout = QtWidgets.QVBoxLayout()
        vlovk_layout.setSpacing(8)
        t_layout, self.trans_vis_cb, self.trans_lock_cb = self.create_checkbox_group("T: ", True, False)
        r_layout, self.rotate_vis_cb, self.rotate_lock_cb = self.create_checkbox_group("R: ", True, False)
        s_layout, self.scale_vis_cb, self.scale_lock_cb = self.create_checkbox_group("S: ", True, False)
        v_layout, self.vis_vis_cb, self.vis_lock_cb = self.create_checkbox_group("V: ", True, False)

        btn_layout, self.vlock_apply_btn, vlock_help_btn = py_widgets.create_Qbuttons("Apply")
        vlock_help_btn.clicked.connect(self.show_vlock_help)
        vlovk_layout.addLayout(t_layout)
        vlovk_layout.addLayout(r_layout)
        vlovk_layout.addLayout(s_layout)
        vlovk_layout.addLayout(v_layout)
        vlovk_layout.addLayout(btn_layout)
        sec_vlock.addLayout(vlovk_layout)

        layout_r = QtWidgets.QHBoxLayout(self)
        ord_layout = QtWidgets.QHBoxLayout(self)
        lh_vis_layout, self.lh_vis_apply_btn, lh_vis_help_btn = py_widgets.create_Qbuttons("Lock/Hide Vis")
        self.lh_vis_apply_btn.setToolTip(u"锁定并隐藏场景里所有曲线的visibility")
        self.lh_vis_apply_btn.clicked.connect(lambda: self.dispatcher.execute("Lock/Hide Ctrls Vis"))
        lh_vis_help_btn.clicked.connect(self.show_vis_help)
        self.combo = QtWidgets.QComboBox()
        self.rotate_orders_list = ["xyz", "yzx", "zxy", "xzy", "yxz", "zyx"]
        self.combo.addItems(self.rotate_orders_list)
        self.combo.setMinimumWidth(50)
        self.combo.currentIndexChanged.connect(self.set_rotate_order)

        add_attribute_frame = self.add_attribute_lay()
        edit_attribute_frame = self.edit_attribute_lay()
        rename_container_frame = self.rename_container_lay()
        animCurve_convert_frame = self.animCurve_convert_lay()

        ord_layout.addWidget(QtWidgets.QLabel("RotateOrder:"))
        ord_layout.addWidget(self.combo)
        layout_r.addLayout(lh_vis_layout)
        layout_r.addLayout(ord_layout)
        layout.addWidget(sec_vlock)
        set_frame.addLayout(layout)
        sec2.addLayout(layout_r)
        sec2.addWidget(set_frame)
        sec2.addWidget(edit_attribute_frame)
        sec2.addWidget(add_attribute_frame)
        sec4.addWidget(rename_container_frame)
        sec4.addWidget(animCurve_convert_frame)

        lay.addWidget(sec0)
        lay.addWidget(sec3)
        lay.addWidget(sec2)
        lay.addWidget(sec4)
        lay.addStretch()
        return self.attribute_page

    def rename_container_lay(self):
        return self._embedded_frame(
            u"rename 重命名工具", PYRenameQWidget(parent=self).init_ui())

    def animCurve_convert_lay(self):
        return self._embedded_frame(
            u"animCurve convert", PYConvertQtWidgets(parent=self).init_ui())

    def edit_attribute_lay(self):
        self.limit_ui = PYBoxLimitInformation()
        return self._embedded_frame(u"LimitInformation 属性限制", self.limit_ui)

    def add_attribute_lay(self):
        frame = py_widgets.create_collapsible_frame(u"Add Attribute 添加属性")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 0, 4, 0)
        cbx_layout = QtWidgets.QVBoxLayout()
        self._attr_value_page = QtWidgets.QWidget()
        value_layout = QtWidgets.QHBoxLayout(self._attr_value_page)
        separator_layout, self.add_separator_name, self.add_separator_btn = py_widgets.create_QLineEdit_row(
            " ________________: ")
        self.add_separator_btn.setText("  Add  ")
        self.attr_type_block = py_widgets.create_radiogroup(
            title="Type:",
            items=[
                ("Enum", 1, None),
                ("Float ", 2, None),
                ("Int", 3, None),
                ("Bool", 4, None),
                ("String", 5, None)
            ],
            default_id=1
        )
        self.value_cbx = py_widgets.add_checkbox('Min/Max/Default value:')
        self.min_value_field = QtWidgets.QSpinBox()
        self.max_value_field = QtWidgets.QSpinBox()
        self.default_value_field = QtWidgets.QSpinBox()
        for f in (self.min_value_field, self.max_value_field, self.default_value_field):
            f.setRange(-500, 500)
        self.proxy_cbx = py_widgets.add_checkbox('Is Proxy ?(代理属性不可单独使用)')
        self.add_attr_hit = py_widgets.create_text(
            u"Enum first is the attribute name, then the internal object name\nEnum: 第一个名称是属性名，然后开个后全部是内部对象名")
        name_layout, self.add_attr_name_field = py_widgets.create_QLineEdit_grp("Attribute Name:")
        btn_layout, self.add_attr_apply_btn, add_attr_help_btn = py_widgets.create_Qbuttons(" Apply ")

        self.attr_type_block.idClicked.connect(self._attr_block_toggled)
        add_attr_help_btn.clicked.connect(lambda: self.dispatcher.execute("Show Help", 15))

        value_layout.addWidget(self.value_cbx)
        value_layout.addWidget(self.min_value_field)
        value_layout.addWidget(self.max_value_field)
        value_layout.addWidget(self.default_value_field)
        cbx_layout.addWidget(self._attr_value_page)
        cbx_layout.addWidget(self.proxy_cbx)
        main_layout.addWidget(py_widgets.create_text("Add separator"))
        main_layout.addLayout(separator_layout)
        py_widgets.separator(main_layout)
        main_layout.addWidget(py_widgets.create_text(u"Write multiple attributes, separated by spaces\n编写多个属性，用空格分隔"))
        main_layout.addWidget(self.attr_type_block)
        main_layout.addLayout(cbx_layout)
        main_layout.addWidget(self.add_attr_hit)
        py_widgets.separator(main_layout, True)
        main_layout.addLayout(name_layout)
        main_layout.addLayout(btn_layout)
        for field in (self._attr_value_page, self.min_value_field,
                      self.max_value_field, self.default_value_field):
            field.setEnabled(False)
        self.value_cbx.stateChanged.connect(self._on_value_fields)
        frame.addLayout(main_layout)
        return frame

    def build_mesh_tab(self):
        self.page_widget = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(self.page_widget)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(6)

        sec0 = py_widgets.create_section(u"快速编辑")
        # 雕刻权重：点击进入/结束雕刻模式，按钮随状态变红 / 复原
        self._sculpt_active = None
        sculpt_row = QtWidgets.QHBoxLayout()
        self.sculpt_weight_btn = self._add_action_row(
            sculpt_row, [(u"雕刻权重", self.toggle_sculpt_weight, 1, "main")])[0]
        self.sculpt_weight_btn.setToolTip(
            u"选中带 skinCluster 的模型、解锁要雕刻的关节后点击；\n"
            u"修改生成的 sculpt_自动回算权重")
        sec0.addLayout(sculpt_row)
        self._add_action_grids(sec0, [("mesh_edit", 3)])

        sec1 = py_widgets.create_section("Mesh Editor")
        frame = py_widgets.create_collapsible_frame(u"导出模型数据")
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(4)
        layout.addWidget(py_widgets.create_text(u" 将模型以数据形式导出出去 "))
        btn_layout = QtWidgets.QHBoxLayout()
        uv_cbx = py_widgets.add_checkbox('Export UV?')
        mesh_help_btn = py_widgets.help_button()
        self._add_action_row(btn_layout, [
            (u'导出选中的模型',
             lambda: self.dispatcher.execute("Export Mesh Data", uv_cbx.isChecked()), 5, "main"),
            (u'导入数据生成模型',
             lambda: self.dispatcher.execute("Import Mesh Data"), 5, "main"),
        ], mesh_help_btn)
        layout.addWidget(uv_cbx)
        layout.addLayout(btn_layout)
        frame.addLayout(layout)
        sec1.addWidget(frame)
        sec1.addWidget(self.split_target_lay())
        sec1.addWidget(self.cut_mesh_lay())
        lay.addWidget(sec0)
        lay.addWidget(sec1)

        lay.addStretch()
        self.page_widget.setVisible(False)
        return self.page_widget

    def split_target_lay(self):
        frame = py_widgets.create_collapsible_frame(u"拆分 blendShape Target")
        sec0 = py_widgets.create_section("Split blendShape Target")
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.setContentsMargins(4, 0, 4, 0)
        main_layout.setSpacing(4)
        sec0.addLayout(main_layout)
        base_layout, self.base_shape_field, self.assign_base_btn = py_widgets.create_QLineEdit_row("Shape:")
        blend_layout, self.dest_blsp_field, self.assign_dest_btn = py_widgets.create_QLineEdit_row("BlendShape:")
        self.assign_base_btn.clicked.connect(self.assign_base_shape)
        self.assign_dest_btn.clicked.connect(self.assign_dest_blendshape)
        main_layout.addLayout(base_layout)
        main_layout.addLayout(blend_layout)

        layout3, self.split_name_field = py_widgets.create_QLineEdit_grp("Split Name:")
        form_layout = QtWidgets.QFormLayout()
        self.divisions_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.divisions_slider.setMinimum(2)
        self.divisions_slider.setMaximum(20)
        self.divisions_slider.setValue(2)
        self.divisions_slider.valueChanged.connect(self.update_division_label)
        self.division_label = QtWidgets.QLabel("2")
        div_layout = QtWidgets.QHBoxLayout()
        div_layout.addWidget(self.divisions_slider)
        div_layout.addWidget(self.division_label)
        form_layout.addRow("Number Divisions:", div_layout)
        main_layout.addLayout(layout3)
        main_layout.addLayout(form_layout)
        py_widgets.separator(main_layout)

        group = QtWidgets.QGroupBox(u"Add Ctrl:")
        layout = QtWidgets.QVBoxLayout(group)
        ctrl_layout = QtWidgets.QHBoxLayout()
        self.create_ctrl_cb = QtWidgets.QCheckBox("Add Controller ?")
        self.create_ctrl_cb.toggled.connect(self.on_create_ctrl_toggled)
        ctrl_layout.addWidget(self.create_ctrl_cb)

        self.controller_type_group = QtWidgets.QButtonGroup(self)
        self.radio_slider = QtWidgets.QRadioButton("Sliders")
        self.radio_circle = QtWidgets.QRadioButton("Circles")
        self.radio_slider.setChecked(True)
        self.radio_slider.setEnabled(False)
        self.radio_circle.setEnabled(False)
        self.controller_type_group.addButton(self.radio_slider)
        self.controller_type_group.addButton(self.radio_circle)
        ctrl_layout.addWidget(self.radio_slider)
        ctrl_layout.addWidget(self.radio_circle)
        layout.addLayout(ctrl_layout)

        self.pos_dir_cb = QtWidgets.QCheckBox("Positive Direction")
        self.pos_dir_cb.setChecked(True)
        self.pos_dir_cb.setEnabled(False)
        layout.addWidget(self.pos_dir_cb)
        main_layout.addWidget(group)

        btn_layout = QtWidgets.QHBoxLayout()
        help_btn = py_widgets.help_button()
        help_btn.clicked.connect(self.show_split_help)
        self._add_action_row(btn_layout, [
            ("Create Plane", self.create_plane_btn_cmd, 1, "main"),
            ("Make blendshapes", self.make_blsp_btn_cmd, 1, "main"),
        ], help_btn)
        main_layout.addLayout(btn_layout)
        frame.addWidget(sec0)
        return frame

    def cut_mesh_lay(self):
        frame = py_widgets.create_collapsible_frame(u"切割模型")
        sec = py_widgets.create_section("Cut Mesh")
        sec.addWidget(py_widgets.create_text(u"选择需要切割的模型，创建cutPlane;阁下可以自行复制plan数量和调节位置"))
        self._add_action_grids(sec, [("js_cutPlane", 2)])
        frame.addWidget(sec)
        return frame

    def create_checkbox_group(self, label_text, vis_checked=True, lock_checked=False):
        label = QtWidgets.QLabel(label_text)
        label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)  # 右对齐垂直居中
        label.setFixedWidth(80)

        vis_cb = QtWidgets.QCheckBox("vis")
        lock_cb = QtWidgets.QCheckBox("lock")
        vis_cb.setChecked(vis_checked)
        lock_cb.setChecked(lock_checked)

        h_layout = QtWidgets.QHBoxLayout()
        h_layout.addWidget(label)
        h_layout.addWidget(vis_cb)
        h_layout.addWidget(lock_cb)
        h_layout.addStretch()
        return h_layout, vis_cb, lock_cb

    def create_connection(self):
        self.add_separator_btn.clicked.connect(self.create_separator)
        self.add_attr_apply_btn.clicked.connect(self.create_attr)
        self.vlock_apply_btn.clicked.connect(self.apply_attr_vis_lock)
        # 场景里手动删掉雕刻组时，按钮也能自动复原
        self._sculpt_timer = QtCore.QTimer(self)
        self._sculpt_timer.timeout.connect(self._sync_sculpt_btn)
        self._sculpt_timer.start(1500)

    # ------------------------------------------------------------ 雕刻权重
    @staticmethod
    def _sculpt_core():
        u"""延迟加载雕刻核心，核心文件缺失时也不会拖垮整个 General Dialog。"""
        try:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        except NameError:
            return None
        core_dir = os.path.join(root, "other_scripts").replace("\\", "/")
        if core_dir not in sys.path:
            sys.path.insert(0, core_dir)
        try:
            import JointEdit.sculpt_weight_core as sculpt_weight_core
        except ImportError as exc:
            mayaPrint.warning(u"[雕刻权重] 找不到 sculpt_weight_core.py (%s): %s" % (core_dir, exc))
            return None
        return sculpt_weight_core

    def _set_sculpt_btn_state(self, active):
        active = bool(active)
        if active == self._sculpt_active:
            return
        self._sculpt_active = active
        self.sculpt_weight_btn.setText(u"结束雕刻模式" if active else u"雕刻权重")
        self.sculpt_weight_btn.setStyleSheet(
            u"QPushButton{background-color:#C0392B; color:#FFFFFF;"
            u" font-weight:bold; border:1px solid #D8503F;}" if active else u"")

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
        mayaPrint.log(u"[雕刻权重] " + msg)
        self._set_sculpt_btn_state(active)

    def _on_general_tab_block_toggled(self, btn_id):
        pages = ((1, self.attribute_page), (2, self.page_widget))
        visible_ids = (btn_id,) if btn_id in (1, 2) else (1, 2)
        for page_id, page in pages:
            if page_id in visible_ids:
                page.show()
            else:
                page.hide()

    def _on_value_fields(self, enabled):
        for field in (self.min_value_field, self.max_value_field, self.default_value_field):
            field.setEnabled(enabled)

    def _attr_block_toggled(self, btn_id):
        if btn_id == 1:
            self.add_attr_hit.setText(
                u"Enum first is the attribute name, then the internal object name\nEnum: 第一个名称是属性名，然后开个后全部是内部对象名")
        else:
            self.add_attr_hit.setText(u"\n批量写入多个属性,属性名称用空格分开")
            # self.add_attr_hit.setVisible(False)
        if btn_id == 2 or btn_id == 3:
            self._attr_value_page.setEnabled(True)
        else:
            self._attr_value_page.setEnabled(False)

    def update_division_label(self, value):
        self.division_label.setText(str(value))

    def on_create_ctrl_toggled(self, checked):
        self.radio_slider.setEnabled(checked)
        self.radio_circle.setEnabled(checked)
        self.pos_dir_cb.setEnabled(checked)

    def assign_base_shape(self):
        sel = cmds.ls(sl=True)
        if sel:
            try:
                shape = cmds.listRelatives(sel[0], s=True)[0]
                self.base_shape_field.setText(shape)
            except:
                mayaPrint.warning("Please select a mesh or nurbs surface.")
        else:
            mayaPrint.warning("Nothing selected.")

    def assign_dest_blendshape(self):
        sel = cmds.ls(sl=True)
        if sel and cmds.objectType(sel[0], i="blendShape"):
            self.dest_blsp_field.setText(sel[0])
        else:
            mayaPrint.error("Please select a blendShape node.")

    def show_vlock_help(self):
        QtWidgets.QMessageBox.information(self, "帮助", "Diaplay\n\n"
                                                      "Translate, Rotate, Scale, Visibility属性显示和隐藏\n")

    def show_vis_help(self):
        QtWidgets.QMessageBox.information(self, "帮助", "Lock/Hide Vis\n\n"
                                                      "锁定并隐藏场景里所有曲线的visibility\n")

    def show_split_help(self):
        QtWidgets.QMessageBox.information(self, "帮助", "拆分BlendShape目标工具\n\n"
                                                      "1. 选择模型载入Shape\n"
                                                      "2. 选择blendShape载入, 且将拆分的目标weight设置1\n"
                                                      "3. 写入拆分后对象名称\n"
                                                      "4. 设置拆分的数量\n"
                                                      "5. 点击“Create Plane”生成分割平面(自行调整plane位置)\n"
                                                      "6. 点击“Make blendShape”创建分割目标和控制器\n")

    def run_action(self, text):
        print("Run:", text)
        if hasattr(self, "dispatcher"):
            self.dispatcher.execute(text)

    def create_separator(self):
        name = self.add_separator_name.text()
        self.dispatcher.execute("create separator", name)

    def create_attr(self):
        attr_id = self.attr_type_block.checkedId()
        names_str = self.add_attr_name_field.text()
        if self.value_cbx.isChecked():
            min_value = self.min_value_field.value()
            max_value = self.max_value_field.value()
            def_value = self.default_value_field.value()
        else:
            min_value, max_value, def_value = 0, 0, 0

        proxy = self.proxy_cbx.isChecked()

        datas = {
            "attr_id": attr_id,
            "names_str": names_str,
            "min_value": min_value,
            "max_value": max_value,
            "def_value": def_value,
            "proxy": proxy,
        }
        self.dispatcher.execute("create attrs", datas)

    def apply_attr_vis_lock(self):
        datas = {}
        for key, vis_cb, lock_cb in (
                ("t_info", self.trans_vis_cb, self.trans_lock_cb),
                ("r_info", self.rotate_vis_cb, self.rotate_lock_cb),
                ("s_info", self.scale_vis_cb, self.scale_lock_cb),
                ("v_info", self.vis_vis_cb, self.vis_lock_cb),
        ):
            datas[key] = [vis_cb.isChecked(), lock_cb.isChecked()]
        self.dispatcher.execute("apply attr vis lock", datas)

    def set_rotate_order(self, index):
        sel = cmds.ls(sl=True)
        if not sel:
            mayaPrint.error("Select object first")
            return

        cmds.undoInfo(openChunk=True)
        try:
            for obj in sel:
                if cmds.attributeQuery("rotateOrder", node=obj, exists=True):
                    cmds.setAttr("{}.rotateOrder".format(obj), index)
        finally:
            cmds.undoInfo(closeChunk=True)

    def get_ui_values(self):
        return (
            self.divisions_slider.value(),
            self.create_ctrl_cb.isChecked(),
            "Slider" if self.radio_slider.isChecked() else "Circle",
            self.split_name_field.text(),
            True,
            self.base_shape_field.text(),
            self.dest_blsp_field.text(),
            self.pos_dir_cb.isChecked()
        )

    def print_info(self):
        divisions, create_ctrl, ctrl_type, name_base, specify_base, base_shape, dest_blsp, pos_dir = self.get_ui_values()
        print("=" * 60)
        print("Number of Division is:", divisions)
        print("Should create controller:", create_ctrl)
        print("Controller type:", ctrl_type)
        print("Name base:", name_base)
        print("Should Specify BaseShape:", specify_base)
        print("BaseShape:", base_shape)
        print("Destination blendShape:", dest_blsp)
        print("Positive Direction:", pos_dir)

    def create_plane_btn_cmd(self):
        divisions, create_ctrl, ctrl_type, name_base, specify_base, base_shape_text, dest_blsp, pos_dir = self.get_ui_values()
        split_blendshape_target.create_plane_btn_cmd(divisions, specify_base, base_shape_text)

    def make_blsp_btn_cmd(self):
        divisions, create_ctrl, ctrl_type, name_base, specify_base, base_shape_text, dest_blsp, pos_dir = self.get_ui_values()
        split_blendshape_target.make_blsp_btn_cmd(divisions, create_ctrl, ctrl_type, name_base, specify_base,
                                                  base_shape_text, dest_blsp, pos_dir)
        mayaPrint.log("split successfully.")


