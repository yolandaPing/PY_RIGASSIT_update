# -*- coding: utf-8 -*-
"""ngSkin 权重绘制模式快捷键（从 yolanda_p_setHotKey.py 拆分）。

由主模块 yolanda_p_setHotKey 延迟导入，通过 module_init(core) 注入共享符号，
避免循环导入；不建议单独执行本文件。
"""
import os
import sys

import maya.cmds as mc
import maya.mel as mel
import maya.OpenMaya as om


def module_init(core):
    """由主模块注入共享符号；返回本模块引用供主模块缓存。"""
    g = globals()
    g["BASE_PATH"] = core.BASE_PATH
    g["HOTKEY_SET_NAME"] = core.HOTKEY_SET_NAME
    g["WEIGHT_HOTKEY_SET_NAME"] = core.WEIGHT_HOTKEY_SET_NAME
    g["NGSKIN_HOTKEY_SET_NAME"] = core.NGSKIN_HOTKEY_SET_NAME
    g["_apply_paint_hotkey_set"] = core._apply_paint_hotkey_set
    g["_set_hotkey_set_current"] = core._set_hotkey_set_current
    g["install_ngskin_hotkey_context_monitor"] = core.install_weight_hotkey_context_monitor
    return sys.modules[__name__]

# ==================== ngSkin 权重绘制模式（Python 完整提取版） ====================
NGSKIN_HOTKEY_SET_NAME = "YolandaPing_ngSkin_hotkeys"
NGSKIN_TOOLS_HOTKEY_SET_NAME = "ngSkinTools2"
NGSKIN_RUNTIME_PREFIX = "PYRIGASSIT_NGSKIN_RT_"
NGSKIN_NAME_PREFIX = "PYRIGASSIT_NGSKIN_NC_"
_NGSKIN_PREVIOUS_SET = None


def _ngskin_context_type():
    """返回当前 Tool Context 的类型名。"""
    try:
        return mc.contextInfo(mc.currentCtx(), q=True, c=True) or ""
    except Exception:
        return ""


def _ngskin_is_painting():
    """是否正处于 ngSkin 权重绘制模式。"""
    ctx = mc.currentCtx()
    return ctx == "ngst2PaintContext" or _ngskin_context_type() == "ngst2PaintContext"


def _ngskin_import_api():
    """延迟导入 ngSkinTools2 API；兼容工具目录内的随包脚本。"""
    try:
        from ngSkinTools2.api import PaintMode, PaintTool
        from ngSkinTools2.api.session import session
        return PaintMode, PaintTool, session
    except Exception:
        import sys
        scripts_path = os.path.join(BASE_PATH, "ngskintools2", "Contents", "scripts").replace("\\", "/")
        if os.path.isdir(scripts_path) and scripts_path not in sys.path:
            sys.path.insert(0, scripts_path)
        from ngSkinTools2.api import PaintMode, PaintTool
        from ngSkinTools2.api.session import session
        return PaintMode, PaintTool, session


def pyNgSkinPaintModeOperation(operation):
    """切换 ngSkin 绘制模式：replace / add / scale / smooth。"""
    key = str(operation).lower()
    if key not in ("replace", "add", "scale", "smooth"):
        return False
    if not _ngskin_is_painting():
        return False
    try:
        PaintMode, PaintTool, session = _ngskin_import_api()
        paint = session.paint_tool
        target = getattr(PaintMode, key)
        if paint.paint_mode != target:
            paint.paint_mode = target
            # 同步 ngSkin 工具栏上的模式按钮状态
            try:
                from ngSkinTools2.api import eventtypes as et
                et.tool_settings_changed.emit()
            except Exception:
                pass
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin paint mode switch failed: {}".format(e))
        return False


def pyNgSkinPaintFlood():
    """对当前层/影响执行 ngSkin Flood（与 ngSkin 自带 Ctrl+F 一致）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_flood
        paint_tool_flood()
        return True
    except Exception:
        try:
            PaintMode, PaintTool, session = _ngskin_import_api()
            layer = session.state.currentLayer.layer
            if layer is None:
                return False
            session.paint_tool.flood(layer, influences=layer.paint_targets)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin flood failed: {}".format(e))
            return False


def pyNgSkinBrushShape(shape_key):
    """1/2/3 切换笔刷形状。ngSkin 的 BrushShape 顺序与 Maya 相反：3/2/1。"""
    mapping = {"1": "gaus", "2": "smooth", "3": "solid"}
    key = str(shape_key)
    if key not in mapping or not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.api import BrushShape
        PaintMode, PaintTool, session = _ngskin_import_api()
        target = getattr(BrushShape, mapping[key])
        paint = session.paint_tool
        if paint.brush_shape != target:
            paint.brush_shape = target
            # 同步 ngSkin 工具栏上的笔刷形状按钮状态
            try:
                from ngSkinTools2.api import eventtypes as et
                et.tool_settings_changed.emit()
            except Exception:
                pass
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin brush shape switch failed: {}".format(e))
        return False


def pyNgSkinMirror():
    """执行 ngSkin Mirror 面板的 Mirror 按钮（使用面板当前配置）。"""
    try:
        from ngSkinTools2.api.session import session
        from ngSkinTools2.api.mirror import MirrorOptions
        from ngSkinTools2.ui.options import config
        if not session.active() or session.state.currentLayer.layer is None:
            return False
        options = MirrorOptions()
        options.direction = config.mirror_direction()
        options.mirrorDq = config.mirror_dq()
        options.mirrorMask = config.mirror_mask()
        options.mirrorWeights = config.mirror_weights()
        session.state.mirror().mirror(options)
        om.MGlobal.displayInfo(u"ngSkin mirror")
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin mirror failed: {}".format(e))
        return False


def pyNgSkinFlipValue():
    """按 Alt+D：按当前模式反转 ngSkin 笔刷数值（对应 Maya 权重 D）。"""
    if not _ngskin_is_painting():
        return False
    try:
        PaintMode, PaintTool, session = _ngskin_import_api()
        paint = session.paint_tool
        value = float(paint.intensity)
        mode = paint.paint_mode
        if mode == PaintMode.add:
            value = -value
        elif mode == PaintMode.scale:
            value = 2.0 - value
        elif mode in (PaintMode.smooth, PaintMode.sharpen):
            return True
        else:
            value = 1.0 - value
        paint.intensity = value
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin flip value failed: {}".format(e))
        return False


def pyNgSkinAssignFromClosestJoint(create_new_layer=False):
    """按 L / Alt+L：Tools 面板 Assign From Closest Joint（使用选择的影响）。

    L     -> create_new_layer=True  新建层
    Alt+L -> create_new_layer=False 当前层
    两者都对应面板的 "Use selected influences"（layer.paint_targets）。
    """
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.api.session import session
        from ngSkinTools2.api import assign_from_closest_joint
        if not session.active() or session.state.currentLayer.layer is None:
            return False
        layer = session.state.currentLayer.layer
        # 使用选择的影响（对应面板 "Use selected influences"）
        influences = layer.paint_targets
        if not influences:
            om.MGlobal.displayWarning(u"ngSkin: 请先在 Influences 列表选择影响")
            return False
        # 新建层（对应面板 "Create new layer"）
        if create_new_layer:
            from ngSkinTools2.operations import layers as layer_ops
            layer = layer_ops.addLayer()
        assign_from_closest_joint(session.state.selectedSkinCluster, layer, influences=influences)
        session.events.currentLayerChanged.emitIfChanged()
        session.events.influencesListUpdated.emit()
        if layer.paint_target is None:
            used = layer.get_used_influences()
            if used:
                layer.paint_target = min(used)
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin assign from closest joint failed: {}".format(e))
        return False


def pyNgSkinSampleInfluence():
    """按住 Alt+S：吸取当前笔刷下的骨骼/影响（ngSkin 原本的 S 快捷键）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_sample_influence
        paint_tool_sample_influence()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextSampleInfluence=True)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin sample influence failed: {}".format(e))
            return False


def pyNgSkinSampleInfluenceRelease():
    """松开 Alt+S：结束吸取影响。"""
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_sample_influence_release
        paint_tool_sample_influence_release()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextSampleInfluence=False)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin sample influence release failed: {}".format(e))
            return False


def pyNgSkinBrushSize():
    """按住 B：进入 ngSkin 笔刷半径调整模式（按住后拖动鼠标左键改变半径）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_brush_size
        paint_tool_brush_size()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextBrushSize=True)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin brush size failed: {}".format(e))
            return False


def pyNgSkinBrushSizeRelease():
    """松开 B：退出 ngSkin 笔刷半径调整模式。"""
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_brush_size_release
        paint_tool_brush_size_release()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextBrushSize=False)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin brush size release failed: {}".format(e))
            return False


def pyNgSkinBrushIntensity():
    """按 I：打开 ngSkin 笔刷强度设置面板。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import select_paint_brush_intensity
        select_paint_brush_intensity()
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin brush intensity failed: {}".format(e))
        return False


def pyNgSkinViewFitInfluence():
    """按 F：视图聚焦当前影响（ngSkin 原生 F）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_focus_current_influence
        paint_tool_focus_current_influence()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextViewFit=True)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin view fit failed: {}".format(e))
            return False


def pyNgSkinToggleHelp():
    """按 H：显示/隐藏 ngSkin 帮助（ngSkin 原生 H）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_toggle_help
        paint_tool_toggle_help()
        return True
    except Exception:
        try:
            from ngSkinTools2.api import plugin
            plugin.ngst2_hotkey(paintContextToggleHelp=True)
            return True
        except Exception as e:
            om.MGlobal.displayWarning("ngSkin toggle help failed: {}".format(e))
            return False


def pyNgSkinCycleWeightsDisplay():
    """按 D：循环权重显示模式（ngSkin 原生 D）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_cycle_weights_display_mode
        paint_tool_cycle_weights_display_mode()
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin cycle weights display failed: {}".format(e))
        return False


def pyNgSkinToggleOriginalMesh():
    """按 T：权重显示/原始网格切换（ngSkin 原生 T）。"""
    if not _ngskin_is_painting():
        return False
    try:
        from ngSkinTools2.ui.hotkeys import paint_tool_toggle_original_mesh
        paint_tool_toggle_original_mesh()
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin toggle original mesh failed: {}".format(e))
        return False


def pyNgSkinPaintToolClose():
    """退出 ngSkin 绘制模式。"""
    try:
        mc.setToolTo("selectSuperContext")
        return True
    except Exception:
        return False


def _get_ngskin_hotkey_definitions():
    """ngSkin 权重模式快捷键，与 Maya 权重模式保持一致的手感。

    每项为 (按键, 修饰键, 按下命令, 说明, 松开命令)。
    """
    return [
        ("1", {}, "pyNgSkinBrushShape('1')", u"ngSkin 笔刷1（Gaus）", None),
        ("2", {}, "pyNgSkinBrushShape('2')", u"ngSkin 笔刷2（Smooth）", None),
        ("3", {}, "pyNgSkinBrushShape('3')", u"ngSkin 笔刷3（Solid）", None),
        ("b", {}, "pyNgSkinBrushSize()", u"ngSkin 笔刷半径调整（按住）",
         "pyNgSkinBrushSizeRelease()"),
        ("r", {}, "pyNgSkinPaintModeOperation('replace')", u"ngSkin 替换模式", None),
        ("a", {}, "pyNgSkinPaintModeOperation('add')", u"ngSkin 添加模式", None),
        ("s", {}, "pyNgSkinPaintModeOperation('scale')", u"ngSkin 缩放模式", None),
        ("s", {"shift": True}, "pyNgSkinPaintModeOperation('smooth')", u"ngSkin 圆滑模式", None),
        ("f", {"shift": True}, "pyNgSkinPaintFlood()", u"ngSkin 填充 Flood", None),
        ("f", {"alt": True}, "pyNgSkinPaintFlood()", u"ngSkin 填充 Flood (Alt)", None),
        ("s", {"alt": True}, "pyNgSkinSampleInfluence()", u"ngSkin 吸取骨骼（按住）",
         "pyNgSkinSampleInfluenceRelease()"),
        ("m", {}, "pyNgSkinMirror()", u"ngSkin 镜像权重（Mirror）", None),
        ("i", {}, "pyNgSkinBrushIntensity()", u"ngSkin 笔刷强度设置", None),
        ("f", {}, "pyNgSkinViewFitInfluence()", u"ngSkin 聚焦当前影响", None),
        ("h", {}, "pyNgSkinToggleHelp()", u"ngSkin 帮助显示切换", None),
        ("d", {}, "pyNgSkinCycleWeightsDisplay()", u"ngSkin 权重显示模式循环", None),
        ("d", {"alt": True}, "pyNgSkinFlipValue()", u"ngSkin 反转笔刷数值", None),
        ("l", {}, "pyNgSkinAssignFromClosestJoint(True)", u"ngSkin 最近骨骼分配权重（选择影响+新建层）", None),
        ("l", {"alt": True}, "pyNgSkinAssignFromClosestJoint(False)", u"ngSkin 最近骨骼分配权重（选择影响+当前层）", None),
        ("t", {}, "pyNgSkinToggleOriginalMesh()", u"ngSkin 权重/原始网格切换", None),
    ]


def _ngskin_runtime_name(name):
    return NGSKIN_RUNTIME_PREFIX + name


def _ngskin_name_command(name):
    return NGSKIN_NAME_PREFIX + name


def _register_ngskin_python_runtime(name, expression, annotation):
    runtime_name = _ngskin_runtime_name(name)
    name_command = _ngskin_name_command(name)
    try:
        if mc.runTimeCommand(runtime_name, exists=True):
            mc.runTimeCommand(runtime_name, e=True, delete=True)
        mc.runTimeCommand(
            runtime_name,
            annotation=annotation,
            command='python("import __main__; __main__.{}")'.format(expression),
            commandLanguage="mel",
            category="PY_RIGASSIT ngSkin",
        )
        mc.nameCommand(name_command, annotation=annotation,
                       command=runtime_name, sourceType="mel")
        return name_command
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin RuntimeCommand failed [{}]: {}".format(name, e))
        return None


def _clear_ngskin_hotkey(key, mods):
    args = dict(
        keyShortcut=key,
        altModifier=mods.get("alt", False),
        ctrlModifier=mods.get("ctrl", False),
        shiftModifier=mods.get("shift", False),
    )
    for flag in ("name", "releaseName"):
        try:
            mc.hotkey(**dict(args, **{flag: ""}))
        except Exception:
            pass


def _bind_ngskin_hotkey(key, mods, name_command, release_name=None):
    _clear_ngskin_hotkey(key, mods)
    try:
        mc.hotkey(
            keyShortcut=key,
            altModifier=mods.get("alt", False),
            ctrlModifier=mods.get("ctrl", False),
            shiftModifier=mods.get("shift", False),
            name=name_command,
            releaseName=release_name or "",
        )
        return True
    except Exception as e:
        om.MGlobal.displayWarning("ngSkin hotkey bind failed [{}]: {}".format(key, e))
        return False


def _create_ngskin_hotkey_set():
    current = mc.hotkeySet(q=True, current=True)
    if mc.hotkeySet(NGSKIN_HOTKEY_SET_NAME, exists=True):
        mc.hotkeySet(NGSKIN_HOTKEY_SET_NAME, edit=True, current=True)
    else:
        try:
            mc.hotkeySet(NGSKIN_HOTKEY_SET_NAME, source=current, current=True)
        except Exception:
            mel.eval('hotkeySet -source "{}" -current "{}";'.format(
                current, NGSKIN_HOTKEY_SET_NAME))
    return NGSKIN_HOTKEY_SET_NAME


def _install_ngskin_python_exports():
    import __main__
    names = [
        "pyNgSkinPaintModeOperation", "pyNgSkinPaintFlood", "pyNgSkinPaintToolClose",
        "pyNgSkinSampleInfluence", "pyNgSkinSampleInfluenceRelease",
        "pyNgSkinBrushShape", "pyNgSkinMirror", "pyNgSkinFlipValue",
        "pyNgSkinAssignFromClosestJoint",
        "pyNgSkinBrushSize", "pyNgSkinBrushSizeRelease",
        "pyNgSkinBrushIntensity", "pyNgSkinViewFitInfluence",
        "pyNgSkinToggleHelp", "pyNgSkinCycleWeightsDisplay",
        "pyNgSkinToggleOriginalMesh",
        "_ngskin_is_painting", "_ngskin_context_type",
    ]
    for name in names:
        setattr(__main__, name, globals()[name])


def register_ngskin_hotkeys():
    global _NGSKIN_PREVIOUS_SET
    current = mc.hotkeySet(q=True, current=True)
    if current != NGSKIN_HOTKEY_SET_NAME:
        _NGSKIN_PREVIOUS_SET = _ngskin_restore_hotkey_set(current)
    _create_ngskin_hotkey_set()
    _install_ngskin_python_exports()

    definitions = _get_ngskin_hotkey_definitions()
    success = 0
    for index, (key, mods, expression, annotation, release_expression) in enumerate(definitions):
        runtime = _register_ngskin_python_runtime("K{:02d}".format(index), expression, annotation)
        release_runtime = None
        if release_expression:
            release_runtime = _register_ngskin_python_runtime(
                "K{:02d}R".format(index), release_expression, annotation + u"(松开)"
            )
        if runtime and _bind_ngskin_hotkey(key, mods, runtime, release_runtime):
            success += 1

    if current and mc.hotkeySet(current, exists=True):
        mc.hotkeySet(current, edit=True, current=True)
    om.MGlobal.displayInfo(u"[PY_RIGASSIT] ngSkin 权重快捷键注册: {}/{}".format(success, len(definitions)))
    return success == len(definitions)


def _ngskin_restore_hotkey_set(current):
    """推断退出 ngSkin 绘制后应该回到哪个 Hotkey Set。"""
    if current == WEIGHT_HOTKEY_SET_NAME:
        return globals().get("_WEIGHT_PREVIOUS_SET") or HOTKEY_SET_NAME
    if current == NGSKIN_TOOLS_HOTKEY_SET_NAME:
        # ngSkin 自己会在进入绘制时记住旧集合，优先复用它。
        try:
            from ngSkinTools2.ui import hotkeys_setup
            handler = getattr(hotkeys_setup, "__hotkey_set_handler", None)
            previous = getattr(handler, "prev_hotkey_set", None)
            if previous and mc.hotkeySet(previous, exists=True):
                return previous
        except Exception:
            pass
        return HOTKEY_SET_NAME
    return current or HOTKEY_SET_NAME


def enable_ngskin_hotkeys():
    global _NGSKIN_PREVIOUS_SET
    current = mc.hotkeySet(q=True, current=True)
    if current != NGSKIN_HOTKEY_SET_NAME:
        _NGSKIN_PREVIOUS_SET = _ngskin_restore_hotkey_set(current)
    if not mc.hotkeySet(NGSKIN_HOTKEY_SET_NAME, exists=True):
        register_ngskin_hotkeys()
    mc.hotkeySet(NGSKIN_HOTKEY_SET_NAME, edit=True, current=True)
    return True


def disable_ngskin_hotkeys():
    target = _NGSKIN_PREVIOUS_SET or HOTKEY_SET_NAME
    if mc.hotkeySet(target, exists=True):
        mc.hotkeySet(target, edit=True, current=True)
    else:
        _set_hotkey_set_current()
    return True


def setup_ngskin_hotkeys():
    register_ngskin_hotkeys()
    install_ngskin_hotkey_context_monitor()
    _apply_paint_hotkey_set()
    return True
