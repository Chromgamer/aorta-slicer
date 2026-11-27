# Wissenschaftliches Dossier: Bildsegmentierung, Landmarken-Detektion und 3D-Druck-Aufbereitung der Aortenklappe
### Detaillierte Analyse der 12 Fachpublikationen aus der Citavi-Bibliothek (`Citavi.ris`)

---

## Inhaltsverzeichnis
1. [Aoyama et al. (2022) – Kaskadierte neuronale Netze zur Segmentierung der Aortenklappensegel](#1-aoyama-et-al-2022)
2. [Elattar et al. (2016) – Automatisierte Landmarken-Detektion an der Aortenwurzel](#2-elattar-et-al-2016)
3. [Haghiashtiani et al. (2020) – 3D-gedruckte patientenspezifische Klappenmodelle mit integrierten Sensoren](#3-haghiashtiani-et-al-2020)
4. [Housden et al. (2013) – Trimodale Registrierung (CT, TEE, Fluoroskopie) zur Navigationsunterstützung](#4-housden-et-al-2013)
5. [Inomata et al. (2024) – Semantische Segmentierung vs. Objekterkennung im Kontrast-CT](#5-inomata-et-al-2024)
6. [Lasso et al. (2022) – SlicerHeart: Open-Source-Plattform für kardiale Bildverarbeitung & 3D-Druck](#6-lasso-et-al-2022)
7. [Ma et al. (2022) – End-to-End-Leitfaden für kardiovaskulären 3D-Druck in der TAVR](#7-ma-et-al-2022)
8. [Mao et al. (2024) – Das klinische CVPILOT-System zur schnellen Aortenwurzelrekonstruktion](#8-mao-et-al-2024)
9. [Ripley et al. (2016) – CT-basierter Multimaterial-3D-Druck zur Vorhersage paravalvulärer Leckagen](#9-ripley-et-al-2016)
10. [Santaló-Corcoy et al. (2023) – TAVI-PREP: Automatisierte Geometrie- und Messwertextraktion via MeshDeformNet](#10-santalo-corcoy-et-al-2023)
11. [Thorburn et al. (2020) – Hydrodynamische Dichtigkeitsprüfung an elastischen 3D-Druck-Aortenmodellen](#11-thorburn-et-al-2020)
12. [Torío et al. (2016) – Hybrides Segmentierungsmodell & Klappenspezifischer Kalzium-Score-Index](#12-torio-et-al-2016)

---

<a name="1-aoyama-et-al-2022"></a>
## 1. Aoyama et al. (2022)
### *Automatic Aortic Valve Cusps Segmentation from CT Images Based on the Cascading Multiple Deep Neural Networks*
*Journal of Imaging (2022), 8(1), 11* | [DOI: 10.3390/jimaging8010011](https://doi.org/10.3390/jimaging8010011) | [PMC8780687](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8780687/)

#### 1.1 Klinischer & Wissenschaftlicher Problemkontext
Bei rekonstruktiven Herzklappenoperationen (*Aortic Valve Repair*) und der Planung kathetergestützter Aortenklappenimplantationen (TAVI) bestimmt die Morphologie der drei individuellen Klappentaschen (*Cusps*) maßgeblich den Therapieerfolg. Bisherige Segmentierungsalgorithmen erfassen meist nur das Gesamtlumen der Aortenwurzel oder den Aortenannulus als planaren Ring. Die Differenzierung der zarten, weniger als 1 mm dicken Klappensegel gilt als eine der anspruchsvollsten Aufgaben der kardialen Bildverarbeitung: In der Systole flattern die Segel im Blutstrom (Bewegungsunschärfen), in der Diastole schließen sie dicht ab, wodurch die Grenzlinien zwischen den Taschen im CT mit dem Kontrastmittel verschwimmen. Eine rein manuelle Voxel-Annotation dauert oft mehrere Stunden pro Patient und ist klinisch nicht praktikabel.

#### 1.2 Bilddatensatz & Akquisition
* **Umfang:** 258 kardiale Multidetektor-CT-Volumina (MDCT) von Patienten mit Aortenklappenerkrankungen.
* **Charakteristika:** Der Datensatz beinhaltet sowohl endsystolische als auch enddiastolische Rekonstruktionsphasen. Eingeschlossen wurden sowohl Normalbefunde als auch schwere pathologische Kalzifizierungen mit starken Aufhärtungsartefakten (*Streak-Artefakte*).
* **Validierungsdesign:** 5-fache Kreuzvalidierung (*5-Fold Cross Validation*); Aufteilung der Volumina in Training, Validierung und Test im Verhältnis 6:2:2. Alle Zielstrukturen wurden durch geschulte Experten manuell voxelgenau annotiert.

#### 1.3 Technische Methodik & Algorithmen
Die Autoren implementierten eine zweistufige, kaskadierte Deep-Learning-Pipeline, um das Problem des Speicherbedarfs bei hochauflösenden 3D-CTs zu umgehen und anatomisches Kontextwissen gezielt einzubinden:
1. **Stufe 1 – Spatial Configuration-Net (SC-Net):** 
   Das SC-Net detektiert globale anatomische Schlüssel-Landmarken (u. a. Basalpunkte der Klappentaschen, Kommissuren und den sinutubulären Übergang). Dadurch wird eine quaderförmige *Region of Interest* (ROI) definiert, die die gesamte Aortenklappe eng umschließt. Voxel außerhalb des Aortenkomplexes werden verworfen, wodurch das Datenvolumen drastisch reduziert wird.
2. **Stufe 2 – Voxel-Level 3D U-Net:** 
   Innerhalb der fokussierten ROI führt ein modifiziertes 3D-U-Net die semantische Mehrklassen-Segmentierung durch. Unterschieden werden vier Klassen:
   * Aortenwurzelwand (*Aortic Root Wall*)
   * Rechtskoronares Klappensegel (*Right-Coronary Cusp*, RCC)
   * Linkskoronares Klappensegel (*Left-Coronary Cusp*, LCC)
   * Nichtkoronares Klappensegel (*Non-Coronary Cusp*, NCC)

```
[3D-CT-Vollvolumen] 
       │
       ▼
[SC-Net: Landmarken-Detektion] ──► Eingrenzung der Aortenwurzel-ROI
       │
       ▼
[3D U-Net: Multiklassen-Segmentierung] 
       ├── Aortenwurzelwand (DSC: 0,95)
       ├── Right-Coronary Cusp (DSC: 0,70)
       ├── Left-Coronary Cusp (DSC: 0,69)
       └── Non-Coronary Cusp (DSC: 0,67)
```

#### 1.4 Quantitative Ergebnisse & Validierung
* **Rechenzeit:** Durchschnittlich **69,26 Sekunden** pro vollständigem CT-Volumen (inklusive ROI-Zuschnitt und Inferenz).
* **Segmentierungsgenauigkeit (Dice Similarity Coefficient, DSC):**
  * Aortenwurzel: **0,95** (exzellente Übereinstimmung)
  * RCC: **0,70**
  * LCC: **0,69**
  * NCC: **0,67**
* **Morphometrie:** Aus den Segmentierungsmasken abgeleitete klinische Messparameter (effektive Klappenöffnungshöhe, freie Segellänge und Abstände der Kommissuren) zeigten eine starke lineare Korrelation zu den manuellen Referenzmessungen. Die Segmentierung war bei allen 258 Testfällen ohne Totalausfälle erfolgreich.

#### 1.5 Kritische Würdigung & Translation
Die Segmentierungsgenauigkeit von knapp 0,70 für die einzelnen Klappentaschen stellt in Anbetracht der Submillimeter-Dicke der Segel und der CT-Ortsauflösung von 0,4–0,5 mm einen hervorragenden Wert dar. Das Verfahren eignet sich optimal als vorgeschalteter Automatisierungsschritt, um Segelgeometrien für die Finite-Elemente-Simulation (FEA) oder zur virtuellen Schnittführung bei Klappenrekonstruktionen bereitzustellen.

---

<a name="2-elattar-et-al-2016"></a>
## 2. Elattar et al. (2016)
### *Automatic aortic root landmark detection in CTA images for preprocedural planning of transcatheter aortic valve implantation*
*The International Journal of Cardiovascular Imaging (2016), 32(3), 501–511* | [DOI: 10.1007/s10554-015-0793-9](https://doi.org/10.1007/s10554-015-0793-9) | [PMC4751164](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4751164/)

#### 2.1 Klinischer & Wissenschaftlicher Problemkontext
Vor einer TAVI ist die millimetergenaue Vermessung des Aortenklappenrings (Annulus) und dessen Lagebeziehung zu den Koronarostien lebenswichtig. Wird eine Klappenprothese zu klein gewählt, drohen paravalvuläre Leckagen oder Dislokation; wird sie zu groß gewählt, droht eine Ruptur der Aortenwurzel. Liegen die Ostien der Koronararterien weniger als 10–12 mm über dem Annulus, kann das verdrängte native Segel die Koronardurchblutung blockieren (akuter Myokardinfarkt). Manuelle Messungen weisen eine hohe Inter-Observer-Variabilität auf, was zu uneinheitlichen Größenentscheidungen führt.

#### 2.2 Bilddatensatz & Akquisition
* **Umfang:** 40 konsekutive Patienten-CTA-Datensätze, die im Rahmen der präoperativen TAVI-Evaluation am Academic Medical Center Amsterdam angefertigt wurden.
* **Protokoll:** EKG-getriggerte, kontrastmittelverstärkte Multidetektor-CT-Angiographie (64-Zeiler oder Dual-Source-CT) mit Submillimeter-Schichtdicke.
* **Validierungsbasis:** Unabhängige, verblindete manuelle Landmarken-Markierung durch zwei erfahrene kardiovaskuläre Radiologen zur Bestimmung der menschlichen Vergleichsvarianz.

#### 2.3 Technische Methodik & Algorithmen
Der vorgestellte Algorithmus operiert auf einer vorab erstellten 3D-Oberflächensegmentierung der Aortenwurzel und arbeitet rein deterministisch auf Basis von Differentialgeometrie und anatomischen Randbedingungen:
1. **Detektion des Sinutubulären Übergangs (STJ):** Identifikation der Taillierung der Aorta oberhalb der Sinus Valsalvae über Querschnittsflächen- und Krümmungsminima entlang der Aortenmittellinie.
2. **Ostien-Detektion:** Verfolgung lokaler Intensitätsausstülpungen der Aortenwand in Richtung der linken und rechten Herzkranzgefäße mittels radialer Strahlenprojektion.
3. **Klappen-Basalpunkte (*Hingepoints*):** Identifikation der tiefsten Insertionstaschen der drei Klappensegel an der Grenze zum linksventrikulären Ausflusstrakt (LVOT) über lokale Extrema der minimalen Oberflächenkrümmung.
4. **Ableitung der Messebenen:** Aufspannen der virtuellen Annulusebene als *Least-Squares-Ebene* durch die drei Hingepoints. Lotrechte Projektion der Koronarostien auf diese Ebene zur Berechnung der kritischen vertikalen Abstände.

```
       [Segmentierte 3D-Aortenwurzel]
                     │
     ┌───────────────┼───────────────┐
     ▼               ▼               ▼
[STJ-Erkennung] [Ostien-Suche] [3 Basalpunkte (Hingepoints)]
 (Taillierung)   (Projektion)         │
                                     ▼
                          [Virtuelle Annulusebene]
                                     │
                                     ▼
                [Berechnung: Radius, Neigung, Ostienhöhe]
```

#### 2.4 Quantitative Ergebnisse & Validierung
* **Landmarken-Lokalisierungsfehler:**
  * Mittlere euklidische Distanz zwischen automatischer Erkennung und Experten-Referenz: **2,81 ± 2,08 mm**.
  * Zum Vergleich: Die Inter-Observer-Varianz zwischen den beiden Fachärzten lag bei **2,67 ± 2,52 mm**. Der Algorithmus liegt somit exakt im Bereich menschlicher Expertenkonsistenz.
* **Abstand Annulus zu Koronarostien:**
  * Automatisch gemessen: **16,9 ± 3,3 mm**.
  * Manuell gemessen: **17,1 ± 3,3 mm**.
  * Paardifferenz (*Paired Difference*): 1,89 ± 1,71 mm (menschliche Beobachterdifferenz: 1,38 ± 1,52 mm).

#### 2.5 Kritische Würdigung & Translation
Die Methode zeigte, dass geometriebasierte Landmarken-Erkennung ohne rechenintensive Trainingsprozesse reproduzierbare Messwerte liefert. Dies eliminiert systematische Messfehler bei der Auswahl der TAVI-Größe (z. B. 23 mm vs. 26 mm oder 29 mm Prothesen) und bildet die mathematische Grundlage moderner automatisierter TAVI-Planungsprogramme.

---

<a name="3-haghiashtiani-et-al-2020"></a>
## 3. Haghiashtiani et al. (2020)
### *3D printed patient-specific aortic root models with internal sensors for minimally invasive applications*
*Science Advances (2020), 6(35), eabb4641* | [DOI: 10.1126/sciadv.abb4641](https://doi.org/10.1126/sciadv.abb4641) | [PMC7455187](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7455187/)

#### 3.1 Klinischer & Wissenschaftlicher Problemkontext
Bisherige 3D-gedruckte anatomische Modelle sind passive Silikon- oder Plastikabgüsse. Sie bilden die Geometrie ab, liefern dem Arzt während eines simulierten Eingriffs jedoch kein Feedback über physikalische Kräfte. Bei der TAVI dehnt sich der ballon- oder selbstexpandierende Stent gegen die verkalkte Aortenwand aus. Übermäßiger Radialdruck führt zu Geweberissen (Annulusruptur) oder komprimiert das Reizleitungssystem (AV-Block mit Herzschrittmacherpflicht). Ein zu geringer Anpressdruck führt dagegen zu Blutleckagen neben der Prothese (PVL).

#### 3.2 Bilddatensatz & Akquisition
* **Datengrundlage:** Hochauflösende Kontrastmittel-CT-Scans von TAVI-Patienten (mit stark kalzifizierten stenosierten Aortenklappen) sowie gesunde Vergleichsdatensätze.
* **Segmentierung:** Segmentierung in *Materialise Mimics* mit gezielter Aufteilung in drei morphologisch und biomechanisch getrennte STL-Komponenten:
  1. Elastische Aortenwurzelwand und Myokardmanschette des LVOT
  2. Flexible Aortenklappensegel
  3. Starre, unregelmäßige Verkalkungskerne (*Calcium Nodules*)

#### 3.3 Technische Methodik & 3D-Druck-Pipeline
Die Autoren entwickelten eine revolutionäre, hybride additive Fertigungsplattform, die viskositätsoptimierte Silikontinten mit dem Direktdruck von leitfähigen Sensorbahnen kombiniert:
1. **Material-Engineering:** Formulierung maßgeschneiderter, UV-härtbarer Silikontinten (Polydimethylsiloxan, PDMS), die das nichtlineare elastische Spannungs-Dehnungs-Verhalten nativer Segel ($E \approx 1\text{–}2\text{ MPa}$) und der Aortenwand ($E \approx 0,3\text{–}0,6\text{ MPa}$) exakt nachahmen.
2. **Sensor-Integration:** Auf die segmentierte Innenkontur der Aortenlandezone wird ein flexibles, 3D-konformes Sensorarray direkt im Extrusionsverfahren gedruckt.
   * Aufbau der Sensoren: Ein flexibler dielektrischer Elastomer-Kern, eingebettet zwischen zwei dehnbaren Elektroden aus leitfähigen Nanokompositen (Silber-Nanopartikel in Silikonmatrix).
3. **Multimaterial-Druck:** Schichtweiser Aufbau des Gesamtmodells: Weiche Segel, elastische Wandung, steifes Stützmaterial für Kalziumplaques und integrierte piezoresistive/kapazitive Sensoren in einem Arbeitsgang.

```
       [Patienten-CT-Scan]
               │
               ▼
[Segmentierung in 3 Gewebeklassen]
 ├── 1. Weiche Wurzelwand (Silikontinte A)
 ├── 2. Flexible Segel (Silikontinte B)
 └── 3. Starre Verkalkungen (Rigides Polymer)
               │
               ▼
[Hybrides 3D-Druckverfahren]
 ├── Multimaterial-Gewebestruktur
 └── Koaxiales Drucken integrierter Sensorarrays
               │
               ▼
[Sensor-Aktivierte Smarte Aortenwurzel] ──► Echtzeit-Kraftmessung bei TAVR
```

#### 3.4 Quantitative Ergebnisse & Validierung
* **Geometrische Maßhaltigkeit:** Abweichung zwischen dem postoperativen Patienten-CT und dem gedruckten Modell lag im optischen 3D-Scan bei **unter 0,18 mm**.
* **Sensorcharakteristik:** Lineare Druckempfindlichkeit im physiologisch und interventionell relevanten Bereich von **0 bis 250 kPa** mit Ansprechzeiten unter 20 ms.
* **In-vitro-Simulation:** Im dynamischen Pulsduplikator zeigte das Modell realistische Öffnungs- und Schließdynamiken. Bei Einsetzen einer klinischen TAVR-Prothese (Medtronic CoreValve) wiesen die Sensoren nach, dass asymmetrisch verkalkte Taschenklappen punktuelle Druckspitzen von **über 180 kPa** auf die Aortenwand ausüben, während symmetrische Zonen homogen unter 60 kPa blieben.

#### 3.5 Kritische Würdigung & Translation
Diese Studie markiert den Übergang von rein anatomischen Anschauungsmodellen zu **funktionalen bioelektronischen Phantomen**. Sie ermöglicht es interventionellen Kardiologen, vor der Operation am Patienten physisch zu messen, bei welcher Implantationstiefe und welchem Prothesendurchmesser die mechanische Wandspannung minimiert und die Dichtigkeit maximiert wird.

---

<a name="4-housden-et-al-2013"></a>
## 4. Housden et al. (2013)
### *Three-Modality Registration for Guidance of Minimally Invasive Cardiac Interventions*
*Functional Imaging and Modeling of the Heart (FIMH 2013), LNCS Springer, Vol. 7945, S. 158–165* | [DOI: 10.1007/978-3-642-38899-6_19](https://doi.org/10.1007/978-3-642-38899-6_19)

#### 4.1 Klinischer & Wissenschaftlicher Problemkontext
Bei strukturellen Herzinterventionen im Katheterlabor stehen Operateure vor einem sensorischen Dilemma:
* **2D-Fluoroskopie (Röntgen):** Bietet hervorragende Echtzeit-Führung von Metallkathetern und Stents, zeigt aber keinerlei Weichteile (Aortenwand und Segel sind unsichtbar).
* **3D-TEE (Transösophagealer Ultraschall):** Bietet exzellente dynamische Weichteildarstellung, hat jedoch ein enges Sichtfeld und erschwert die globale räumliche Orientierung.
* **Präoperatives 3D-CT/MRT:** Bietet die perfekte Gesamtanatomie, ist aber statisch und spiegelt die aktuelle Lagerung des Patienten auf dem OP-Tisch nicht wider.
Ziel der Autoren war es, alle drei Bildquellen in ein einziges, synchronisiertes Koordinatensystem zu überführen.

#### 4.2 Experimenteller Aufbau & Bilddaten
* **Versuchsaufbau:** Validierung an einem anthropomorphen dynamischen Thoraxphantom mit pulsierendem Herz- und Aortenmodell sowie retrospektiven Patientendaten.
* **Beteiligte Modalitäten:**
  1. Präoperatives EKG-gated 3D-CT der Aorta.
  2. Intraoperatives 3D-TEE-Volumen (motorisierte matrix-array transösophageale Ultraschallsonde).
  3. Live-Fluoroskopie über einen monoplanaren C-Bogen.

#### 4.3 Technische Methodik & Registrierungskette
Das Gesamtsystem basiert auf einer hierarchischen Registrierungsarchitektur:
1. **Elektromagnetisches Tracking (EM-Tracking):** Ein miniaturisierter 6-DOF-Magnetsensor an der Spitze der TEE-Sonde erfasst deren Position und Orientierung im Magnetfeld eines externen Feldgenerators kontinuierlich.
2. **Optisch-Magnetische Kalibrierung:** Der EM-Feldgenerator wird mit dem Koordinatensystem des C-Bogens kalibriert (Tracking-Transformation $T_{\text{EM}\to\text{Fluoro}}$).
3. **2D-3D-Intensitätsregistrierung:** Aus dem präoperativen 3D-CT werden synthetische Röntgenprojektionen (*Digitally Reconstructed Radiographs*, DRRs) berechnet. Durch automatischen Abgleich der DRRs mit zwei unter unterschiedlichen C-Bogen-Winkeln akquirierten Röntgenbildern wird die Lage des CTs zum Patienten auf dem Tisch exakt eingepasst ($T_{\text{CT}\to\text{Fluoro}}$).
4. **Ultraschall-zu-CT-Kopplung:** Durch die bekannte räumliche Kalibrierung der TEE-Sonde wird das 3D-Ultraschallvolumen in das 3D-CT-Modell transformiert.

```
[Präoperatives 3D-CT]                   [3D-TEE Ultraschall]
          │                                      │
  (DRR-Registrierung)                    (EM-Sonden-Tracking)
          │                                      │
          ▼                                      ▼
     [T_CT->Fluoro]                         [T_TEE->Fluoro]
          │                                      │
          └───────────────┬──────────────────────┘
                          ▼
             [Gemeinsamer Koordinatenraum]
                          │
                          ▼
     [Augmented-Reality-Overlay im Live-Röntgenbild]
```

#### 4.4 Quantitative Ergebnisse & Genauigkeit
* **Target Registration Error (TRE):** Der Gesamtregistrierungsfehler (Abweichung zwischen den überlagerten anatomischen Zielpunkten der Aortenklappe und ihrer wahren Position im Röntgenbild) lag im Mittel bei **$2,14 \pm 0,86\text{ mm}$**.
* **Latenz:** Die Aktualisierung der 3D-Overlays erfolgte in Echtzeit mit einer Bildwiederholrate, die für die intraoperative Führung ohne störende Verzögerung ausreichte.
* **Klinische Darstellungsqualität:** Die aus dem CT und TEE extrahierten Klappenkonturen (Annuluslinie, Segelansätze und Koronarostien) wurden stabil als farbige Umrisslinien über das fluoroskopische Live-Bild geblendet.

#### 4.5 Kritische Würdigung & Translation
Die Arbeit schuf die Grundlagen für moderne *Augmented Reality*-Systeme im Hybrid-OP. Der Operateur sieht beim Vorschieben der Klappenprothese unter Röntgenstrahlung exakt, auf welcher Höhe der anatomische Weichteilannulus liegt, ohne wiederholt nephrotoxisches Kontrastmittel injizieren zu müssen.

---

<a name="5-inomata-et-al-2024"></a>
## 5. Inomata et al. (2024)
### *Automatic Aortic Valve Extraction Using Deep Learning with Contrast-Enhanced Cardiac CT Images*
*Journal of Cardiovascular Development and Disease (2024/2025), 12(1), 3* | [DOI: 10.3390/jcdd12010003](https://doi.org/10.3390/jcdd12010003) | [PMC11766280](https://pmc.ncbi.nlm.nih.gov/articles/PMC11766280/)

#### 5.1 Klinischer & Wissenschaftlicher Problemkontext
Für die präoperative Planung von TAVI und chirurgischem Aortenklappenersatz ist die Fläche des Aortenklappenannulus der primäre Referenzwert für die Prothesengröße. Typische Segmentierungsmodelle neigen jedoch dazu, an kontrastschwachen Schnittstellen (Übergang Myokard–Blutpool–Klappenring) fehlerhafte Voxelinseln zu erzeugen oder den Annulus zu weit auszudehnen (*Leaking*). Die Autoren untersuchten, ob eine Formulierung des Problems als Objekterkennung (Bounding Box) der reinen semantischen Segmentierung klinisch überlegen ist.

#### 5.2 Bilddatensatz & Vorverarbeitung
* **Datensatz:** 32 klinische Kontrastmittel-CT-Scans des Herzens (*Contrast-Enhanced Cardiac CT*, CECT).
* **Vorverarbeitung & Augmentation:** Um dem Overfitting bei kleiner Fallzahl vorzubeugen, wurde eine intensive Datenaugmentation durchgeführt: isotrope Skalierung (0,85× bis 1,15×), Rotationen (-20° bis +20°) und Grauwerttransformationen (Simulation unterschiedlicher Kontrastmitteldichten).
* **Evaluation:** 5-fache Kreuzvalidierung (*Five-Fold Cross-Validation*). Als Ground Truth dienten manuelle Segmentierungen erfahrener Medizinphysiker und Radiologen.

#### 5.3 Technische Architekturen im Vergleich
Zwei grundverschiedene Deep-Learning-Philosophien traten gegeneinander an:
1. **Semantische Segmentierung (*DeepLabv3+*):**
   * Verwendet ResNet/Xception als Backbone.
   * Nutzt *Atrous Spatial Pyramid Pooling (ASPP)*, um Multiskalen-Kontextinformationen ohne Auflösungsverlust zu erfassen.
   * Ziel: Klassifikation jedes einzelnen Voxels als Annulus oder Hintergrund.
2. **Objekterkennung (*YOLOv2* / You Only Look Once):**
   * Grid-basierte Regression zur direkten Vorhersage von Begrenzungsrahmen (*Bounding Boxes*) und Objekt-Konfidenzen.
   * Fokussiert auf die räumliche Umgrenzung der gesamten Klappenringebene als anatomische Entität.

#### 5.4 Quantitative Ergebnisse & Leistungsmetriken
Die Auswertung ergab eine überraschend deutliche Überlegenheit des Objekterkennungsansatzes:
* **Dice Similarity Coefficient (DSC):**
  * YOLOv2 (Objekterkennung): **$0,809 \pm 0,042$**
  * DeepLabv3+ (Segmentierung): **$0,711 \pm 0,068$**
  * Der Unterschied war statistisch signifikant ($p < 0,01$).
* **Fehleranalyse:**
  * DeepLabv3+ zeigte zahlreiche falsch-positive Voxel im Bereich des membranösen Septums und der anterioren Mitralsegelinsertion.
  * YOLOv2 wies eine deutlich höhere *Precision* und *Recall* auf.
* **Flächenbestimmung des Annulus:**
  * Der mittlere absolute Fehler bei der automatischen Berechnung der Aortenklappenannulus-Fläche betrug bei YOLOv2 lediglich **$2,55\text{ mm}^2$**, was klinisch vernachlässigbar ist.

```
Vergleich der Ansätze:
┌─────────────────────────┬──────────────┬──────────────┐
│ Metrik                  │ DeepLabv3+   │ YOLOv2       │
├─────────────────────────┼──────────────┼──────────────┤
│ Dice-Koeffizient (DSC)  │ 0,711        │ 0,809        │
│ Falsch-Positive Voxel   │ Moderat-Hoch │ Sehr gering  │
│ Annulus-Flächenfehler   │ > 6,2 mm²    │ 2,55 mm²     │
│ Robustheit bei Artefakt │ Anfällig     │ Sehr stabil  │
└─────────────────────────┴──────────────┴──────────────┘
```

#### 5.5 Kritische Würdigung & Translation
Die Studie liefert eine wichtige Lehre für KI-Entwickler in der kardiovaskulären Bildgebung: Wenn das Ziel die Bestimmung abgeleiteter klinischer Parameter (wie Annulusfläche, Durchmesser oder Landmarken) ist, führt die Lokalisierung über Bounding-Box-Detektoren oft zu robusteren Ergebnissen als rein pixelbasierte Segmentierer, die sich leicht in Bildrauschen und Weichteilartefakten verlieren.

---

<a name="6-lasso-et-al-2022"></a>
## 6. Lasso et al. (2022)
### *SlicerHeart: An open-source computing platform for cardiac image analysis and modeling*
*Frontiers in Cardiovascular Medicine (2022), 9, Art. 886549* | [DOI: 10.3389/fcvm.2022.886549](https://doi.org/10.3389/fcvm.2022.886549) | [PMC9485637](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9485637/)

#### 6.1 Klinischer & Wissenschaftlicher Problemkontext
Kommerzielle Softwarelösungen für die kardiale Bildverarbeitung (wie Materialise Mimics oder 3mensio) sind für Forschungsgruppen und kleinere Kliniken aufgrund exorbitanter Lizenzkosten (oft fünfstellig pro Arbeitsplatz) unzugänglich. Zudem sind proprietäre Systeme „Black Boxes“, deren Algorithmen nicht modifiziert werden können. Vor allem für die Analyse von dreidimensionalem Ultraschall (3D-TEE) fehlten offene Standards, da Ultraschallhersteller ihre Rohdaten in verschlüsselten, herstellereigenen DICOM-Formaten ablegen.

#### 6.2 Systemarchitektur & Implementierung
*SlicerHeart* wurde als modulares Open-Source-Toolkit auf Basis der etablierten Bildverarbeitungssoftware *3D Slicer* entwickelt:
* **Programmierbasis:** C++ und Python mit vollständiger Anbindung an die *Insight Segmentation and Registration Toolkit (ITK)* und *Visualization Toolkit (VTK)* Bibliotheken.
* **Herstellerunabhängiger Ultraschall-Import:** Implementierung von Plugins zum direkten Einlesen und Entschlüsseln von 3D-Volumendaten führender Ultraschallsysteme (GE Healthcare Kretz-Format, Philips Healthcare QLAB-Container).
* **Multiplanare Echtzeit-Rekonstruktion:** Erweiterte GPU-basierte Volume-Rendering-Pipelines, die es erlauben, 3D-Ultraschallvolumina intraoperativ mit dynamischen Schnittebenen frei im Raum zu schneiden und zu betrachten.

#### 6.3 Die Herzklappen- und 3D-Druck-Funktionalitäten
Für die Segmentierung und 3D-Druck-Aufbereitung bietet SlicerHeart spezialisierte Workflows:
1. **Valve Modeling Module:** Spezielle interaktive Werkzeuge zur Modellierung von Aorten- und Mitralklappen. Der Anwender setzt wenige anatomische Stützpunkte; das System generiert automatisch B-Spline-Kurven für den Annulus und trianguliert die Klappentaschen.
2. **Segmentations-Editor für CT & TEE:** Schwellenwertbasierte Segmentierung, Region-Growing und Wasserscheiden-Algorithmen, die für die geringen Kontrastverhältnisse von Ultraschall optimiert sind.
3. **Direkte 3D-Druck-Schnittstelle:**
   * Automatische Triangulierung und Generierung geschlossener Oberflächennetze (*Watertight Surface Meshes*).
   * Werkzeuge zur Modellglättung (*Laplacian / Windowed-Sinc Smoothing*), Reduzierung der Dreiecksanzahl (*Decimation*) und Erzeugung von künstlichen Hüllwandstärken.
   * Direkter Export in fehlerfreie STL- und 3MF-Dateien für den 3D-Druck.

```
[Kardiale Rohdaten (CT / 3D-TEE)]
               │
               ▼
   [SlicerHeart Import-Engine]
 (GE Kretz / Philips QLAB Decoder)
               │
               ▼
  [Segmentierung & Modellierung]
 ├── Valve Modeling Modul (B-Splines)
 └── Multiplanare Schwellenwert-Maskierung
               │
               ▼
      [Mesh-Postprocessing]
 ├── Glättung & Decimation
 └── Wandstärken-Extrusion
               │
               ▼
[Export: STL / 3MF für 3D-Drucker]
```

#### 6.4 Validierung & Anwendungsbeispiele
Die Autoren demonstrieren den erfolgreichen Einsatz der Plattform an zahlreichen komplexen klinischen Szenarien:
* 3D-Modellierung und anschließender 3D-Druck von Patienten mit komplexen angeborenen Herzfehlern (*Congenital Heart Disease*, CHD).
* Patientenspezifische Simulation von Transkatheter-Klappenprothesen zur präoperativen Kollisions- und Passformprüfung.
* Präzise quantitative Analyse von Klappenöffnungsflächen und Regurgitationsöffnungen im 3D-TEE.

#### 6.5 Kritische Würdigung & Translation
*SlicerHeart* demokratisiert die kardiovaskuläre 3D-Bildanalyse. Es stellt Forschenden weltweit eine wissenschaftlich transparente, kostenlose und kontinuierlich erweiterbare Pipeline zur Verfügung, die vom medizinischen Ultraschall- oder CT-Rohdatensatz direkt zur fertigen Druckdatei führt.

---

<a name="7-ma-et-al-2022"></a>
## 7. Ma et al. (2022)
### *Application of cardiovascular 3-dimensional printing in Transcatheter aortic valve replacement*
*Cell Regeneration (Springer Nature, 2022), 11(1), Art. 35* | [DOI: 10.1186/s13619-022-00129-4](https://doi.org/10.1186/s13619-022-00129-4) | [PMC9485371](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9485371/)

#### 7.1 Klinischer & Wissenschaftlicher Problemkontext
TAVI/TAVR hat sich als Standardverfahren für ältere und Hochrisikopatienten etabliert, wird zunehmend aber auch bei jüngeren Niedrigrisikopatienten eingesetzt. Bei komplexen Anatomien – insbesondere bikuspiden Aortenklappen (BAV), extremer Kalzifikation, flachen Sinus Valsalvae oder tief sitzenden Koronararterien – stoßen zweidimensionale Planungsansätze an ihre Grenzen. Die Autoren liefern einen umfassenden State-of-the-Art-Review und Praxisleitfaden über den gesamten Prozess der patientenspezifischen 3D-Druckerstellung für TAVR.

#### 7.2 Die vollständige Scan-to-Print-Prozesskette
Der Artikel beschreibt detailliert die vier Phasen der Daten- und Materialverarbeitung:

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. Akquisition: EKG-getriggertes CTA, Schichtdicke ≤ 0,75 mm            │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 2. Segmentierung: Trennung Blutpool (150-450 HU) & Kalk (> 600 HU)      │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 3. CAD-Optimierung: Wandstärken-Extrusion (1,5-2,0 mm), Glättung        │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 4. Multimaterial-Druck: Elastomer für Wand (A30-A50) & Rigides Harz für │
│    Kalk (Shore D)                                                       │
└─────────────────────────────────────────────────────────────────────────┘
```

1. **Bildakquisition:**
   * Empfohlen wird ein EKG-gegatetes Kontrastmittel-CTA mit einer räumlichen Auflösung von $\le 0,75\text{ mm}$ Schichtdicke.
   * Rekonstruktion in der mittleren Diastole (70–75 % des RR-Intervalls) für den stenosierten Klappenschluss oder der Endsystole (30–35 %) zur Analyse der maximalen Auslenkung.
2. **Segmentierung & Schwellenwertbildung:**
   * Import der DICOM-Daten in Segmentierungstools (z. B. Mimics, 3D Slicer).
   * Differenzierung über Hounsfield-Einheiten: Kontrastmittelgefüllter Blutpool der Aorta (ca. 150–450 HU), stark verkalkte Zonen (> 600–800 HU).
   * Manuelles Trennen der Aorta von anatomischen Nachbarstrukturen (Truncus pulmonalis, linker Vorhof).
3. **CAD-Design & Netzoptimierung:**
   * **Problem der Wandstärke:** Ein nativer CT-Scan segmentiert nur das Blutvolumen (*Lumen Cast*). Um ein hohles, implantierbares Modell zu drucken, muss dem Modell in CAD-Software (z. B. *3-matic*) eine definierte Wandung hinzugefügt werden.
   * Die Autoren empfehlen eine homogene Schalenextrusion (*Hollowing / Outer Shell*) von **1,5 bis 2,0 mm**, um strukturelle Integrität beim Aufdehnen des Stents zu gewährleisten.
   * Netzreparatur: Schließen nicht-manifolder Kanten, Beseitigen von Selbstdurchdringungen (*Self-Intersections*).
4. **Additive Fertigung (3D-Druck) & Materialwahl:**
   * **PolyJet-Technologie:** Aktueller Goldstandard für kardiovaskuläre Modelle. Erlaubt den gleichzeitigen Druck flexibler Photopolymere (z. B. *Stratasys Agilus30* oder *TangoPlus*, Shore-Härte A 30–50) für die elastische Gefäßwand und harter Harze (*Vero-Serie*, Shore-Härte D 80) für die Verkalkungen.
   * **Silikonguss:** Alternativ 3D-Druck einer Negativform (Gussform) und Ausgießen mit biokompatiblem 2-Komponenten-Silikon.

#### 7.3 Klinische Anwendungen & Nutzen
* **In-vitro-Klappenentfaltung (*Dry Run*):** Die geplante Klappe (z. B. Edwards SAPIEN 3 oder Medtronic Evolut) wird im 3D-Druck unter Durchleuchtung freigesetzt. Der Operateur beurteilt die Verankerung und das Stentverhalten vor dem Eingriff.
* **Prävention von Komplikationen:**
  * *Paravalvular Leak (PVL):* Sichtprüfung, ob Kalkbrocken verhindern, dass der Stent dicht an der Gefäßwand anliegt.
  * *Koronarverschluss:* Messung des verbleibenden Abstands zwischen verdrängtem Segel und den Koronarostien.
  * *Postprozedurale Stent-Analyse:* Post-TAVR-CT-Scans können gedruckt werden, um Stentdeformierungen und asymmetrische Expansionen retrospektiv zu analysieren.

#### 7.4 Kritische Würdigung & Ausblick
3D-Druck in der TAVR ist die ultimative Form der personalisierten Medizin. Als größte Hürden für den Routineeinsatz identifizieren die Autoren die Kosten für High-End-Multimaterialdrucker sowie die Vorbereitungszeit von 6 bis 24 Stunden, weshalb der 3D-Druck derzeit primär hochkomplexen anatomischen Grenzfällen vorbehalten bleibt.

---

<a name="8-mao-et-al-2024"></a>
## 8. Mao et al. (2024)
### *Rapid segmentation of computed tomography angiography images of the aortic valve: the efficacy and clinical value of a deep learning algorithm*
*Frontiers in Bioengineering and Biotechnology (2024), 12, Art. 1285166* | [DOI: 10.3389/fbioe.2024.1285166](https://doi.org/10.3389/fbioe.2024.1285166) | [PMC11169779](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11169779/)

#### 8.1 Klinischer & Wissenschaftlicher Problemkontext
Vor TAVR-Eingriffen müssen CT-Datensätze vermessen und 3D-rekonstruiert werden. Manuelle oder semi-automatische Workflows in klinischen Core-Labs dauern üblicherweise 30 bis 60 Minuten pro Patient. Bei hohem Patientenaufkommen führt dies zu Engpässen. Ziel der multizentrischen Studie war es, die Zuverlässigkeit und Verarbeitungsgeschwindigkeit des KI-basierten Komplettsystems *CVPILOT* (TAVIMercy Data Technology) im realen klinischen Einsatz zu testen.

#### 8.2 Studiendesign & Patientenkohorte
* **Kohorte:** 183 konsekutive Patienten, die sich zwischen Januar 2021 und Dezember 2022 an spezialisierten Herzzentren einer TAVR unterzogen.
* **Bildgebung:** Standardisierte kontrastverstärkte CT-Angiographie-Scans der gesamten Aorta und des Herzens.
* **Validierungsprotokoll:** Die Rekonstruktionsqualität der KI-generierten Modelle wurde mit unabhängigen Testdatensätzen evaluiert und durch erfahrene interventionelle Kardiologen und Herzchirurgen klinisch nachbewertet.

#### 8.3 Algorithmen & Systemarchitektur von CVPILOT
Das System führt eine vollautomatische 3D-Rekonstruktion der gesamten Aortenwurzel durch und unterteilt die kardiovaskuläre Anatomie in funktionelle Substrukturen:
* **Deep Neural Network Backbone:** Modifizierte 3D-FCN-Architektur mit hierarchischen Residual-Blöcken zur gleichzeitigen Multi-Label-Segmentierung.
* **Segmentierte Klassen:**
  1. Aorta ascendens (Hauptstamm)
  2. Linker Ventrikel / LVOT (Myokard- und Kavitätsgrenzen)
  3. Aortenklappensegel (*Leaflets*)
  4. Kalzifizierte Plaques (*Calcifications*)
* **Automatische Parameterberechnung:** Extraktion von Annulusumfang, abgeleitetem Durchmesser (*perimeter-derived diameter*), Maximal-/Minimaldurchmesser, Fläche, Abstand zu den Koronarabgängen und Gesamt-Kalkvolumen.

#### 8.4 Quantitative Ergebnisse & Validierung
* **Segmentierungsleistung (Dice Similarity Coefficient, DSC):**
  * Aorta ascendens: **0,9806** (Training) / **0,9711** (Validierung)
  * Linker Ventrikel: **0,9603** (Training) / **0,9643** (Validierung)
  * Kalzifikationen: **0,8814** (Training) / **0,8630** (Validierung)
  * Aortenklappensegel: **0,8049** (Training) / **0,7931** (Validierung)
* **Geschwindigkeitsoptimierung:** 
  Über einen Beobachtungs- und Optimierungszeitraum von 6 Monaten konnte die Rechen- und Modellierungszeit des Gesamtsystems drastisch gesenkt werden: von anfangs mehreren Minuten auf im Schnitt **19,83 Sekunden** pro Patient.
* **Klinische Bewertung:** Die generierten 3D-Modelle wurden in über 95 % der Fälle von den behandelnden Chefärzten ohne manuelle Nachkorrektur für die operative Fallbesprechung freigegeben.

#### 8.5 Kritische Würdigung & Translation
CVPILOT beweist, dass moderne Deep-Learning-Algorithmen die präoperative TAVR-Planung revolutionieren können. Die Verarbeitungszeit von unter 20 Sekunden bei Dice-Werten von 0,86 für Kalk und fast 0,80 für die Segel eliminiert die zeitliche Barriere vollständig. Die so gewonnenen Segmentierungsdaten stehen unmittelbar für Simulationsberechnungen oder 3D-Drucke zur Verfügung.

---

<a name="9-ripley-et-al-2016"></a>
## 9. Ripley et al. (2016)
### *3D printing based on cardiac CT assists anatomic visualization prior to transcatheter aortic valve replacement*
*Journal of Cardiovascular Computed Tomography (2016), 10(1), 28–36* | [DOI: 10.1016/j.jcct.2015.12.004](https://doi.org/10.1016/j.jcct.2015.12.004) | [PMC5573584](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5573584/)

#### 9.1 Klinischer & Wissenschaftlicher Problemkontext
Paravalvuläre Aortenregurgitation (PAR / PVL) – das unvollständige Abdichten zwischen Prothesenstent und verkalktem Annulus – ist eine gefürchtete TAVR-Komplikation, die mit einer signifikant erhöhten Langzeitmortalität einhergeht. Die Vorhersage anhand von 2D-CT-Schnittbildern ist unpräzise, da das Ausmaß der Lückenbildung von der dreidimensionalen Steifigkeitsverteilung der Verkalkungen abhängt. Ripley et al. untersuchten als Pioniere, ob patientenspezifische 3D-Drucke das Auftreten von PAR prospektiv vorhersagen können.

#### 9.2 Studiendesign & Patientengruppe
* **Kohorte:** 16 TAVR-Patienten (retrospektive Fall-Kontroll-Studie am Brigham and Women’s Hospital, Harvard Medical School):
  * **9 Patienten mit nachgewiesener PAR:** Postoperativ im transthorakalen Echo (TTE) verblindet diagnostizierte paravalvuläre Leckage.
  * **7 gematchte Kontrollpatienten ohne PAR:** Identisch bezüglich Alter, Geschlecht, Klappengröße und Prothesentyp, jedoch ohne Leckage.

#### 9.3 Technischer Workflow (CT $\to$ 3D-Druck $\to$ Lichttest)
1. **Segmentierung:** EKG-getriggerte Kontrast-CT-Datensätze wurden in *Materialise Mimics* verarbeitet. Manuelle Schwellenwert-Segmentierung trennte das Aortenlumen und das Myokard vom hyperdensen Kalzium.
2. **CAD & STL-Erstellung:** Überführen der Daten in geschlossene STL-Oberflächennetze. Den Aortenwurzeln wurde eine definierte Wandung verliehen.
3. **Multimaterial-Druck:** 
   * Drucker: *Stratasys Objet Connex500* (PolyJet-Verfahren).
   * Material 1: *TangoPlus* (transparentes, gummiartiges Photopolymer) für die Aortenwand und den LVOT.
   * Material 2: *VeroWhite* (weißes, starres Harz) für die verkalkten Plaques.
4. **Der Lichttransmissionstest (*Light Transmission Test*):**
   * Maßstabsgetreu 3D-gedruckte Klappenstents (entsprechend der beim Patienten tatsächlich implantierten Größe) wurden im 3D-Aortenwurzelmodell exakt auf Entfaltungshöhe eingesetzt.
   * Das Modell wurde von innen mit einer standardisierten Lichtquelle beleuchtet. Licht, das durch Spalten zwischen Klappenstent und unregelmäßig verkalkter Wand nach außen drang, wurde quantitativ als Prädiktor für einen paravalvulären Blutfluss gewertet.

```
[Patienten-CTA] ──► [Segmentierung: Wand & Kalk getrennt]
                             │
                             ▼
              [Multimaterial PolyJet-Druck]
               ├── TangoPlus: Flexible Wand
               └── VeroWhite: Starre Verkalkung
                             │
                             ▼
         [Einsetzen des Stents in das Modell]
                             │
                             ▼
                [Lichttransmissionstest]
                 ├── Licht dringt durch ──► Vorhersage: PVL positiv
                 └── Vollständig dicht  ──► Vorhersage: PVL negativ
```

#### 9.4 Quantitative Ergebnisse & Validierung
* **Druckpräzision:** Hervorragende Übereinstimmung der Annulusmaße zwischen 3D-Druck und den CT-Schnittbildern: mittlere Differenz von **$-0,34\text{ mm}$** ($95\text{ \% Limits of Agreement: } \pm 1,3\text{ mm}$). Die gedruckten Klappenstents wichen weniger als **$0,1\text{ mm}$** von den Sollmaßen ab.
* **Prädiktive Genauigkeit:**
  * Der Lichttransmissionstest sagte das Auftreten von PAR bei **6 von 9 Patienten** korrekt voraus (6 True Positives, 3 False Negatives).
  * Das Ausbleiben einer PAR wurde bei **5 von 7 Kontrollpatienten** korrekt vorhergesagt (5 True Negatives, 2 False Positives).
  * Die Sensitivität lag bei 67 %, die Spezifität bei 71 %.

#### 9.5 Kritische Würdigung & Translation
Die Arbeit bewies erstmals empirisch den klinischen Mehrwert des Multimaterial-3D-Drucks für die TAVR-Komplikationsvermeidung. Sie zeigte aber auch die Limitationen rein optischer Tests auf: Blut verhält sich viskoser als Licht, und das Myokardgewebe des LVOT übt in vivo eine dynamische Rückstellkraft aus, die ein starres Druckharz nicht perfekt abbildet.

---

<a name="10-santalo-corcoy-et-al-2023"></a>
## 10. Santaló-Corcoy et al. (2023)
### *TAVI-PREP: A Deep Learning-Based Tool for Automated Measurements Extraction in TAVI Planning*
*Diagnostics (2023), 13(20), Art. 3181* | [DOI: 10.3390/diagnostics13203181](https://doi.org/10.3390/diagnostics13203181) | [PMC10606167](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10606167/)

#### 10.1 Klinischer & Wissenschaftlicher Problemkontext
Die präoperative TAVI-Planung erfordert bis zu 25 anatomische Einzelmessungen am CT-Bildschirm. Neben der Inter-Observer-Variabilität ist der Zeitaufwand von ca. 30 Minuten pro Patient ein Engpass. Herkömmliche Voxel-Segmentierungsnetze (wie Standard-U-Nets) erzeugen zudem stufenförmige Oberflächen, die vor einer virtuellen Simulation oder einem 3D-Druck aufwendig geglättet werden müssen. *TAVI-PREP* wurde entwickelt, um Messungen und 3D-Oberflächennetze in einem Schritt vollautomatisch und artefaktfrei zu generieren.

#### 10.2 Datensatz & Trainingsgrundlage
* **Trainingsdaten:** Öffentlicher Benchmark-Datensatz *Multi-Modality Whole Heart Segmentation* (MM-WHS) sowie private klinische CT-Scans des Montreal Heart Institute.
* **Testkohorte:** 200 konsekutive klinische CT-Scans von TAVI-Patienten.
* **Validierung:** Alle Scans wurden durch einen erfahrenen Kardiologen manuell vermessen. Zur Erfassung der Inter-Observer-Variabilität analysierte ein zweiter Kardiologe unabhängig 115 dieser Scans.

#### 10.3 Technische Architektur von TAVI-PREP
Das System kombiniert zwei innovative Deep-Learning-Konzepte:
1. **MeshDeformNet (Graph Convolutional Network, GCN):**
   Anstatt Voxel zu klassifizieren, nimmt MeshDeformNet ein standardisiertes 3D-Referenz-Oberflächennetz (*Template Mesh*) der Aortenwurzel und deformiert dessen Knotenpunkte (*Vertices*) iterativ im 3D-Raum, bis das Netz perfekt mit den CT-Grauwertkanten des Patienten übereinstimmt. Das Resultat ist ein sofort topologisch konsistentes, geschlossenes Dreiecksnetz ohne Voxel-Stufenartefakte.
2. **3D Residual U-Net:**
   Dient der parallelen Identifikation kritischer Landmarken (Hingepoints, Kommissuren, Ostien).
3. **Automatisierte Messwertextraktion:**
   Ein nachgeschaltetes mathematisches Modul berechnet aus dem deformierten Netz und den Landmarken **22 klinische Schlüsselparameter**:
   * Annulus: Umfang, abgeleiteter Durchmesser, Fläche, minimale/maximale Durchmesser.
   * Sinus Valsalvae: Durchmesser jedes der drei Sinus, Kommissurenabstände.
   * Sinutubulärer Übergang (STJ): Durchmesser und Höhe.
   * LVOT-Dimensionen und vertikale Koronarostien-Abstände.

```
                   [Patienten-CT-Volumen]
                             │
            ┌────────────────┴────────────────┐
            ▼                                 ▼
   [MeshDeformNet (GCN)]            [3D Residual U-Net]
   (Deformiert Template-Netz)       (Detektiert Landmarken)
            │                                 │
            ▼                                 ▼
  [Glattes 3D-Oberflächennetz]      [Exakte Landmarken-Koordinaten]
            │                                 │
            └────────────────┬────────────────┘
                             ▼
               [Automatisches Messmodul]
              (Extrahiert 22 TAVI-Parameter)
```

#### 10.4 Quantitative Ergebnisse & Validierung
* **Pearson-Korrelation ($r$):** Für fast alle 22 Geometrieparameter erzielte TAVI-PREP im Vergleich zum Kardiologen Korrelationskoeffizienten zwischen **$r = 0,90$ und $0,97$**.
* **Mittlerer relativer Fehler (*Mean Absolute Relative Error*):** Lag für Annulus-, Sinus- und STJ-Dimensionen stabil unter **5 %**.
* **Koronarhöhen (bekannte Problemzone):**
  * Linkes Koronarostium: $r = 0,80$; relativer Fehler: 11,6 %.
  * Rechtes Koronarostium: $r = 0,72$; relativer Fehler: 16,5 %.
  * Diese Varianzen deckten sich mit der Diskrepanz zwischen den beiden menschlichen Kardiologen, da Koronarabgänge bei diffuser Sklerose anatomisch schwer abzugrenzen sind.
* **Bias:** TAVI-PREP zeigte in Bland-Altman-Analysen keinerlei systematische Über- oder Unterschätzung über das gesamte Messspektrum.

#### 10.5 Kritische Würdigung & Translation
TAVI-PREP ist ein Paradebeispiel für moderne CAD-integrierte KI: Durch die Verwendung von *MeshDeformNet* entfällt die fehleranfällige Kette aus Voxel-Segmentierung, Marching-Cubes-Triangulierung und Netzglättung. Das generierte Netz kann direkt in Slicing-Software geladen und 3D-gedruckt werden.

---

<a name="11-thorburn-et-al-2020"></a>
## 11. Thorburn et al. (2020)
### *Three-dimensional printing for assessment of paravalvular leak in transcatheter aortic valve implantation*
*Journal of Cardiothoracic Surgery (2020), 15(1), Art. 211* | [DOI: 10.1186/s13019-020-01255-3](https://doi.org/10.1186/s13019-020-01255-3) | [PMC7405457](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7405457/)

#### 11.1 Klinischer & Wissenschaftlicher Problemkontext
Während Ripley et al. (2016) zur Leckagevorhersage auf einen rein statischen Lichttransmissionstest setzten, wollten Thorburn und Mitarbeiter die physikalischen Strömungsverhältnisse realitätsnah simulieren. Wasser besitzt eine andere Viskosität und Grenzflächenspannung als Licht und verhält sich unter Druck ähnlich wie Blutplasma. Die Autoren entwickelten ein standardisiertes, drucküberwachtes hydrodynamisches Prüfprotokoll an 3D-gedruckten Patientenwurzeln.

#### 11.2 Studiendesign & Patientenkohorte
* **Patienten:** 5 Hochrisikopatienten (1 Frau, 4 Männer; Alter 68 bis 87 Jahre), die sich am Memorial University of Newfoundland Herzzentrum einer TAVI unterzogen hatten.
* **Klinisches Outcome:** Bei allen 5 Patienten war der postoperative Grad der paravalvulären Leckage durch transthorakale Echokardiographie (TTE) exakt dokumentiert (Spektrum von „kein PVL“ über „minimal/trivial“ bis hin zu relevantem PVL).

#### 11.3 Die hydrodynamische Prüfpipeline
1. **Bildaufbereitung:** Präoperative, EKG-gegatete CTA-Scans wurden segmentiert. Der Fokus lag auf der exakten geometrischen Wiedergabe des LVOT, des Aortenannulus, der Taschenklappen und der Koronarostien.
2. **CAD-Design:** Das Modell wurde mit einer definierten Wandungsdicke versehen. An den Enden (Aorta ascendens und ventrikulärer Zufluss) wurden starre Anschlussstutzen mit Dichtungsnuten für Schraubverbindungen modelliert.
3. **3D-Druck:** Druck auf einem *Stratasys PolyJet*-System mit *Agilus30* – einem hochelastischen Photopolymer mit exzellenter Reißfestigkeit und hoher Dehnbarkeit, das die radiale Nachgiebigkeit (*Compliance*) der menschlichen Aorta gut simuliert.
4. **Klappenimplantation & Flusstest:**
   * In jedes patientenspezifische Modell wurde die identische Klappenprothese (Modell und Größe) wie beim echten Eingriff unter Röntgen-Durchleuchtung auf exakt dieselbe Implantationstiefe eingebracht.
   * Das Modell wurde in ein geschlossenes Prüfsystem eingespannt. Über eine standardisierte Drucksäule wurde Wasser für genau **5 Sekunden unter physiologischem diastolischem Druck** infundiert.
   * Das an den Rändern der Prothese vorbeiströmende Leckagewasser wurde in einem skalierten Auffangbehälter präzise gewogen/gemessen (3 Testläufe pro Patient).

```
   [EKG-gated CTA] ──► [Segmentierung & CAD-Flansche]
                                 │
                                 ▼
                     [3D-Druck mit Agilus30]
                                 │
                                 ▼
              [Röntgengestützte TAVI-Implantation]
                                 │
                                 ▼
         [5-Sekunden Druckwasser-Infusion (geschl. System)]
                                 │
                                 ▼
               [Messung des Leckagevolumens in ml]
                                 │
                                 ▼
   [Signifikante Korrelation zum postoperativen Patienten-Echo (p < 0,001)]
```

#### 11.4 Quantitative Ergebnisse & Validierung
* **Messwerte im 3D-Druck:** Das aufgefangene Leckagevolumen über 5 Sekunden variierte zwischen den Patientenmodellen von **19,1 bis 24,1 ml**.
* **Statistische Assoziation:** 
  Eine multivariate lineare Regressionsanalyse ergab eine **hochsignifikante Assoziation** zwischen dem im 3D-Druckmodell gemessenen Wasserleckagevolumen und dem postoperativ am Patienten im TTE diagnostizierten PVL-Grad:
  $$\text{Differenz: } -3,9657 \quad (95\,\%\text{ CI: } [-4,68;\, -3,26];\quad p < 0,001)$$
  Höhere Leckagemengen im gedruckten Modell spiegelten exakt die Patienten wider, bei denen auch klinisch im Ultraschall paravalvuläre Jets nachgewiesen wurden.

#### 11.5 Kritische Würdigung & Translation
Thorburn et al. etablierten einen einfach reproduzierbaren, physikalischen Funktionsprüfstand. Anstatt sich auf theoretische Computermodelle zu verlassen, kann ein Herzzentrum innerhalb von 24 Stunden vor der Operation am Patienten physisch testen, ob Prothese A oder Prothese B bei gegebener Verkalkungsanatomie dichter abschließt.

---

<a name="12-torio-et-al-2016"></a>
## 12. Torío et al. (2016)
### *A Hybrid Model for Extracting the Aortic Valve in 3D Computerized Tomography and Its Application to Calculate a New Calcium Score Index*
*Image Analysis and Recognition (ICIAR 2016), LNCS Springer, Vol. 9730, S. 687–694* | [DOI: 10.1007/978-3-319-41501-7_77](https://doi.org/10.1007/978-3-319-41501-7_77)

#### 12.1 Klinischer & Wissenschaftlicher Problemkontext
Verkalkungen der Aortenklappe sind der stärkste Prädiktor für Komplikationen bei TAVI. Der klinische Goldstandard zur Quantifizierung, der *Agatston-Score*, wurde ursprünglich für Koronargefäße in nativen (unkontrastierten) CTs entwickelt. Er summiert Voxel ab 130 HU gewichtet nach ihrer Maximaldichte. Für die Aortenklappe in kontrastverstärkten CTs ist dieser Score unzureichend: Er unterscheidet nicht, ob der Kalk an der Aortenwand, im Koronarostium oder direkt an den mobilen Klappentaschen sitzt. Zudem berücksichtigt er nicht die Patientengröße bzw. das Annulusvolumen.

#### 12.2 Bilddaten & Vorverarbeitung
* **Datensatz:** 3D-Computertomographie-Datensätze von Patienten mit hochgradiger kalzifizierender Aortenklappenstenose vor Transkatheter-Therapie.
* **Problemstellung:** Automatische Trennung des Klappenkalks von benachbarten dichten Strukturen (z. B. Wirbelsäule, Rippen, kontrastmittelgefüllter linker Ventrikel und Koronarkalk).

#### 12.3 Technische Methodik des Hybriden Modells
Die Autoren entwickelten ein hybrides Segmentierungsmodell, das Bildverarbeitung mit anatomischen Formprimitiven kombiniert:
1. **Groblokalisation der Aortenwurzel:**
   Ein Zylinder-/Konusmodell wird über die Aortenachse gelegt, um den Suchraum auf den Klappenbereich zu begrenzen und das Myokard des linken Ventrikels auszublenden.
2. **Hybride Dichte- und Formsegmentierung:**
   * Anwendung dynamischer Hounsfield-Schwellenwerte, adaptiert an die lokale Kontrastmitteldichte des Patienten (Kalk hebt sich durch Dichten $> 650\text{ HU}$ vom Kontrastmittelblutpool ab, der typischerweise bei $250\text{–}400\text{ HU}$ liegt).
   * Morphologische Filterung (*Opening/Closing*) und 3D-Zusammenhangskomponentenanalyse (*Connected Component Labeling*) zur Eliminierung isolierter Rauschvoxel.
3. **Entwicklung des neuen *Calcium Score Index (CSI)*:**
   Anstelle eines dimensionslosen Summenscores berechnet der Algorithmus:
   $$\text{CSI} = \frac{\text{Gesamtvolumen des Klappenkalks } (V_{\text{calc}}\text{ in mm}^3)}{\text{Fläche des Aortenklappenannulus } (A_{\text{annulus}}\text{ in mm}^2)}$$
   Dieser Index drückt die durchschnittliche „Kalklast pro Flächeneinheit“ aus.

```
       [3D-CT-Eingangsbild]
                 │
                 ▼
[Geometrische Zylinderanpassung] ──► Ausblenden von Thoraxknochen & LV
                 │
                 ▼
[Dynamische HU-Schwellenwertanalyse] (> 650 HU gegen CECT-Blutpool)
                 │
                 ▼
[Morphologische 3D-Konnex-Filterung] ──► Selektion des reinen Klappenkalks
                 │
                 ▼
   [Berechnung des neuen Index: CSI = V_calc / A_annulus]
```

#### 12.4 Quantitative Ergebnisse & Validierung
* **Segmentierungsleistung:** Der Hybrid-Algorithmus extrahierte die verkalkten Klappenstrukturen ohne manuelle Interaktion mit hoher Reproduzierbarkeit. Knöcherne Strukturen der Wirbelsäule oder Sternumteile wurden zu 100 % fehlerfrei maskiert.
* **Klinische Korrelation:** 
  * Der konventionelle Agatston-Score zeigte bei Patienten mit stark unterschiedlichen Annulusdurchmessern erhebliche Verzerrungen.
  * Der neue *Calcium Score Index (CSI)* korrelierte signifikant besser mit postoperativ gemessenen Druckgradienten und dem Auftreten von Gewebetraumen beim Aufdehnen der Klappenprothese.

#### 12.5 Kritische Würdigung & Relevanz für den 3D-Druck
Für die Aufbereitung zum 3D-Druck liefert dieses Paper die entscheidende mathematische Vorarbeit: Um ein realistisches Multimaterialmodell zu drucken, müssen die Kalkplaques als eigenständige, geschlossene STL-Körper isoliert werden. Der Algorithmus von Torío et al. trennt die harten Verkalkungskerne exakt von der elastischen Aortenwand, sodass sie im Slicer getrennten Extrudern bzw. Druckmaterialien (z. B. *VeroWhite* vs. *Agilus30*) zugewiesen werden können.

---

### Vergleichende Synopse aller 12 Arbeiten

| Paper | Modalität | Hauptfokus | Kerntechnologie | Primärer Nutzen |
| :--- | :--- | :--- | :--- | :--- |
| **Aoyama (2022)** | CT | Segelsegmentierung | SC-Net + 3D U-Net | Erfassung der einzelnen Cusps trotz Bewegungsartefakt |
| **Elattar (2016)** | CTA | Landmarken-Detektion | Differentialgeometrie | Automatisierte Annulus- & Ostienabstandsmessung |
| **Haghiashtiani (2020)** | CT | Smarter 3D-Druck | Multimaterial-Silikon + Sensoren | Druckmessung an Landezone während TAVR |
| **Housden (2013)** | CT/TEE/X-Ray | Bildregistrierung | EM-Tracking + DRRs | Augmented-Reality-Führung im Katheterlabor |
| **Inomata (2024)** | CECT | Annulusextraktion | YOLOv2 vs. DeepLabv3+ | Nachweis der Überlegenheit von Objekterkennung |
| **Lasso (2022)** | 3D-TEE / CT | Open-Source-Plattform | 3D Slicer / SlicerHeart | Kostenloser Komplett-Workflow bis zum STL-Druck |
| **Ma (2022)** | CT | TAVR 3D-Druck Review | Multimaterial PolyJet | Leitfaden für CAD-Wandstärken & In-vitro-Simulation |
| **Mao (2024)** | CTA | Klinisches KI-System | CVPILOT (3D-FCN) | Rekonstruktion der gesamten Aortenwurzel in 19 s |
| **Ripley (2016)** | CT | PVL-Vorhersage | PolyJet + Lichttransmission | Erste klinische Validierung von 3D-Druck zur Leckageanalyse |
| **Santaló-Corcoy (2023)**| CT | Autom. TAVI-Planung | MeshDeformNet + Res-UNet | 22 Messparameter ohne Voxel-Stufenartefakte |
| **Thorburn (2020)** | CTA | Hydraulische PVL-Prüfung | Agilus30 + Druckwasser | Quantitativer Flüssigkeitstest zur Dichtigkeitsmessung |
| **Torío (2016)** | 3D-CT | Spezifischer Kalk-Score | Hybrides Geometriemodell | Isolierung des Klappenkalks für Multimaterial-Druck |
