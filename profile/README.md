<!--
GitHub organization profile: shown at https://github.com/thalovant.
-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/thalovant-banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/thalovant-banner-light.png">
    <img src="assets/thalovant-banner-light.png" alt="Thalovant — One hub. All your apps." width="808">
  </picture>
</p>

<p align="center">
  <a href="https://thalovant.com/"><strong>Website</strong></a>
  &nbsp;·&nbsp;
  <a href="https://dash.thalovant.com/explore/daily-desk"><strong>Try Daily Desk</strong></a>
  &nbsp;·&nbsp;
  <a href="https://docs.thalovant.com/"><strong>Docs</strong></a>
  &nbsp;·&nbsp;
  <a href="https://journal.thalovant.com/"><strong>Journal</strong></a>
  &nbsp;·&nbsp;
  <a href="https://www.youtube.com/@thalovant"><strong>YouTube</strong></a>
  &nbsp;·&nbsp;
  <a href="https://discord.gg/ZRVMARguxC"><strong>Discord</strong></a>
</p>

A Thalovant hub runs the skills you choose or build. Thalovant hosts the hub,
and you ask it from a browser, a phone, a speaker, a terminal, your own app or
an AI agent: the same hub answers each of them. Built in Montréal.

## Start here

- **Try it:** [Ask Daily Desk](https://dash.thalovant.com/explore/daily-desk)
  in your browser, without an account. The web preview keeps no chat memory.
- **Find a hub:** [Browse public hubs](https://thalovant.com/hubs/) by topic,
  from Montréal bus times to fairy tales, or
  [open Explore](https://dash.thalovant.com/explore) to try their example
  questions.
- **Build a skill:** [Skill Studio](https://studio.thalovant.com/) builds one
  from blocks in your browser. The
  [Studio guide](https://docs.thalovant.com/developers/skill-studio/) walks
  through it.
- **Write code:** [Make your first request](https://docs.thalovant.com/developers/)
  or [choose an SDK](https://docs.thalovant.com/developers/sdks/).

## Use your hub

| Where | With |
| --- | --- |
| Browser or TV | [Assistant](https://assistant.thalovant.com/): connect your hub, then talk or type |
| Shared screen | [Board](https://board.thalovant.com/): the cards a hub's skills send, on a web page |
| iPhone and Android | The Thalovant app, on [Google Play](https://play.google.com/store/apps/details?id=com.thalovant.voice) and the App Store; both are linked from [thalovant.com](https://thalovant.com/) |
| macOS, Windows and Linux | [Thalovant Voice](https://docs.thalovant.com/manage/install-thalovant-voice/); the installers are in [thalovant-downloads](https://github.com/thalovant/thalovant-downloads) |
| Terminal | [Thalovant Terminal](https://docs.thalovant.com/developers/terminal/): type `thalo` to ask by keyboard or voice, or use the answer in a script |
| Home Assistant | [Setup guide](https://docs.thalovant.com/manage/home-assistant/) · [ha-thalovant](https://github.com/thalovant/ha-thalovant), installed through HACS |
| Telegram, Discord, Matrix, Mattermost or Twitch | [Chat apps guide](https://docs.thalovant.com/manage/chat-apps/), with your own bot |

## Build with Thalovant

| I want to | Guide and source |
| --- | --- |
| Connect an app or service | [SDK guide](https://docs.thalovant.com/developers/sdks/) and the language repositories below |
| Connect an AI agent | [MCP guide](https://docs.thalovant.com/developers/mcp/) · [thalovant-mcp](https://github.com/thalovant/thalovant-mcp) |
| Write a skill in Python | [Skill guide](https://docs.thalovant.com/developers/writing-a-skill/) · [thalovant-skillkit](https://github.com/thalovant/thalovant-skillkit) |
| Try a skill as I write it | [VS Code guide](https://docs.thalovant.com/developers/vscode-extension/) · [thalovant-vscode](https://github.com/thalovant/thalovant-vscode) |
| Read a worked example | [Quiz tutorial](https://docs.thalovant.com/developers/skillkit-tutorial/) · [an OVOS intent ported to SkillKit](https://github.com/thalovant/thalovant-skillkit-avaros-example) · [a party-mode skill](https://github.com/thalovant/thalovant-skill-interaction-modes) · [a Montréal bus button](https://github.com/thalovant/montreal-bus-button) |
| Connect an embedded device to a hub | [Embedded C guide](https://docs.thalovant.com/developers/sdks/embedded-c/) · [thalovant-embedded-c](https://github.com/thalovant/thalovant-embedded-c); your device supplies the transport, TLS and protected storage |
| Add a faceplate, a button or an LED to a Raspberry Pi | [Voice add-ons guide](https://docs.thalovant.com/manage/voice-add-ons/) · [thalovant-devices](https://github.com/thalovant/thalovant-devices) |
| Use a Mycroft Mark II's SJ201 audio board on Linux | [thalovant-sj201-board](https://github.com/thalovant/thalovant-sj201-board): audio driver, device tree overlays and LED ring diagnostics · [Journal story](https://journal.thalovant.com/sj201-board/) |
| Reuse our language rules | [thalovant-languages](https://github.com/thalovant/thalovant-languages), built from Unicode, CLDR and Universal Dependencies data |

**SDK repositories:**
[Python](https://github.com/thalovant/thalovant-python-sdk) ·
[Node.js / TypeScript](https://github.com/thalovant/thalovant-node-sdk) ·
[Go](https://github.com/thalovant/thalovant-go-sdk) ·
[Rust](https://github.com/thalovant/thalovant-rust-sdk) ·
[Swift](https://github.com/thalovant/thalovant-swift-sdk) ·
[Kotlin](https://github.com/thalovant/thalovant-kotlin-sdk) ·
[.NET](https://github.com/thalovant/thalovant-dotnet-sdk).

## Open source and contributions

This organization hosts our public SDKs, integrations, skill tools, device
code and forks. Parts of the hosted service are private. Thalovant builds on
[OpenVoiceOS](https://github.com/OpenVoiceOS) and
[HiveMind](https://github.com/JarbasHiveMind), and the Journal follows
[our upstream contributions](https://journal.thalovant.com/upstream-contributions/).
Each repository states its own license and contribution process; upstream
credits and licenses stay with the projects they belong to.

Read the repository's contribution instructions first, or use our
[contribution guide](https://github.com/thalovant/.github/blob/main/CONTRIBUTING.md)
when it has none.

## Help and security

For product help, start with the [support guide](https://docs.thalovant.com/account/get-support/)
or join [Discord](https://discord.gg/ZRVMARguxC). If something looks down,
check [service status](https://status.thalovant.com/). Report software bugs in
the relevant repository's issue tracker.

Report suspected vulnerabilities privately to
[hello@thalovant.com](mailto:hello@thalovant.com), following our
[security policy](https://github.com/thalovant/.github/blob/main/SECURITY.md).
Please do not include credentials or customer data in public issues.

<p align="center">
  Thalovant Technologies Inc., Montréal
  &nbsp;·&nbsp;
  <a href="https://www.linkedin.com/company/thalovant">LinkedIn</a>
</p>
