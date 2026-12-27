"""Repintura e transições dos controles próprios."""
from .drawing import Command, Drawing
from math import ceil, floor
from .colors import mix


CURVES = ("linear", "ease-in", "ease-out", "ease-in-out")


def easing(progress, curve):
    t = min(1, max(0, progress))
    if curve == "linear":
        return t
    if curve == "ease-in":
        return t ** 3
    if curve == "ease-out":
        return 1 - (1 - t) ** 3
    if curve == "ease-in-out":
        return t * t * (3 - 2 * t)
    raise ValueError("Curva de animação inválida")


BOXES = ("rect", "overlay", "shadow", "smooth_gradient")


def padding(cmd):
    if cmd.operation == "shadow":
        return 3 * cmd.args[7] + 2
    return cmd.args[-1] + 1 if cmd.operation == "rect" else 2


def _bounds(cmd):
    if cmd.operation in ("circle", "ellipse"):
        x, y, rx = cmd.args[:3]
        ry = rx if cmd.operation == "circle" else cmd.args[3]
        return x-rx, y-ry, 2*rx, 2*ry
    if cmd.operation == "segment":
        x, y, u, v = cmd.args[:4]
        return min(x, u), min(y, v), abs(u-x), abs(v-y)
    return cmd.args[:4]


def needs_backdrop(frame):
    from .effects import Bloom, Glass, Reflection
    return any(cmd.operation == "effect" and isinstance(cmd.args[-1], (Bloom, Glass, Reflection))
               for cmd in frame.commands)


def damage(before, after):
    """Une os limites antigos e novos das formas alteradas."""
    full = (0, 0, after.width, after.height)
    if (before.width, before.height) != full[2:]:
        return full
    region = getattr(after, "slide_region", None)
    previous = getattr(before, "slide_region", None)
    if region and previous:
        first, end, bounds = region
        old_first, old_end, old_bounds = previous
        if (bounds == old_bounds and first == old_first
                and before.commands[:first] == after.commands[:first]
                and before.commands[old_end:] == after.commands[end:]
                and not needs_backdrop(after) and not needs_backdrop(before)):
            if before.commands[first:old_end] == after.commands[first:end]:
                return None
            return bounds
    if len(before.commands) != len(after.commands):
        return full
    left, top, right, bottom = after.width, after.height, 0, 0
    for old, new in zip(before.commands, after.commands):
        if old is new or old == new:
            continue
        if old.operation != new.operation or old.operation not in BOXES + ("circle", "ellipse", "segment", "effect"):
            return full
        for cmd in (old, new):
            x, y, width, height = _bounds(cmd)
            pad = abs(cmd.args[5])+2 if cmd.operation == "segment" else padding(cmd)
            left, top = min(left, x-pad), min(top, y-pad)
            right, bottom = max(right, x+width+pad), max(bottom, y+height+pad)
    left, top = max(0, left), max(0, top)
    right, bottom = min(after.width, right), min(after.height, bottom)
    if left < right and top < bottom:
        if needs_backdrop(after) or needs_backdrop(before):
            return full
        return floor(left), floor(top), ceil(right), ceil(bottom)


def interpolate(start, end, progress, curve="ease-out"):
    if progress >= 1:
        return end
    if progress <= 0:
        return start
    amount = easing(progress, curve)
    frame = Drawing(end.width, end.height)
    frame.commands = end.commands.copy()
    for i, (a, b) in enumerate(zip(start.commands, end.commands)):
        if a is b or a == b or a.operation != b.operation or a.operation not in BOXES:
            continue
        args = list(b.args)
        if b.operation == "smooth_gradient":
            for index in range(8):
                first, last = a.args[index], b.args[index]
                if index in (4, 5):
                    args[index] = mix(first, last, amount)
                else:
                    value = first + (last - first) * amount
                    args[index] = round(value) if index < 4 else value
            frame.commands[i] = Command(b.operation, tuple(args))
            continue
        for index in (0, 1, 2, 3, 5):
            first, last = a.args[index], b.args[index]
            if first != last:
                args[index] = round(first + (last-first)*amount)
        if b.operation == "shadow":
            args[7] = round(a.args[7] + (b.args[7] - a.args[7]) * amount)
        if b.operation != "rect":
            args[6] = a.args[6] + (b.args[6] - a.args[6]) * amount
        for index in ((4, 6) if b.operation == "rect" else (4,)):
            first, last = a.args[index], b.args[index]
            if first and last and first != last:
                args[index] = mix(first, last, amount)
        frame.commands[i] = Command(b.operation, tuple(args))
    return frame
