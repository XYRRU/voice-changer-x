# Voice Changer X

A lightweight real-time voice changer for Windows. It runs [Beatrice 2](https://prj-beatrice.com/), an AI voice conversion plugin that works on the CPU, so no graphics card is needed. The converted voice comes out as a virtual microphone you can pick in any app.

Everything runs on your PC. The app never connects to the internet, and the installer adds a Windows Firewall rule that blocks it from doing so.

## Requirements

- Windows 10 or 11 (64-bit)
- A microphone
- [VB-Audio Virtual Cable](https://vb-audio.com/Cable/) (free)
- [Beatrice 2](https://prj-beatrice.com/) (free)

VB-Cable and Beatrice are separate projects with their own terms, so they are not included. Install them yourself, as described below.

## Install

1. **VB-Audio Virtual Cable.** Download it from [vb-audio.com/Cable](https://vb-audio.com/Cable/). Unzip it, right-click `VBCABLE_Setup_x64.exe`, choose **Run as administrator**, and click **Install Driver**. Restart your PC.
2. **Beatrice 2.** On [prj-beatrice.com](https://prj-beatrice.com/) (in Japanese), find the newest **Beatrice 2** version and click its **Windows** link. Unzip it and move the `beatrice_...` folder into `C:\Program Files\Common Files\VST3`. Create the `VST3` folder if it doesn't exist.
3. **Voice Changer X.** Download `VoiceChangerX-Setup.exe` from [Releases](https://github.com/XYRRU/voice-changer-x/releases/latest) and run it. Windows may show "Windows protected your PC", because the installer isn't signed. Click **More info**, then **Run anyway**.

If something is missing, Voice Changer X tells you what and links to it.

## Use

1. Open **Voice Changer X**.
2. Click **SWITCH VOICE**. In Beatrice's window, click **MODEL** at the top and open `beatrice_paraphernalia_jvs.toml`, in the `beatrice_paraphernalia_jvs` folder that came with Beatrice. Pick a voice under **VOICE**. Close the window with **Alt+F4**. Your choice is saved.
3. Click **RUN**. The status turns **ACTIVE**.
4. In the app where you want the changed voice, choose **CABLE Output (VB-Audio Virtual Cable)** as the microphone.
5. Click **STOP** to turn it off.

Other Beatrice 2 models work the same way: in step 2, open the model's `.toml` file. Follow the terms of Beatrice and of the voice model you use.

## Build from source

Needs [uv](https://docs.astral.sh/uv/) and, for the installer, [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
uv sync
uv run voice-changer-x                        # run from source
uv run pyinstaller --noconfirm VoiceChangerX.spec   # build dist\VoiceChangerX
ISCC.exe VoiceChangerX.iss                    # build dist\VoiceChangerX-Setup.exe
```

## License

[GPL-3.0-or-later](LICENSE). Voice Changer X uses [pedalboard](https://github.com/spotify/pedalboard) (GPL-3.0) to host Beatrice, and [sounddevice](https://github.com/spatialaudio/python-sounddevice) with PortAudio for audio.
