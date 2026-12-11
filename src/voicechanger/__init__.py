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
SETTINGS = Path.home() / "voicechanger-beatrice.bin"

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
    root.title("Voice Changer")
    status_label = tk.Label(root, text="Inactive")

    def run_or_stop():
        if stream.active:
            stream.stop()
            run_button["text"] = "RUN"
            status_label["text"] = "Inactive"
        else:
            stream.start()
            run_button["text"] = "STOP"
            status_label["text"] = "Active"

    def switch_voice():
        threading.Thread(target=center_beatrice_window).start()
        beatrice.show_editor()
        SETTINGS.write_bytes(beatrice.raw_state)

    tk.Label(root, text="Mic: " + sd.query_devices(mic)["name"]).pack()
    run_button = tk.Button(root, text="RUN", command=run_or_stop)
    run_button.pack()
    status_label.pack()
    tk.Button(root, text="SWITCH VOICE", command=switch_voice).pack()
    root.mainloop()
