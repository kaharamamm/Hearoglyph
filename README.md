<div align="center">

<img src="assets/hearoglyph-1024.png" alt="Hearoglyph icon: a golden ear with a sound wave inside" width="112" height="112">

# Hearoglyph

**Turns the speech on your computer into text you can copy, live and without sending it anywhere.**

The other side of a call, a video, a stream or your own microphone. For Windows, in English and Turkish.

[![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-dca544)](CHANGELOG.md)
[![Platform: Windows 10 and 11](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-555)](#get-it)
[![Licence: MCVC Games License 1.1](https://img.shields.io/badge/licence-MCVC%20Games%201.1-dca544)](LICENSE)

[Get it](#get-it) · [Features](#features) · [How accurate is it?](#how-accurate-is-it) · [Privacy](#privacy) · [Türkçe](#türkçe)

<img src="docs/media/hearoglyph-hero-v1.0.0.png" alt="Hearoglyph beside its window: a question from the call, an answer from the microphone, and the next question being written in grey" width="100%">

</div>

## Get it

There is no installer to download yet. Until the first one is on the [Releases](https://github.com/kaharamamm/Hearoglyph/releases) page, run it from the source. You need Windows 10 (1809) or 11 and [uv](https://docs.astral.sh/uv/):

```powershell
git clone https://github.com/kaharamamm/Hearoglyph.git
cd Hearoglyph
uv venv --python 3.12
uv pip install -r requirements.txt
.venv\Scripts\pythonw.exe run.pyw
```

The first start offers three ways of writing and marks the one that fits your computer. It downloads the speech models once, from their official sources, and picks up where it stopped if the connection drops.

| | Needs | Download |
|---|---|---|
| **Most accurate** | NVIDIA card with 6 GB or more | 5.3 GB |
| **Fast** | NVIDIA card with 4 GB or more | 2.2 GB |
| **Without a graphics card** | Any 64-bit PC | 486 MB |

## Hear it, copy it, next

<img src="docs/media/hearoglyph-copy-a-question-v1.0.0.gif" alt="A spoken question appears in grey while it is being said, turns white when it is final, is copied with one click, and the screen is empty for the next one" width="100%">

Text appears in grey while someone is still speaking and turns white when it is final. One click copies it and clears the screen for what comes next.

## Features

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/media/hearoglyph-both-sides-v1.0.0.png" alt="Lines marked Them and Me" width="100%"><br><b>Both sides of the talk.</b> Listen to the computer's sound, the microphone, or both at once, with each line marked <b>Them</b> or <b>Me</b>.</td>
    <td width="50%" valign="top"><img src="docs/media/hearoglyph-history-v1.0.0.png" alt="The History page with three copied texts" width="100%"><br><b>Nothing you copied is lost.</b> History keeps it until you close the app. Click a text to copy it again, or save it all as a file.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/media/hearoglyph-setup-v1.0.0.png" alt="The page that chooses how to write" width="100%"><br><b>Fits your computer.</b> The large model on a graphics card, or a small one on the processor. Change it whenever you like.</td>
    <td width="50%" valign="top"><b>Out of your way</b><ul><li>A switch for small talk you don't need written.</li><li>Shortcut keys that work in every program: <b>Ctrl+F9</b> copies, <b>Ctrl+F10</b> turns listening on and off. You turn them on in Settings.</li><li>The window can stay on top of your call.</li><li>It expects the languages you choose, or finds the language itself.</li></ul></td>
  </tr>
</table>

## How accurate is it?

Words it got wrong, measured on people reading sentences aloud ([FLEURS](https://huggingface.co/datasets/google/fleurs)), once clean and once with noise added:

| | English | English, noisy | Turkish | Turkish, noisy | Final text after you stop |
|---|---|---|---|---|---|
| **Most accurate** | 4.2 % | 8.5 % | 6.1 % | 13.2 % | about 3 s |
| **Fast** | 4.0 % | 10.0 % | 6.4 % | 15.4 % | about 2 s |
| **Without a graphics card** | 6.2 % | 11.4 % | 16.9 % | 37.6 % | about 4 to 5 s |

The first two rows come from 40 sentences per language, the last from 10, so read them as a guide. Times are from an RTX 4060 Ti and a Ryzen 7 5800X3D; a slower computer takes longer, most of all without a graphics card.

## Privacy

- Speech is turned into text on your computer. Neither the sound nor the text is sent anywhere.
- Sound is never saved. Text is saved only when you press **Save as a file**.
- There is no account and no tracking. The app goes online only to download the speech models.
- Tell the people you talk to that you use it. In many places you need their permission.

## How it is built

Python 3.12 and Tkinter. WASAPI loopback captures the sound, Silero VAD finds the speech, and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CTranslate2) runs OpenAI's Whisper models. A fast model writes the live text and the large one the final text. What each file does, and how to test and build: [AGENTS.md](AGENTS.md).

## Türkçe

Hearoglyph bilgisayarındaki konuşmayı canlı olarak kopyalanabilir metne çevirir: görüşmenin karşı tarafı, bir video, bir yayın veya kendi mikrofonun. Her şey bilgisayarında çalışır, ses de metin de dışarı gönderilmez. Uygulama Windows'un diline göre Türkçe açılır; dili Ayarlar'dan değiştirebilirsin.

## Continue the project

The current state, the rules and what comes next are in [AGENTS.md](AGENTS.md). Changes are listed in the [changelog](CHANGELOG.md).

## Licence

[MCVC Games License 1.1](LICENSE). Free to use, also for paid work. You may read the code; changing, copying or selling it needs permission: mcvcgamesdev@gmail.com.

The open-source parts keep their own licences, listed in full in [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt). The main ones are faster-whisper, CTranslate2, Whisper, Silero VAD, ONNX Runtime and PyAudioWPatch.

© 2026 [MCVC Games](https://mcvcgames.com/) · [Ahmet Kadir Zengin](https://ahmetkadirzengin.com/)
