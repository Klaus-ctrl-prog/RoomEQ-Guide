# RoomEQ Guide – Übungsversion 0.2.0

### ⬇️ [Herunterladen · RoomEQ Guide 0.2.0 (ZIP)](https://github.com/Klaus-ctrl-prog/RoomEQ-Guide/releases/download/v0.2.0/RoomEQ-Guide-0.2.0.zip)

**Testversion · nur Übung · misst nicht**  
Stille Übung ohne Messung · Unabhängig von Room EQ Wizard (REW). Kein offizielles REW-Produkt. [English](README.en.md)

Übe vor einem Messabend, in welcher Reihenfolge du Hörplätze und Kanäle abgehst. Lege einen Stereoplan mit oder ohne Subwoofer an. Probiere aus, wo du nach einer Unterbrechung weitermachst. Wenn unklar ist, welcher Lautsprecher einzeln spielen kann, bleibt der Schritt offen.

![Die Auswahl zeigt sieben Plätze und 14 Schritte für Stereo.](images/de-plan.png)

## Start

Für Windows 10 oder 11 mit [Python](https://www.python.org/downloads/windows/) ab 3.11, Tcl/Tk und venv. Python muss als `python.exe` verfügbar sein. Keine Geräte, kein REW und keine weiteren Python-Pakete nötig.

1. ZIP lokal entpacken und **Einrichten.cmd** öffnen. Der Guide richtet sich ein, testet sich und startet. Eine Desktop-Verknüpfung legt er nur auf Wunsch an. Später genügt derselbe Doppelklick.
2. **Stereo** oder **Stereo mit Subwoofer** wählen. **Passt, weiter** öffnet Schritt 1. Die Angaben sind Beispiele. Unklare Schaltungen offen lassen.
3. **Pause** wählen oder das Fenster schließen. Beim nächsten Start zeigt der Guide Datum und nächsten Schritt. **Weitermachen** öffnet die Übung. [Kurzanleitung](ANLEITUNG.md)

![Fortsetzen nach einer Pause](images/de-resume.png)

Bei deutschem Windows startet der Guide auf Deutsch, sonst auf Englisch. **DE** und **EN** wechseln die Sprache. Der Guide merkt sich die Wahl, die Anlage, die Anzahl der Plätze und den Hauptplatz. Kein Ton, keine Aufnahme, kein Zugriff auf Audiogeräte oder Netz.

## Lokaler Test

Die Tests öffnen beide Sprachfassungen, unterbrechen und setzen die Übung in einem neuen Prozess fort. Die Bedienung auf einem weiteren Rechner, die Verknüpfung und Warnungen beim Doppelklick auf einen Download sind gesondert zu prüfen.

[SmartScreen](https://learn.microsoft.com/en-us/windows/security/operating-system-security/virus-and-threat-protection/microsoft-defender-smartscreen/) kann bei unbekannten Downloads warnen. [Smart App Control](https://support.microsoft.com/en-us/windows/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003) kann den Start blockieren. In diesem Fall abbrechen, die Schutzfunktionen eingeschaltet lassen und die Meldung ohne private Angaben melden.

[Feedback](FEEDBACK.md) · [Änderungen](CHANGELOG.md) · [MIT](LICENSE) · [Herkunft](QUELLEN.md)

## Bei einem Abbruch

Schließe das andere Einrichtungsfenster oder warte, bis es fertig ist. Öffne **Einrichten.cmd** erneut. Der Guide verschiebt nur einen eigenen abgebrochenen Versuch mit `Start.json` und ohne `Fertig.json` nach `Abbruch-Datum-Uhrzeit-Kennung` neben den Programmordner. Er beginnt dann neu. Die Einrichtung verwendet dort eine eigene Sperrdatei. Bei geänderten oder fremden Dateien halte dich an die Meldung mit dem vollständigen Pfad. Die Übungen bleiben erhalten.

## Speicherorte und Entfernen

`%LOCALAPPDATA%\RoomEQ-Guide` enthält `Programm-0.2.0` mit Python-Umgebung, `Uebungen` mit Entwürfen und Sitzungen, `Auswahl.json`, `Sprache.json`, `RoomEQ-Guide.lock`, `Probe-*.lock` und `Pruefungen`. Ohne die Variable gilt `AppData\Local` im Benutzerprofil. Eigene Ordner unter **Erweitert** bleiben am gewählten Ort.

Alle Fenster schließen. Eigene Pläne und Stände zuerst sichern. Zum Entfernen nur die zugehörigen Ordner, eine angelegte Verknüpfung und die Downloadkopien entfernen. System-Python bleibt erhalten.

[Anleitung](ANLEITUNG.md) · [Problem melden](https://github.com/Klaus-ctrl-prog/RoomEQ-Guide/issues/new/choose) · [Sicherheitsproblem vertraulich melden](SECURITY.md)
