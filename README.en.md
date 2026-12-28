# RoomEQ Plan – Practice Edition 0.3.0

### ⬇️ [Download · RoomEQ Plan 0.3.0 (ZIP)](https://github.com/Klaus-ctrl-prog/RoomEQ-Plan/releases/download/v0.3.0/RoomEQ-Plan-0.3.0.zip)

**Plan room measurements and walk through them step by step** · formerly RoomEQ Guide

**This preview plays no sound and takes no measurements.**

Independent of Room EQ Wizard (REW). [Deutsch](README.md)

Rehearse the order of listening positions and channels before a measurement session. Create a stereo plan with or without a subwoofer. Try stopping and picking up where you left off. If you do not know how to play a speaker on its own, leave that step open.

![Stereo template with seven positions and 14 steps](images/en-plan.png)

## Start

For Windows 10 or 11 with [Python](https://www.python.org/downloads/windows/) 3.11 or later, Tcl/Tk and venv. The command `python.exe` must be on your path. No hardware, REW or extra Python packages required.

1. Extract the ZIP locally and open **Einrichten.cmd**. Setup runs the tests and opens RoomEQ Plan. It asks before creating a desktop shortcut. Open the same file next time.
2. Select **Stereo** or **Stereo with subwoofer**. Confirm the preview to start step 1. These are examples. Leave any uncertain routing open.
3. Pause or close the window. On restart, check the date and step, then select **Continue**. [Quick start](QUICKSTART.md)

![Resuming a practice session](images/en-resume.png)

RoomEQ Plan starts in German on German Windows, otherwise in English. Select **DE** or **EN** to switch. It remembers your language, setup, number of positions and main position. No playback, recording, device discovery or network access.

## Switching from RoomEQ Guide

Close RoomEQ Guide and open **Einrichten.cmd** from the new ZIP. Use **Continue** to resume an unfinished session from your existing profile. For a custom folder, choose **Advanced**. Your previous installation and its shortcut stay in place.

## Local testing

The tests exercise both languages, pause and resume in a fresh process. Hands-on use on another PC, the shortcut and Windows warnings on downloaded files need separate checks.

[SmartScreen](https://learn.microsoft.com/en-us/windows/security/operating-system-security/virus-and-threat-protection/microsoft-defender-smartscreen/) may warn about unfamiliar downloads. [Smart App Control](https://support.microsoft.com/en-us/windows/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003) may block startup. If this happens, stop, leave protection enabled and report the message without any personal details.

[Feedback](FEEDBACK.md) · [Changes](CHANGELOG.md) · [MIT](LICENSE) · [Credits](QUELLEN.md)

## Interrupted setup

Wait for the other setup window to finish or close it, then reopen **Einrichten.cmd**. RoomEQ Plan moves only its own unfinished installation with `Start.json` and no `Fertig.json` to a sibling folder named `Abbruch-date-time-ID` and starts over. Setup uses a separate lock file there. For changed or unrelated files, follow the message showing the full path. Your practice sessions stay in place.

## Storage and removal

`%LOCALAPPDATA%\RoomEQ-Guide` holds `Programm-0.3.0` with its Python environment, `Uebungen` with drafts and sessions, `Auswahl.json`, `Sprache.json`, `RoomEQ-Guide.lock`, `Probe-*.lock` and `Pruefungen`. Without that variable the base is `AppData\Local` in your profile. Custom folders under **Advanced** stay where you chose them.

Close all windows. Back up the plans and sessions you want to keep. To remove RoomEQ Plan, delete only `Programm-0.3.0`, the optional **RoomEQ Plan** shortcut and the related download copies. Keep the shared `RoomEQ-Guide` profile folder with your sessions. Your system Python stays installed.

[Manual in German](ANLEITUNG.md) · [Report a problem](https://github.com/Klaus-ctrl-prog/RoomEQ-Plan/issues/new/choose) · [Report a security issue privately](SECURITY.md)
