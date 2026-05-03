from __future__ import annotations

import ctypes
import logging
import os
import platform


_x11_display: int | None = None
_x11_lib: ctypes.CDLL | None = None
_xext_lib: ctypes.CDLL | None = None
_shape_warning_logged = False
_shape_extension_checked = False
_shape_extension_available = False


def set_click_through(window_id: int, enabled: bool, logger: logging.Logger) -> None:
    if platform.system() != "Windows":
        if enabled:
            logger.warning("Click-through is only available when running as native Windows Python")
        return

    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        get_window_long = user32.GetWindowLongW
        set_window_long = user32.SetWindowLongW
        set_layered_window = user32.SetLayeredWindowAttributes
        get_window_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_window_long.restype = ctypes.c_long
        set_window_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        set_window_long.restype = ctypes.c_long

        hwnd = wintypes.HWND(window_id)
        gwl_exstyle = -20
        ws_ex_layered = 0x00080000
        ws_ex_transparent = 0x00000020
        lwa_alpha = 0x00000002

        style = get_window_long(hwnd, gwl_exstyle)
        if enabled:
            style |= ws_ex_layered | ws_ex_transparent
            set_window_long(hwnd, gwl_exstyle, style)
            set_layered_window(hwnd, 0, 255, lwa_alpha)
        else:
            style &= ~ws_ex_transparent
            set_window_long(hwnd, gwl_exstyle, style)
    except Exception:
        logger.exception("Failed to update click-through window style")


def set_x11_window_shape(
    window_id: int,
    mask_data: bytes,
    width: int,
    height: int,
    logger: logging.Logger,
) -> bool:
    """Clip an X11 window to a 1-bit alpha mask.

    Tk's `-transparentcolor` is not reliable under WSLg/Xwayland. XShape is a
    cheap compositor-level fallback that removes the rectangular key-color area.
    """

    if platform.system() != "Linux" or not os.environ.get("DISPLAY"):
        return False
    if width <= 0 or height <= 0 or not mask_data:
        return False

    try:
        x11, xext, display = _load_xshape()
        if not display:
            return False
        if not _has_shape_extension(xext, display):
            return False

        bitmap_buffer = ctypes.create_string_buffer(mask_data)
        pixmap = x11.XCreateBitmapFromData(
            ctypes.c_void_p(display),
            ctypes.c_ulong(window_id),
            ctypes.cast(bitmap_buffer, ctypes.c_char_p),
            ctypes.c_uint(width),
            ctypes.c_uint(height),
        )
        if not pixmap:
            return False

        try:
            shape_bounding = 0
            shape_clip = 1
            shape_set = 0
            xext.XShapeCombineMask(
                ctypes.c_void_p(display),
                ctypes.c_ulong(window_id),
                ctypes.c_int(shape_bounding),
                ctypes.c_int(0),
                ctypes.c_int(0),
                ctypes.c_ulong(pixmap),
                ctypes.c_int(shape_set),
            )
            xext.XShapeCombineMask(
                ctypes.c_void_p(display),
                ctypes.c_ulong(window_id),
                ctypes.c_int(shape_clip),
                ctypes.c_int(0),
                ctypes.c_int(0),
                ctypes.c_ulong(pixmap),
                ctypes.c_int(shape_set),
            )
            x11.XFlush(ctypes.c_void_p(display))
            x11.XSync(ctypes.c_void_p(display), ctypes.c_bool(False))
        finally:
            x11.XFreePixmap(ctypes.c_void_p(display), ctypes.c_ulong(pixmap))
        return True
    except Exception as exc:
        _log_shape_warning_once(logger, exc)
        return False


def _load_xshape() -> tuple[ctypes.CDLL, ctypes.CDLL, int | None]:
    global _x11_display, _x11_lib, _xext_lib

    if _x11_lib is None:
        _x11_lib = ctypes.CDLL("libX11.so.6")
        _x11_lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        _x11_lib.XOpenDisplay.restype = ctypes.c_void_p
        _x11_lib.XCreateBitmapFromData.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_char_p,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        _x11_lib.XCreateBitmapFromData.restype = ctypes.c_ulong
        _x11_lib.XFreePixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        _x11_lib.XFlush.argtypes = [ctypes.c_void_p]
        _x11_lib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_bool]

    if _xext_lib is None:
        _xext_lib = ctypes.CDLL("libXext.so.6")
        _xext_lib.XShapeQueryExtension.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
        ]
        _xext_lib.XShapeQueryExtension.restype = ctypes.c_bool
        _xext_lib.XShapeCombineMask.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_ulong,
            ctypes.c_int,
        ]

    if _x11_display is None:
        display = _x11_lib.XOpenDisplay(None)
        _x11_display = int(display) if display else None

    return _x11_lib, _xext_lib, _x11_display


def _has_shape_extension(xext: ctypes.CDLL, display: int) -> bool:
    global _shape_extension_checked, _shape_extension_available

    if _shape_extension_checked:
        return _shape_extension_available

    event_base = ctypes.c_int()
    error_base = ctypes.c_int()
    _shape_extension_available = bool(
        xext.XShapeQueryExtension(
            ctypes.c_void_p(display),
            ctypes.byref(event_base),
            ctypes.byref(error_base),
        )
    )
    _shape_extension_checked = True
    return _shape_extension_available


def _log_shape_warning_once(logger: logging.Logger, exc: Exception) -> None:
    global _shape_warning_logged
    if _shape_warning_logged:
        return
    _shape_warning_logged = True
    logger.warning("X11 shape transparency is unavailable: %s", exc)
