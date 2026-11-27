import os
import unittest
import logging
import vtk, qt, ctk, slicer
from slicer.ScriptedLoadableModule import *
from slicer.util import VTKObservationMixin


class HeartCTSegmenter(ScriptedLoadableModule):
    """3D Slicer Scripted Loadable Module zur KI-gestützten Segmentierung von
    Aorta, linkem Ventrikel und Koronararterien aus Herz-CT-Daten (CCTA / Thorax-CT).
    """

    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "Heart CT AI Segmenter"
        self.parent.categories = ["Cardiac", "Segmentation"]
        self.parent.dependencies = []
        self.parent.contributors = ["Antigravity AI"]
        self.parent.helpText = (
            "KI-basierte automatische Segmentierung der Aorta, des linken Ventrikels (LV) "
            "und der Koronararterien aus Herz-CT-Daten mittels TotalSegmentator (nnU-Net) "
            "und optionaler SimpleITK-Gefäßverfeinerung."
        )
        self.parent.acknowledgementText = (
            "Nutzt TotalSegmentator (Wasserthal et al.) und MONAI / SimpleITK in 3D Slicer."
        )


class HeartCTSegmenterWidget(ScriptedLoadableModuleWidget, VTKObservationMixin):
    """GUI-Klasse in 3D Slicer."""

    def __init__(self, parent=None):
        ScriptedLoadableModuleWidget.__init__(self, parent)
        VTKObservationMixin.__init__(self)
        self.logic = None

    def setup(self):
        ScriptedLoadableModuleWidget.setup(self)
        self.logic = HeartCTSegmenterLogic()
        self.logic.logCallback = self.addLog

        # --- Hardware / GPU Status-Anzeige + Direkt-Reload-Button ---
        topBarLayout = qt.QHBoxLayout()
        self.gpuStatusLabel = qt.QLabel("Hardware-Status: Noch nicht geprüft")
        self.gpuStatusLabel.setStyleSheet(
            "padding: 6px; border-radius: 4px; background-color: #2b2b2b; color: #dddddd; font-weight: bold;"
        )
        topBarLayout.addWidget(self.gpuStatusLabel, 1)

        self.reloadModuleButton = qt.QPushButton("🔄 Modul neu laden (Reload)")
        self.reloadModuleButton.toolTip = "Lädt den aktuellen Python-Code von HeartCTSegmenter & HeartCADProcessor sofort neu."
        self.reloadModuleButton.setStyleSheet("padding: 6px; font-weight: bold;")
        topBarLayout.addWidget(self.reloadModuleButton)
        self.layout.addLayout(topBarLayout)
        self.reloadModuleButton.connect("clicked(bool)", self.onReloadModuleClicked)
        self.updateGpuStatusBadge()

        # --- I/O Bereich ---
        ioCollapsibleButton = ctk.ctkCollapsibleButton()
        ioCollapsibleButton.text = "Ein- und Ausgabe (Input / Output)"
        self.layout.addWidget(ioCollapsibleButton)
        ioFormLayout = qt.QFormLayout(ioCollapsibleButton)

        # Input CT Volume Selector
        self.inputSelector = slicer.qMRMLNodeComboBox()
        self.inputSelector.nodeTypes = ["vtkMRMLScalarVolumeNode"]
        self.inputSelector.selectNodeUponCreation = True
        self.inputSelector.addEnabled = False
        self.inputSelector.removeEnabled = False
        self.inputSelector.noneEnabled = False
        self.inputSelector.showHidden = False
        self.inputSelector.setMRMLScene(slicer.mrmlScene)
        self.inputSelector.setToolTip("Wählen Sie das Herz-CT / CCTA Volume aus.")
        ioFormLayout.addRow("Eingabe Herz-CT Volume: ", self.inputSelector)

        # Output Segmentation Selector
        self.outputSegmentationSelector = slicer.qMRMLNodeComboBox()
        self.outputSegmentationSelector.nodeTypes = ["vtkMRMLSegmentationNode"]
        self.outputSegmentationSelector.selectNodeUponCreation = True
        self.outputSegmentationSelector.addEnabled = True
        self.outputSegmentationSelector.removeEnabled = True
        self.outputSegmentationSelector.renameEnabled = True
        self.outputSegmentationSelector.noneEnabled = True
        self.outputSegmentationSelector.setMRMLScene(slicer.mrmlScene)
        self.outputSegmentationSelector.baseName = "HerzCT_Segmentierung"
        self.outputSegmentationSelector.setToolTip(
            "Ziel-Segmentierung (wird automatisch erstellt, falls leer)."
        )
        ioFormLayout.addRow("Ausgabe-Segmentierung: ", self.outputSegmentationSelector)

        # --- Einstellungen ---
        settingsCollapsibleButton = ctk.ctkCollapsibleButton()
        settingsCollapsibleButton.text = "KI-Modell & Strukturen"
        self.layout.addWidget(settingsCollapsibleButton)
        settingsFormLayout = qt.QFormLayout(settingsCollapsibleButton)

        self.chkAorta = qt.QCheckBox("Aorta segmentieren (nur bis X cm über Aortenklappe)")
        self.chkAorta.checked = True
        settingsFormLayout.addRow(self.chkAorta)

        # Einstellbare Länge der Aorta ab Aortenklappe (Standard: 8.0 cm)
        self.spinAortaLengthCm = ctk.ctkDoubleSpinBox()
        self.spinAortaLengthCm.minimum = 1.0
        self.spinAortaLengthCm.maximum = 30.0
        self.spinAortaLengthCm.singleStep = 0.5
        self.spinAortaLengthCm.decimals = 1
        self.spinAortaLengthCm.value = 8.0
        self.spinAortaLengthCm.suffix = " cm"
        self.spinAortaLengthCm.setToolTip(
            "Begrenzt die Segmentierung der Aorta ascendens exakt auf die angegebene Länge "
            "oberhalb der Aortenklappe (Aortenbogen/Aorta descendens werden abgeschnitten)."
        )
        settingsFormLayout.addRow("Max. Aortenlänge ab Aortenklappe: ", self.spinAortaLengthCm)

        self.chkLV = qt.QCheckBox("Linken Ventrikel segmentieren (nur Kavität / Blutpool, OHNE Myokard)")
        self.chkLV.checked = True
        settingsFormLayout.addRow(self.chkLV)

        self.chkMergeLVAorta = qt.QCheckBox(
            "Linken Ventrikel + Aorta zusätzlich als gemeinsames 'LV_Aorta_Konstrukt' verschmelzen"
        )
        self.chkMergeLVAorta.checked = False
        self.chkMergeLVAorta.setToolTip(
            "Wenn deaktiviert (Standard & empfohlen), werden 'Aorta_8cm' und 'Linker_Ventrikel' sauber getrennt "
            "segmentiert und importiert. Wenn aktiviert, werden beide zu einem gemeinsamen Segment ('LV_Aorta_Konstrukt') verschmolzen."
        )
        settingsFormLayout.addRow(self.chkMergeLVAorta)

        self.chkCoronary = qt.QCheckBox("Koronararterien (LCA / RCA) segmentieren")
        self.chkCoronary.checked = True
        settingsFormLayout.addRow(self.chkCoronary)

        self.chkAorticValveLeaflets = qt.QCheckBox(
            "Aortenklappe aufgeteilt in 3 Segel segmentieren (LCC, RCC, NCC)"
        )
        self.chkAorticValveLeaflets.checked = True
        self.chkAorticValveLeaflets.setToolTip(
            "Segmentiert die Aortenklappe im Sinus Valsalvae aufgeteilt in ihre 3 anatomischen Taschenklappen-Segel:\n"
            "• Aortenklappe_LCC (Linkskoronares Segel, am LCA-Ostium)\n"
            "• Aortenklappe_RCC (Rechtskoronares Segel, am RCA-Ostium)\n"
            "• Aortenklappe_NCC (Nicht-koronares Segel, posterior)\n"
            "Kombiniert echte CT-Weichgewebs-/Kalk-Detektion im Aortenbulbus mit einer lochfreien 3D-Segelgeometrie."
        )
        settingsFormLayout.addRow(self.chkAorticValveLeaflets)

        self.spinLeafletThicknessMm = ctk.ctkDoubleSpinBox()
        self.spinLeafletThicknessMm.minimum = 0.4
        self.spinLeafletThicknessMm.maximum = 3.5
        self.spinLeafletThicknessMm.singleStep = 0.1
        self.spinLeafletThicknessMm.decimals = 1
        self.spinLeafletThicknessMm.value = 0.7
        self.spinLeafletThicknessMm.suffix = " mm"
        self.spinLeafletThicknessMm.setToolTip(
            "Wandstärke der 3 rekonstruierten Aortenklappen-Segel (LCC, RCC, NCC).\n"
            "Standard 0.7 mm entspricht der Stratasys/Alphacam-Konstruktion (ThickSurface: 0.6 mm + 0.1 mm)."
        )
        settingsFormLayout.addRow("Segel-Wandstärke (LCC/RCC/NCC): ", self.spinLeafletThicknessMm)

        self.spinCoaptationGapHalfMm = ctk.ctkDoubleSpinBox()
        self.spinCoaptationGapHalfMm.minimum = 0.1
        self.spinCoaptationGapHalfMm.maximum = 1.2
        self.spinCoaptationGapHalfMm.singleStep = 0.1
        self.spinCoaptationGapHalfMm.decimals = 1
        self.spinCoaptationGapHalfMm.value = 0.4
        self.spinCoaptationGapHalfMm.suffix = " mm (pro Seite → 0.8 mm Gesamtspalt)"
        self.spinCoaptationGapHalfMm.setToolTip(
            "Halber Koaptations-/Druckspalt zu den 3 Kommissuren-Ebenen (analog zu Sketch-Offset 0.4 mm in Stratasys/Alphacam).\n"
            "Verhindert das Zusammenkleben der 3 Klappentaschen beim 3D-Druck (PolyJet)."
        )
        settingsFormLayout.addRow("Koaptationsspalt-Offset (je Seite): ", self.spinCoaptationGapHalfMm)

        self.spinWallAnchorMm = ctk.ctkDoubleSpinBox()
        self.spinWallAnchorMm.minimum = 0.0
        self.spinWallAnchorMm.maximum = 3.0
        self.spinWallAnchorMm.singleStep = 0.2
        self.spinWallAnchorMm.decimals = 1
        self.spinWallAnchorMm.value = 1.0
        self.spinWallAnchorMm.suffix = " mm"
        self.spinWallAnchorMm.setToolTip(
            "Radiale Extrapolation der Klappentaschen nach außen in die Aortenwand (analog zu Extrapol = 1.0 mm in Stratasys/Alphacam).\n"
            "Sorgt für eine feste, spaltfreie Verankerung der 3 Segel in der 1.9 mm starken Aortenwand."
        )
        settingsFormLayout.addRow("Wand-Verankerung (Extrapol): ", self.spinWallAnchorMm)

        self.spinValveAxialOffsetMm = ctk.ctkDoubleSpinBox()
        self.spinValveAxialOffsetMm.minimum = -25.0
        self.spinValveAxialOffsetMm.maximum = 25.0
        self.spinValveAxialOffsetMm.singleStep = 1.0
        self.spinValveAxialOffsetMm.decimals = 1
        self.spinValveAxialOffsetMm.value = 0.0
        self.spinValveAxialOffsetMm.suffix = " mm (0 = Auto unter Ostien, - = tiefer zum LV, + = höher)"
        self.spinValveAxialOffsetMm.setToolTip(
            "Feinverschiebung der Aortenklappen-Ebene entlang der Aortenwurzel-Achse:\n"
            "• 0.0 mm = Automatisch im Sinus Valsalvae (ca. 9–11 mm unterhalb der Koronar-Ostien)\n"
            "• Negative Werte (z. B. -4 mm) = Verschiebt die Klappe tiefer in Richtung LVOT / linker Ventrikel\n"
            "• Positive Werte (z. B. +4 mm) = Verschiebt die Klappe höher in Richtung Aorta ascendens"
        )
        settingsFormLayout.addRow("Klappen-Höhenversatz (Offset): ", self.spinValveAxialOffsetMm)

        self.chkUseManualValveLandmarks = qt.QCheckBox(
            "7 anatomische Klappen-Referenzpunkte ('Aortenklappe_Referenzpunkte') nutzen, falls vorhanden"
        )
        self.chkUseManualValveLandmarks.checked = False
        self.chkUseManualValveLandmarks.setToolTip(
            "Nach jedem Klappen-Lauf werden 7 Referenzpunkte (Zentrum, 3 Kommissuren, 3 Nadire – analog zu "
            "'Markanter_Punkt_Aortengeometrie1-7' in 3DEXPERIENCE) als Markups erzeugt.\n"
            "Aktivieren Sie diese Option, nachdem Sie Punkte manuell verschoben haben, um die 3 Segel exakt neu zu berechnen."
        )
        settingsFormLayout.addRow(self.chkUseManualValveLandmarks)

        self.chkCalcifications = qt.QCheckBox(
            "Verkalkungen (Kalkplaques) in Umgebung von Aorta & LV segmentieren"
        )
        self.chkCalcifications.checked = True
        self.chkCalcifications.setToolTip(
            "Segmentiert Verkalkungen an der Aortenklappe, Aortenwand (bis 8 cm) und in der Umgebung "
            "des linken Ventrikels (Mitralring / LVOT / Koronarien)."
        )
        settingsFormLayout.addRow(self.chkCalcifications)

        self.spinCalcMinHU = ctk.ctkDoubleSpinBox()
        self.spinCalcMinHU.minimum = 0.0
        self.spinCalcMinHU.maximum = 2000.0
        self.spinCalcMinHU.singleStep = 25.0
        self.spinCalcMinHU.decimals = 0
        self.spinCalcMinHU.value = 0.0
        self.spinCalcMinHU.suffix = " HU (0 = Auto)"
        self.spinCalcMinHU.setToolTip(
            "Bei 0 wird der Kalk-Schwellenwert automatisch an die Kontrastmitteldichte im Blutpool angepasst "
            "(Nativ-CT: 130 HU, Kontrast-CT: adaptiv > Blutpool-HU). Alternativ festen HU-Wert einstellen (z.B. 500 HU)."
        )
        settingsFormLayout.addRow("Kalk-Schwellenwert (HU): ", self.spinCalcMinHU)

        # Fast-Mode Checkbox
        self.chkFastMode = qt.QCheckBox("Schneller Modus (3 mm Auflösung für Aorta/LV, empfohlen für CPU)")
        self.chkFastMode.checked = False
        self.chkFastMode.setToolTip(
            "Nutzt das schnellere 3mm-Modell für Aorta und linken Ventrikel. "
            "Hinweis: Für Koronararterien wird immer hohe Auflösung verwendet."
        )
        settingsFormLayout.addRow(self.chkFastMode)

        # Optional: High-Res Subtask (falls Lizenz vorhanden)
        self.chkUseHighResChambers = qt.QCheckBox(
            "High-Res Heartchambers Subtask nutzen (erfordert TotalSegmentator-Lizenz)"
        )
        self.chkUseHighResChambers.checked = False
        self.chkUseHighResChambers.setToolTip(
            "Verwendet den Task 'heartchambers_highres' für Aorta, LV-Myokard und LV-Blutpool."
        )
        settingsFormLayout.addRow(self.chkUseHighResChambers)

        # Optional: Frangi / HU Vesselness Nachbearbeitung für feine Koronaräste
        self.chkVesselRefinement = qt.QCheckBox(
            "Kontrastmittel-Nachschärfung für Koronararterien (HU-Filter & Glättung)"
        )
        self.chkVesselRefinement.checked = False
        self.chkVesselRefinement.setToolTip(
            "Beschränkt die KI-Koronarsegmentierung optional auf kontrastierte Voxel (> 120 HU) "
            "und entfernt isolierte Artefakte."
        )
        settingsFormLayout.addRow(self.chkVesselRefinement)

        self.chkShow3D = qt.QCheckBox("3D-Oberflächenmodell automatisch generieren")
        self.chkShow3D.checked = True
        settingsFormLayout.addRow(self.chkShow3D)

        # --- Aktions-Buttons ---
        self.depsButton = qt.QPushButton("1. Abhängigkeiten prüfen / installieren (PyTorch & TotalSegmentator)")
        self.depsButton.toolTip = "Installiert bei Bedarf PyTorch und TotalSegmentator in 3D Slicer."
        self.layout.addWidget(self.depsButton)

        self.applyButton = qt.QPushButton("2. KI-Segmentierung starten")
        self.applyButton.toolTip = "Startet die KI-Segmentierung für die ausgewählten Herzstrukturen."
        self.applyButton.setStyleSheet("font-weight: bold; padding: 8px;")
        self.layout.addWidget(self.applyButton)

        self.segmentValveNowButton = qt.QPushButton(
            "瓣 2b. Aortenklappe (3 Segel: LCC, RCC, NCC) direkt aus vorhandener Segmentierung berechnen"
        )
        self.segmentValveNowButton.toolTip = (
            "Berechnet die 3 Aortenklappen-Segel (Aortenklappe_LCC, Aortenklappe_RCC, Aortenklappe_NCC) "
            "in wenigen Sekunden direkt aus dem geladenen CT-Volume und der bereits vorhandenen Aorta/LV-Segmentierung "
            "(ohne erneuten TotalSegmentator-Lauf)."
        )
        self.segmentValveNowButton.setStyleSheet(
            "font-weight: bold; padding: 7px; background-color: #2b6a4c; color: white;"
        )
        self.layout.addWidget(self.segmentValveNowButton)

        self.openCadToolButton = qt.QPushButton(
            "➡️ 3. Separates CAD-Tool öffnen (Heart CAD Processor)"
        )
        self.openCadToolButton.toolTip = (
            "Wechselt direkt zum eigenständigen Modul 'Heart CAD Processor' für Disassemble, "
            "Schnittebenen (Plane.1/Plane.2), Offset-Gefäßwand, Ostium-Lochstanzung (Split.3/.4) und STL-Export."
        )
        self.openCadToolButton.setStyleSheet(
            "font-weight: bold; padding: 8px; background-color: #1f4e78; color: white;"
        )
        self.layout.addWidget(self.openCadToolButton)

        # Status-Log & Volumen-Tabelle
        self.statusLog = qt.QTextEdit()
        self.statusLog.setReadOnly(True)
        self.statusLog.setMaximumHeight(190)
        self.layout.addWidget(self.statusLog)

        # Connections
        self.depsButton.connect("clicked(bool)", self.onInstallDependencies)
        self.applyButton.connect("clicked(bool)", self.onApplyButton)
        self.segmentValveNowButton.connect("clicked(bool)", self.onSegmentValveNowClicked)
        self.openCadToolButton.connect("clicked(bool)", self.onOpenCadTool)

        self.ensureCadModuleRegistered()
        self.layout.addStretch(1)

    def onReloadModuleClicked(self):
        try:
            slicer.util.reloadScriptedModule("HeartCTSegmenter")
            if hasattr(slicer.modules, "heartcadprocessor"):
                slicer.util.reloadScriptedModule("HeartCADProcessor")
        except Exception as e:
            slicer.util.errorDisplay(f"Fehler beim Neuladen des Moduls:\n{e}")

    def onSegmentValveNowClicked(self):
        inputVolume = self.inputSelector.currentNode()
        if not inputVolume:
            slicer.util.errorDisplay("Bitte wählen Sie zuerst das Eingabe-CT-Volume aus.")
            return

        outputSeg = self.outputSegmentationSelector.currentNode()
        if not outputSeg:
            segNodes = slicer.util.getNodesByClass("vtkMRMLSegmentationNode")
            outputSeg = segNodes[0] if segNodes else None
        if not outputSeg:
            slicer.util.errorDisplay(
                "Keine vorhandene Segmentierung gefunden. Bitte führen Sie zuerst '2. KI-Segmentierung starten' aus."
            )
            return

        self.statusLog.clear()
        self.segmentValveNowButton.setEnabled(False)
        try:
            with slicer.util.tryWithErrorDisplay("Fehler bei der Aortenklappen-Segmentierung:", waitCursor=True):
                vols = self.logic.segmentThreeLeafletsInScene(
                    inputVolume=inputVolume,
                    segmentationNode=outputSeg,
                    leafletThicknessMm=self.spinLeafletThicknessMm.value,
                    coaptationGapHalfMm=self.spinCoaptationGapHalfMm.value,
                    wallAnchoringMm=self.spinWallAnchorMm.value,
                    axialOffsetMm=self.spinValveAxialOffsetMm.value,
                    useManualLandmarks=self.chkUseManualValveLandmarks.isChecked(),
                    show3D=self.chkShow3D.isChecked(),
                )
                self.addLog("\n--- Aortenklappe (3 Segel) erfolgreich segmentiert ---")
                for segName, volMl in vols.items():
                    self.addLog(f"• {segName}: {volMl:.2f} mL (cm³)")
        finally:
            self.segmentValveNowButton.setEnabled(True)

    def ensureCadModuleRegistered(self):
        """Registriert das separate Modul 'HeartCADProcessor' automatisch in der laufenden Slicer-Sitzung."""
        try:
            if hasattr(slicer.modules, "heartcadprocessor"):
                return
            currentDir = os.path.dirname(os.path.abspath(__file__))
            candidates = [
                os.path.join(currentDir, "HeartCADProcessor.py"),
                os.path.join(os.path.dirname(currentDir), "HeartCADProcessor", "HeartCADProcessor.py"),
            ]
            for cadPath in candidates:
                if os.path.exists(cadPath):
                    factoryManager = slicer.app.moduleManager().factoryManager()
                    factoryManager.registerModule(qt.QFileInfo(cadPath))
                    factoryManager.instantiateModules(["HeartCADProcessor"])
                    factoryManager.loadModules(["HeartCADProcessor"])
                    break
        except Exception as e:
            logging.debug(f"Hinweis bei automatischer HeartCADProcessor-Registrierung: {e}")

    def onOpenCadTool(self):
        self.ensureCadModuleRegistered()
        try:
            slicer.util.selectModule("HeartCADProcessor")
        except Exception as e:
            slicer.util.errorDisplay(
                f"Das Modul 'HeartCADProcessor' konnte noch nicht geöffnet werden:\n{e}\n\n"
                "Bitte starten Sie 3D Slicer einmal neu oder fügen Sie den Ordner 'HeartCADProcessor' "
                "unter Edit -> Application Settings -> Modules hinzu."
            )

    def addLog(self, text):
        self.statusLog.append(text)
        slicer.app.processEvents()

    def updateGpuStatusBadge(self):
        """Zeigt direkt oben im Modul an, ob PyTorch eine NVIDIA-GPU (CUDA) erkannt hat."""
        try:
            import torch
            if torch.cuda.is_available():
                gpuName = torch.cuda.get_device_name(0)
                vramGb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
                self.gpuStatusLabel.setText(
                    f"🟢 GPU aktiv: {gpuName} ({vramGb:.1f} GB VRAM) – Schnelle KI-Berechnung"
                )
                self.gpuStatusLabel.setStyleSheet(
                    "padding: 6px; border-radius: 4px; background-color: #1b4332; color: #b7e4c7; font-weight: bold;"
                )
            else:
                self.gpuStatusLabel.setText(
                    "🟡 Nur CPU aktiv (PyTorch installiert, aber kein CUDA gefunden)"
                )
                self.gpuStatusLabel.setStyleSheet(
                    "padding: 6px; border-radius: 4px; background-color: #5c4d1c; color: #fff3b0; font-weight: bold;"
                )
        except ImportError:
            self.gpuStatusLabel.setText(
                "⚪ PyTorch noch nicht installiert (Klicke unten auf '1. Abhängigkeiten prüfen')"
            )

    def onInstallDependencies(self):
        self.statusLog.clear()
        try:
            self.depsButton.setEnabled(False)
            self.logic.setupDependencies()
            self.updateGpuStatusBadge()
            self.addLog("✅ Alle KI-Abhängigkeiten sind einsatzbereit!")
        except Exception as e:
            self.addLog(f"❌ Fehler bei der Installation: {str(e)}")
            slicer.util.errorDisplay(f"Fehler bei der Installation:\n{str(e)}")
        finally:
            self.depsButton.setEnabled(True)

    def onApplyButton(self):
        inputVolume = self.inputSelector.currentNode()
        if not inputVolume:
            slicer.util.errorDisplay("Bitte wählen Sie zuerst ein Eingabe-CT-Volume aus.")
            return

        outputSeg = self.outputSegmentationSelector.currentNode()
        if not outputSeg:
            outputSeg = slicer.mrmlScene.AddNewNodeByClass(
                "vtkMRMLSegmentationNode", "HerzCT_Segmentierung"
            )
            self.outputSegmentationSelector.setCurrentNode(outputSeg)

        self.statusLog.clear()
        self.applyButton.setEnabled(False)
        try:
            with slicer.util.tryWithErrorDisplay("Fehler bei der Segmentierung:", waitCursor=True):
                results = self.logic.process(
                    inputVolume=inputVolume,
                    outputSegmentation=outputSeg,
                    segmentAorta=self.chkAorta.isChecked(),
                    aortaMaxLengthCm=self.spinAortaLengthCm.value,
                    segmentLV=self.chkLV.isChecked(),
                    mergeLVAorta=self.chkMergeLVAorta.isChecked(),
                    segmentCoronary=self.chkCoronary.isChecked(),
                    segmentAorticValve=self.chkAorticValveLeaflets.isChecked(),
                    leafletThicknessMm=self.spinLeafletThicknessMm.value,
                    coaptationGapHalfMm=self.spinCoaptationGapHalfMm.value,
                    wallAnchoringMm=self.spinWallAnchorMm.value,
                    valveAxialOffsetMm=self.spinValveAxialOffsetMm.value,
                    useManualValveLandmarks=self.chkUseManualValveLandmarks.isChecked(),
                    segmentCalcifications=self.chkCalcifications.isChecked(),
                    calcMinHU=self.spinCalcMinHU.value,
                    fastMode=self.chkFastMode.isChecked(),
                    useHighResChambers=self.chkUseHighResChambers.isChecked(),
                    refineCoronaryHU=self.chkVesselRefinement.isChecked(),
                    show3D=self.chkShow3D.isChecked(),
                )
                self.addLog("\n--- Fertig! Berechnete Volumina ---")
                for segName, volMl in results.items():
                    self.addLog(f"• {segName}: {volMl:.2f} mL (cm³)")
                self.addLog(
                    "\n👉 Klicken Sie auf '3. Separates CAD-Tool öffnen (Heart CAD Processor)' "
                    "für die CAD- & Visual-Scripting-Nachbearbeitung."
                )
        finally:
            self.applyButton.setEnabled(True)


class HeartCTSegmenterLogic(ScriptedLoadableModuleLogic):
    """Logik-Klasse zur Ausführung von TotalSegmentator (nnU-Net) und CAD-Nachbearbeitung."""

    # Anatomische Farben (RGB 0..1) – OHNE Myokard
    STRUCTURE_CONFIG = {
        "lv_aorta_construct": {
            "displayName": "LV_Aorta_Konstrukt",
            "color": (0.85, 0.18, 0.22),  # Kräftiges Arteriell-Rot für das gemeinsame Konstrukt
        },
        "aorta": {
            "displayName": "Aorta_8cm",
            "color": (0.85, 0.15, 0.15),  # Rot
        },
        "heart_ventricle_left": {
            "displayName": "Linker_Ventrikel",
            "color": (0.90, 0.35, 0.45),  # Hellrot / Rosa (nur Kavität, ohne Myokard)
        },
        "coronary_arteries": {
            "displayName": "Koronararterien",
            "color": (0.95, 0.65, 0.10),  # Orange-Gold
        },
        "coronary_lca": {
            "displayName": "Koronararterie_1_LCA",
            "color": (1.00, 0.62, 0.08),  # Gold-Orange (Disassemble.1: Linke Koronararterie)
        },
        "coronary_rca": {
            "displayName": "Koronararterie_2_RCA",
            "color": (0.92, 0.40, 0.10),  # Kupfer-Orange (Disassemble.2: Rechte Koronararterie)
        },
        "valve_lcc": {
            "displayName": "Aortenklappe_LCC",
            "color": (0.20, 0.82, 0.48),  # Smaragdgrün (Linkskoronares Segel / LCC)
        },
        "valve_rcc": {
            "displayName": "Aortenklappe_RCC",
            "color": (0.18, 0.62, 0.96),  # Azurblau (Rechtskoronares Segel / RCC)
        },
        "valve_ncc": {
            "displayName": "Aortenklappe_NCC",
            "color": (0.78, 0.36, 0.92),  # Violett (Nicht-koronares Segel / NCC)
        },
        "calcifications": {
            "displayName": "Verkalkungen_Aorta_LV",
            "color": (0.96, 0.96, 0.82),  # Kalk-Weiß / Elfenbein
        },
        "cad_combined": {
            "displayName": "CAD_Herzmodell_Gesamt",
            "color": (0.82, 0.22, 0.26),  # CAD-Konstruktionsrot
        },
    }

    def __init__(self):
        ScriptedLoadableModuleLogic.__init__(self)
        self.logCallback = None

    def log(self, message):
        logging.info(message)
        if self.logCallback:
            self.logCallback(message)

    def setupDependencies(self):
        """Prüft und installiert PyTorch sowie TotalSegmentator in 3D Slicer."""
        self.log("Prüfe PyTorch-Installation...")
        try:
            import torch
            self.log(f"PyTorch gefunden: {torch.__version__} (CUDA verfügbar: {torch.cuda.is_available()})")
        except ImportError:
            self.log("PyTorch nicht gefunden. Installiere über SlicerPyTorch / pip...")
            slicer.util.pip_install("torch torchvision --extra-index-url https://download.pytorch.org/whl/cu118")

        self.log("Prüfe TotalSegmentator-Installation...")
        try:
            import totalsegmentator
            self.log("TotalSegmentator ist bereits installiert.")
        except ImportError:
            self.log("Installiere TotalSegmentator via pip (kann einige Minuten dauern)...")
            slicer.util.pip_install("TotalSegmentator")

    def process(
        self,
        inputVolume,
        outputSegmentation,
        segmentAorta=True,
        aortaMaxLengthCm=8.0,
        segmentLV=True,
        mergeLVAorta=False,
        segmentCoronary=True,
        segmentAorticValve=True,
        leafletThicknessMm=0.7,
        coaptationGapHalfMm=0.4,
        wallAnchoringMm=1.0,
        valveAxialOffsetMm=0.0,
        useManualValveLandmarks=False,
        segmentCalcifications=True,
        calcMinHU=0.0,
        fastMode=False,
        useHighResChambers=False,
        refineCoronaryHU=False,
        show3D=True,
    ):
        """Führt die KI-Segmentierung auf dem Eingabe-Volume durch und importiert
        die Masken in die Slicer-SegmentationNode.
        """
        import tempfile
        import shutil

        self.setupDependencies()

        tempDir = tempfile.mkdtemp(prefix="SlicerHeartCT_")
        inputFile = os.path.join(tempDir, "input_ct.nii.gz")
        outTotalDir = os.path.join(tempDir, "out_total")
        outCoronaryDir = os.path.join(tempDir, "out_coronary")
        os.makedirs(outTotalDir, exist_ok=True)
        os.makedirs(outCoronaryDir, exist_ok=True)

        volumesMl = {}

        try:
            self.log("Exportiere CT-Volume in temporäres NIfTI-Format...")
            slicer.util.saveNode(inputVolume, inputFile)

            outputSegmentation.CreateDefaultDisplayNodes()
            outputSegmentation.SetReferenceImageGeometryParameterFromVolumeNode(inputVolume)

            # 1) Aorta, Linker Ventrikel (OHNE Myokard) & Verkalkungen
            if segmentAorta or segmentLV or segmentCalcifications or segmentAorticValve:
                aortaMaskPath = os.path.join(outTotalDir, "aorta.nii.gz")
                lvMaskPath = os.path.join(outTotalDir, "heart_ventricle_left.nii.gz")
                heartMaskPath = os.path.join(outTotalDir, "heart.nii.gz")
                mergedConstructPath = os.path.join(outTotalDir, "lv_aorta_construct.nii.gz")
                calcMaskPath = os.path.join(outTotalDir, "calcifications.nii.gz")

                if useHighResChambers:
                    self.log("Starte KI-Modell 'heartchambers_highres' für Aorta & Linken Ventrikel (ohne Myokard)...")
                    self._runTotalSegmentator(
                        inputFile=inputFile,
                        outputDir=outTotalDir,
                        task="heartchambers_highres",
                        fast=False,
                        roiSubset=None,
                    )
                    if os.path.exists(aortaMaskPath):
                        refHeartPath = lvMaskPath if os.path.exists(lvMaskPath) else heartMaskPath
                        self.log(
                            f"Bereinige Aorta & begrenze exakt auf {aortaMaxLengthCm:.1f} cm oberhalb der Aortenklappe..."
                        )
                        self._cropAortaAboveValve(
                            ctPath=inputFile,
                            aortaMaskPath=aortaMaskPath,
                            heartMaskPath=refHeartPath,
                            maxLengthCm=aortaMaxLengthCm,
                        )
                else:
                    # Prüfe vorab anhand der TotalSegmentator-Version, welche Klassennamen im 'total'-Task existieren.
                    # Wir nehmen 'aorta' und 'heart' (bzw. 'heart_ventricle_left') immer gemeinsam auf,
                    # damit die Aortenklappe exakt am Übergang LV -> Aorta bestimmt werden kann.
                    lvClassInTotal = self._getLvClassNameInTotal()
                    roiSubset = ["aorta", lvClassInTotal]

                    self.log(
                        f"Starte KI-Modell 'total' für {', '.join(roiSubset)} "
                        f"(Fast-Modus: {'Ja' if fastMode else 'Nein'})..."
                    )
                    self._runTotalSegmentator(
                        inputFile=inputFile,
                        outputDir=outTotalDir,
                        task="total",
                        fast=fastMode,
                        roiSubset=roiSubset,
                    )

                    # 1. ZUERST Linken Ventrikel (nur Kavität, OHNE linken Vorhof & OHNE Myokard) extrahieren
                    if not os.path.exists(lvMaskPath):
                        self.log("Extrahiere Linken Ventrikel (nur Kavität, OHNE Vorhof & OHNE Myokard)...")
                        self._extractLVFromHeartMask(
                            inputFile,
                            heartMaskPath,
                            aortaMaskPath,
                            lvMaskPath,
                        )

                    # 2. DANACH Aorta ab dem bereits bereinigten Linken Ventrikel (Aortenklappe) auf max. X cm (8 cm) zuschneiden & glätten
                    if os.path.exists(aortaMaskPath):
                        refHeartPath = lvMaskPath if os.path.exists(lvMaskPath) else heartMaskPath
                        self.log(
                            f"Bereinige Aorta & begrenze exakt auf {aortaMaxLengthCm:.1f} cm oberhalb der Aortenklappe..."
                        )
                        self._cropAortaAboveValve(
                            ctPath=inputFile,
                            aortaMaskPath=aortaMaskPath,
                            heartMaskPath=refHeartPath,
                            maxLengthCm=aortaMaxLengthCm,
                        )

                # Gemeinsames Konstrukt (LV + Aorta bis 8 cm) erzeugen
                self._mergeLVAndAortaConstruct(
                    ctPath=inputFile,
                    lvMaskPath=lvMaskPath,
                    aortaMaskPath=aortaMaskPath,
                    outConstructPath=mergedConstructPath,
                )

                # Verkalkungen in der Umgebung von Aorta & linkem Ventrikel segmentieren
                if segmentCalcifications and os.path.exists(mergedConstructPath):
                    self.log("Segmentiere Verkalkungen (Kalkplaques) in Umgebung von Aorta & linkem Ventrikel...")
                    self._segmentCalcifications(
                        ctPath=inputFile,
                        constructMaskPath=mergedConstructPath,
                        heartMaskPath=heartMaskPath if os.path.exists(heartMaskPath) else lvMaskPath,
                        outCalcPath=calcMaskPath,
                        manualMinHU=calcMinHU,
                    )

                # Vorhandene alte Segmente bereinigen, bevor die neuen Segmente importiert werden
                segObj = outputSegmentation.GetSegmentation()
                for oldName in ("LV_Aorta_Konstrukt", "Aorta_8cm", "Aorta", "Linker_Ventrikel", "LV_Myokard", "Aortenklappe"):
                    oldId = segObj.GetSegmentIdBySegmentName(oldName)
                    if oldId:
                        segObj.RemoveSegment(oldId)

                if mergeLVAorta and segmentAorta and segmentLV:
                    self._importMaskIfPresent(
                        mergedConstructPath,
                        "lv_aorta_construct",
                        outputSegmentation,
                    )
                else:
                    if segmentAorta:
                        self._importMaskIfPresent(
                            aortaMaskPath,
                            "aorta",
                            outputSegmentation,
                        )
                    if segmentLV:
                        self._importMaskIfPresent(
                            lvMaskPath,
                            "heart_ventricle_left",
                            outputSegmentation,
                        )

                if segmentCalcifications and os.path.exists(calcMaskPath):
                    self._importMaskIfPresent(
                        calcMaskPath,
                        "calcifications",
                        outputSegmentation,
                    )

            # 2) Koronararterien (Task 'coronary_arteries')
            if segmentCoronary:
                self.log("Starte KI-Modell 'coronary_arteries' (hochauflösend für LCA/RCA)...")
                self._runTotalSegmentator(
                    inputFile=inputFile,
                    outputDir=outCoronaryDir,
                    task="coronary_arteries",
                    fast=False,
                    roiSubset=None,
                )
                coronaryMaskPath = os.path.join(outCoronaryDir, "coronary_arteries.nii.gz")
                if refineCoronaryHU and os.path.exists(coronaryMaskPath):
                    self.log("Verfeinere Koronararterien-Maske anhand der Hounsfield-Units (HU)...")
                    self._refineCoronaryMaskWithHU(inputFile, coronaryMaskPath)

                self._importMaskIfPresent(
                    coronaryMaskPath,
                    "coronary_arteries",
                    outputSegmentation,
                )
            else:
                coronaryMaskPath = None

            # 2b) Aortenklappe aufgeteilt in 3 Segel (LCC, RCC, NCC) segmentieren
            if segmentAorticValve:
                self.log("Segmentiere Aortenklappe aufgeteilt in 3 Taschenklappen-Segel (LCC, RCC, NCC)...")
                lccMaskPath = os.path.join(outTotalDir, "valve_lcc.nii.gz")
                rccMaskPath = os.path.join(outTotalDir, "valve_rcc.nii.gz")
                nccMaskPath = os.path.join(outTotalDir, "valve_ncc.nii.gz")
                manualLm = self._readValveLandmarksFromScene() if useManualValveLandmarks else None
                valveLm = self._segmentAorticValveThreeLeaflets(
                    ctPath=inputFile,
                    aortaMaskPath=aortaMaskPath,
                    lvMaskPath=lvMaskPath if os.path.exists(lvMaskPath) else heartMaskPath,
                    coronaryMaskPath=coronaryMaskPath,
                    calcMaskPath=calcMaskPath if os.path.exists(calcMaskPath) else None,
                    outLccPath=lccMaskPath,
                    outRccPath=rccMaskPath,
                    outNccPath=nccMaskPath,
                    leafletThicknessMm=leafletThicknessMm,
                    coaptationGapHalfMm=coaptationGapHalfMm,
                    wallAnchoringMm=wallAnchoringMm,
                    axialOffsetMm=valveAxialOffsetMm,
                    manualLandmarksLps=manualLm,
                )
                if valveLm and not useManualValveLandmarks:
                    self._writeValveLandmarksToScene(valveLm)
                for key, path in (
                    ("valve_lcc", lccMaskPath),
                    ("valve_rcc", rccMaskPath),
                    ("valve_ncc", nccMaskPath),
                ):
                    if os.path.exists(path):
                        self._importMaskIfPresent(path, key, outputSegmentation)

            # 3) 3D-Oberflächengenerierung & Volumenberechnung
            if show3D:
                self.log("Erzeuge geglättete 3D-Oberflächenmodelle...")
                outputSegmentation.CreateClosedSurfaceRepresentation()
                displayNode = outputSegmentation.GetDisplayNode()
                if displayNode:
                    displayNode.SetOpacity3D(0.85)

            volumesMl = self._computeSegmentVolumesMl(outputSegmentation, inputVolume)

        finally:
            shutil.rmtree(tempDir, ignore_errors=True)

        return volumesMl

    def _getLvClassNameInTotal(self):
        """Prüft, ob 'heart_ventricle_left' direkt im 'total'-Task enthalten ist (v1) oder 'heart' (v2)."""
        try:
            from totalsegmentator.map_to_binary import class_map
            totalClasses = class_map.get("total", {}).values()
            if "heart_ventricle_left" in totalClasses:
                return "heart_ventricle_left"
        except Exception:
            pass
        return "heart"

    def _cleanupPartialDownloads(self):
        """Entfernt unvollständige .zip-Downloads im TotalSegmentator-Cache nach einem Netzwerkabbruch."""
        tsHome = os.path.join(os.path.expanduser("~"), ".totalsegmentator", "nnunet", "results")
        if not os.path.isdir(tsHome):
            return
        for root, _, files in os.walk(tsHome):
            for f in files:
                if f.endswith(".zip") or f.endswith(".tmp"):
                    zipPath = os.path.join(root, f)
                    try:
                        os.remove(zipPath)
                        self.log(f"🧹 Unvollständigen Download bereinigt: {f}")
                    except Exception:
                        pass

    def _ensureWeightsDownloaded(self, task, fast=False, roiSubset=None):
        """Lädt benötigte TotalSegmentator-Gewichte vorab mit automatischem Retry herunter."""
        import time
        from totalsegmentator.libs import download_pretrained_weights

        # Task-IDs in TotalSegmentator v2
        taskIds = []
        if task == "total":
            if fast or roiSubset:
                taskIds.append(298)  # 3mm Modell (auch für roi_subset Cropping benötigt)
            if not fast:
                # 293 = Heart/Aorta/Vessels Part in TotalSegmentator v2, 297 = 1.5mm
                taskIds.extend([291, 292, 293, 294, 295])
        elif task == "coronary_arteries":
            taskIds.append(503)
        elif task == "heartchambers_highres":
            taskIds.append(301)

        for tid in taskIds:
            for attempt in range(1, 4):
                try:
                    self.log(f"📦 Prüfe / lade KI-Gewichte (Paket {tid}, Versuch {attempt}/3)...")
                    slicer.app.processEvents()
                    download_pretrained_weights(tid)
                    break
                except Exception as e:
                    self.log(f"⚠️ Download-Unterbrechung bei Paket {tid}: {e}")
                    self._cleanupPartialDownloads()
                    if attempt == 3:
                        raise
                    time.sleep(2)

    def _runTotalSegmentator(self, inputFile, outputDir, task="total", fast=False, roiSubset=None):
        """Startet TotalSegmentator als separaten PythonSlicer-Prozess (verhindert Windows-Multiprocessing-Deadlocks in 3D Slicer)."""
        import subprocess
        import shutil
        import torch

        self._cleanupPartialDownloads()
        try:
            self._ensureWeightsDownloaded(task=task, fast=fast, roiSubset=roiSubset)
        except Exception as e:
            self.log(f"Hinweis beim Vorab-Download ({e}) – überlasse Download dem CLI-Prozess...")

        device = "gpu" if torch.cuda.is_available() else "cpu"
        pythonSlicerExec = shutil.which("PythonSlicer")
        if not pythonSlicerExec:
            pythonSlicerExec = os.path.join(slicer.app.slicerHome, "bin", "PythonSlicer.exe")

        cmd = [
            pythonSlicerExec,
            "-m",
            "totalsegmentator.bin.TotalSegmentator",
            "-i",
            inputFile,
            "-o",
            outputDir,
            "-ta",
            task,
            "-d",
            device,
        ]
        if fast:
            cmd.append("--fast")
        if roiSubset:
            cmd.append("--roi_subset")
            cmd.extend(roiSubset)

        self.log(f"🚀 Starte KI-Inferenz via PythonSlicer (Task='{task}', Device='{device}')...")
        slicer.app.processEvents()

        env = slicer.util.startupEnvironment()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            startupinfo=startupinfo,
        )

        lastLine = ""
        while True:
            line = proc.stdout.readline()
            if not line and proc.poll() is not None:
                break
            if line:
                cleanLine = line.strip()
                # Filtere reine Fortschrittsbalken-Duplikate, zeige aber alle Statusschritte live an
                if cleanLine and cleanLine != lastLine and not cleanLine.startswith("0%|"):
                    self.log(f"  {cleanLine}")
                    lastLine = cleanLine
            slicer.app.processEvents()

        retCode = proc.wait()
        if retCode != 0:
            raise RuntimeError(
                f"TotalSegmentator-Prozess beendet mit Fehlercode {retCode}. Letzte Ausgabe: {lastLine}"
            )

    def _refineCoronaryMaskWithHU(self, ctPath, maskPath, minHU=100):
        """Filtert unkontrastiertes Rauschen aus der Koronararterien-Maske mit SimpleITK."""
        import SimpleITK as sitk

        ctImg = sitk.ReadImage(ctPath)
        maskImg = sitk.ReadImage(maskPath)

        huFilter = sitk.BinaryThreshold(ctImg, lowerThreshold=minHU, upperThreshold=2500, insideValue=1, outsideValue=0)
        huFilter = sitk.Cast(huFilter, maskImg.GetPixelID())
        refined = sitk.And(maskImg, huFilter)

        # Falls der CT-Scan nativ (ohne Kontrastmittel) ist und alles weggefiltert würde, Original behalten
        stats = sitk.StatisticsImageFilter()
        stats.Execute(refined)
        if stats.GetSum() > 50:
            sitk.WriteImage(refined, maskPath)
        else:
            self.log("Hinweis: Wenige Voxel > 100 HU (vermutlich Nativ-CT) – behalte ungefilterte KI-Maske.")

    def _voxelIndicesToLPS(self, img, zyxCoords):
        """Wandelt NumPy (z, y, x) Voxel-Indizes vektorisiert in physische LPS-Koordinaten (mm) um.
        LPS: L = Links (+), P = Posterior/Rücken (+), S = Superior/Kopf (+).
        """
        import numpy as np

        xyz = zyxCoords[:, ::-1].astype(np.float64)  # (N, 3) als (x, y, z)
        spacing = np.array(img.GetSpacing(), dtype=np.float64)
        origin = np.array(img.GetOrigin(), dtype=np.float64)
        direction = np.array(img.GetDirection(), dtype=np.float64).reshape(3, 3)

        scaled = xyz * spacing
        lps = origin + scaled @ direction.T
        return lps

    def _cropAortaAboveValve(self, ctPath, aortaMaskPath, heartMaskPath=None, maxLengthCm=8.0):
        """Schneidet die Aorta sauber und ohne Stufenartefakte auf exakt 'maxLengthCm' (Standard: 8.0 cm)
        oberhalb der Aortenklappe zu, trennt die Aorta descendens über zusammenhängende Querschnitte ab
        und glättet die Gefäßwand anhand der CT-Hounsfield-Units.
        """
        import SimpleITK as sitk
        import numpy as np

        if not os.path.exists(aortaMaskPath):
            return

        maxLengthMm = float(maxLengthCm) * 10.0
        aortaImg = sitk.ReadImage(aortaMaskPath)
        aortaArr = (sitk.GetArrayFromImage(aortaImg) > 0).astype(np.uint8)

        zyx = np.argwhere(aortaArr > 0)
        if zyx.shape[0] < 20:
            return

        lps = self._voxelIndicesToLPS(aortaImg, zyx)
        L, P, S = lps[:, 0], lps[:, 1], lps[:, 2]

        # 1) Bestimme die Position der Aortenklappe (kaudaler Beginn der Aorta ascendens am Herzen)
        sMax = np.max(S)
        upperMask = S >= (sMax - 145.0)

        if heartMaskPath and os.path.exists(heartMaskPath):
            heartImg = sitk.ReadImage(heartMaskPath)
            distToHeart = sitk.SignedMaurerDistanceMap(
                sitk.Cast(heartImg > 0, sitk.sitkUInt8),
                insideIsPositive=False,
                squaredDistance=False,
                useImageSpacing=True,
            )
            distArr = sitk.GetArrayFromImage(distToHeart)
            aortaDistToHeart = distArr[zyx[:, 0], zyx[:, 1], zyx[:, 2]]
            nearHeartMask = (aortaDistToHeart <= 18.0) & upperMask
            if np.count_nonzero(nearHeartMask) > 20:
                pMedianHeart = np.percentile(P[nearHeartMask], 70)
                ascCandidates = nearHeartMask & (P <= pMedianHeart)
                if np.count_nonzero(ascCandidates) > 10:
                    sValve = float(np.percentile(S[ascCandidates], 1))
                else:
                    sValve = float(np.percentile(S[nearHeartMask], 1))
            else:
                pMid = np.percentile(P[upperMask], 45)
                sValve = float(np.percentile(S[upperMask & (P <= pMid)], 1))
        else:
            pMid = np.percentile(P[upperMask], 45)
            sValve = float(np.percentile(S[upperMask & (P <= pMid)], 1))

        # Start-Mittelpunkt an der Aortenklappe (Aortenwurzel)
        pMidAll = np.percentile(P[upperMask], 55)
        valveSeedMask = (S >= sValve - 2.0) & (S <= sValve + 8.0) & (P <= pMidAll)
        if np.count_nonzero(valveSeedMask) == 0:
            valveSeedMask = (S >= sValve - 4.0) & (S <= sValve + 12.0)

        currentCenterLP = np.median(lps[valveSeedMask, :2], axis=0)

        # 2) Verfolge die komplette Aorta ascendens in feinen 1.5-mm-Schichten nach kranial (+S).
        #    Trennt die anteriore Aorta ascendens sauber von der posterioren Aorta descendens (ohne Wand-Abschneiden!).
        stepMm = 1.5
        arcLengthMm = 0.0
        prevPointLPS = np.array([currentCenterLP[0], currentCenterLP[1], sValve])
        centerlinePoints = [prevPointLPS.copy()]

        keepVoxelMask = np.zeros(zyx.shape[0], dtype=bool)

        sLevels = np.arange(sValve - 2.0, sMax + stepMm, stepMm)
        for sCur in sLevels:
            if (sCur - sValve) > (maxLengthMm + 6.0):
                break

            slabIdx = np.where((S >= sCur) & (S < sCur + stepMm))[0]
            if slabIdx.size == 0:
                continue

            slabLPS = lps[slabIdx]
            # Prüfe, ob in dieser Schicht auch die posteriore Aorta descendens liegt:
            # Die Aorta descendens ist > 45 mm weiter posterior (+P) als das aktuelle Zentrum der Aorta ascendens.
            distsLP = np.linalg.norm(slabLPS[:, :2] - currentCenterLP, axis=1)
            # Großzügiger Radius (48 mm) + Ausschluss der posterioren Aorta descendens
            ascSlabMask = (distsLP <= 48.0) & ((slabLPS[:, 1] - currentCenterLP[1]) <= 36.0)
            if np.count_nonzero(ascSlabMask) == 0:
                continue

            validSlabIdx = slabIdx[ascSlabMask]
            newCenterLP = np.median(lps[validSlabIdx, :2], axis=0)
            newPointLPS = np.array([newCenterLP[0], newCenterLP[1], sCur + 0.5 * stepMm])

            stepArc = float(np.linalg.norm(newPointLPS - prevPointLPS))
            if (arcLengthMm + stepArc) > maxLengthMm or (sCur - sValve) > maxLengthMm:
                break

            arcLengthMm += stepArc
            currentCenterLP = newCenterLP
            prevPointLPS = newPointLPS
            centerlinePoints.append(newPointLPS.copy())
            keepVoxelMask[validSlabIdx] = True

        # 3) Glatter, senkrechter Schnitt am oberen Ende (8 cm) entlang der Gefäß-Tangente
        if len(centerlinePoints) >= 4:
            pCut = centerlinePoints[-1]
            pPrev = centerlinePoints[max(0, len(centerlinePoints) - 6)]
            tangent = pCut - pPrev
            normT = np.linalg.norm(tangent)
            if normT > 1e-3:
                tangent = tangent / normT
                # Entferne Voxel jenseits der senkrechten Schnittebene bei pCut
                keptIdx = np.where(keepVoxelMask)[0]
                proj = (lps[keptIdx] - pCut) @ tangent
                keepVoxelMask[keptIdx[proj > 1.5]] = False

        croppedArr = np.zeros_like(aortaArr, dtype=np.uint8)
        keptZyx = zyx[keepVoxelMask]
        croppedArr[keptZyx[:, 0], keptZyx[:, 1], keptZyx[:, 2]] = 1

        # 4) Kontrastmittel-basierte Wandverfeinerung & 3D-Gauß-Glättung gegen Stufenartefakte
        croppedImg = sitk.GetImageFromArray(croppedArr)
        croppedImg.CopyInformation(aortaImg)

        if ctPath and os.path.exists(ctPath) and np.count_nonzero(croppedArr) > 100:
            ctImg = sitk.ReadImage(ctPath)
            ctArr = sitk.GetArrayFromImage(ctImg)
            aortaHu = ctArr[croppedArr > 0]
            medianHu = float(np.median(aortaHu))
            if medianHu > 140:
                # Erweitere Aortenmaske um 2 Voxel am Rand und fülle echte kontrastierte Gefäßwand-Voxel auf,
                # die durch das 1.5mm/3mm-Raster von TotalSegmentator treppenförmig abgeschnitten wurden
                dilated = sitk.BinaryDilate(croppedImg, [2, 2, 2])
                dilArr = sitk.GetArrayFromImage(dilated) > 0
                lowBoundHu = max(110.0, medianHu * 0.48)
                refinedArr = ((croppedArr > 0) | (dilArr & (ctArr >= lowBoundHu))).astype(np.uint8)
                # Entferne periaortales Fett (< -10 HU) am Rand
                refinedArr[ctArr < -10] = 0
                croppedImg = sitk.GetImageFromArray(refinedArr)
                croppedImg.CopyInformation(aortaImg)

        # Schließe kleine Lücken und glätte die Oberfläche sub-voxel-genau (entfernt Treppenstufen)
        closedImg = sitk.BinaryMorphologicalClosing(croppedImg, [2, 2, 2])
        floatImg = sitk.Cast(closedImg, sitk.sitkFloat32)
        smoothedFloat = sitk.DiscreteGaussian(floatImg, variance=0.8, useImageSpacing=True)
        smoothBin = sitk.BinaryThreshold(smoothedFloat, lowerThreshold=0.45, upperThreshold=10.0, insideValue=1, outsideValue=0)
        smoothBin = sitk.Cast(smoothBin, sitk.sitkUInt8)

        cc = sitk.ConnectedComponent(smoothBin)
        relabeled = sitk.RelabelComponent(cc, sortByObjectSize=True)
        finalAortaImg = sitk.Cast(relabeled == 1, sitk.sitkUInt8)

        sitk.WriteImage(finalAortaImg, aortaMaskPath)
        self.log(
            f"✔ Aorta ab Aortenklappe (S={sValve:.1f} mm) sauber auf {maxLengthCm:.1f} cm begrenzt & geglättet."
        )

    def _extractLVFromHeartMask(self, ctPath, heartMaskPath, aortaMaskPath, outLvPath):
        """Extrahiert aus der 'heart'-Gesamtmaske ausschließlich die Kavität (Blutpool)
        des linken Ventrikels OHNE linken Vorhof (LA) und OHNE das Myokard (Herzmuskelwand).
        """
        import SimpleITK as sitk
        import numpy as np

        if not os.path.exists(heartMaskPath):
            return

        heartImg = sitk.ReadImage(heartMaskPath)
        heartArr = (sitk.GetArrayFromImage(heartImg) > 0).astype(np.uint8)

        # Kombiniere Herz + Aorta für die innere Distanzberechnung, damit der Übergang
        # am Ausflusstrakt (LVOT -> Aortenklappe) nicht als künstliche Außenwand erodiert wird
        combinedForDistArr = heartArr.copy()
        if os.path.exists(aortaMaskPath):
            aortaArr = sitk.GetArrayFromImage(sitk.ReadImage(aortaMaskPath)) > 0
            combinedForDistArr = np.where((heartArr > 0) | aortaArr, 1, 0).astype(np.uint8)
            heartArr = np.where(aortaArr, 0, heartArr).astype(np.uint8)

        combinedBin = sitk.GetImageFromArray(combinedForDistArr)
        combinedBin.CopyInformation(heartImg)

        zyx = np.argwhere(heartArr > 0)
        if zyx.size == 0:
            return

        # 1) Physische 3D-Distanztransformation vom Epikard nach innen (zum Abtragen der ~8 mm Myokardwand)
        innerDistMap = sitk.SignedMaurerDistanceMap(
            combinedBin,
            insideIsPositive=True,
            squaredDistance=False,
            useImageSpacing=True,
        )
        innerDistArr = sitk.GetArrayFromImage(innerDistMap)

        lps = self._voxelIndicesToLPS(heartImg, zyx)
        L, P, S = lps[:, 0], lps[:, 1], lps[:, 2]

        # 2) Geometrische Eingrenzung auf den linken Ventrikel (links-kaudal, schließt Vorhöfe kranial > 82% S aus)
        lThreshold = np.percentile(L, 42)
        sUpperLimit = np.percentile(S, 82)
        lvRegionMask = (L >= lThreshold) & (S <= sUpperLimit)

        candidateArr = np.zeros_like(heartArr, dtype=np.uint8)
        candZyx = zyx[lvRegionMask]
        candidateArr[candZyx[:, 0], candZyx[:, 1], candZyx[:, 2]] = 1

        # 3) Entferne die äußere Myokard-Wand (~8 mm Epikard->Endokard) rein geometrisch ohne HU-Löcher im Ventrikel
        endoMask = (candidateArr > 0) & (innerDistArr >= 7.5)

        lvArr = endoMask.astype(np.uint8)
        lvImg = sitk.GetImageFromArray(lvArr)
        lvImg.CopyInformation(heartImg)

        # Behalte nur die größte zusammenhängende Komponente (LV-Kavität) und glätte leicht
        cc = sitk.ConnectedComponent(lvImg)
        relabeled = sitk.RelabelComponent(cc, sortByObjectSize=True)
        lvLargest = sitk.Cast(relabeled == 1, sitk.sitkUInt8)
        lvClosed = sitk.BinaryMorphologicalClosing(lvLargest, [2, 2, 2])
        lvFilled = sitk.BinaryFillhole(lvClosed)

        sitk.WriteImage(lvFilled, outLvPath)

    def _mergeLVAndAortaConstruct(self, ctPath, lvMaskPath, aortaMaskPath, outConstructPath):
        """Vereinigt die LV-Kavität (ohne Myokard) und die Aorta (bis 8 cm über der Aortenklappe)
        zu einem einzigen durchgehenden, oberflächengeglätteten 3D-Konstrukt ('LV_Aorta_Konstrukt').
        """
        import SimpleITK as sitk
        import numpy as np

        hasLV = os.path.exists(lvMaskPath)
        hasAorta = os.path.exists(aortaMaskPath)
        if not hasLV and not hasAorta:
            return

        if hasLV and not hasAorta:
            sitk.WriteImage(sitk.ReadImage(lvMaskPath), outConstructPath)
            return
        if hasAorta and not hasLV:
            sitk.WriteImage(sitk.ReadImage(aortaMaskPath), outConstructPath)
            return

        lvImg = sitk.ReadImage(lvMaskPath)
        aortaImg = sitk.ReadImage(aortaMaskPath)

        lvArr = sitk.GetArrayFromImage(lvImg) > 0
        aortaArr = sitk.GetArrayFromImage(aortaImg) > 0

        mergedArr = (lvArr | aortaArr).astype(np.uint8)
        mergedImg = sitk.GetImageFromArray(mergedArr)
        mergedImg.CopyInformation(lvImg)

        # Schließe eventuelle minimale Spalte in der Aortenklappenebene und glätte den Übergang
        mergedClosed = sitk.BinaryMorphologicalClosing(mergedImg, [3, 3, 3])
        floatImg = sitk.Cast(mergedClosed, sitk.sitkFloat32)
        smoothed = sitk.DiscreteGaussian(floatImg, variance=0.9, useImageSpacing=True)
        threshImg = sitk.Cast(
            sitk.BinaryThreshold(smoothed, lowerThreshold=0.45, upperThreshold=10.0, insideValue=1, outsideValue=0),
            sitk.sitkUInt8,
        )
        cc = sitk.ConnectedComponent(threshImg)
        rel = sitk.RelabelComponent(cc, sortByObjectSize=True)
        finalConstruct = sitk.Cast(rel == 1, sitk.sitkUInt8)

        sitk.WriteImage(finalConstruct, outConstructPath)
        self.log("✔ Linker Ventrikel + Aorta (8 cm) als gemeinsames, geglättetes Konstrukt verbunden.")

    def _segmentCalcifications(self, ctPath, constructMaskPath, heartMaskPath, outCalcPath, manualMinHU=0.0):
        """Segmentiert Verkalkungen (Kalkplaques) an der Aortenklappe, Aortenwand (bis 8 cm)
        und in der unmittelbaren Umgebung des linken Ventrikels (ohne loses Kontrastmittel-Rauschen).
        """
        import SimpleITK as sitk
        import numpy as np

        if not os.path.exists(ctPath) or not os.path.exists(constructMaskPath):
            return

        ctImg = sitk.ReadImage(ctPath)
        ctArr = sitk.GetArrayFromImage(ctImg)

        constructImg = sitk.ReadImage(constructMaskPath)
        constructArr = sitk.GetArrayFromImage(constructImg) > 0
        if np.count_nonzero(constructArr) < 50:
            return

        distToConstruct = sitk.SignedMaurerDistanceMap(
            sitk.Cast(constructImg > 0, sitk.sitkUInt8),
            insideIsPositive=False,
            squaredDistance=False,
            useImageSpacing=True,
        )
        distArr = sitk.GetArrayFromImage(distToConstruct)

        # Strenger anatomischer Suchraum: nur direkt an der Aorten-/LV-Wand (<= 4.5 mm Abstand)
        searchRegion = distArr <= 4.5

        bloodHu = ctArr[constructArr]
        p50, p75, p90, p95 = np.percentile(bloodHu, [50, 75, 90, 95])
        iqr = max(15.0, float(p75 - np.percentile(bloodHu, 25)))

        if manualMinHU and float(manualMinHU) > 0:
            lumenCalcThresh = float(manualMinHU)
            wallCalcThresh = float(manualMinHU)
            self.log(f"  Nutze manuell gewählten Kalk-Schwellenwert: {lumenCalcThresh:.0f} HU")
        else:
            if p50 > 140.0:
                lumenCalcThresh = max(520.0, float(p90 + 2.2 * iqr), float(p95 + 95.0))
                wallCalcThresh = max(420.0, float(p75 + 1.6 * iqr))
                self.log(
                    f"  Kontrast-CT erkannt (Blutpool-Median: {p50:.0f} HU) -> "
                    f"Auto-Kalkschwelle: {lumenCalcThresh:.0f} HU (Lumen/Klappe) / {wallCalcThresh:.0f} HU (Wand)"
                )
            else:
                lumenCalcThresh = 130.0
                wallCalcThresh = 130.0
                self.log("  Nativ-CT erkannt -> Nutze Standard-Kalkschwelle: 130 HU")

        inLumenOrEdge = searchRegion & (distArr <= 1.5) & (ctArr >= lumenCalcThresh)
        inOuterWall = searchRegion & (distArr > 1.5) & (ctArr >= wallCalcThresh)
        rawCalcArr = (inLumenOrEdge | inOuterWall).astype(np.uint8)

        if np.count_nonzero(rawCalcArr) == 0:
            self.log("ℹ Keine Verkalkungen oberhalb des Schwellenwerts gefunden.")
            return

        rawCalcImg = sitk.GetImageFromArray(rawCalcArr)
        rawCalcImg.CopyInformation(ctImg)

        # Entferne kleine Rausch-Speckles (behalte nur echte Kalk-Plaques >= 6 Voxel)
        cc = sitk.ConnectedComponent(rawCalcImg)
        stats = sitk.LabelShapeStatisticsImageFilter()
        stats.Execute(cc)
        ccArr = sitk.GetArrayFromImage(cc)

        validLabels = [lbl for lbl in stats.GetLabels() if stats.GetNumberOfPixels(lbl) >= 6]
        cleanCalcArr = np.isin(ccArr, validLabels).astype(np.uint8)

        if np.count_nonzero(cleanCalcArr) == 0:
            self.log("ℹ Keine signifikanten Verkalkungen (>= 6 Voxel) gefunden.")
            return

        cleanCalcImg = sitk.GetImageFromArray(cleanCalcArr)
        cleanCalcImg.CopyInformation(ctImg)
        sitk.WriteImage(cleanCalcImg, outCalcPath)

        self.log(
            f"✔ Verkalkungen segmentiert ({len(validLabels)} Kalk-Plaques/Cluster gefunden)."
        )

    VALVE_LANDMARK_NODE_NAME = "Aortenklappe_Referenzpunkte"
    VALVE_LANDMARK_LABELS = (
        "Zentrum_Arantius",
        "Kommissur_LR",
        "Kommissur_LN",
        "Kommissur_NR",
        "Nadir_LCC",
        "Nadir_RCC",
        "Nadir_NCC",
    )

    def _readValveLandmarksFromScene(self):
        """Liest die 7 manuellen Aortenklappen-Referenzpunkte (RAS -> LPS) aus der Slicer-Szene."""
        import numpy as np

        lmNode = slicer.mrmlScene.GetFirstNodeByName(self.VALVE_LANDMARK_NODE_NAME)
        if not lmNode or not lmNode.IsA("vtkMRMLMarkupsFiducialNode"):
            return None
        nPts = lmNode.GetNumberOfControlPoints()
        if nPts < 4:
            return None
        result = {}
        for idx in range(nPts):
            lbl = lmNode.GetNthControlPointLabel(idx)
            ras = [0.0, 0.0, 0.0]
            lmNode.GetNthControlPointPositionWorld(idx, ras)
            # Slicer RAS -> SimpleITK LPS: (-R, -A, S)
            lps = np.array([-ras[0], -ras[1], ras[2]], dtype=np.float64)
            result[lbl] = lps
        return result if result else None

    def _writeValveLandmarksToScene(self, landmarksLps):
        """Erstellt oder aktualisiert den 7-Punkte-Markup-Node 'Aortenklappe_Referenzpunkte' (analog zu
        'Markanter_Punkt_Aortengeometrie1-7' in 3DEXPERIENCE Modell_Stratasys/Alphacam)."""
        if not landmarksLps:
            return
        lmNode = slicer.mrmlScene.GetFirstNodeByName(self.VALVE_LANDMARK_NODE_NAME)
        if not lmNode or not lmNode.IsA("vtkMRMLMarkupsFiducialNode"):
            lmNode = slicer.mrmlScene.AddNewNodeByClass(
                "vtkMRMLMarkupsFiducialNode", self.VALVE_LANDMARK_NODE_NAME
            )
            lmNode.CreateDefaultDisplayNodes()

        lmNode.RemoveAllControlPoints()
        for lbl in self.VALVE_LANDMARK_LABELS:
            if lbl not in landmarksLps:
                continue
            lps = landmarksLps[lbl]
            # SimpleITK LPS -> Slicer RAS: (-L, -P, S)
            lmNode.AddControlPointWorld(-float(lps[0]), -float(lps[1]), float(lps[2]), lbl)

        disp = lmNode.GetDisplayNode()
        if disp:
            disp.SetSelectedColor(1.0, 0.85, 0.1)
            disp.SetGlyphScale(2.0)
            disp.SetTextScale(2.5)
            disp.SetVisibility(True)
            disp.SetVisibility3D(True)

    def _extractThreeAorticLeafletsArrays(
        self,
        ctImg,
        aortaArr,
        lvArr=None,
        coronaryArr=None,
        calcArr=None,
        leafletThicknessMm=0.7,
        coaptationGapHalfMm=0.4,
        wallAnchoringMm=1.0,
        axialOffsetMm=0.0,
        manualLandmarksLps=None,
    ):
        """Extrahiert die Aortenklappe aufgeteilt in ihre 3 anatomischen Taschenklappen-Segel:
        - LCC (Linkskoronares Segel, im Sinus am LCA-Ostium)
        - RCC (Rechtskoronares Segel, im Sinus am RCA-Ostium)
        - NCC (Nicht-koronares Segel, posterior)

        Optimiert nach der 3DEXPERIENCE-Konstruktion 'Modell_Stratasys/Alphacam A.1':
        1. 7 anatomische Referenzpunkte (Zentrum, 3 Kommissuren, 3 Nadire) – automatisch detektiert
           und als editierbare 3D-Slicer-Markups gespeichert.
        2. Definierter Koaptations-/Druckspalt (Standard: 0.4 mm pro Seite = 0.8 mm Gesamtspalt),
           damit die 3 Taschen beim PolyJet-3D-Druck nicht zusammenkleben.
        3. Radiale Wand-Verankerung (Standard: +1.0 mm Extrapolation in die Aortenwand), damit die
           3 Segel fest in der 1.9 mm starken Aortenwand verankert sind.
        4. Asymmetrische Aufdickung (analog ThickSurface: 0.6 mm + 0.1 mm = 0.7 mm).
        """
        import SimpleITK as sitk
        import numpy as np

        aoBaseMask = aortaArr > 0
        if np.count_nonzero(aoBaseMask) < 40:
            empty = np.zeros_like(aortaArr, dtype=np.uint8)
            return empty, empty.copy(), empty.copy(), {}

        spacing = ctImg.GetSpacing()
        ctArr = sitk.GetArrayFromImage(ctImg)

        # 1) Binde etwaige Klappenverkalkungen (die zuvor aus Aorta_8cm abgezogen wurden) wieder in die
        #    Aortenwurzel-Maske ein, damit der Sinus Valsalvae an verkalkten Taschen vollständig ist:
        aoBinImg = sitk.GetImageFromArray(aoBaseMask.astype(np.uint8))
        aoBinImg.CopyInformation(ctImg)
        distToAoMap = sitk.SignedMaurerDistanceMap(
            aoBinImg, insideIsPositive=False, squaredDistance=False, useImageSpacing=True
        )
        distToAoArr = sitk.GetArrayFromImage(distToAoMap)

        if calcArr is not None and np.count_nonzero(calcArr) > 0:
            calcNearAo = (calcArr > 0) & (distToAoArr <= 6.5)
        else:
            calcNearAo = (ctArr >= 460) & (distToAoArr <= 5.5)

        aoWithCalcMask = aoBaseMask | calcNearAo
        aoZyx = np.argwhere(aoWithCalcMask)
        aoLps = self._voxelIndicesToLPS(ctImg, aoZyx)
        aoL, aoP, aoS = aoLps[:, 0], aoLps[:, 1], aoLps[:, 2]
        sMinAo = float(np.percentile(aoS, 1))
        sMaxAo = float(np.percentile(aoS, 99))
        totalSpanS = max(20.0, sMaxAo - sMinAo)
        totalSpanL = float(np.percentile(aoL, 99) - np.percentile(aoL, 1))
        aoVolMl = float(aoZyx.shape[0] * spacing[0] * spacing[1] * spacing[2]) / 1000.0

        isCombinedConstruct = (lvArr is None or np.count_nonzero(lvArr) < 40) and (
            totalSpanS > 90.0 or totalSpanL > 72.0 or aoVolMl > 115.0
        )

        # 2) Verfolge das reine Aortenrohr von der Aorta ascendens nach unten durch den Sinus Valsalvae
        #    mit engem Radius-Gate (19.0 mm) und Bounding-Midpoint (0.5*(p5+p95)), sodass auch bei
        #    LV_Aorta_Konstrukt der linke Ventrikel strikt vom Aortenrohr getrennt bleibt:
        sTopSeed = float(np.clip(sMaxAo - 6.0, sMinAo + 20.0, sMaxAo - 2.5))
        topSeedMask = (aoS >= sTopSeed - 3.5) & (aoS <= sTopSeed + 3.5)
        if np.count_nonzero(topSeedMask) > 10:
            curLP = np.array([
                0.5 * (float(np.percentile(aoL[topSeedMask], 5)) + float(np.percentile(aoL[topSeedMask], 95))),
                0.5 * (float(np.percentile(aoP[topSeedMask], 5)) + float(np.percentile(aoP[topSeedMask], 95))),
            ], dtype=np.float64)
        else:
            curLP = np.median(aoLps[:, :2], axis=0)

        sBottomSearch = (sMinAo + 0.25 * totalSpanS) if isCombinedConstruct else (sMinAo - 2.0)
        trackS = []
        trackLP = []
        stepS = 2.0
        for sVal in np.arange(sTopSeed, sBottomSearch - stepS, -stepS):
            slabMask = (aoS >= sVal - 1.6) & (aoS <= sVal + 1.6)
            if np.count_nonzero(slabMask) < 15:
                continue
            ptsSlab = aoLps[slabMask]
            distsLP = np.linalg.norm(ptsSlab[:, :2] - curLP, axis=1)
            nearTube = distsLP <= 19.0
            if np.count_nonzero(nearTube) < 12:
                continue
            tubePts = ptsSlab[nearTube]
            curLP = np.array([
                0.5 * (float(np.percentile(tubePts[:, 0], 5)) + float(np.percentile(tubePts[:, 0], 95))),
                0.5 * (float(np.percentile(tubePts[:, 1], 5)) + float(np.percentile(tubePts[:, 1], 95))),
            ], dtype=np.float64)
            trackS.append(float(sVal))
            trackLP.append(curLP.copy())

        trackSArr = np.array(trackS[::-1], dtype=np.float64)
        trackLPArr = np.array(trackLP[::-1], dtype=np.float64)

        def _interpTubeLP(sQuery):
            if trackSArr.size >= 2:
                return np.array([
                    float(np.interp(sQuery, trackSArr, trackLPArr[:, 0])),
                    float(np.interp(sQuery, trackSArr, trackLPArr[:, 1])),
                ], dtype=np.float64)
            return np.array([float(np.median(aoL)), float(np.median(aoP))], dtype=np.float64)

        # 3) Bestimme die beiden Koronar-Ostien (LCA und RCA) direkt an der Wand des Sinus Valsalvae:
        ostiumLcaLps = None
        ostiumRcaLps = None
        if coronaryArr is not None and np.count_nonzero(coronaryArr) > 15:
            corImg = sitk.GetImageFromArray((coronaryArr > 0).astype(np.uint8))
            corImg.SetSpacing(spacing)
            ccCor = sitk.ConnectedComponent(corImg)
            ccCorArr = sitk.GetArrayFromImage(ccCor)
            labels, counts = np.unique(ccCorArr[ccCorArr > 0], return_counts=True)

            sSearchMin = sBottomSearch
            sSearchMax = sMaxAo - 10.0

            ostiumCandidates = []
            for lbl, cnt in zip(labels, counts):
                if cnt < 10:
                    continue
                cZyx = np.argwhere(ccCorArr == lbl)
                cLps = self._voxelIndicesToLPS(ctImg, cZyx)
                cDists = distToAoArr[cZyx[:, 0], cZyx[:, 1], cZyx[:, 2]]
                if trackSArr.size >= 2:
                    cTubeL = np.interp(cLps[:, 2], trackSArr, trackLPArr[:, 0])
                    cTubeP = np.interp(cLps[:, 2], trackSArr, trackLPArr[:, 1])
                    cRadTube = np.hypot(cLps[:, 0] - cTubeL, cLps[:, 1] - cTubeP)
                else:
                    cRadTube = np.zeros(cLps.shape[0], dtype=np.float64)

                validBand = (
                    (cLps[:, 2] >= sSearchMin)
                    & (cLps[:, 2] <= sSearchMax)
                    & (cDists <= 8.0)
                    & (cRadTube <= 23.5)
                )
                if np.count_nonzero(validBand) < 2:
                    continue
                bLps = cLps[validBand]
                bDists = cDists[validBand]
                minD = float(np.min(bDists))
                ostPts = bLps[bDists <= minD + 2.2]
                if ostPts.shape[0] > 4 and (float(np.max(ostPts[:, 2])) - float(np.min(ostPts[:, 2]))) > 7.0:
                    sHighCut = float(np.percentile(ostPts[:, 2], 80)) - 4.5
                    ostPts = ostPts[ostPts[:, 2] >= sHighCut]
                ostCenter = np.median(ostPts, axis=0)
                ostiumCandidates.append({
                    "count": int(cnt),
                    "minDist": minD,
                    "ostiumLps": ostCenter,
                })

            ostiumCandidates.sort(key=lambda item: item["count"], reverse=True)
            if len(ostiumCandidates) >= 2:
                firstOst = ostiumCandidates[0]["ostiumLps"]
                secondOst = ostiumCandidates[1]["ostiumLps"]
                for cand in ostiumCandidates[1:]:
                    if np.linalg.norm(cand["ostiumLps"] - firstOst) >= 12.0:
                        secondOst = cand["ostiumLps"]
                        break
                if firstOst[0] >= secondOst[0]:
                    ostiumLcaLps, ostiumRcaLps = firstOst, secondOst
                else:
                    ostiumLcaLps, ostiumRcaLps = secondOst, firstOst
            elif len(ostiumCandidates) == 1:
                onlyOst = ostiumCandidates[0]["ostiumLps"]
                cRefLP = _interpTubeLP(float(onlyOst[2]))
                if onlyOst[0] >= cRefLP[0]:
                    ostiumLcaLps = onlyOst
                else:
                    ostiumRcaLps = onlyOst

        # 4) Bestimme die wahre gekippte 3D-Aortenwurzel-Achse uZ oberhalb der Koronar-Ostien (damit bei
        #    LV_Aorta_Konstrukt niemals der linke Ventrikel die Achse kippt!) und verankere die
        #    Sinotubuläre Übergangsebene (cStj) exakt auf der gekippten Ostien-Ebene:
        if trackSArr.size >= 4:
            if ostiumLcaLps is not None and ostiumRcaLps is not None:
                sStopRoot = min(float(ostiumLcaLps[2]), float(ostiumRcaLps[2])) - 2.0
                sinusTrackMask = (trackSArr >= sStopRoot) & (trackSArr <= sStopRoot + 32.0)
            else:
                sinusTrackMask = trackSArr <= (sBottomSearch + 30.0)
            if np.count_nonzero(sinusTrackMask) < 4:
                sinusTrackMask = np.ones(trackSArr.shape[0], dtype=bool)
            pts3dTrack = np.column_stack([trackLPArr[sinusTrackMask, 0], trackLPArr[sinusTrackMask, 1], trackSArr[sinusTrackMask]])
            _, _, vvInit = np.linalg.svd(pts3dTrack - np.mean(pts3dTrack, axis=0))
            uZ = vvInit[0].astype(np.float64)
            if uZ[2] < 0:
                uZ = -uZ
        else:
            uZ = np.array([-0.68, -0.32, 0.66], dtype=np.float64)
        uZ = uZ / max(1e-6, float(np.linalg.norm(uZ)))

        dOstUnit = None
        if ostiumLcaLps is not None and ostiumRcaLps is not None:
            dOst = (ostiumLcaLps - ostiumRcaLps).astype(np.float64)
            dOstNorm = float(np.linalg.norm(dOst))
            if dOstNorm >= 10.0:
                dOstUnit = dOst / dOstNorm
                uZOrth = uZ - np.dot(uZ, dOstUnit) * dOstUnit
                if float(np.linalg.norm(uZOrth)) > 1e-3:
                    uZOrth = uZOrth / float(np.linalg.norm(uZOrth))
                    if uZOrth[2] < 0:
                        uZOrth = -uZOrth
                    uZ = 0.85 * uZOrth + 0.15 * uZ
                    uZ = uZ / float(np.linalg.norm(uZ))

        originLps = np.array(ctImg.GetOrigin(), dtype=np.float64)
        dirMat = np.array(ctImg.GetDirection(), dtype=np.float64).reshape(3, 3)
        invDir = np.linalg.inv(dirMat)
        spVec = np.array(spacing, dtype=np.float64)

        def _sampleMaskOnPlane(cPlane, uXVec, uYVec, XXGrid, YYGrid):
            ptsPlane = cPlane[None, None, :] + XXGrid[..., None] * uXVec + YYGrid[..., None] * uYVec
            relPts = ptsPlane - originLps
            ijkFloat = (relPts @ invDir.T) / spVec
            iIdx = np.clip(np.round(ijkFloat[..., 0]).astype(int), 0, ctArr.shape[2] - 1)
            jIdx = np.clip(np.round(ijkFloat[..., 1]).astype(int), 0, ctArr.shape[1] - 1)
            kIdx = np.clip(np.round(ijkFloat[..., 2]).astype(int), 0, ctArr.shape[0] - 1)
            return aoWithCalcMask[kIdx, jIdx, iIdx]

        # Bestimme den Ankerpunkt cStj auf der gekippten Ostien-Ebene (NIEMALS über horizontale S-Schnitte
        # _interpTubeLP, da horizontales S-Slicing bei 50° Aortenkippung das Zentrum um +11 mm entlang uZ verschiebt!):
        if ostiumLcaLps is not None and ostiumRcaLps is not None:
            midOst = 0.5 * (ostiumLcaLps + ostiumRcaLps).astype(np.float64)
            cStj = midOst.copy()
        elif ostiumLcaLps is not None or ostiumRcaLps is not None:
            singleOst = (ostiumLcaLps if ostiumLcaLps is not None else ostiumRcaLps).astype(np.float64)
            midOst = singleOst.copy()
            cStj = singleOst.copy()
        else:
            sFallback = (sBottomSearch + 16.0) if isCombinedConstruct else (sMinAo + 15.0)
            lpFallback = _interpTubeLP(sFallback)
            midOst = np.array([lpFallback[0], lpFallback[1], sFallback], dtype=np.float64)
            cStj = midOst.copy()

        xsGrid = np.arange(-20.0, 20.5, 1.0)
        ysGrid = np.arange(-20.0, 20.5, 1.0)
        YY, XX = np.meshgrid(ysGrid, xsGrid, indexing="ij")
        RR = np.hypot(XX, YY)

        for _ in range(3):
            eL = np.array([1.0, 0.0, 0.0], dtype=np.float64)
            uX = eL - np.dot(eL, uZ) * uZ
            uX = uX / max(1e-6, float(np.linalg.norm(uX)))
            uY = np.cross(uZ, uX)
            uY = uY / max(1e-6, float(np.linalg.norm(uY)))

            orthoCenters = []
            for zStep in np.arange(-8.0, 19.0, 2.0):
                cPlane = cStj + zStep * uZ
                aoPlane = _sampleMaskOnPlane(cPlane, uX, uY, XX, YY)
                lumenHit = (RR <= 18.5) & aoPlane
                if np.count_nonzero(lumenHit) >= 20:
                    dx = 0.5 * (float(np.percentile(XX[lumenHit], 4)) + float(np.percentile(XX[lumenHit], 96)))
                    dy = 0.5 * (float(np.percentile(YY[lumenHit], 4)) + float(np.percentile(YY[lumenHit], 96)))
                    cRef = cPlane + dx * uX + dy * uY
                    orthoCenters.append(cRef)
                    if abs(zStep) < 1e-3:
                        # Halte die axiale Höhe entlang uZ strikt auf der Ostien-Ebene midOst fixiert:
                        cStj = midOst + float(np.dot(cRef - midOst, uX)) * uX + float(np.dot(cRef - midOst, uY)) * uY

            if len(orthoCenters) >= 5:
                orthoArr = np.array(orthoCenters, dtype=np.float64)
                _, _, vvOrtho = np.linalg.svd(orthoArr - np.mean(orthoArr, axis=0))
                svdUz = vvOrtho[0].astype(np.float64)
                if svdUz[2] < 0:
                    svdUz = -svdUz
                if dOstUnit is not None:
                    svdOrth = svdUz - np.dot(svdUz, dOstUnit) * dOstUnit
                    if float(np.linalg.norm(svdOrth)) > 1e-3:
                        svdOrth = svdOrth / float(np.linalg.norm(svdOrth))
                        if svdOrth[2] < 0:
                            svdOrth = -svdOrth
                        uZ = 0.80 * svdOrth + 0.20 * svdUz
                    else:
                        uZ = svdUz
                else:
                    uZ = svdUz
                uZ = uZ / max(1e-6, float(np.linalg.norm(uZ)))

        eL = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        uX = eL - np.dot(eL, uZ) * uZ
        uX = uX / max(1e-6, float(np.linalg.norm(uX)))
        uY = np.cross(uZ, uX)
        uY = uY / max(1e-6, float(np.linalg.norm(uY)))

        # Das Koaptations-Zentrum (Y-Stern / Nodulus Arantii) liegt 9.0 mm stromaufwärts (-uZ) unterhalb
        # der gekippten Ostien-/STJ-Ebene cStj mitten im Sinus Valsalvae:
        hubEst = cStj - 9.0 * uZ + float(axialOffsetMm) * uZ
        for _ in range(2):
            aoPlane = _sampleMaskOnPlane(hubEst, uX, uY, XX, YY)
            lumenHit = (RR <= 19.0) & aoPlane
            if np.count_nonzero(lumenHit) >= 20:
                dx = 0.5 * (float(np.percentile(XX[lumenHit], 3)) + float(np.percentile(XX[lumenHit], 97)))
                dy = 0.5 * (float(np.percentile(YY[lumenHit], 3)) + float(np.percentile(YY[lumenHit], 97)))
                hubEst = hubEst + dx * uX + dy * uY

        # 5) Lokales 3D-Subvolumen um den Sinus Valsalvae (±25 mm) & direkte Extraktion der echten dunklen
        #    CT-Klappenspalten (cleftSub = 25..335 HU innerhalb des geschlossenen Aortenbulbus):
        cornersLps = np.array([
            hubEst + dx * uX + dy * uY + dz * uZ
            for dx in (-24.0, 24.0)
            for dy in (-24.0, 24.0)
            for dz in (-14.0, 12.0)
        ], dtype=np.float64)
        cornersIjk = ((cornersLps - originLps) @ invDir.T) / spVec
        k0 = max(0, int(np.floor(np.min(cornersIjk[:, 2]))) - 3)
        k1 = min(aortaArr.shape[0], int(np.ceil(np.max(cornersIjk[:, 2]))) + 4)
        j0 = max(0, int(np.floor(np.min(cornersIjk[:, 1]))) - 3)
        j1 = min(aortaArr.shape[1], int(np.ceil(np.max(cornersIjk[:, 1]))) + 4)
        i0 = max(0, int(np.floor(np.min(cornersIjk[:, 0]))) - 3)
        i1 = min(aortaArr.shape[2], int(np.ceil(np.max(cornersIjk[:, 0]))) + 4)

        kkSub, jjSub, iiSub = np.meshgrid(
            np.arange(k0, k1), np.arange(j0, j1), np.arange(i0, i1), indexing="ij"
        )
        zyxFlat = np.column_stack([kkSub.ravel(), jjSub.ravel(), iiSub.ravel()])
        ptsSubLps = self._voxelIndicesToLPS(ctImg, zyxFlat).reshape(k1 - k0, j1 - j0, i1 - i0, 3)

        relSub0 = ptsSubLps - hubEst[None, None, None, :]
        xSub0 = np.sum(relSub0 * uX, axis=-1)
        ySub0 = np.sum(relSub0 * uY, axis=-1)
        zSub0 = np.sum(relSub0 * uZ, axis=-1)
        rSub0 = np.hypot(xSub0, ySub0)

        subAo = aoBaseMask[k0:k1, j0:j1, i0:i1]
        subCalc = calcNearAo[k0:k1, j0:j1, i0:i1]
        subAoWithCalc = aoWithCalcMask[k0:k1, j0:j1, i0:i1]
        subLv = (
            (lvArr[k0:k1, j0:j1, i0:i1] > 0)
            if (lvArr is not None and np.count_nonzero(lvArr) > 20)
            else np.zeros_like(subAoWithCalc)
        )
        subCt = ctArr[k0:k1, j0:j1, i0:i1]

        # Schnelles, randartefaktfreies separables 3D-Box-Closing zum Überbrücken der dunklen Segelspalten
        # innerhalb des Sinus Valsalvae (ohne dass Segment_1 / dunkle Segelspalten als "außerhalb" gelten!):
        def _dilateBox3D(maskArr, rz, ry, rx):
            out = maskArr.copy()
            for axis, rSteps in ((0, rz), (1, ry), (2, rx)):
                if rSteps <= 0:
                    continue
                padWidth = [(rSteps if a == axis else 0, rSteps if a == axis else 0) for a in range(3)]
                padded = np.pad(out, padWidth, mode="constant", constant_values=False)
                acc = np.zeros_like(out)
                for sIdx in range(2 * rSteps + 1):
                    slc = [slice(None), slice(None), slice(None)]
                    slc[axis] = slice(sIdx, sIdx + out.shape[axis])
                    acc |= padded[tuple(slc)]
                out = acc
            return out

        def _erodeBox3D(maskArr, rz, ry, rx):
            return ~_dilateBox3D(~maskArr, rz, ry, rx)

        rzClose = max(4, int(round(5.2 / spacing[2])))
        ryClose = max(6, int(round(4.8 / spacing[1])))
        rxClose = max(6, int(round(4.8 / spacing[0])))
        rzErode = max(1, int(round(0.75 / spacing[2])))
        ryErode = max(1, int(round(0.85 / spacing[1])))
        rxErode = max(1, int(round(0.85 / spacing[0])))

        rootSeed = ((subAoWithCalc | subLv) & (rSub0 <= 21.5))
        closedRoot = _erodeBox3D(_dilateBox3D(rootSeed, rzClose, ryClose, rxClose), rzClose, ryClose, rxClose)
        innerRoot = _erodeBox3D(closedRoot, rzErode, ryErode, rxErode)

        aoHuMed = float(np.median(subCt[subAo])) if np.count_nonzero(subAo) >= 20 else 400.0
        bloodThr = max(255.0, aoHuMed - 80.0)
        bloodSub = subAo & (subCt >= bloodThr)

        # Die echten dunklen Klappensegel-Spalten (cleftSub) liegen IM Inneren des geschlossenen Sinus-Bulbus
        # (innerRoot), gehören aber nicht zum hellen Kontrastmittel-Blut (bloodSub):
        cleftSub = innerRoot & (~bloodSub) & (~subCalc) & (subCt >= 25) & (subCt <= bloodThr + 15.0)

        # 6) Zentriere hubLps exakt auf den 3D-Mercedes-Stern (Schnittpunkt der 3 Kommissuren-Spalten in cleftSub)
        #    und die Sinus-Bulbus-Mitte:
        inSinusBand = closedRoot & (zSub0 >= -5.0) & (zSub0 <= 5.0) & (rSub0 <= 20.0)
        if np.count_nonzero(inSinusBand) >= 30:
            xBox = 0.5 * (float(np.percentile(xSub0[inSinusBand], 4)) + float(np.percentile(xSub0[inSinusBand], 96)))
            yBox = 0.5 * (float(np.percentile(ySub0[inSinusBand], 4)) + float(np.percentile(ySub0[inSinusBand], 96)))
        else:
            xBox, yBox = 0.0, 0.0

        centralCleft = (
            cleftSub
            & (np.hypot(xSub0 - xBox, ySub0 - yBox) <= 8.5)
            & (zSub0 >= -4.5)
            & (zSub0 <= 4.0)
        )
        if np.count_nonzero(centralCleft) >= 40:
            xCleftMed = float(np.median(xSub0[centralCleft]))
            yCleftMed = float(np.median(ySub0[centralCleft]))
            zCleftRef = float(np.percentile(zSub0[centralCleft], 65))
            dxHub = 0.55 * xBox + 0.45 * xCleftMed
            dyHub = 0.55 * yBox + 0.45 * yCleftMed
            dzHub = float(np.clip(zCleftRef, -2.0, 2.0))
        else:
            dxHub, dyHub, dzHub = xBox, yBox, 0.0

        hubLps = hubEst + dxHub * uX + dyHub * uY + dzHub * uZ
        relSub = ptsSubLps - hubLps[None, None, None, :]
        xSub = np.sum(relSub * uX, axis=-1)
        ySub = np.sum(relSub * uY, axis=-1)
        zRelSub = np.sum(relSub * uZ, axis=-1)
        rSub = np.hypot(xSub, ySub)
        thetaSub = np.arctan2(ySub, xSub)
        degSub = (np.rad2deg(thetaSub) + 360.0) % 360.0

        # Lokaler Sinus-Außenradius rSinusLocal(deg) in 36 Winkelsektoren (je 10°):
        validBulbVox = closedRoot & (zRelSub >= -7.5) & (zRelSub <= 5.0)
        rBins = np.full(36, 14.0, dtype=np.float64)
        for bIdx in range(36):
            bDeg = bIdx * 10.0
            dAng = np.abs(((degSub - bDeg + 180.0) % 360.0) - 180.0)
            mBin = validBulbVox & (dAng <= 12.0)
            if np.count_nonzero(mBin) >= 8:
                rBins[bIdx] = float(np.clip(np.percentile(rSub[mBin], 96), 10.5, 17.5))

        rBinsSmooth = np.array([
            float(np.mean([rBins[(bIdx + w) % 36] for w in range(-2, 3)]))
            for bIdx in range(36)
        ], dtype=np.float64)
        binLookup = np.floor(((degSub + 5.0) % 360.0) / 10.0).astype(int) % 36
        rSinusLocal = rBinsSmooth[binLookup]
        rRootMean = float(np.mean(rBinsSmooth))

        # 7) Detektiere die 3 INDIVIDUELLEN Kommissuren-Winkel (commLrDeg, commLnDeg, commNrDeg) direkt aus den
        #    3 radialen Maxima der echten CT-Klappenspalten (cleftSub | subCalc), da reale Sinus-Taschen oft
        #    asymmetrische Öffnungswinkel (z.B. 105° / 123° / 132° statt starrer 120°) besitzen:
        cleftDegScore = np.zeros(360, dtype=np.float64)
        commBand = (zRelSub >= -3.0) & (zRelSub <= 4.0) & (rSub >= 2.0) & (rSub <= 13.5) & innerRoot
        cleftOrCalc = cleftSub | subCalc
        for d in range(360):
            dDiff = np.abs(((degSub - d + 180.0) % 360.0) - 180.0)
            mRay = commBand & (dDiff <= 4.5)
            if np.count_nonzero(mRay) >= 10:
                cleftDegScore[d] = float(np.mean(cleftOrCalc[mRay]))

        cleftDegSmooth = np.array([
            float(np.mean([cleftDegScore[(d + w) % 360] for w in range(-4, 5)]))
            for d in range(360)
        ], dtype=np.float64)

        if ostiumLcaLps is not None and ostiumRcaLps is not None:
            vLca = ostiumLcaLps - hubLps
            vRca = ostiumRcaLps - hubLps
            degLca = (float(np.rad2deg(np.arctan2(np.dot(vLca, uY), np.dot(vLca, uX)))) + 360.0) % 360.0
            degRca = (float(np.rad2deg(np.arctan2(np.dot(vRca, uY), np.dot(vRca, uX)))) + 360.0) % 360.0
            spanRcaToLca = (degLca - degRca + 360.0) % 360.0
            commLrSeed = (degRca + 0.52 * spanRcaToLca) % 360.0
            commLnSeed = (degLca + 42.0) % 360.0
            commNrSeed = (degRca - 55.0 + 360.0) % 360.0
        elif ostiumLcaLps is not None:
            vLca = ostiumLcaLps - hubLps
            degLca = (float(np.rad2deg(np.arctan2(np.dot(vLca, uY), np.dot(vLca, uX)))) + 360.0) % 360.0
            commLrSeed = (degLca - 50.0 + 360.0) % 360.0
            commLnSeed = (degLca + 50.0) % 360.0
            commNrSeed = (degLca + 175.0) % 360.0
        elif ostiumRcaLps is not None:
            vRca = ostiumRcaLps - hubLps
            degRca = (float(np.rad2deg(np.arctan2(np.dot(vRca, uY), np.dot(vRca, uX)))) + 360.0) % 360.0
            commLrSeed = (degRca + 55.0) % 360.0
            commLnSeed = (degRca + 165.0) % 360.0
            commNrSeed = (degRca - 55.0 + 360.0) % 360.0
        else:
            commLrSeed, commLnSeed, commNrSeed = 355.0, 95.0, 220.0

        def _findCommPeak(seedDeg, halfWin=28):
            bestD = int(round(seedDeg)) % 360
            bestVal = -1e9
            for off in range(-halfWin, halfWin + 1):
                d = (int(round(seedDeg)) + off) % 360
                val = cleftDegSmooth[d] - 0.003 * abs(off)
                if val > bestVal:
                    bestVal = val
                    bestD = d
            return float(bestD)

        commLrDeg = _findCommPeak(commLrSeed, 26)
        commLnDeg = _findCommPeak(commLnSeed, 28)
        commNrDeg = _findCommPeak(commNrSeed, 28)

        # Optional: 7 manuelle Referenzpunkte ('Aortenklappe_Referenzpunkte', analog zu
        # 'Markanter_Punkt_Aortengeometrie1-7' in 3DEXPERIENCE) anwenden, falls vom Nutzer aktiviert:
        manualNadirZ = {}
        if manualLandmarksLps:
            if "Zentrum_Arantius" in manualLandmarksLps:
                hubLps = manualLandmarksLps["Zentrum_Arantius"].astype(np.float64) + float(axialOffsetMm) * uZ
                relSub = ptsSubLps - hubLps[None, None, None, :]
                xSub = np.sum(relSub * uX, axis=-1)
                ySub = np.sum(relSub * uY, axis=-1)
                zRelSub = np.sum(relSub * uZ, axis=-1)
                rSub = np.hypot(xSub, ySub)
                thetaSub = np.arctan2(ySub, xSub)
                degSub = (np.rad2deg(thetaSub) + 360.0) % 360.0
                binLookup = np.floor(((degSub + 5.0) % 360.0) / 10.0).astype(int) % 36
                rSinusLocal = rBinsSmooth[binLookup]

            def _degFromPt(ptLps, fallbackDeg):
                v = ptLps - hubLps
                vx = float(np.dot(v, uX))
                vy = float(np.dot(v, uY))
                if math.hypot(vx, vy) < 1.0:
                    return fallbackDeg
                return (float(np.rad2deg(np.arctan2(vy, vx))) + 360.0) % 360.0

            import math
            if "Kommissur_LR" in manualLandmarksLps:
                commLrDeg = _degFromPt(manualLandmarksLps["Kommissur_LR"], commLrDeg)
            if "Kommissur_LN" in manualLandmarksLps:
                commLnDeg = _degFromPt(manualLandmarksLps["Kommissur_LN"], commLnDeg)
            if "Kommissur_NR" in manualLandmarksLps:
                commNrDeg = _degFromPt(manualLandmarksLps["Kommissur_NR"], commNrDeg)
            for cuspKey, lmLbl in (("LCC", "Nadir_LCC"), ("RCC", "Nadir_RCC"), ("NCC", "Nadir_NCC")):
                if lmLbl in manualLandmarksLps:
                    manualNadirZ[cuspKey] = float(np.dot(manualLandmarksLps[lmLbl] - hubLps, uZ))

        gapHalfMm = float(np.clip(coaptationGapHalfMm, 0.1, 1.5))
        anchorMm = float(np.clip(wallAnchoringMm, 0.0, 3.5))
        # Asymmetrische Aufdickung analog ThickSurface.41-44 (0.6 mm Sinus-Seite + 0.1 mm LVOT-Seite = 0.7 mm):
        minVoxelSafeThick = 0.85 * float(min(spacing))
        effThickMm = max(float(leafletThicknessMm), minVoxelSafeThick)
        upperThick = 0.85 * effThickMm
        lowerThick = 0.15 * effThickMm
        halfThick = 0.50 * effThickMm

        self.log(
            f"  Aortenklappe (Stratasys-Optimierung): Zentrum LPS=({hubLps[0]:.1f}, {hubLps[1]:.1f}, {hubLps[2]:.1f}), "
            f"Achse uZ=({uZ[0]:.2f}, {uZ[1]:.2f}, {uZ[2]:.2f}), Radius={rRootMean:.1f} mm | "
            f"Kommissuren: LR={commLrDeg:.0f}°, LN={commLnDeg:.0f}°, NR={commNrDeg:.0f}° | "
            f"Dicke={leafletThicknessMm:.1f} mm (eff {effThickMm:.2f} mm), Spalt=±{gapHalfMm:.2f} mm ({2*gapHalfMm:.2f} mm), "
            f"Wand-Extrapol=+{anchorMm:.1f} mm"
        )

        # Abstand zu den 3 Kommissuren-Halbebenen (Mercedes-Stern im Zentrum, analog Sketch.21/23/24):
        distToCommPlane = np.full_like(rSub, 100.0, dtype=np.float64)
        for cDeg in (commLrDeg, commLnDeg, commNrDeg):
            cRad = np.deg2rad(cDeg)
            cDirX, cDirY = np.cos(cRad), np.sin(cRad)
            alongComm = (xSub * cDirX + ySub * cDirY) >= -0.35
            perpDist = np.abs(-xSub * cDirY + ySub * cDirX)
            distToCommPlane = np.where(alongComm, np.minimum(distToCommPlane, perpDist), distToCommPlane)

        # Äußere Verankerungshülle (dilatedRoot) für Extrapolation in die Aortenwand (+wallAnchoringMm):
        if anchorMm > 0.05:
            rzAnc = max(1, int(round((anchorMm + 0.4) / spacing[2])))
            ryAnc = max(1, int(round((anchorMm + 0.4) / spacing[1])))
            rxAnc = max(1, int(round((anchorMm + 0.4) / spacing[0])))
            anchorRoot = _dilateBox3D(closedRoot, rzAnc, ryAnc, rxAnc)
        else:
            anchorRoot = innerRoot

        lccFull = np.zeros_like(aortaArr, dtype=np.uint8)
        rccFull = np.zeros_like(aortaArr, dtype=np.uint8)
        nccFull = np.zeros_like(aortaArr, dtype=np.uint8)

        sectorDefs = [
            ("LCC", commLrDeg, commLnDeg, lccFull),
            ("NCC", commLnDeg, commNrDeg, nccFull),
            ("RCC", commNrDeg, commLrDeg, rccFull),
        ]

        valveLandmarksLps = {
            "Zentrum_Arantius": hubLps.copy(),
        }
        zCommTop = 3.2
        for lmLbl, cDeg in (
            ("Kommissur_LR", commLrDeg),
            ("Kommissur_LN", commLnDeg),
            ("Kommissur_NR", commNrDeg),
        ):
            cRad = np.deg2rad(cDeg)
            rLoc = float(rBinsSmooth[int(round(cDeg / 10.0)) % 36])
            valveLandmarksLps[lmLbl] = (
                hubLps
                + (rLoc * np.cos(cRad)) * uX
                + (rLoc * np.sin(cRad)) * uY
                + zCommTop * uZ
            )

        for cuspName, dStart, dEnd, outArr in sectorDefs:
            spanDeg = (dEnd - dStart + 360.0) % 360.0
            relDeg = (degSub - dStart + 360.0) % 360.0
            inSectorAng = (relDeg >= 0.0) & (relDeg <= spanDeg)

            uSigned = (relDeg - 0.5 * spanDeg) / max(10.0, 0.5 * spanDeg)
            uAng = np.clip(np.abs(uSigned), 0.0, 1.0)
            rNorm = np.clip(rSub / np.maximum(rSinusLocal, 1.0), 0.0, 1.0)

            # Messe die tatsächliche basale Taschenbodentiefe zNadir direkt aus den CT-Segelspalten
            # (cleftOrCalc) und dem Sinus-Blutboden (bloodSub) in diesem Sektor (oder aus manuellem Nadir-Punkt):
            if cuspName in manualNadirZ:
                zNadir = float(np.clip(manualNadirZ[cuspName], -14.0, -2.5))
            else:
                bellyZone = inSectorAng & (rSub >= 4.0) & (rSub <= 12.5) & (uAng <= 0.70)
                cleftInBelly = bellyZone & cleftOrCalc & (zRelSub >= -11.5) & (zRelSub <= 0.5)
                bloodInBelly = bellyZone & bloodSub & (zRelSub >= -12.0) & (zRelSub <= 5.0)
                if np.count_nonzero(cleftInBelly) >= 30:
                    zNadirMeas = float(np.percentile(zRelSub[cleftInBelly], 25))
                elif np.count_nonzero(bloodInBelly) >= 50:
                    zNadirMeas = float(np.percentile(zRelSub[bloodInBelly], 10))
                else:
                    zNadirMeas = -7.0
                zNadir = float(np.clip(zNadirMeas, -8.8, -6.4))

            midDeg = (dStart + 0.5 * spanDeg) % 360.0
            midRad = np.deg2rad(midDeg)
            rMidLoc = float(rBinsSmooth[int(round(midDeg / 10.0)) % 36])
            valveLandmarksLps[f"Nadir_{cuspName}"] = (
                hubLps
                + (rMidLoc * np.cos(midRad)) * uX
                + (rMidLoc * np.sin(midRad)) * uY
                + zNadir * uZ
            )

            zHubFree = 0.6
            zHubBottom = -2.6

            # Äußerer semilunärer Aufhängering (Hinge Line) von zNadir bis zCommTop an den Kommissuren:
            zHinge = zNadir + (zCommTop - zNadir) * (uAng ** 1.60)
            # Freier Schließrand (Free Edge) vom zentralen Nodulus Arantii (zHubFree) zu den Kommissuren:
            zFree = zHubFree + (zCommTop - zHubFree) * (uAng ** 1.25) * (rNorm ** 0.85)

            # Semilunäre Taschenbauch-Fläche (Cusp Belly):
            zCenterStart = zHubBottom + (zCommTop - zHubBottom) * (uAng ** 1.45)
            bellyDip = (1.0 - 0.75 * (uAng ** 1.35)) * np.sin(np.pi * (rNorm ** 0.90))
            zBelly = (1.0 - (rNorm ** 1.15)) * zCenterStart + (rNorm ** 1.15) * zHinge - 2.4 * bellyDip

            slopeFactor = 1.0 + 0.35 * (rNorm ** 2) + 0.25 * (uAng ** 2)
            dzBelly = (zRelSub - zBelly) / slopeFactor
            # Asymmetrische ThickSurface-Aufdickung (+85% nach oben/Sinus, -15% nach unten/LVOT):
            onBellySheet = (
                ((dzBelly >= -lowerThick) & (dzBelly <= upperThick))
                | (cleftOrCalc & (np.abs(dzBelly) <= halfThick + 0.75))
            ) & (zRelSub >= zHinge - 1.2) & (zRelSub <= np.maximum(zFree, zHinge) + 0.8)

            # Seitliche Koaptationsflügel (Lunulae entlang der beiden begrenzenden Kommissuren-Strahlen)
            # mit exaktem Druckspalt gapHalfMm (Standard 0.4 mm -> 0.8 mm Gesamtspalt):
            inCoaptationFin = (
                (distToCommPlane >= gapHalfMm)
                & (distToCommPlane <= gapHalfMm + max(0.55, effThickMm * 0.95))
                & (zRelSub >= np.minimum(zBelly, zHubBottom) - 0.35)
                & (zRelSub <= zFree + 0.7)
                & (rSub <= rSinusLocal + anchorMm * 0.65)
            )

            # Äußerer basaler Aufhängesaum (Hinge Rim) inkl. Extrapolation (+anchorMm) in die Aortenwand
            # (analog zu Extrapol.6/7/9/10 = 1.0 mm in Modell_Stratasys/Alphacam):
            rOuterLimit = rSinusLocal + anchorMm
            inHingeRim = (
                (rSub >= rSinusLocal - 1.8)
                & (rSub <= rOuterLimit)
                & ((zRelSub - zHinge) >= -(lowerThick + 0.35))
                & ((zRelSub - zHinge) <= (upperThick + 0.45))
            )

            validDomain = (
                anchorRoot
                & (rSub <= rOuterLimit)
                & (rSub >= max(0.35, gapHalfMm))
                & (distToCommPlane >= gapHalfMm)
                & inSectorAng
            )

            subLeaf = validDomain & (onBellySheet | inCoaptationFin | inHingeRim)
            subLeaf = (
                _erodeBox3D(_dilateBox3D(subLeaf, 1, 1, 1), 1, 1, 1)
                & validDomain
            )
            if np.count_nonzero(subLeaf) < 10:
                continue

            subImg = sitk.GetImageFromArray(subLeaf.astype(np.uint8))
            subImg.SetSpacing(spacing)
            closedSub = sitk.BinaryFillhole(subImg)
            floatSub = sitk.Cast(closedSub, sitk.sitkFloat32)
            smoothSub = sitk.DiscreteGaussian(floatSub, variance=0.22, useImageSpacing=True)
            binSub = sitk.Cast(
                sitk.BinaryThreshold(smoothSub, lowerThreshold=0.40, upperThreshold=10.0, insideValue=1, outsideValue=0),
                sitk.sitkUInt8,
            )
            cc = sitk.ConnectedComponent(binSub)
            relComp = sitk.RelabelComponent(cc, sortByObjectSize=True)
            largestSub = sitk.GetArrayFromImage(sitk.Cast(relComp == 1, sitk.sitkUInt8)) > 0
            # Strikte Einhaltung des Koaptationsspalts NACH der Glättung, damit keine 2 Segel verkleben:
            largestSub = (
                largestSub
                & anchorRoot
                & (rSub <= rOuterLimit)
                & (rSub >= max(0.35, gapHalfMm))
                & (distToCommPlane >= gapHalfMm)
                & inSectorAng
            ).astype(np.uint8)

            outArr[k0:k1, j0:j1, i0:i1] = largestSub

        return lccFull, rccFull, nccFull, valveLandmarksLps

    def _segmentAorticValveThreeLeaflets(
        self,
        ctPath,
        aortaMaskPath,
        lvMaskPath,
        coronaryMaskPath,
        calcMaskPath,
        outLccPath,
        outRccPath,
        outNccPath,
        leafletThicknessMm=0.7,
        coaptationGapHalfMm=0.4,
        wallAnchoringMm=1.0,
        axialOffsetMm=0.0,
        manualLandmarksLps=None,
    ):
        """Speichert die 3 Aortenklappen-Segel (LCC, RCC, NCC) als separate NIfTI-Masken."""
        import SimpleITK as sitk
        import numpy as np

        if not os.path.exists(ctPath) or not os.path.exists(aortaMaskPath):
            return {}

        ctImg = sitk.ReadImage(ctPath)
        aortaArr = (sitk.GetArrayFromImage(sitk.ReadImage(aortaMaskPath)) > 0).astype(np.uint8)
        lvArr = (
            (sitk.GetArrayFromImage(sitk.ReadImage(lvMaskPath)) > 0).astype(np.uint8)
            if (lvMaskPath and os.path.exists(lvMaskPath))
            else None
        )
        corArr = (
            (sitk.GetArrayFromImage(sitk.ReadImage(coronaryMaskPath)) > 0).astype(np.uint8)
            if (coronaryMaskPath and os.path.exists(coronaryMaskPath))
            else None
        )
        calcArr = (
            (sitk.GetArrayFromImage(sitk.ReadImage(calcMaskPath)) > 0).astype(np.uint8)
            if (calcMaskPath and os.path.exists(calcMaskPath))
            else None
        )

        lccArr, rccArr, nccArr, valveLandmarksLps = self._extractThreeAorticLeafletsArrays(
            ctImg=ctImg,
            aortaArr=aortaArr,
            lvArr=lvArr,
            coronaryArr=corArr,
            calcArr=calcArr,
            leafletThicknessMm=leafletThicknessMm,
            coaptationGapHalfMm=coaptationGapHalfMm,
            wallAnchoringMm=wallAnchoringMm,
            axialOffsetMm=axialOffsetMm,
            manualLandmarksLps=manualLandmarksLps,
        )

        for arr, outPath, label in (
            (lccArr, outLccPath, "Aortenklappe_LCC"),
            (rccArr, outRccPath, "Aortenklappe_RCC"),
            (nccArr, outNccPath, "Aortenklappe_NCC"),
        ):
            if np.count_nonzero(arr) > 0:
                img = sitk.GetImageFromArray(arr.astype(np.uint8))
                img.CopyInformation(ctImg)
                sitk.WriteImage(img, outPath)
                self.log(f"✔ {label} segmentiert ({np.count_nonzero(arr)} Voxel).")
        return valveLandmarksLps

    def segmentThreeLeafletsInScene(
        self,
        inputVolume,
        segmentationNode,
        leafletThicknessMm=0.7,
        coaptationGapHalfMm=0.4,
        wallAnchoringMm=1.0,
        axialOffsetMm=0.0,
        useManualLandmarks=False,
        show3D=True,
    ):
        """Berechnet die 3 Aortenklappen-Segel (LCC, RCC, NCC) direkt aus einer bereits in 3D Slicer
        vorhandenen Segmentierung (ohne erneuten TotalSegmentator-Lauf in ~2–3 Sekunden).
        """
        import tempfile
        import shutil
        import SimpleITK as sitk
        import numpy as np

        segObj = segmentationNode.GetSegmentation()
        aoId = (
            segObj.GetSegmentIdBySegmentName("Aorta_8cm")
            or segObj.GetSegmentIdBySegmentName("Aorta")
            or segObj.GetSegmentIdBySegmentName("LV_Aorta_Konstrukt")
        )
        if not aoId:
            raise RuntimeError(
                "Kein Aorta-Segment ('Aorta_8cm' oder 'LV_Aorta_Konstrukt') in der gewählten Segmentierung gefunden."
            )

        lvId = segObj.GetSegmentIdBySegmentName("Linker_Ventrikel")
        corArr = None
        for corName in ("Koronararterien", "Koronararterie_1_LCA", "Koronararterie_2_RCA"):
            cId = segObj.GetSegmentIdBySegmentName(corName)
            if cId:
                cPart = (
                    slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, cId, inputVolume) > 0
                ).astype(np.uint8)
                corArr = cPart if corArr is None else (corArr | cPart).astype(np.uint8)
        calcId = segObj.GetSegmentIdBySegmentName("Verkalkungen_Aorta_LV")

        aortaArr = (
            slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, aoId, inputVolume) > 0
        ).astype(np.uint8)
        lvArr = (
            (slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, lvId, inputVolume) > 0).astype(np.uint8)
            if lvId
            else None
        )
        calcArr = (
            (slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, calcId, inputVolume) > 0).astype(np.uint8)
            if calcId
            else None
        )

        manualLm = self._readValveLandmarksFromScene() if useManualLandmarks else None
        if useManualLandmarks and manualLm:
            self.log(f"📍 Verwende {len(manualLm)} manuelle Referenzpunkte aus '{self.VALVE_LANDMARK_NODE_NAME}'.")

        tempDir = tempfile.mkdtemp(prefix="SlicerValve3_")
        try:
            ctPath = os.path.join(tempDir, "ct_ref.nii.gz")
            slicer.util.saveNode(inputVolume, ctPath)
            ctImg = sitk.ReadImage(ctPath)

            self.log("Berechne 3 Aortenklappen-Segel (LCC, RCC, NCC) im Sinus Valsalvae...")
            lccArr, rccArr, nccArr, valveLandmarksLps = self._extractThreeAorticLeafletsArrays(
                ctImg=ctImg,
                aortaArr=aortaArr,
                lvArr=lvArr,
                coronaryArr=corArr,
                calcArr=calcArr,
                leafletThicknessMm=leafletThicknessMm,
                coaptationGapHalfMm=coaptationGapHalfMm,
                wallAnchoringMm=wallAnchoringMm,
                axialOffsetMm=axialOffsetMm,
                manualLandmarksLps=manualLm,
            )

            if valveLandmarksLps and not useManualLandmarks:
                self._writeValveLandmarksToScene(valveLandmarksLps)
                self.log(
                    f"📍 7 anatomische Referenzpunkte in '{self.VALVE_LANDMARK_NODE_NAME}' gespeichert "
                    "(bei Bedarf im 3D/Slice-Viewer verschieben & neu berechnen)."
                )

            for key, arr in (
                ("valve_lcc", lccArr),
                ("valve_rcc", rccArr),
                ("valve_ncc", nccArr),
            ):
                cfg = self.STRUCTURE_CONFIG[key]
                displayName = cfg["displayName"]
                color = cfg["color"]
                segId = segObj.GetSegmentIdBySegmentName(displayName)
                if not segId:
                    segId = segObj.AddEmptySegment(displayName, displayName, color)
                else:
                    segObj.GetSegment(segId).SetColor(*color)

                slicer.util.updateSegmentBinaryLabelmapFromArray(
                    arr.astype(np.uint8),
                    segmentationNode,
                    segId,
                    inputVolume,
                )
                self.log(f"✔ Segment aktualisiert: {displayName} ({np.count_nonzero(arr)} Voxel)")

            if show3D:
                segmentationNode.CreateClosedSurfaceRepresentation()

            allVols = self._computeSegmentVolumesMl(segmentationNode, inputVolume)
            return {
                k: v for k, v in allVols.items()
                if k in ("Aortenklappe_LCC", "Aortenklappe_RCC", "Aortenklappe_NCC")
            }
        finally:
            shutil.rmtree(tempDir, ignore_errors=True)

    def _importMaskIfPresent(self, niftiPath, structureKey, segmentationNode):
        """Lädt eine erzeugte NIfTI-Maske als farbiges Segment in die Slicer-SegmentationNode."""
        if not os.path.exists(niftiPath):
            self.log(f"⚠️ Maske nicht gefunden: { os.path.basename(niftiPath) }")
            return

        cfg = self.STRUCTURE_CONFIG.get(
            structureKey,
            {"displayName": structureKey, "color": (0.2, 0.7, 0.9)},
        )
        displayName = cfg["displayName"]
        color = cfg["color"]

        # Vorhandenes gleichnamiges Segment ggf. aktualisieren
        segmentation = segmentationNode.GetSegmentation()
        existingSegId = segmentation.GetSegmentIdBySegmentName(displayName)
        if existingSegId:
            segmentation.RemoveSegment(existingSegId)

        labelmapNode = slicer.util.loadLabelVolume(niftiPath)
        try:
            slicer.modules.segmentations.logic().ImportLabelmapToSegmentationNode(
                labelmapNode, segmentationNode
            )
            # Das neu importierte Segment ist das letzte Segment
            numSegments = segmentation.GetNumberOfSegments()
            if numSegments > 0:
                seg = segmentation.GetNthSegment(numSegments - 1)
                seg.SetName(displayName)
                seg.SetColor(*color)
                self.log(f"✔ Segment importiert: {displayName}")
        finally:
            slicer.mrmlScene.RemoveNode(labelmapNode)

    def _computeSegmentVolumesMl(self, segmentationNode, referenceVolumeNode):
        """Berechnet das Volumen jedes Segments in Millilitern (cm³)."""
        import numpy as np

        volumes = {}
        segmentation = segmentationNode.GetSegmentation()
        spacing = referenceVolumeNode.GetSpacing()
        voxelVolMl = (spacing[0] * spacing[1] * spacing[2]) / 1000.0

        for i in range(segmentation.GetNumberOfSegments()):
            segId = segmentation.GetNthSegmentID(i)
            segName = segmentation.GetNthSegment(i).GetName()
            arr = slicer.util.arrayFromSegmentBinaryLabelmap(
                segmentationNode, segId, referenceVolumeNode
            )
            volumes[segName] = float(np.count_nonzero(arr) * voxelVolMl)

        return volumes


class HeartCTSegmenterTest(ScriptedLoadableModuleTest):
    """Test-Klasse für 3D Slicer Reload & Test."""

    def setUp(self):
        slicer.mrmlScene.Clear()

    def runTest(self):
        self.setUp()
        self.test_HeartCTSegmenterLoaded()

    def test_HeartCTSegmenterLoaded(self):
        self.delayDisplay("Prüfe Modul-Initialisierung...")
        logic = HeartCTSegmenterLogic()
        self.assertIsNotNone(logic)
        self.delayDisplay("Test erfolgreich!")
