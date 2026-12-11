from pedalboard.io import AudioStream

MIC = "Microphone (Realtek(R) Audio)"
CABLE = "CABLE Input (VB-Audio Virtual Cable)"


def main() -> None:
    stream = AudioStream(MIC, CABLE, sample_rate=48000)
    print("Voice changer running. Press Ctrl+C to stop.")
    stream.run()
