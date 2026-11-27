# Projektstand – Aorta / 3D-Slicer-Module (Übergabe-Dokument)

Stand: 27.11.2026. Dieses Dokument fasst die bisherigen Agenten-Sitzungen zusammen, damit auf jedem Rechner
(und in jeder neuen KI-Sitzung) direkt weitergearbeitet werden kann.

> **Für die KI:** Lies zuerst dieses Dokument und `README.md`, danach die beiden Module.

## 1. Module

| Modul | Datei | Zweck |
|---|---|---|
| Heart CT AI Segmenter | `HeartCTSegmenter/HeartCTSegmenter.py` | TotalSegmentator-Segmentierung: Aorta (bis X cm über Klappe), LV-Blutpool, Koronarien, Kalk, **Aortenklappe in 3 Segeln (LCC/RCC/NCC)** |
| Heart CAD Processor | `HeartCADProcessor/HeartCADProcessor.py` | CAD-Nachbearbeitung (ersetzt 3DEXPERIENCE „Design Sequence.1“ aus Versuch 2): Schnittebenen, Ostium-Stanzung, Offset-Wand, Klappen-/Kalk-CAD, STL/OBJ-Export |

Der Segmenter registriert den CAD Processor automatisch aus `../HeartCADProcessor/` (keine Kopie mehr im Segmenter-Ordner).

## 2. Referenz: 3DEXPERIENCE-Modell `Modell_Stratasys/Alphacam A.1`

Ausgelesen am 20.11.2026 per COM (`scripts/inspect_3dx.ps1`, `scripts/inspect_stratasys_detail.ps1`).
Rohdaten: `docs/stratsys_alhacam_analyse.txt`, `docs/stratsys_alhacam_detail.txt`.

Aufbau (Body `Bearbeitung_Modell`):
- Quellen: `STL_KI-Segmentierung` + `STL_Handsegmentierung_Aortenwurzel` (jeweils neu vernetzt)
- 7 Punkte `Markanter_Punkt_Aortengeometrie1–7`
- Aortenwand: `ThickSurface.40` = **1,0 + 0,9 = 1,9 mm**
- OGS `Rekonstruktion_der_Klappen`: Plane.14–17, Skizzen mit **2 × 0,4 mm Offset** (→ 0,8 mm Spalt zwischen Taschen),
  Leitkurven Line/Spline, 6 `Hilfsfläche` + 6 `Klappenfläche` (2 Hälften × 3 Taschen)
- OGS `Wandstärke_der_Klappen`: Join → **Extrapol 1,0 mm** (Verankerung in Aortenwand) → **ThickSurface 0,6 + 0,1 = 0,7 mm**
- Ältere Version (`veraltete_Klappenerstellung`): 0,2 mm Offset, 0,4 mm Dicke
- Body 2 `Verkalkungen_Bereich_Aortenwurzel` / Body 3 `restliche_Verkalkungen`: Disassemble → Automatic Surface → CloseSurface

## 3. Daraus übernommene Änderungen (20.11.2026)

**HeartCTSegmenter**
- Segeldicke Standard **0,7 mm** (asymmetrisch 85 % Sinus- / 15 % LVOT-Seite), Minimum 0,4 mm
- Neuer Parameter **Koaptationsspalt** 0,4 mm je Seite (wird auch nach der Glättung erzwungen)
- Neuer Parameter **Wand-Verankerung** 1,0 mm (Segel ragen in die Aortenwand)
- 7 Markups `Aortenklappe_Referenzpunkte` (Zentrum_Arantius, Kommissur_LR/LN/NR, Nadir_LCC/RCC/NCC);
  per Checkbox manuell verschiebbar und als Eingabe für Neuberechnung nutzbar

**HeartCADProcessor**
- Aortenwand Standard **1,9 mm**
- Abschnitt „3b“: wasserdichte Klappen-Meshes `CAD_Aortenklappe_LCC/RCC/NCC/Gesamt`,
  Kalk getrennt in `CAD_Verkalkungen_Aortenwurzel` (≤ 20 mm vom Klappenzentrum) und `CAD_Verkalkungen_Rest`
- Export schreibt alle CAD-Teilmodelle mit

> Status: Syntax geprüft (`py_compile`). **In 3D Slicer an echten Daten noch nicht getestet.**

## 4. Hinweise zur 3DEXPERIENCE-Anbindung

- Verbindung nur an die **laufende** App: `GetActiveObject("CATIA.Application")` (nie selbst starten),
  vgl. Repo https://github.com/TimSch1912/swcraft-mcp (`wissen/regeln/3dexperience.yaml`, DX-007).
- Aus der KI-Sandbox ist die COM-Tabelle leer → Skripte vom Nutzer in eigener PowerShell ausführen lassen, z. B.:
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\inspect_3dx.ps1 | Out-File docs\analyse.txt -Encoding utf8
  ```

## 5. Offene Punkte

- Test der neuen Klappen-Parameter in 3D Slicer (Spalt/Verankerung sichtbar? Segel zusammenhängend?)
- Ggf. Handsegmentierung der Aortenwurzel als alternative Eingabe (wie in 3DEXPERIENCE)
- Ggf. Halbierung jeder Tasche in 2 Flächen wie im CAD (bisher 1 Volumen pro Tasche)
