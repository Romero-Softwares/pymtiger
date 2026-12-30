"""Destino da soltura física via UI Automation e Shell do Windows."""
from contextlib import ExitStack
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from uuid import UUID

from ..win32_ui import bind, user, P, I, S

ole = c.OleDLL("ole32")
automation = c.WinDLL("oleaut32")
clear = bind(automation, "VariantClear", I, P)
free_string = bind(automation, "SysFreeString", None, P)
desktop_path = bind(c.WinDLL("shell32"), "SHGetFolderPathW", I, P, I, P, I, S)


class Variant(c.Structure):
    _fields_ = [("vt", c.c_ushort), ("reserved", c.c_ushort * 3),
                ("value", P), ("extra", P)]


class Params(c.Structure):
    _fields_ = [("args", P), ("named", P), ("count", w.UINT), ("names", w.UINT)]


def _call(obj, index, types=(), *args):
    if not obj:
        raise ValueError("Interface do Windows indisponível")
    table = c.cast(obj, c.POINTER(c.POINTER(P)))[0]
    method = c.WINFUNCTYPE(I, P, *types)(table[index])
    status = method(obj, *args)
    if status < 0 and index != 2:
        raise OSError(status, "Falha na consulta ao Windows")


def _create(stack, clsid, iid):
    obj = P()
    ole.CoCreateInstance(UUID(clsid).bytes_le, None, 5, UUID(iid).bytes_le, c.byref(obj))
    stack.callback(_call, obj, 2)
    return obj


def _dispatch(stack, obj, name, arg=None):
    """IDispatch.GetIDsOfNames e Invoke para propriedades e métodos do Shell."""
    member, result, params = I(), Variant(), Params()
    null = bytes(16)
    _call(obj, 5, (P, P, I, I, P), null, c.byref(S(name)), 1, 0, c.byref(member))
    if arg is not None:
        value = Variant(vt=3, value=arg)  # VT_I4
        params.args, params.count = c.addressof(value), 1
    stack.callback(clear, c.byref(result))
    _call(obj, 6, (I, P, I, w.WORD, P, P, P, P), member, null, 0, 3,
          c.byref(params), c.byref(result), None, None)
    if name in ("Name", "Path"):
        if result.vt == 8:  # VT_BSTR
            return c.wstring_at(result.value) if result.value else ""
    elif name in ("HWND", "Count", "IsLink", "IsFileSystem", "IsFolder"):
        if result.vt in (3, 19, 11, 20, 21):
            return result.value or 0
    elif result.vt == 9 and result.value:  # VT_DISPATCH
        return result.value
    raise ValueError("Resultado inesperado do Shell")


def _hit(stack, point, root):
    uia = _create(stack, "ff48dba4-60ef-4201-aa87-54103eef594e",
                  "30cbe57d-d9d0-452a-ab13-7ac5ac4825ee")
    node, walker = P(), P()
    _call(uia, 7, (w.POINT, P), point, c.byref(node))  # ElementFromPoint
    stack.callback(_call, node, 2)
    _call(uia, 16, (P,), c.byref(walker))  # RawViewWalker
    stack.callback(_call, walker, 2)

    def prop(index, kind=P):
        result = kind()
        _call(node, index, (P,), c.byref(result))
        return result.value

    def string(index):
        ptr = prop(index)
        try:
            return c.wstring_at(ptr) if ptr else ""
        finally:
            free_string(ptr)

    item, view = None, False
    for _ in range(64):
        # IUIAutomationElement: ControlType, Name, ClassName, AutomationId, HWND.
        if prop(21, I) == 50007:
            item = string(23)
        if string(30) in ("SysListView32", "UIItemsView") or string(29) in ("ItemsView", "FolderView"):
            view = True
        if prop(36) == root:
            if view:
                return item
            break
        parent = P()
        _call(walker, 3, (P, P), node, c.byref(parent))
        if not parent:
            break
        stack.callback(_call, parent, 2)
        node = parent
    raise ValueError("Solte no painel de arquivos")


def _folder(stack, root, desk, item):
    shell = _create(stack, "13709620-c279-11ce-a49e-444553540000",
                    "00020400-0000-0000-c000-000000000046")

    def get(obj, name, arg=None):
        return _dispatch(stack, obj, name, arg)

    if desk:
        buf = c.create_unicode_buffer(260)
        if desktop_path(None, 16, None, 0, buf) != 0:
            raise ValueError("Área de Trabalho indisponível")
        path = buf.value
        folder = get(shell, "NameSpace", 0)
    else:
        windows = get(shell, "Windows")
        matches = []
        for index in range(get(windows, "Count")):
            window = get(windows, "Item", index)
            if get(window, "HWND") == root:
                matches.append(window)
        if len(matches) != 1:
            raise ValueError("Janela ambígua")
        folder = get(get(matches[0], "Document"), "Folder")
        path = get(get(folder, "Self"), "Path")
    if item is not None:
        items = get(folder, "Items")
        found = False
        for index in range(get(items, "Count")):
            with ExitStack() as local:
                entry = _dispatch(local, items, "Item", index)
                if _dispatch(local, entry, "Name").casefold() != item.casefold():
                    continue
                if found or get(entry, "IsLink") or not get(entry, "IsFileSystem"):
                    raise ValueError("Item inválido ou ambíguo")
                found = True
                if get(entry, "IsFolder"):
                    path = get(entry, "Path")
        if not found:
            raise ValueError("Item não encontrado")
    path = Path(path)
    if not path.is_absolute() or len(path.drive) != 2 or not path.is_dir():
        raise ValueError("Destino local inválido")
    return path


def shell_folder(x, y):
    point = w.POINT(x, y)
    window = bind(user, "WindowFromPoint", P, w.POINT)(point)
    root = bind(user, "GetAncestor", P, P, I)(window, 2)
    name = c.create_unicode_buffer(128)
    if not root or not bind(user, "GetClassNameW", I, P, S, I)(root, name, len(name)):
        raise ValueError("Janela indisponível")
    if name.value not in ("Progman", "WorkerW", "CabinetWClass"):
        raise ValueError("Destino incompatível")
    with ExitStack() as stack:
        ole.CoInitializeEx(None, 0)
        stack.callback(c.windll.ole32.CoUninitialize)
        item = _hit(stack, point, root)
        return _folder(stack, root, name.value != "CabinetWClass", item)
