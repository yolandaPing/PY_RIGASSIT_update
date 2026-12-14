
PYTHON = 'python'
MEL = 'mel'
NUKE_TCL = 'nuke tcl'
NUKE_EXPRESSION = 'nuke expression'
HSCRIPT = 'houdini script'


def get_maya_cmds():
    """Return ``maya.cmds`` when running inside Maya, otherwise None."""
    try:
        from maya import cmds
        return cmds
    except ImportError:
        return None


def execute_code(language, code):
    cmds = get_maya_cmds()
    if cmds is None:
        return EXECUTORS[language](code)

    # A hotbox action usually runs several Maya commands in one go. Without a
    # chunk, every single one becomes its own undo step and the user has to hit
    # Ctrl+Z many times. Group the whole action into a single undo chunk so one
    # undo reverts everything the button did. try/finally guarantees the chunk
    # is closed even if the command raises, leaving the undo stack consistent.
    cmds.undoInfo(openChunk=True, chunkName='Hotbox Designer')
    try:
        return EXECUTORS[language](code)
    finally:
        cmds.undoInfo(closeChunk=True)


def execute_python(code):
    exec(code, globals())


def execute_mel(code):
    from maya import mel
    mel.eval(code.replace(u'\u2029', '\n'))


def execute_nuke_tcl(code):
    import nuke
    nuke.tcl(code)


def execute_nuke_expression(code):
    import nuke
    nuke.expression(code)


def execute_hscript(code):
    import hou
    hou.hscript(code)


EXECUTORS = {
    PYTHON: execute_python,
    MEL: execute_mel,
    NUKE_TCL: execute_nuke_tcl,
    NUKE_EXPRESSION: execute_nuke_expression,
    HSCRIPT: execute_hscript
}
