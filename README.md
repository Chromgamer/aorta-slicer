# Projekt Aorta – 3D Slicer KI-Segmentierung, CAD-Verarbeitung & 3D-Druck-Vorbereitung

Dieses Projektverzeichnis bündelt alle Komponenten zur bildbasierten Segmentierung, geometrischen CAD-Aufbereitung und additiven Fertigung (3D-Druck) der menschlichen Aorta, der Aortenwurzel und der Aortenklappe aus kardialen CT- und Ultraschalldaten.

---

## 📁 Projektstruktur

```
Aorta/
├── HeartCTSegmenter/              # 3D Slicer Modul 1: KI-Segmentierung
│   └── HeartCTSegmenter.py       # Segmentiert LV-Kavität, Aorta ascendens, Koronarien & Kalk
├── HeartCADProcessor/             # 3D Slicer Modul 2: CAD & Visual Scripting
│   └── HeartCADProcessor.py      # Schnittebenen, Offset-Wand (1.8 mm), Ostienstanzung & STL-Export
├── docs/                          # Wissenschaftliche Dokumentation & Literatur
│   ├── PROJEKTSTAND.md                 # Übergabe-Dokument / aktueller Entwicklungsstand
│   ├── aortenklappe_paper_dossier.pdf   # 14-seitiges PDF-Dossier (1 Seite pro Paper)
│   ├── aortenklappe_paper_dossier.md    # Markdown-Quelle des Paper-Dossiers
│   ├── Citavi.ris                      # Citavi-Bibliothek mit allen 12 Referenzen
│   ├── versuch2_analyse.txt            # Analyse der 3DEXPERIENCE-Vorgabe (Versuch 2)
│   ├── versuch2_visual_scripting.txt   # Visual Scripting Spezifikation ("Design Sequence.1")
│   ├── versuch2_screen.png             # Screenshot des Referenz-CAD-Modells
│   └── versuch2_viewer.jpg             # Viewer-Darstellung aus Versuch 2
├── scripts/                       # Hilfsskripte & Automatisierung
│   └── convert_dossier_to_pdf.py  # Skript zur automatischen Generierung des PDF-Dossiers
└── README.md                      # Projektdokumentation & Installationsanleitung
```

---

## 🛠️ Die beiden 3D Slicer Module

### 1. `HeartCTSegmenter` (`Heart CT AI Segmenter`)
* **Kategorie in 3D Slicer:** `Cardiac` $\rightarrow$ `Segmentation`
* **Funktion:**
  * Vollautomatische Extraktion des **`LV_Aorta_Konstrukt`** (linker Ventrikel-Blutpool ohne Myokard + Aorta ascendens bis einstellbar $X\text{ cm}$ über der Klappe).
  * Extraktion der **`Koronararterien`** (LCA & RCA).
  * Schwellenwert-Differenzierung von **`Verkalkungen_Aorta_LV`**.
  * Direkt-Button zur nahtlosen Übergabe der Segmentierung an den *Heart CAD Processor*.

### 2. `HeartCADProcessor` (`Heart CAD Processor`)
* **Kategorie in 3D Slicer:** `Cardiac` $\rightarrow$ `Segmentation`
* **Funktion (ersetzt 3DEXPERIENCE & "Design Sequence.1"):**
  * **Koronarien-Disassemble:** Trennt den Gefäßbaum automatisch in `Koronararterie_1_LCA` und `Koronararterie_2_RCA`.
  * **Ostium-Lochstanzung:** Stanzt die Koronarostien als saubere Durchgangslöcher durch die Aortenwand (oder verschmilzt sie alternativ per Boolean Union).
  * **Interaktive Schnittebenen:** Platziert `Plane.1` am oberen Aortenende und `Plane.2` am LVOT / Klappenbereich.
  * **Offset-Gefäßwand:** Erzeugt eine druckbare Gefäßwandung (Standard: `1.8 mm`) mit offenen Ein-/Ausflussöffnungen.
  * **Glättung & Export:** Volumenerhaltende Taubin-Glättung und direkter Export als 100 % wasserdichtes STL/OBJ.

---

## 🔬 Wissenschaftliche Fundierung (Paper-Dossier)

Die Module basieren auf den Erkenntnissen aus 12 peer-reviewed Fachartikeln, die im Verzeichnis `docs/` hinterlegt sind:
* **[aortenklappe_paper_dossier.pdf](file:///C:/Users/user/.gemini/antigravity/scratch/Aorta/docs/aortenklappe_paper_dossier.pdf):** 14-seitiges Dossier mit exakt einer Seite pro Publikation.
* **[Citavi.ris](file:///C:/Users/user/.gemini/antigravity/scratch/Aorta/docs/Citavi.ris):** Vollständige bibliografische Importdatei für Citavi.

### Wichtigste Paper-Integrationen:
1. **Elattar et al. (2016) & Santaló-Corcoy et al. (2023):** Automatische Ausrichtung der Schnittebene `Plane.2` an der Annulusebene via Least-Squares-Einpassung der drei Klappen-Hingepoints.
2. **Torío et al. (2016):** Berechnung des *Calcium Score Index (CSI)* zur Quantifizierung der lokalen Klappenverkalkung.
3. **Ma et al. (2022) & Ripley et al. (2016):** Validierte Wandstärken-Extrusion (1,5–2,0 mm) und Multimaterial-PolyJet-Split (Weichgewebe *Agilus30* vs. Kalk *VeroWhite*).
4. **Thorburn et al. (2020):** Zylindrische Montageflansche an den Gefäßenden für reale In-vitro-Dichtigkeitsprüfungen am Wasserprüfstand.
5. **Lasso et al. (2022):** Vollständige Kompatibilität zur Open-Source-Plattform *SlicerHeart*.

---

## 🚀 Installation der Module in 3D Slicer

### Variante A – über Git (empfohlen, auf jedem Rechner gleich)

```powershell
cd $HOME\Documents
git clone https://github.com/<BENUTZER>/<REPO>.git Aorta
```
Aktualisieren: `git pull` · Änderungen hochladen: `git add -A; git commit -m "..."; git push`

### Variante B – ZIP
Auf GitHub **Code → Download ZIP** und entpacken.

### Module in 3D Slicer eintragen (einmal pro Rechner)

1. Öffnen Sie **3D Slicer**.
2. **Edit** → **Application Settings** → **Modules**.
3. Unter **Additional module paths** auf **Add** klicken und beide Ordner hinzufügen (Pfad je nach Speicherort), z. B.:
   * `C:\Users\<Name>\Documents\Aorta\HeartCTSegmenter`
   * `C:\Users\<Name>\Documents\Aorta\HeartCADProcessor`
4. 3D Slicer neu starten.
5. Beide Module stehen unter **Cardiac** bereit. Nach einem `git pull` genügt im Modul **„🔄 Modul neu laden (Reload)“**.

> Den aktuellen Entwicklungsstand inkl. 3DEXPERIENCE-Referenz enthält [docs/PROJEKTSTAND.md](docs/PROJEKTSTAND.md).
