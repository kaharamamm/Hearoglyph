# The assistant

A second section of Hearoglyph. It listens to the other side of a call, [Claude](https://claude.com/product/claude-code) writes the answer from what you told it, and your own cloned voice says it.

It is new. It has been tested with a second program as the other side, not yet in many real calls, and on one computer (Windows 11, RTX 4060 Ti 16 GB). It runs from the source only.

## Set it up

You need an NVIDIA card with about 8 GB of free memory, [uv](https://docs.astral.sh/uv/), [Git](https://git-scm.com/), and the "Fast" or "Most accurate" speech models from Hearoglyph's first page.

1. **The voice tool** (about 8 GB, into `data\assistant\tool`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\voice_tool.ps1
   ```
2. **Your voice.** Read the short texts aloud. The sixth one becomes the voice:
   ```powershell
   .venv\Scripts\python.exe -m hearoglyph.assistant.record
   ```
3. **[Claude Code](https://claude.com/product/claude-code)**, installed and signed in with your own account. Anthropic's terms ask for an API key when Claude is part of a product or service, so use one if it answers your customers.
4. **[VB-CABLE](https://vb-audio.com/Cable/)**, the virtual microphone the other side hears it through. Its setup makes the cable Windows' default speaker and microphone; choose your own again in Windows' sound settings.

Start Hearoglyph again: "Write down" and "Assistant" appear at the top.

## Use it

1. In the call app, choose **CABLE Output** as the microphone. Leave the speaker as it is.
2. **Voice**: write your name, and choose your microphone.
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
