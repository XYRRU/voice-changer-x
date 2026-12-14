import ctypes
import ctypes.wintypes
import json
import os
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import font, messagebox

import numpy as np
import pedalboard
import sounddevice as sd

CABLE = "CABLE Input (VB-Audio Virtual Cable), Windows WASAPI"
VST3 = Path(os.environ["CommonProgramFiles"]) / "VST3"
# where Windows apps keep their settings
DATA = Path(os.environ["APPDATA"]) / "Voice Changer X"
SETTINGS = DATA / "beatrice.bin"
KEYS = DATA / "keys.json"
LOGO = Path(__file__).with_name("logo.png")
ICON = Path(__file__).with_name("logo.ico")

BLACK = "#000000"
GRAY = "#555555"
DIM = "#8a8a8a"
WHITE = "#ffffff"
GREEN = "#22c55e"
RED = "#e0263c"

CIRCLE = ""
MIC = ""
SQUARE = ""

MEASURE_SECONDS = 15
# Windows names keyboard keys itself, but not mouse buttons, and it names the
# left Shift, Ctrl and Alt without "LEFT" (the right ones get "RIGHT")
KEY_NAMES = {
    2: "RIGHT MOUSE",
    4: "MIDDLE MOUSE",
    5: "MOUSE 4",
    6: "MOUSE 5",
    0xA0: "LEFT SHIFT",
    0xA2: "LEFT CTRL",
    0xA4: "LEFT ALT",
}

user32 = ctypes.windll.user32
# types for the calls where ctypes' default (a 32-bit int) doesn't fit
user32.LoadImageW.restype = ctypes.c_void_p
user32.SendMessageW.argtypes = [
    ctypes.c_void_p,
    ctypes.c_uint,
    ctypes.c_void_p,
    ctypes.c_void_p,
]
user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
user32.GetAsyncKeyState.restype = ctypes.c_short


def place_beatrice_window(owner, closed):
    """Centers Beatrice's window on the screen and keeps it in front of the app."""
    while not closed.is_set():
        window = user32.FindWindowW(None, "Pedalboard")
        # Beatrice's window gets its size and a spot (top-left, title bar above
        # the screen) before it's shown, so move it once it's shown
        if window and user32.IsWindowVisible(window):
            rect = ctypes.wintypes.RECT()
            user32.GetWindowRect(window, ctypes.byref(rect))
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            x = max(0, (user32.GetSystemMetrics(0) - width) // 2)
            y = max(0, (user32.GetSystemMetrics(1) - height) // 2)
            # 0x0001 | 0x0004 = keep its size and stacking order, only move it
            user32.SetWindowPos(window, 0, x, y, 0, 0, 0x0001 | 0x0004)
            # owned by the app, like a dialog: always in front of it
            user32.SetWindowLongPtrW(window, -8, owner)  # -8 = the owner
            return
        time.sleep(0.01)


def speaking_pitch(samples):
    """The median pitch of the speech in 48 kHz mono samples, as a MIDI note
    (Beatrice's unit: 60 = 261.6 Hz), or None if there are under 3 s of speech.

    YIN method: a voiced sound repeats once per vocal-fold cycle, so the pitch
    is the shortest shift at which the sound nearly matches itself."""
    if len(samples) < 3 * 48000:
        return None
    rate, width, hop = 16000, 512, 160  # 32 ms windows, every 10 ms
    shortest, longest = rate // 500, rate // 60  # cycles of 500 Hz down to 60 Hz
    x = samples[: len(samples) // 3 * 3].reshape(-1, 3).mean(axis=1)  # to 16 kHz
    starts = range(0, len(x) - width - longest, hop)
    loudness = np.array([np.sqrt(np.mean(x[s : s + width] ** 2)) for s in starts])
    # below this: silence or breath (0.001 = -60 dB, for a muted mic's zeros)
    quiet = max(0.15 * np.percentile(loudness, 95), 0.001)
    pitches = []
    for start, level in zip(starts, loudness):
        if level < quiet:
            continue
        frame = x[start : start + width + longest]
        shifted = np.lib.stride_tricks.sliding_window_view(frame, width)
        diff = np.sum((shifted - frame[:width]) ** 2, axis=1)  # one per shift
        norm = np.ones(longest + 1)
        norm[1:] = (
            diff[1:]
            * np.arange(1, longest + 1)
            / np.maximum(np.cumsum(diff[1:]), 1e-12)
        )
        dips = np.flatnonzero(norm[shortest:] < 0.15)
        if not dips.size:
            continue  # no clear pitch: a consonant or noise
        shift = dips[0] + shortest
        while shift < longest and norm[shift + 1] < norm[shift]:
            shift += 1  # to the bottom of the dip
        pitches.append(69 + 12 * np.log2(rate / shift / 440))
    if len(pitches) * hop < 3 * rate:
        return None
    return float(np.median(pitches))


def main() -> None:
    # Check what the app needs. Any Beatrice version works; if there are
    # several, the last by folder name is used.
    plugins = sorted(VST3.glob("**/beatrice*.vst3/Contents/x86_64-win/*.vst3"))
    wasapi = next(api for api in sd.query_hostapis() if api["name"] == "Windows WASAPI")
    mic = wasapi["default_input_device"]
    missing = []  # (what, download page, note)
    if not any(d["name"].startswith("CABLE Input") for d in sd.query_devices()):
        missing.append(
            (
                "VB-Audio Virtual Cable",
                "https://vb-audio.com/Cable/",
                "Restart your PC after installing it",
            )
        )
    if not plugins:
        missing.append(
            ("Beatrice 2", "https://prj-beatrice.com/", f"Unzip it into {VST3}")
        )
    if mic < 0:
        missing.append(("A microphone", None, "Plug one in"))

    if not missing:
        # One copy at a time: two would fight over the mic and the cable.
        # Opening it again brings the running window to the front instead.
        # Checked only now, so an open setup screen doesn't block a new start.
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW(None, False, "VoiceChangerX")
        if ctypes.get_last_error() == 183:  # 183 = the mutex already exists
            window = user32.FindWindowW("TkTopLevel", "Voice Changer X")
            user32.ShowWindow(window, 9)  # 9 = restore if minimized
            user32.SetForegroundWindow(window)
            return

        DATA.mkdir(exist_ok=True)
        beatrice = pedalboard.load_plugin(str(plugins[-1]))
        if SETTINGS.exists():
            beatrice.raw_state = SETTINGS.read_bytes()
        # shared with the audio thread, which reads it every 10 ms
        voice = {"on": False, "held": False, "was_on": False, "recording": None}

        def convert(indata, outdata, frames, time_info, status):
            on = voice["on"] or voice["held"]
            if on:
                # reset when just switched on, so no old audio plays
                reset = not voice["was_on"]
                outdata[:] = beatrice.process(indata.T, 48000, reset=reset).T
            else:
                outdata[:] = indata  # the normal voice, to both cable channels
            voice["was_on"] = on
            # read once: the app can end the recording between two reads
            recording = voice["recording"]
            if recording is not None:
                recording.append(indata[:, 0].copy())

        stream = sd.Stream(
            device=(mic, CABLE),
            samplerate=48000,
            channels=(1, 2),  # 1 mic channel works with any mic; the cable takes 2
            latency="low",
            callback=convert,
            # let Windows convert if the mic or cable isn't set to 48 kHz
            extra_settings=sd.WasapiSettings(auto_convert=True),
        )
        # always on: INACTIVE passes the normal voice, so apps can keep the cable
        stream.start()

    root = tk.Tk()
    root.title("Voice Changer X")
    root.configure(bg=BLACK, padx=32, pady=18)
    root.resizable(False, False)
    root.iconbitmap(default=ICON)
    logo = tk.PhotoImage(file=LOGO)

    # dark title bar (Windows attribute 20 = use dark mode)
    root.update()
    window = user32.GetParent(root.winfo_id())
    dark = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 20, ctypes.byref(dark), 4)

    # Give Windows exact-size icons from logo.ico: 16 px for the title bar and
    # 24 px for the taskbar. Otherwise it shrinks one 32 px icon for both.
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

    if missing:
        tk.Label(
            root,
            text="Voice Changer X needs:",
            font=("Segoe UI", 10),
            fg=WHITE,
            bg=BLACK,
        ).pack()
        for what, url, note in missing:
            label = tk.Label(
                root,
                text=what,
                font=("Segoe UI", 10, "underline" if url else "normal"),
                fg=WHITE,
                bg=BLACK,
                cursor="hand2" if url else "",
            )
            label.pack(pady=(10, 0))
            if url:
                label.bind("<Button-1>", lambda event, url=url: webbrowser.open(url))
            tk.Label(root, text=note, font=("Segoe UI", 9), fg=DIM, bg=BLACK).pack()
        tk.Label(
            root,
            text="Then open Voice Changer X again.",
            font=("Segoe UI", 10),
            fg=WHITE,
            bg=BLACK,
        ).pack(pady=(14, 0))
        root.mainloop()
        return

    # Shapes come from Windows' icon font, which Windows draws smoothly.
    # A colored circle with a slightly smaller dark circle on top = a thin ring.
    # Windows 10 lacks Segoe Fluent Icons; its older icon font has the same shapes.
    icons = "Segoe Fluent Icons"
    if icons not in font.families():
        icons = "Segoe MDL2 Assets"
    canvas = tk.Canvas(
        root, width=130, height=130, bg=BLACK, highlightthickness=0, cursor="hand2"
    )
    ring = canvas.create_text(65, 65, text=CIRCLE, font=(icons, -118))
    canvas.create_text(65, 65, text=CIRCLE, font=(icons, -112), fill="#0a0a0a")
    mic_icon = canvas.create_text(65, 55, text=MIC, font=(icons, -26))
    stop_icon = canvas.create_text(65, 55, text=SQUARE, font=(icons, -20))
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

    def button(text, size=10):
        # a label with a thin border that lights up under the mouse
        label = tk.Label(
            root,
            text=text,
            font=("Segoe UI", size),
            fg=WHITE,
            bg=BLACK,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=GRAY,
            pady=4,
        )
        label.bind("<Enter>", lambda event: label.config(highlightbackground=WHITE))
        label.bind("<Leave>", lambda event: label.config(highlightbackground=GRAY))
        return label

    # all buttons as wide as the widest (fill="x")
    switch_label = button("SWITCH VOICE")
    switch_label.pack(fill="x")
    measure_label = button("AUTO-SET MY PITCH")
    measure_label.pack(fill="x", pady=(6, 0))
    titles = {"toggle": "RUN/STOP KEY", "hold": "PUSH-TO-TALK KEY"}
    key_labels = {which: button("", 9) for which in titles}
    for which in titles:
        # wide enough for any key name, so the window keeps its size
        key_labels[which].config(width=28)
    key_labels["toggle"].pack(fill="x", pady=(14, 0))
    key_labels["hold"].pack(fill="x", pady=(6, 0))
    # shown under a key while it's being set
    esc_hint = tk.Label(
        root, text="or Esc for no key", font=("Segoe UI", 9), fg=DIM, bg=BLACK
    )

    hovered = False
    painted = None  # the ACTIVE state the button last showed
    choosing = None  # which key is being set
    toggle_was_down = False

    def paint():
        nonlocal painted
        active = painted = voice["on"] or voice["held"]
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

    def hover(state):
        nonlocal hovered
        hovered = state
        paint()

    def run_or_stop(event):
        voice["on"] = not voice["on"]
        paint()

    def switch_voice(event):
        closed = threading.Event()
        threading.Thread(target=place_beatrice_window, args=(window, closed)).start()
        # like any dialog: the app takes no clicks until Beatrice's window closes
        root.attributes("-disabled", True)
        try:
            beatrice.show_editor()
        finally:
            closed.set()
            root.attributes("-disabled", False)
            root.focus_force()  # Windows moved the focus away while disabled
        save_settings()

    def save_settings():
        # Beatrice takes changed settings in with the next audio it processes,
        # and none goes through it while INACTIVE: give it a moment of silence
        beatrice.process(np.zeros((1, 480), np.float32), 48000, reset=False)
        SETTINGS.write_bytes(beatrice.raw_state)

    def measure(event):
        if voice["recording"] is None and messagebox.askokcancel(
            "Auto-set my pitch",
            f"After you click OK, talk normally for {MEASURE_SECONDS} seconds.\n\n"
            "Voice Changer X then sets Beatrice's Average Source Pitch to the pitch "
            "of your voice, and Pitch Shift to match the chosen voice. This "
            "replaces your current settings: Average Source Pitch "
            f"{beatrice.average_source_pitch:.2f}, Pitch Shift "
            f"{beatrice.pitch_shift_st:.2f}.",
            parent=root,
        ):
            voice["recording"] = []
            count_down(MEASURE_SECONDS)

    def count_down(seconds):
        if seconds:
            measure_label.config(text=f"TALK NORMALLY... {seconds}")
            root.after(1000, count_down, seconds - 1)
            return
        chunks, voice["recording"] = voice["recording"], None
        pitch = speaking_pitch(np.concatenate(chunks)) if chunks else None
        if pitch is None:
            measure_label.config(text="TOO QUIET, TRY AGAIN")
        else:
            # Set Beatrice the way its own sliders do: your pitch, then the
            # shift from it to the chosen voice's average pitch.
            beatrice.lock = "Average Source Pitch"
            beatrice.average_source_pitch = pitch
            number = beatrice.voice.removeprefix("ID ")
            # None in morphing mode, 0 before a model is loaded
            target = getattr(beatrice, f"speaker_{number}", None)
            if target:
                beatrice.pitch_shift_st = max(-24.0, min(24.0, target - pitch))
            save_settings()
            # Beatrice rounds to 0.25 steps
            measure_label.config(text=f"PITCH SET: {beatrice.average_source_pitch:.2f}")
        root.after(4000, lambda: measure_label.config(text="AUTO-SET MY PITCH"))

    # Keys work while other apps are in front: the app checks every 20 ms
    # whether they're down. It only reads them; other apps still get every key.
    keys = json.loads(KEYS.read_text()) if KEYS.exists() else {"toggle": 0, "hold": 0}

    def down(key):
        return key and user32.GetAsyncKeyState(key) & 0x8000

    def show_key(which):
        key = keys[which]
        if not key:
            name = "NONE"
        elif key in KEY_NAMES:
            name = KEY_NAMES[key]
        else:
            # Windows names a key by its scan code, in the keyboard's language.
            # Some keys share a scan code with a number pad key; an "extended"
            # flag tells them apart. 4 = return that flag as a 0xE0 prefix.
            # Windows leaves it off arrows, Home, Insert, etc. (0x21-0x2E).
            scan = user32.MapVirtualKeyW(key, 4)
            extended = scan >> 8 == 0xE0 or 0x21 <= key <= 0x2E
            buffer = ctypes.create_unicode_buffer(32)
            user32.GetKeyNameTextW((scan & 0xFF) << 16 | extended << 24, buffer, 32)
            name = buffer.value.upper()
            if not name:  # Windows has no names for F13-F24 (0x7C-0x87)
                name = f"F{key - 0x6F}" if 0x7C <= key <= 0x87 else f"KEY {key}"
        key_labels[which].config(text=f"{titles[which]}: {name}")

    def choose_key(which):
        nonlocal choosing
        if choosing:
            show_key(choosing)  # clicked one key, then the other
        choosing = which
        key_labels[which].config(text=f"{titles[which]}: PRESS A KEY")
        esc_hint.pack(after=key_labels[which])

    def check_keys():
        nonlocal choosing, toggle_was_down
        if choosing:
            # from 2: 1 is the left mouse button, which clicks this window.
            # 0x10-0x12 mean Shift, Ctrl or Alt on either side; skip them so
            # the left or right one is saved.
            key = next(
                (k for k in range(2, 255) if not 0x10 <= k <= 0x12 and down(k)), None
            )
            if key:
                keys[choosing] = 0 if key == 0x1B else key  # 0x1B = Esc
                KEYS.write_text(json.dumps(keys))
                show_key(choosing)
                esc_hint.pack_forget()
                choosing = None
                toggle_was_down = True  # a new toggle key acts on its next press
        else:
            toggle_down = bool(down(keys["toggle"]))
            if toggle_down and not toggle_was_down:
                voice["on"] = not voice["on"]
            toggle_was_down = toggle_down
            voice["held"] = bool(down(keys["hold"]))
        if (voice["on"] or voice["held"]) != painted:
            paint()
        root.after(20, check_keys)

    canvas.bind("<Enter>", lambda event: hover(True))
    canvas.bind("<Leave>", lambda event: hover(False))
    canvas.bind("<Button-1>", run_or_stop)
    switch_label.bind("<Button-1>", switch_voice)
    measure_label.bind("<Button-1>", measure)
    for which in titles:
        show_key(which)
        # on release: a mouse button still down would be taken as the new key
        # (left-handed mice swap the buttons, so the click isn't always skipped)
        key_labels[which].bind(
            "<ButtonRelease-1>", lambda event, w=which: choose_key(w)
        )
    paint()
    check_keys()
    root.mainloop()
