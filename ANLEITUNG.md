# RoomEQ Plan – Übungsversion

Stille Übung ohne Messung · Unabhängig von Room EQ Wizard (REW)

[Einrichtung](README.md) · [English](QUICKSTART.md)

1. **Stereo** übt sieben Plätze mit links und rechts. Passe Plätze und Hauptplatz an. **Passt, weiter** speichert den Entwurf und öffnet Schritt 1 mit simuliertem Eingang 1 und Ausgang 1.
2. **Übungsschritt starten** übernimmt den angezeigten Schritt ohne Ton. RoomEQ Plan prüft Plan, Kanal und gespeicherten Stand. Den tatsächlichen Mikrofonplatz kannst nur du bestätigen. Bei einem neuen Platz wähle **Mikrofon steht**. Lass unklare Zuordnungen offen. Die Abstandshilfe speichert keine Koordinaten.
3. **Pause**, **Stopp** oder Esc übernehmen keinen offenen Schritt. Wähle beim nächsten Start **Weitermachen**. Die zuletzt gesicherte offene Übung steht oben. Andere offene Übungen kannst du über das Datum auswählen. **Ordner öffnen** zeigt während der Übung den Sitzungsordner.

![Übungsschritt](images/de-step.png)
![Platzwechsel](images/de-position.png)

## Automatische Prüfung

RoomEQ Plan wartet auf deinen Start. Das Programm prüft alle zwei Sekunden und vor und nach jedem Schritt. Die Prüfung endet spätestens nach 60 Minuten oder 1.801 Prüfungen. Unveränderte Dateien werden in der Wartezeit anhand ihrer Dateidaten beobachtet. Beim Start prüft RoomEQ Plan den Inhalt erneut. Es läuft nur eine Prüfung je Übungsordner.

Eine fehlende Datei darf noch fertig geschrieben werden. Bleibt sie unvollständig oder tritt derselbe Fehler zweimal auf, hält die Übung an. Bei einem Widerspruch hält sie sofort an. Prüfe die Sicherung und öffne den Stand erneut. Ein schon gespeicherter Schritt bleibt erhalten. Pro Durchgang steht ein kurzes lokales Protokoll im Ordner `Pruefungen` im bisherigen Profil `RoomEQ-Guide`. Es gibt weder Ton noch einen Zugriff auf REW.

## Erweitert

Wähle hier einen eigenen Ordner und Signalweg oder öffne einen fremden Plan. Für eigene Ordner die Plandatei, ihre getrennt geprüfte SHA-256 und den simulierten Weg aufbewahren. Zum Fortsetzen denselben Weg und den Ordner mit `Stand.json` wählen. Nur die regulären Übungen im Profil werden automatisch angeboten.

Bei Fehlern Dateien unverändert lassen. Speicherort und Sicherung prüfen. Die lokale Prüfsumme erkennt Änderungen und belegt keine Urheberschaft. Sitzungsordner privat halten. Die JSON-Schlüssel sind deutsch.

Für fremde Pläne wähle **Durchsuchen**, dann **Prüfdatei wählen**. Verwende eine unabhängig bereitgestellte Textdatei mit einer SHA-256-Prüfsumme und optional dem Plannamen. Ohne diesen Beleg bleibt der externe Plan gesperrt. Für interne Übungen übernimmt das Programm den Plan und die Prüfsumme automatisch.
