# -*- coding: utf-8 -*-
import os
import json
try:
    from ui_framework.core.qtCompat import *

except ImportError:
    from CommonUse.qtCompat import *

from hotbox_designer.dialog import warning
from hotbox_designer.languages import (
    MEL, PYTHON, NUKE_TCL, NUKE_EXPRESSION, HSCRIPT)


HOTBOXES_FILENAME = 'hotboxes.json'
SHARED_HOTBOXES_FILENAME = 'shared_hotboxes.json'
SETMODE_PRESS_RELEASE = 'open on press | close on release'
SETMODE_SWITCH_ON_PRESS = 'switch on press'


def execute(command):
    exec(command)


class AbstractApplication(object):

    def __init__(self):
        self.name = type(self).__name__
        folder = self.get_data_folder()
        self.local_file = os.path.join(folder, HOTBOXES_FILENAME)
        self.shared_file = os.path.join(folder, SHARED_HOTBOXES_FILENAME)
        self.main_window = self.get_main_window()
        self.reader_parent = self.get_reader_parent()
        self.available_languages = self.get_available_languages()
        self.available_set_hotkey_modes = self.get_available_set_hotkey_modes()

    @staticmethod
    def get_data_folder():
        raise NotImplementedError

    @staticmethod
    def get_reader_parent():
        raise NotImplementedError

    @staticmethod
    def get_main_window():
        raise NotImplementedError

    @staticmethod
    def get_available_languages():
        raise NotImplementedError

    @staticmethod
    def get_available_set_hotkey_modes():
        raise NotImplementedError

    def set_hotkey(self, mode, sequence, open_cmd, close_cmd, switch_cmd):
        raise NotImplementedError

    def clear_hotkey(self, name):
        raise NotImplementedError

    def get_hotkey_file(self):
        return os.path.join(self.get_data_folder(), 'hotbox_hotkey.json')

    def load_hotkey(self):
        hotkey_file = self.get_hotkey_file()
        if not os.path.exists(hotkey_file):
            return {}
        with open(hotkey_file, 'r') as f:
            return json.load(f)

    def write_hotkey(self, data):
        with open(str(self.get_hotkey_file()), 'w+') as f:
            json.dump(data, f, indent=2)

    def store_hotkey(self, name, sequence, mode):
        data = self.load_hotkey()
        data[name] = {'sequence': sequence, 'mode': mode}
        self.write_hotkey(data)


class Maya(AbstractApplication):

    @staticmethod
    def get_data_folder():
        from maya import cmds
        return cmds.internalVar(userPrefDir=True)

    @staticmethod
    def get_main_window():
        """Get the main window for maya.

        Returns:
            shiboken2.wrapInstance: The pointer to the maya main window.
        """
        import maya.OpenMayaUI as omui
        try:
            import shiboken2
            if os.name == 'posix':
                return None
            ptr = omui.MQtUtil.mainWindow()
            if ptr is not None:
                return shiboken2.wrapInstance(int(ptr), QtWidgets.QWidget)
        except:
            ptr = omui.MQtUtil.mainWindow()
            if ptr is None:
                return None
            return wrapInstance(ptr, QtWidgets.QWidget)

    @staticmethod
    def get_reader_parent():
        return None

    @staticmethod
    def get_available_languages():
        return [MEL, PYTHON]

    @staticmethod
    def get_available_set_hotkey_modes():
        return [SETMODE_PRESS_RELEASE, SETMODE_SWITCH_ON_PRESS]

    def set_hotkey(
            self, name, mode, sequence, open_cmd, close_cmd, switch_cmd):
        from maya import cmds, mel
        current_hotkey_set = cmds.hotkeySet(current=True, query=True)
        if current_hotkey_set == 'Maya_Default':
            msg = (
                'The current hotkey set is locked,'
                'change in the hotkey editor')
            warning('Hotbox designer', msg)
            return mel.eval("hotkeyEditorWindow;")

        use_alt = 'Alt' in sequence
        use_ctrl = 'Ctrl' in sequence
        use_shift = 'Shift' in sequence
        touch = sequence.split("+")[-1]
        show_name = 'showHotbox_' + name
        hide_name = 'hideHotbox_' + name
        switch_name = 'switchHotbox_' + name
        if mode == SETMODE_PRESS_RELEASE:
            cmds.nameCommand(
                show_name,
                annotation='show ' + name + ' hotbox',
                command=format_command_for_mel(open_cmd),
                sourceType="python")
            cmds.nameCommand(
                hide_name,
                annotation='hide ' + name + ' hotbox',
                command=format_command_for_mel(close_cmd),
                sourceType="python")
            cmds.hotkey(
                keyShortcut=touch,
                altModifier=use_alt,
                ctrlModifier=use_ctrl,
                shiftModifier=use_shift,
                name=show_name,
                releaseName=hide_name)
        else:
            cmds.nameCommand(
                switch_name,
                annotation='switch ' + name + ' hotbox',
                command=format_command_for_mel(switch_cmd),
                sourceType="python")
            cmds.hotkey(
                keyShortcut=touch,
                altModifier=use_alt,
                ctrlModifier=use_ctrl,
                shiftModifier=use_shift,
                name=switch_name)

        # Remember the binding so it can be removed later by clear_hotkey().
        self.store_hotkey(name, sequence, mode)

    def clear_hotkey(self, name):
        """Unbind the hotkey and delete the nameCommands for ``name``."""
        from maya import cmds
        data = self.load_hotkey()
        info = data.pop(name, None)
        self.write_hotkey(data)

        if info:
            sequence = info.get('sequence', '')
            touch = sequence.split('+')[-1]
            if touch:
                cmds.hotkey(
                    keyShortcut=touch,
                    altModifier='Alt' in sequence,
                    ctrlModifier='Ctrl' in sequence,
                    shiftModifier='Shift' in sequence,
                    name='',
                    releaseName='')

        # nameCommands can be removed even for bindings made before hotkey
        # records were stored, but without the saved sequence the key itself
        # cannot be unbound. Return False in that case so the caller can tell
        # the user to clean it up in the Hotkey Editor.
        for prefix in ('showHotbox_', 'hideHotbox_', 'switchHotbox_'):
            cmd_name = prefix + name
            if cmds.nameCommand(cmd_name, query=True, exists=True):
                cmds.nameCommand(cmd_name, delete=True)
        return info is not None


def format_command_for_mel(command):
    '''
    cause cmds.nameCommand fail to set python command, this method
    embed the given command to a mel command callin "python" function.
    It put everylines in a single one cause mel is not supporting multi-lines
    strings. Hopefully Autodesk gonna fixe this soon.
    '''
    command = command.replace("\n", ";")
    command = 'python("{}")'.format(command)
    return command


class Nuke(AbstractApplication):

    @staticmethod
    def get_data_folder():
        return os.path.expanduser('~/.nuke')

    @staticmethod
    def get_main_window():
        for widget in QtWidgets.QApplication.instance().topLevelWidgets():
            if widget.inherits('QMainWindow'):
                return widget

    @staticmethod
    def get_reader_parent():
        return None

    @staticmethod
    def get_available_languages():
        return PYTHON, NUKE_TCL, NUKE_EXPRESSION

    @staticmethod
    def get_available_set_hotkey_modes():
        return [SETMODE_SWITCH_ON_PRESS]

    def set_hotkey(
            self, name, mode, sequence, open_cmd, close_cmd, switch_cmd):
        self.save_hotkey(name, sequence, switch_cmd)
        self.create_menus()

    def get_hotkey_file(self):
        hotkey_file = os.path.join(
            self.get_data_folder(), 'hotbox_hotkey.json')
        return hotkey_file

    def load_hotkey(self):
        hotkey_file = self.get_hotkey_file()
        if not os.path.exists(hotkey_file):
            return {}
        with open(hotkey_file, 'r') as f:
            return json.load(f)

    def save_hotkey(self, name, sequence, command):
        data = self.load_hotkey()
        data[name] = {
            'sequence': sequence,
            'command': command}
        self.write_hotkey(data)

    def clear_hotkey(self, name):
        data = self.load_hotkey()
        if name not in data:
            return False
        del data[name]
        self.write_hotkey(data)
        self.create_menus()
        return True

    def create_menus(self):
        import nuke
        nuke_menu = nuke.menu('Nuke')
        menu = nuke_menu.addMenu('Hotbox Designer')
        hotkey_data = self.load_hotkey()
        for name, value in hotkey_data.items():
            menu.addCommand(
                name='Hotboxes/{name}'.format(name=name),
                command=str(value['command']), shortcut=value['sequence'])


class Houdini(AbstractApplication):

    def __init__(self):
        super(Houdini, self).__init__()
        self._shortcuts = {}

    @staticmethod
    def get_data_folder():
        return os.path.expanduser('~/houdini17.0')

    @staticmethod
    def get_main_window():
        import hou
        return hou.qt.mainWindow()

    @staticmethod
    def get_reader_parent():
        return None

    @staticmethod
    def get_available_languages():
        return [PYTHON, HSCRIPT]

    @staticmethod
    def get_available_set_hotkey_modes():
        return [SETMODE_SWITCH_ON_PRESS]

    def set_hotkey(
            self, name, mode, sequence, open_cmd, close_cmd, switch_cmd):
        from hotbox_designer.qtutils import set_shortcut
        from functools import partial
        shortcut = set_shortcut(
            sequence, self.main_window, partial(execute, switch_cmd))
        self._shortcuts[name] = shortcut
        self.store_hotkey(name, sequence, mode)

    def clear_hotkey(self, name):
        shortcut = self._shortcuts.pop(name, None)
        if shortcut is not None:
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        data = self.load_hotkey()
        existed = name in data
        if existed:
            del data[name]
            self.write_hotkey(data)
        return existed or shortcut is not None
