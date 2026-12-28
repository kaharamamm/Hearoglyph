# The assistant

A second section of Hearoglyph. It listens to the other side of a call, [Claude](https://claude.com/product/claude-code) writes the answer from what you told it, and your own cloned voice says it.

It is new. It has been tested with a second program as the other side, not yet in many real calls, and on one computer (Windows 11, RTX 4060 Ti 16 GB).

## Set it up

You need an NVIDIA card with 8 GB of memory, and room for about 15 GB on the drive Hearoglyph is on. Without an NVIDIA card the section does not show.

![The set-up page: listening and speaking, Claude Code, your voice, virtual microphone](media/hearoglyph-assistant-setup.png)

Open **Assistant** at the top of the window. One line for each thing it needs:

1. **Listening and speaking.** Press **Install**. It downloads up to 8 GB from the official sources, checks it, and installs the voice tool into Hearoglyph's own folder. You can keep writing along meanwhile, or stop and go on later.
2. **[Claude Code](https://code.claude.com/docs/en/setup)**, with your own account. Anthropic's terms ask for an API key when Claude is part of a product or service, so use one if it answers your customers.
3. **Your voice.** Read the short texts aloud. The sixth one becomes the voice.
4. **[VB-CABLE](https://vb-audio.com/Cable/)**, the virtual microphone the other side hears it through. Its setup makes the cable Windows' default speaker and microphone; choose your own again in Windows' sound settings. Without it, only you hear the answers.

Write your name, then press **Start**.

## Use it

1. In the call app, choose **CABLE Output** as the microphone. Leave the speaker as it is.
2. **Voice**: choose your microphone.
3. **Knowledge**: add PDF, Word, Excel, CSV or text files, or write notes. A scanned PDF has no text to read.
4. Choose who to listen to, and turn on the switch.

| | What it does | Your own microphone |
|---|---|---|
| **Asks me** | Shows the answer; it is said when you press "Say it" | The other side hears you, except while it speaks |
| **Answers by itself** | Says the answer at once, and stops when the other side talks | Heard only after "Let me talk" |
| **Only writes** | Shows the answer | Heard |

When it doesn't know, it says so and keeps the question on the Knowledge page for you to answer. Answers start 3 to 4 seconds after a question ends. Getting ready takes about half a minute.

In a browser it hears every tab, not one site. While Hearoglyph is closed, nothing comes out of CABLE Output, so choose your own microphone again after the call.

## What is sent, and what is not

- **To Claude, as text:** what the other side says while the assistant is on, and everything on the Knowledge page. Don't add anything that must stay secret; it may also be told to the other side.
- **Nowhere:** the sound of the call, your recordings and your voice. They stay on your computer, the last two in `data\assistant`.
- Every conversation opens by saying that it is an AI assistant. There is no setting to turn that off.
- Record only your own voice. Many places require telling people that they are being listened to, or getting their permission.
- Each spoken sentence carries Chatterbox's inaudible watermark.

## For developers

The downloads and their SHA-256 values are in `hearoglyph/manifest.json` (`voice`, `tool`), the voice tool's packages in `hearoglyph/assistant/voice/packages.txt`. That list was made from these, held to the versions that were tested:

`numpy<2 librosa==0.11.0 s3tokenizer transformers==5.2.0 diffusers==0.29.0 resemble-perth>=1.0.1 conformer==0.3.2 safetensors==0.5.3 spacy-pkuseg pykakasi==2.3.0 pyloudnorm omegaconf soundfile setuptools<81`, with torch and torchaudio 2.6.0+cu124, using `uv pip compile --generate-hashes`.

`Hearoglyph.exe --selftest-assistant report.txt` installs what is missing, then asks Claude, reads the knowledge folder and speaks one sentence. `HEAROGLYPH_DATA` names another data folder for it.
