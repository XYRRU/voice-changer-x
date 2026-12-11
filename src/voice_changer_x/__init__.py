import ctypes
import ctypes.wintypes
import threading
import time
import tkinter as tk
from pathlib import Path

import pedalboard
import sounddevice as sd

CABLE = "CABLE Input (VB-Audio Virtual Cable), Windows WASAPI"
BEATRICE = r"C:\Program Files\Common Files\VST3\beatrice_2.0.0-rc.3\beatrice_2.0.0-rc.3.vst3\Contents\x86_64-win\beatrice_2.0.0-rc.3.vst3"
SETTINGS = Path.home() / "voice-changer-x-beatrice.bin"
LOGO = Path(__file__).with_name("logo.png")
ICON = Path(__file__).with_name("logo.ico")

BLACK = "#000000"
GRAY = "#555555"
DIM = "#8a8a8a"
WHITE = "#ffffff"
GREEN = "#22c55e"
RED = "#e0263c"

ICONS = "Segoe Fluent Icons"
CIRCLE = "\uea3b"
MIC = "\ue720"
SQUARE = "\ue73b"

beatrice = pedalboard.load_plugin(BEATRICE)
if SETTINGS.exists():
    beatrice.raw_state = SETTINGS.read_bytes()

wasapi = next(api for api in sd.query_hostapis() if api["name"] == "Windows WASAPI")
mic = wasapi["default_input_device"]


def convert(indata, outdata, frames, time_info, status):
    outdata[:] = beatrice.process(indata.T, 48000, reset=False).T


stream = sd.Stream(
    device=(mic, CABLE),
    samplerate=48000,
    channels=2,
    latency="low",
    callback=convert,
)


def center_beatrice_window():
    user32 = ctypes.windll.user32
    for _ in range(50):
        window = user32.FindWindowW(None, "Pedalboard")
        if window:
            rect = ctypes.wintypes.RECT()
            user32.GetWindowRect(window, ctypes.byref(rect))
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            x = max(0, (user32.GetSystemMetrics(0) - width) // 2)
            y = max(0, (user32.GetSystemMetrics(1) - height) // 2)
            # 0x0001 | 0x0004 = keep its size and stacking order, only move it
            user32.SetWindowPos(window, 0, x, y, 0, 0, 0x0001 | 0x0004)
            return
        time.sleep(0.1)


def main() -> None:
    root = tk.Tk()
    root.title("Voice Changer X")
    root.configure(bg=BLACK, padx=48, pady=18)
    root.resizable(False, False)
    root.iconbitmap(default=ICON)
    logo = tk.PhotoImage(file=LOGO)

    # dark title bar (Windows attribute 20 = use dark mode)
    root.update()
    window = ctypes.windll.user32.GetParent(root.winfo_id())
    dark = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 20, ctypes.byref(dark), 4)

    # Give Windows exact-size icons from logo.ico: 16 px for the title bar and
    # 24 px for the taskbar. Otherwise it shrinks one 32 px icon for both.
    user32 = ctypes.windll.user32
    handle = ctypes.c_void_p
    user32.LoadImageW.restype = handle
    user32.SendMessageW.argtypes = [handle, ctypes.c_uint, handle, handle]
    for kind, size in ((0, 16), (1, 24)):  # kind 0 = small icon, 1 = big icon
        # 1 = load an icon, 0x10 = from a file
        icon = user32.LoadImageW(None, str(ICON), 1, size, size, 0x10)
        user32.SendMessageW(window, 0x80, kind, icon)  # 0x80 = set the icon

    # name and logo as one label (logo.png's 2 px left edge sets the gap)
    tk.Label(
        root,
        image=logo,
        text="Voice Changer",
        compound="right",
        font=("Palatino Linotype", 16, "italic"),
        fg=WHITE,
        bg=BLACK,
    ).pack(pady=(0, 10))

    # Shapes come from Windows' icon font, which Windows draws smoothly.
    # A colored circle with a slightly smaller dark circle on top = a thin ring.
    canvas = tk.Canvas(
        root, width=130, height=130, bg=BLACK, highlightthickness=0, cursor="hand2"
    )
    ring = canvas.create_text(65, 65, text=CIRCLE, font=(ICONS, -118))
    canvas.create_text(65, 65, text=CIRCLE, font=(ICONS, -112), fill="#0a0a0a")
    mic_icon = canvas.create_text(65, 55, text=MIC, font=(ICONS, -26))
    stop_icon = canvas.create_text(65, 55, text=SQUARE, font=(ICONS, -20))
    button_text = canvas.create_text(65, 85, font=("Segoe UI", 10))
    canvas.pack()

    status_label = tk.Label(root, font=("Segoe UI", 10), bg=BLACK)
    status_label.pack(pady=(6, 2))
    tk.Label(
        root,
        text=sd.query_devices(mic)["name"],
        font=("Segoe UI", 9),
        fg=DIM,
        bg=BLACK,
    ).pack(pady=(0, 12))
    switch_label = tk.Label(
        root,
        text="SWITCH VOICE",
        font=("Segoe UI", 10, "underline"),
        fg=WHITE,
        bg=BLACK,
        cursor="hand2",
    )
    switch_label.pack()

    def paint(hovered):
        active = stream.active
        if hovered:
            color = RED if active else GREEN
            canvas.itemconfig(ring, fill=color)
        else:
            color = WHITE
            canvas.itemconfig(ring, fill=GREEN if active else GRAY)
        canvas.itemconfig(mic_icon, fill=color, state="hidden" if active else "normal")
        canvas.itemconfig(stop_icon, fill=color, state="normal" if active else "hidden")
        canvas.itemconfig(button_text, fill=color, text="STOP" if active else "RUN")
        status_label.config(
            text="ACTIVE" if active else "INACTIVE", fg=GREEN if active else RED
        )

    def run_or_stop(event):
        if stream.active:
            stream.stop()
        else:
            stream.start()
        paint(True)

    def switch_voice(event):
        threading.Thread(target=center_beatrice_window).start()
        beatrice.show_editor()
        SETTINGS.write_bytes(beatrice.raw_state)

    canvas.bind("<Enter>", lambda event: paint(True))
    canvas.bind("<Leave>", lambda event: paint(False))
    canvas.bind("<Button-1>", run_or_stop)
    switch_label.bind("<Button-1>", switch_voice)
    paint(False)
    root.mainloop()
