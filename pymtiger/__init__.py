"""API pública com carregamento sob demanda."""
from importlib import import_module as _import_module
from typing import TYPE_CHECKING as _TYPE_CHECKING

# Carregue o submódulo antes de expor a função pública de mesmo nome.
from . import gradient as _gradient_module
from .core import DARK, LIGHT, VIOLET, Signal, Theme, gradient

if _TYPE_CHECKING:
    from .analytics import BloomFilter, MovingAverage, RunningStats
    from .borders import Border
    from .ui import Button, Tooltip
    from .layout import Panel
    from .icons import Icon, Icon3D, ICON_GROUPS, ICON_NAMES
    from .picture import Picture
    from .controls import Toggle
    from .effects import Bloom, LiquidGlass, PointerGloss, Glass, Gloss, Glow, Metal, Reflection, Gradient, InnerShadow, Shimmer, Material3D
    from .layout import Screen, Row, AdaptiveRow, Column, Grid, Card, Table, Progress
    from .scene import Scene3D, Mesh, Light3D
    from .process import Equipment, FillController, Selector
    from .telemetry import Sample, Telemetry, Transition, Inbox, InboxStats
    from .streams import AnalyzedTelemetry, read_samples, write_samples
    from .datastream import DataStream, StreamStats
    from .serialio import SerialPort, serial_ports
    from .usbio import USBDevice
    from .modbus import ModbusClient, ModbusError, poll_modbus
    from .archive import SampleArchive
    from .drawing import Drawing, Command
    from .slides import Slides
    from .dashboard import Dashboard
    from .widgets import Instrument, Gauge, Metric, Tank, Trend, ICONS, Histogram, Heatmap, Sparkline
    from .plot import LivePlot, PlotRange, StartUnavailableError
    from .scope import ScopeTrigger, scope_html
    from .desktop_scope import DesktopScope
    from .property_editor import PropertyEditor, PropertySpec
    from .designer import LayoutDesigner, LayoutGeometry

_EXPORTS = {
    "analytics": "BloomFilter MovingAverage RunningStats",
    "borders": "Border",
    "ui": "Button Tooltip",
    "icons": "Icon Icon3D ICON_GROUPS ICON_NAMES",
    "picture": "Picture",
    "controls": "Toggle",
    "effects": "Bloom LiquidGlass PointerGloss Glass Gloss Glow Metal Reflection Gradient InnerShadow Shimmer Material3D",
    "layout": "Panel Screen Row AdaptiveRow Column Grid Card Table Progress",
    "scene": "Scene3D Mesh Light3D",
    "process": "Equipment FillController Selector",
    "telemetry": "Sample Telemetry Transition Inbox InboxStats",
    "streams": "AnalyzedTelemetry read_samples write_samples",
    "datastream": "DataStream StreamStats",
    "serialio": "SerialPort serial_ports",
    "usbio": "USBDevice",
    "modbus": "ModbusClient ModbusError poll_modbus",
    "archive": "SampleArchive",
    "drawing": "Drawing Command",
    "slides": "Slides",
    "dashboard": "Dashboard",
    "widgets": "Instrument Gauge Metric Tank Trend ICONS Histogram Heatmap Sparkline",
    "plot": "LivePlot PlotRange StartUnavailableError",
    "scope": "ScopeTrigger scope_html",
    "desktop_scope": "DesktopScope",
    "property_editor": "PropertyEditor PropertySpec",
    "designer": "LayoutDesigner LayoutGeometry",
}
_MODULE_FOR = {name: module for module, names in _EXPORTS.items() for name in names.split()}
_SUBMODULES = set(_EXPORTS) | {"core", "colors", "icon_catalog", "png", "repaint", "svg", "table_data"}


def __getattr__(name):
    if name in _SUBMODULES:
        return _import_module("." + name, __name__)
    module = _MODULE_FOR.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(_import_module("." + module, __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | _SUBMODULES | set(__all__))


__all__ = ["Border", "Panel", "Button", "Tooltip", "Icon", "Icon3D", "ICON_GROUPS", "ICON_NAMES", "Picture", "Drawing", "Command", "Slides", "Dashboard", "Instrument", "DARK", "LIGHT", "VIOLET", "Signal", "Theme", "gradient",
           "Gauge", "Metric", "Tank", "Trend", "ICONS", "Toggle", "LivePlot", "PlotRange", "Heatmap",
           "StartUnavailableError", "ScopeTrigger", "scope_html", "DesktopScope",
           "PropertyEditor", "PropertySpec",
           "LayoutDesigner",
           "LayoutGeometry",
           "MovingAverage", "RunningStats", "Histogram", "Sparkline",
           "AnalyzedTelemetry", "SampleArchive", "read_samples", "write_samples",
           "DataStream", "StreamStats",
           "SerialPort", "serial_ports", "USBDevice", "ModbusClient", "ModbusError", "poll_modbus",
           "Bloom", "LiquidGlass", "PointerGloss", "Glass", "Gloss", "Glow", "Metal", "Reflection", "Gradient", "InnerShadow", "Shimmer", "Material3D",
           "BloomFilter", "Equipment", "FillController", "Selector", "Sample", "Telemetry", "Transition", "Inbox", "InboxStats",
           "Screen", "Row", "AdaptiveRow", "Column", "Grid", "Card", "Table", "Progress", "Scene3D", "Mesh", "Light3D"]
