from pathlib import Path

import pedalboard
import sounddevice as sd

MIC = "Microphone (Realtek(R) Audio), Windows WASAPI"
CABLE = "CABLE Input (VB-Audio Virtual Cable), Windows WASAPI"
BEATRICE = r"C:\Program Files\Common Files\VST3\beatrice_2.0.0-rc.3\beatrice_2.0.0-rc.3.vst3\Contents\x86_64-win\beatrice_2.0.0-rc.3.vst3"
SETTINGS = Path.home() / "voicechanger-beatrice.bin"

beatrice = pedalboard.load_plugin(BEATRICE)


def convert(indata, outdata, frames, time, status):
    outdata[:] = beatrice.process(indata.T, 48000, reset=False).T


def main() -> None:
    if SETTINGS.exists():
        beatrice.raw_state = SETTINGS.read_bytes()
    with sd.Stream(
        device=(MIC, CABLE),
        samplerate=48000,
        channels=2,
        latency="low",
        callback=convert,
    ):
        print("Voice changer running. Close the Beatrice window to stop.")
        beatrice.show_editor()
    SETTINGS.write_bytes(beatrice.raw_state)
