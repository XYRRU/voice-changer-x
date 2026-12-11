import sounddevice as sd

MIC = "Microphone (Realtek(R) Audio), Windows WASAPI"
CABLE = "CABLE Input (VB-Audio Virtual Cable), Windows WASAPI"


def passthrough(indata, outdata, frames, time, status):
    outdata[:] = indata


def main() -> None:
    with sd.Stream(
        device=(MIC, CABLE),
        samplerate=48000,
        channels=2,
        latency="low",
        callback=passthrough,
    ):
        input("Voice changer running. Press Enter to stop.")
