# Security policy

Only the newest version gets security fixes.

Please don't open a public issue for a vulnerability. Use **[Report a vulnerability](https://github.com/kaharamamm/Hearoglyph/security/advisories/new)** on the Security tab, or write to mcvcgamesdev@gmail.com with the version, your system and the steps to reproduce it.

Hearoglyph runs on your computer and goes online only to download the speech models, whose sizes and SHA-256 values are fixed in the app. For the optional assistant it also downloads a voice tool, with Python and its packages, from their official sources; the assistant then sends the text of the call and the knowledge you added to Claude, through Claude Code. The most relevant issues are a way around the download check, sound leaving the computer, text leaving it in any other way, the sound of a call being written to disk, or the other side of a call making the assistant do more than talk.
