import os
import unittest
import logging
import vtk, qt, ctk, slicer
from slicer.ScriptedLoadableModule import *
from slicer.util import VTKObservationMixin


class HeartCADProcessor(ScriptedLoadableModule):
    """Eigenständiges 3D-Slicer-Modul für die CAD- & Visual-Scripting-Nachbearbeitung
    ('Design Sequence.1' aus 3DEXPERIENCE 'Versuch 2') von Herz-CT-Segmentierungen.
    """

    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "Heart CAD Processor"
        self.parent.categories = ["Cardiac", "Segmentation"]
        self.parent.dependencies = []
        self.parent.contributors = ["Antigravity AI"]
        self.parent.helpText = (
            "Eigenständiges CAD-Nachbearbeitungs-Tool für Herz-CT-Modelle (ersetzt den 3DEXPERIENCE- & "
            "Visual-Scripting-Workflow 'Design Sequence.1' aus 'Versuch 2'):\n"
            "1. Disassemble der Koronararterien in LCA (Disassemble.1) & RCA (Disassemble.2)\n"
            "2. Interaktive Schnittebenen Plane.1 (Aorta oben -> Split.1) & Plane.2 (LVOT/Aortenwurzel unten -> Split.2)\n"
            "3. Reine Oberflächen-Offset-Wand (Surface Sampling -> MeshToSurface -> Offset.1/.2 -> Trim.1..3 -> Close.1)\n"
            "4. Exakte Ostium-Lochstanzung (Intersect.1/.2 -> Barycenter.1/.2 -> Line.2/.3 -> Extrude.1/.2 -> Split.3/.4 -> Publish.1)\n"
            "5. Direkt-Export als 100% wasserdichtes, druckfertiges STL / OBJ."
        )
        self.parent.acknowledgementText = (
            "Entwickelt für den direkten CAD- & 3D-Druck-Workflow in 3D Slicer ohne Umweg über 3DEXPERIENCE."
        )


class HeartCADProcessorWidget(ScriptedLoadableModuleWidget, VTKObservationMixin):
    """GUI-Klasse für das eigenständige CAD-Nachbearbeitungs-Modul in 3D Slicer."""

    def __init__(self, parent=None):
        ScriptedLoadableModuleWidget.__init__(self, parent)
        VTKObservationMixin.__init__(self)
        self.logic = None

    def setup(self):
        ScriptedLoadableModuleWidget.setup(self)
        self.logic = HeartCADProcessorLogic()
        self.logic.logCallback = self.addLog

        # Banner
        bannerLabel = qt.QLabel(
            "🛠️ Heart CAD Processor – 3DEXPERIENCE & Visual Scripting Workflow ('Design Sequence.1')"
        )
        bannerLabel.setStyleSheet(
            "padding: 7px; border-radius: 4px; background-color: #1f4e78; color: #ffffff; font-weight: bold;"
        )
        self.layout.addWidget(bannerLabel)

        # --- 0. Ein- und Ausgabe ---
        ioCollapsibleButton = ctk.ctkCollapsibleButton()
        ioCollapsibleButton.text = "Ein- und Ausgabe (Segmentierung & CAD-Modell)"
        self.layout.addWidget(ioCollapsibleButton)
        ioFormLayout = qt.QFormLayout(ioCollapsibleButton)

        self.inputSegmentationSelector = slicer.qMRMLNodeComboBox()
        self.inputSegmentationSelector.nodeTypes = ["vtkMRMLSegmentationNode"]
        self.inputSegmentationSelector.selectNodeUponCreation = True
        self.inputSegmentationSelector.addEnabled = False
        self.inputSegmentationSelector.removeEnabled = False
        self.inputSegmentationSelector.noneEnabled = False
        self.inputSegmentationSelector.setMRMLScene(slicer.mrmlScene)
        self.inputSegmentationSelector.setToolTip(
            "Wählen Sie die Segmentierung aus (z. B. 'HerzCT_Segmentierung' aus dem Heart CT AI Segmenter)."
        )
        ioFormLayout.addRow("Eingabe-Segmentierung: ", self.inputSegmentationSelector)

        self.referenceVolumeSelector = slicer.qMRMLNodeComboBox()
        self.referenceVolumeSelector.nodeTypes = ["vtkMRMLScalarVolumeNode"]
        self.referenceVolumeSelector.selectNodeUponCreation = True
        self.referenceVolumeSelector.addEnabled = False
        self.referenceVolumeSelector.removeEnabled = False
        self.referenceVolumeSelector.noneEnabled = True
        self.referenceVolumeSelector.setMRMLScene(slicer.mrmlScene)
        self.referenceVolumeSelector.setToolTip(
            "Optionales Referenz-CT-Volume (wird automatisch aus der Segmentierung ermittelt, falls leer)."
        )
        ioFormLayout.addRow("Referenz-CT-Volume (optional): ", self.referenceVolumeSelector)

        # --- 1. Koronararterien (Disassemble.1/.2 & Ostium-Lochstanzung Split.3/.4) ---
        corCollapsibleButton = ctk.ctkCollapsibleButton()
        corCollapsibleButton.text = "1. Koronararterien: Disassemble & Ostium-Stanzung (Split.3 / Split.4)"
        self.layout.addWidget(corCollapsibleButton)
        corFormLayout = qt.QFormLayout(corCollapsibleButton)

        self.chkDisassembleCoronaries = qt.QCheckBox(
            "Koronararterien automatisch in LCA (Disassemble.1) & RCA (Disassemble.2) trennen"
        )
        self.chkDisassembleCoronaries.checked = True
        self.chkDisassembleCoronaries.setToolTip(
            "Trennt das Segment 'Koronararterien' in die beiden Hauptbäume 'Koronararterie_1_LCA' (Input.4) "
            "und 'Koronararterie_2_RCA' (Input.5) und entfernt lose Rausch-Inseln."
        )
        corFormLayout.addRow(self.chkDisassembleCoronaries)

        self.btnDisassembleNow = qt.QPushButton(
            "🔀 Koronararterien jetzt einzeln in LCA & RCA auftrennen (Disassemble.1 / .2)"
        )
        self.btnDisassembleNow.setToolTip(
            "Führt das Auftrennen (Disassemble) der Koronararterien sofort aus, damit Sie LCA und RCA vorab prüfen können."
        )
        corFormLayout.addRow(self.btnDisassembleNow)

        self.comboCoronaryCadMode = qt.QComboBox()
        self.comboCoronaryCadMode.addItem(
            "Ostium-Löcher in Aortenwand stanzen (Visual Scripting: Intersect → Barycenter → Extrude → Split.3/.4)",
            "ostium_holes",
        )
        self.comboCoronaryCadMode.addItem(
            "Koronararterien als 3D-Gefäßbäume an Aorta anbinden & verschmelzen (Boolean Union)",
            "boolean_union",
        )
        self.comboCoronaryCadMode.addItem(
            "Nur in LCA & RCA trennen (keine Ostium-Löcher stanzen)",
            "separate_only",
        )
        self.comboCoronaryCadMode.setToolTip(
            "Bestimmt, ob die Koronararterien wie in 'Design Sequence.1' genutzt werden, um die beiden Koronar-Ostien "
            "als kreisrunde Durchgangslöcher (Split.3 / Split.4) durch die Aortenwand zu stanzen."
        )
        corFormLayout.addRow("Visual-Scripting-Modus: ", self.comboCoronaryCadMode)

        self.spinOstiumDiameterMm = ctk.ctkDoubleSpinBox()
        self.spinOstiumDiameterMm.minimum = 0.0
        self.spinOstiumDiameterMm.maximum = 12.0
        self.spinOstiumDiameterMm.singleStep = 0.5
        self.spinOstiumDiameterMm.decimals = 1
        self.spinOstiumDiameterMm.value = 0.0
        self.spinOstiumDiameterMm.suffix = " mm (0 = Auto ~ 4.4 mm aus Intersect.1/.2)"
        self.spinOstiumDiameterMm.setToolTip(
            "Durchmesser der ausgestanzten Koronar-Ostien (Split.3 / Split.4). Bei 0 mm wird der Durchmesser "
            "automatisch aus der Schnittkontur (Intersect.1 / Intersect.2) von LCA und RCA bestimmt."
        )
        corFormLayout.addRow("Ostium-Lochdurchmesser: ", self.spinOstiumDiameterMm)

        # --- 2. Schnittebenen (Plane.1 / Split.1 & Plane.2 / Split.2) ---
        planesCollapsibleButton = ctk.ctkCollapsibleButton()
        planesCollapsibleButton.text = "2. Schnittebenen: Plane.1 (Aorta oben) & Plane.2 (Aortenwurzel / LVOT unten)"
        self.layout.addWidget(planesCollapsibleButton)
        planesFormLayout = qt.QFormLayout(planesCollapsibleButton)

        self.btnAutoPlaceBothPlanes = qt.QPushButton(
            "📐 Beide Schnittebenen (Plane.1 & Plane.2) neu wie in 'Versuch 2' platzieren"
        )
        self.btnAutoPlaceBothPlanes.setToolTip(
            "Positioniert CAD_Plane_1 am oberen Aortenende (Split.1) und CAD_Plane_2 exakt an der Taille "
            "unterhalb des Sinus Valsalvae / am LVOT (Split.2, trennt den linken Ventrikel wie in 'Versuch 2' ab)."
        )
        planesFormLayout.addRow(self.btnAutoPlaceBothPlanes)

        plane1Layout = qt.QHBoxLayout()
        self.btnCreatePlane1 = qt.QPushButton("👁️ Plane.1 zeigen/anlegen")
        self.btn3PtPlane1 = qt.QPushButton("📍 3-Punkte (Plane.1)")
        self.btnFlipPlane1 = qt.QPushButton("🔄 Normale umkehren")
        plane1Layout.addWidget(self.btnCreatePlane1)
        plane1Layout.addWidget(self.btn3PtPlane1)
        plane1Layout.addWidget(self.btnFlipPlane1)
        planesFormLayout.addRow("Schnittebene 1 (Split.1): ", plane1Layout)

        plane2Layout = qt.QHBoxLayout()
        self.btnCreatePlane2 = qt.QPushButton("👁️ Plane.2 zeigen/anlegen")
        self.btn3PtPlane2 = qt.QPushButton("📍 3-Punkte (Plane.2)")
        self.btnFlipPlane2 = qt.QPushButton("🔄 Normale umkehren")
        plane2Layout.addWidget(self.btnCreatePlane2)
        plane2Layout.addWidget(self.btn3PtPlane2)
        plane2Layout.addWidget(self.btnFlipPlane2)
        planesFormLayout.addRow("Schnittebene 2 (Split.2): ", plane2Layout)

        self.chkAutoPlaceVersuch2Planes = qt.QCheckBox(
            "Schnittebenen (Plane.1 / Plane.2) automatisch wie in 'Versuch 2' anlegen"
        )
        self.chkAutoPlaceVersuch2Planes.checked = True
        planesFormLayout.addRow(self.chkAutoPlaceVersuch2Planes)

        self.chkApplyCutPlanes = qt.QCheckBox(
            "Modell an Schnittebenen (CAD_Plane_1 & CAD_Plane_2) offen zuschneiden (Split.1 & Split.2)"
        )
        self.chkApplyCutPlanes.checked = True
        planesFormLayout.addRow(self.chkApplyCutPlanes)

        self.chkHidePlanesAfterRun = qt.QCheckBox(
            "Schnittebenen-Rahmen nach der Berechnung im 3D-Fenster ausblenden (freie Sicht auf Modell)"
        )
        self.chkHidePlanesAfterRun.checked = True
        planesFormLayout.addRow(self.chkHidePlanesAfterRun)

        # --- 3. Offset-Gefäßwand & Oberfläche (Offset.1/.2 -> Trim.1..3 -> Close.1) ---
        shellCollapsibleButton = ctk.ctkCollapsibleButton()
        shellCollapsibleButton.text = "3. Offset-Gefäßwand (Offset.1/.2 → Trim → Close.1) & CAD-Glättung"
        self.layout.addWidget(shellCollapsibleButton)
        shellFormLayout = qt.QFormLayout(shellCollapsibleButton)

        self.chkHollowShell = qt.QCheckBox(
            "Offset-Gefäßwand / Hohlkörper erzeugen (Offset.1/.2 → Trim.1..3 → Close.1)"
        )
        self.chkHollowShell.checked = True
        shellFormLayout.addRow(self.chkHollowShell)

        self.spinWallThicknessMm = ctk.ctkDoubleSpinBox()
        self.spinWallThicknessMm.minimum = 0.6
        self.spinWallThicknessMm.maximum = 10.0
        self.spinWallThicknessMm.singleStep = 0.1
        self.spinWallThicknessMm.decimals = 1
        self.spinWallThicknessMm.value = 1.9
        self.spinWallThicknessMm.suffix = " mm"
        self.spinWallThicknessMm.setToolTip(
            "Gefäßwandstärke der Aorta. Standard 1.9 mm entspricht Modell_Stratasys/Alphacam (ThickSurface.40: 1.0 + 0.9 mm)."
        )
        shellFormLayout.addRow("Wandstärke (Offset): ", self.spinWallThicknessMm)

        self.comboShellDirection = qt.QComboBox()
        self.comboShellDirection.addItem("Nach außen auftragen (wahres Innenlumen 100% erhalten)", "outward")
        self.comboShellDirection.addItem("Nach innen abtragen (Außenkontur erhalten)", "inward")
        shellFormLayout.addRow("Offset-Richtung: ", self.comboShellDirection)

        self.chkOpenCutEnds = qt.QCheckBox(
            "Schnittflächen an Plane.1 (oben) & Plane.2 (unten) als offene Gefäßlumina ausführen"
        )
        self.chkOpenCutEnds.checked = True
        shellFormLayout.addRow(self.chkOpenCutEnds)

        self.spinSmoothingIterations = ctk.ctkDoubleSpinBox()
        self.spinSmoothingIterations.minimum = 0
        self.spinSmoothingIterations.maximum = 100
        self.spinSmoothingIterations.singleStep = 5
        self.spinSmoothingIterations.decimals = 0
        self.spinSmoothingIterations.value = 40
        self.spinSmoothingIterations.suffix = " Iterationen (Taubin)"
        shellFormLayout.addRow("CAD-Oberflächenglättung: ", self.spinSmoothingIterations)

        self.spinDecimationPercent = ctk.ctkDoubleSpinBox()
        self.spinDecimationPercent.minimum = 0
        self.spinDecimationPercent.maximum = 85
        self.spinDecimationPercent.singleStep = 10
        self.spinDecimationPercent.decimals = 0
        self.spinDecimationPercent.value = 0
        self.spinDecimationPercent.suffix = " % Reduktion (0% = volles feines CAD-Mesh)"
        shellFormLayout.addRow("Mesh-Optimierung (Decimation): ", self.spinDecimationPercent)

        # --- 3b. Aortenklappe & Verkalkungen (Stratasys / PolyJet Multimaterial) ---
        valveCadCollapsibleButton = ctk.ctkCollapsibleButton()
        valveCadCollapsibleButton.text = "3b. Aortenklappe & Verkalkungen (Stratasys / PolyJet Multimaterial)"
        self.layout.addWidget(valveCadCollapsibleButton)
        valveCadFormLayout = qt.QFormLayout(valveCadCollapsibleButton)

        self.chkProcessValveLeaflets = qt.QCheckBox(
            "3 Aortenklappen-Segel (LCC, RCC, NCC) als wasserdichte CAD-Modelle aufbereiten"
        )
        self.chkProcessValveLeaflets.checked = True
        self.chkProcessValveLeaflets.setToolTip(
            "Erzeugt Taubin-geglättete, 100% wasserdichte CAD-Meshes (CAD_Aortenklappe_LCC/RCC/NCC) "
            "und stellt sie direkt in der Aortenwand im 3D-Viewer dar."
        )
        valveCadFormLayout.addRow(self.chkProcessValveLeaflets)

        self.spinValveSmoothingIterations = ctk.ctkDoubleSpinBox()
        self.spinValveSmoothingIterations.minimum = 0
        self.spinValveSmoothingIterations.maximum = 80
        self.spinValveSmoothingIterations.singleStep = 5
        self.spinValveSmoothingIterations.decimals = 0
        self.spinValveSmoothingIterations.value = 25
        self.spinValveSmoothingIterations.suffix = " Iterationen (Taubin)"
        valveCadFormLayout.addRow("Klappen-Glättung: ", self.spinValveSmoothingIterations)

        self.chkCombineValveMesh = qt.QCheckBox(
            "Zusätzlich kombiniertes Klappen-Mesh ('CAD_Aortenklappe_Gesamt') erzeugen"
        )
        self.chkCombineValveMesh.checked = True
        valveCadFormLayout.addRow(self.chkCombineValveMesh)

        self.spinAortaPreviewOpacity = ctk.ctkDoubleSpinBox()
        self.spinAortaPreviewOpacity.minimum = 0.20
        self.spinAortaPreviewOpacity.maximum = 1.00
        self.spinAortaPreviewOpacity.singleStep = 0.10
        self.spinAortaPreviewOpacity.decimals = 2
        self.spinAortaPreviewOpacity.value = 0.60
        self.spinAortaPreviewOpacity.setToolTip(
            "Deckkraft der Aortenwand im 3D-Viewer, wenn Klappenmodelle aktiv sind (0.60 = Klappen innen gut sichtbar)."
        )
        valveCadFormLayout.addRow("Aortenwand-Deckkraft (Vorschau): ", self.spinAortaPreviewOpacity)

        self.chkProcessCalcifications = qt.QCheckBox(
            "Verkalkungen per Disassemble in Aortenwurzel-Kalk (Body 2) & Rest-Kalk (Body 3) trennen"
        )
        self.chkProcessCalcifications.checked = True
        self.chkProcessCalcifications.setToolTip(
            "Analog zu Modell_Stratasys/Alphacam: Trennt Verkalkungen in Einzelinseln, filtert Rauschen "
            "und erzeugt separate wasserdichte Multimaterial-CAD-Modelle für Wurzel-Kalk und restlichen Kalk."
        )
        valveCadFormLayout.addRow(self.chkProcessCalcifications)

        self.spinCalcRootRadiusMm = ctk.ctkDoubleSpinBox()
        self.spinCalcRootRadiusMm.minimum = 8.0
        self.spinCalcRootRadiusMm.maximum = 40.0
        self.spinCalcRootRadiusMm.singleStep = 2.0
        self.spinCalcRootRadiusMm.decimals = 1
        self.spinCalcRootRadiusMm.value = 20.0
        self.spinCalcRootRadiusMm.suffix = " mm ab Klappenzentrum"
        valveCadFormLayout.addRow("Radius Aortenwurzel-Kalk: ", self.spinCalcRootRadiusMm)

        self.spinCalcMinVoxels = ctk.ctkDoubleSpinBox()
        self.spinCalcMinVoxels.minimum = 1
        self.spinCalcMinVoxels.maximum = 200
        self.spinCalcMinVoxels.singleStep = 5
        self.spinCalcMinVoxels.decimals = 0
        self.spinCalcMinVoxels.value = 15
        self.spinCalcMinVoxels.suffix = " Voxel (filtert Rauschen)"
        valveCadFormLayout.addRow("Min. Kalk-Inselgröße: ", self.spinCalcMinVoxels)

        # --- 4. Export-Einstellungen ---
        exportCollapsibleButton = ctk.ctkCollapsibleButton()
        exportCollapsibleButton.text = "4. STL / OBJ Export (Publish.1 / Split_4_1)"
        self.layout.addWidget(exportCollapsibleButton)
        exportFormLayout = qt.QFormLayout(exportCollapsibleButton)

        self.exportDirButton = ctk.ctkDirectoryButton()
        defaultExportDir = os.path.join(os.path.expanduser("~"), "Documents", "HeartCT_STL_Export")
        self.exportDirButton.directory = defaultExportDir
        exportFormLayout.addRow("Export-Ordner: ", self.exportDirButton)

        self.comboExportFormat = qt.QComboBox()
        self.comboExportFormat.addItem("STL (Binär – Standard für 3D-Druck & CAD)", "stl")
        self.comboExportFormat.addItem("OBJ (Wavefront)", "obj")
        self.comboExportFormat.addItem("Beide Formate (STL + OBJ)", "both")
        exportFormLayout.addRow("Export-Format: ", self.comboExportFormat)

        self.chkExportIndividualParts = qt.QCheckBox(
            "Zusätzlich Einzelteile (LV_Aorta, LCA, RCA, Verkalkungen) separat exportieren"
        )
        self.chkExportIndividualParts.checked = True
        exportFormLayout.addRow(self.chkExportIndividualParts)

        # --- Haupt-Aktionsbuttons ---
        self.cadProcessButton = qt.QPushButton(
            "⚡ 1. CAD- & Visual-Scripting-Workflow ausführen ('Split_4_1' erzeugen)"
        )
        self.cadProcessButton.setStyleSheet(
            "font-weight: bold; padding: 9px; background-color: #1f4e78; color: white;"
        )
        self.layout.addWidget(self.cadProcessButton)

        self.exportStlButton = qt.QPushButton("💾 2. Druckfertiges STL / OBJ jetzt exportieren")
        self.exportStlButton.setStyleSheet(
            "font-weight: bold; padding: 8px; background-color: #2b6a4c; color: white;"
        )
        self.layout.addWidget(self.exportStlButton)

        self.backToSegmenterButton = qt.QPushButton(
            "⬅️ Zurück zum KI-Segmentierungs-Modul (Heart CT AI Segmenter)"
        )
        self.layout.addWidget(self.backToSegmenterButton)

        # Status-Log
        self.statusLog = qt.QTextEdit()
        self.statusLog.setReadOnly(True)
        self.statusLog.setMaximumHeight(200)
        self.layout.addWidget(self.statusLog)

        # Signal-Verbindungen
        self.btnDisassembleNow.connect("clicked(bool)", self.onDisassembleOnlyClicked)
        self.btnAutoPlaceBothPlanes.connect("clicked(bool)", self.onAutoPlaceBothPlanesClicked)

        self.btnCreatePlane1.connect("clicked(bool)", lambda: self.onCreateOrShowPlane(1))
        self.btn3PtPlane1.connect("clicked(bool)", lambda: self.onPlacePlane3Points(1))
        self.btnFlipPlane1.connect("clicked(bool)", lambda: self.onFlipPlaneNormal(1))

        self.btnCreatePlane2.connect("clicked(bool)", lambda: self.onCreateOrShowPlane(2))
        self.btn3PtPlane2.connect("clicked(bool)", lambda: self.onPlacePlane3Points(2))
        self.btnFlipPlane2.connect("clicked(bool)", lambda: self.onFlipPlaneNormal(2))

        self.cadProcessButton.connect("clicked(bool)", self.onRunCadPostProcessing)
        self.exportStlButton.connect("clicked(bool)", self.onExportStlClicked)
        self.backToSegmenterButton.connect(
            "clicked(bool)", lambda: slicer.util.selectModule("HeartCTSegmenter")
        )

        self.layout.addStretch(1)

    def addLog(self, text):
        self.statusLog.append(text)
        slicer.app.processEvents()

    def onDisassembleOnlyClicked(self):
        segNode = self.inputSegmentationSelector.currentNode()
        if not segNode:
            slicer.util.errorDisplay("Bitte wählen Sie zuerst eine Eingabe-Segmentierung aus.")
            return
        refVol = self.referenceVolumeSelector.currentNode()
        with slicer.util.tryWithErrorDisplay("Fehler beim Koronar-Disassemble:", waitCursor=True):
            self.logic.disassembleCoronariesStandalone(segNode, refVol)

    def onAutoPlaceBothPlanesClicked(self):
        segNode = self.inputSegmentationSelector.currentNode()
        refVol = self.referenceVolumeSelector.currentNode()
        for idx in (1, 2):
            oldNode = slicer.mrmlScene.GetFirstNodeByName(f"CAD_Plane_{idx}")
            if oldNode:
                slicer.mrmlScene.RemoveNode(oldNode)
            pNode = self.logic.createOrFocusCutPlane(
                planeIndex=idx,
                segmentationNode=segNode,
                referenceVolumeNode=refVol,
                forceVisible=True,
            )
            if pNode:
                self.addLog(
                    f"📐 '{pNode.GetName()}' exakt wie in 'Versuch 2' positioniert "
                    f"(Pfeil zeigt auf die Seite, die weggeschnitten wird)."
                )

    def onCreateOrShowPlane(self, planeIndex):
        segNode = self.inputSegmentationSelector.currentNode()
        refVol = self.referenceVolumeSelector.currentNode()
        planeNode = self.logic.createOrFocusCutPlane(
            planeIndex=planeIndex,
            segmentationNode=segNode,
            referenceVolumeNode=refVol,
            forceVisible=True,
        )
        if planeNode:
            disp = planeNode.GetDisplayNode()
            if disp:
                disp.SetVisibility(True)
                disp.SetVisibility3D(True)
            self.addLog(
                f"👁️ Schnittebene '{planeNode.GetName()}' im 3D-Fenster eingeblendet "
                f"(Pfeil = Seite, die abgeschnitten wird)."
            )

    def onPlacePlane3Points(self, planeIndex):
        planeNode = self.logic.startPlane3PointPlacement(planeIndex=planeIndex)
        if planeNode:
            self.addLog(
                f"📍 3-Punkte-Modus für '{planeNode.GetName()}' aktiv: Klicken Sie 3 Punkte auf dem 3D-Modell an "
                f"(wie Plane3Points in 3DEXPERIENCE)."
            )

    def onFlipPlaneNormal(self, planeIndex):
        flipped = self.logic.flipCutPlaneNormal(planeIndex=planeIndex)
        if flipped:
            self.addLog(f"🔄 Schnittrichtung (Normale) von 'CAD_Plane_{planeIndex}' umgekehrt.")
        else:
            self.addLog(f"⚠️ 'CAD_Plane_{planeIndex}' existiert noch nicht – bitte zuerst anlegen.")

    def onRunCadPostProcessing(self):
        segNode = self.inputSegmentationSelector.currentNode()
        if not segNode:
            slicer.util.errorDisplay("Bitte wählen Sie zuerst eine Eingabe-Segmentierung aus.")
            return
        refVol = self.referenceVolumeSelector.currentNode()
        shellDir = self.comboShellDirection.currentData or "outward"
        corMode = self.comboCoronaryCadMode.currentData or "ostium_holes"

        self.statusLog.clear()
        self.cadProcessButton.setEnabled(False)
        try:
            with slicer.util.tryWithErrorDisplay("Fehler bei der CAD-Nachbearbeitung:", waitCursor=True):
                cadStats = self.logic.runCadPostProcessing(
                    segmentationNode=segNode,
                    referenceVolumeNode=refVol,
                    disassembleCoronaries=self.chkDisassembleCoronaries.isChecked(),
                    coronaryCadMode=corMode,
                    ostiumDiameterMm=self.spinOstiumDiameterMm.value,
                    autoPlaceVersuch2Planes=self.chkAutoPlaceVersuch2Planes.isChecked(),
                    applyCutPlanes=self.chkApplyCutPlanes.isChecked(),
                    hidePlanesAfterRun=self.chkHidePlanesAfterRun.isChecked(),
                    createHollowShell=self.chkHollowShell.isChecked(),
                    wallThicknessMm=self.spinWallThicknessMm.value,
                    shellDirection=shellDir,
                    openCutEnds=self.chkOpenCutEnds.isChecked(),
                    smoothingIterations=int(self.spinSmoothingIterations.value),
                    decimationPercent=float(self.spinDecimationPercent.value),
                    processValveLeaflets=self.chkProcessValveLeaflets.isChecked(),
                    valveSmoothingIterations=int(self.spinValveSmoothingIterations.value),
                    combineValveMesh=self.chkCombineValveMesh.isChecked(),
                    aortaPreviewOpacity=float(self.spinAortaPreviewOpacity.value),
                    processCalcifications=self.chkProcessCalcifications.isChecked(),
                    calcRootRadiusMm=float(self.spinCalcRootRadiusMm.value),
                    calcMinVoxels=int(self.spinCalcMinVoxels.value),
                )
                if cadStats:
                    self.addLog("\n--- CAD-Mesh & Visual-Scripting Ergebnis ---")
                    self.addLog(
                        f"• CAD-Modell: {cadStats.get('modelName', 'CAD_Herzmodell_Druckfertig')} (Publish.1 / Split_4_1)"
                    )
                    if cadStats.get("ostiumHolesCount", 0) > 0:
                        self.addLog(
                            f"• Ausgestanzte Koronar-Ostien (Split.3 / Split.4): {cadStats['ostiumHolesCount']} Öffnungen"
                        )
                    if cadStats.get("valveLeafletCount", 0) > 0:
                        self.addLog(
                            f"• Aufbereitete Aortenklappen-Segel: {cadStats['valveLeafletCount']} wasserdichte CAD-Meshes"
                        )
                    if cadStats.get("calcRootCount", 0) > 0 or cadStats.get("calcRestCount", 0) > 0:
                        self.addLog(
                            f"• Verkalkungen (Disassemble → CloseSurface): "
                            f"{cadStats.get('calcRootCount', 0)} in Aortenwurzel (Body 2), "
                            f"{cadStats.get('calcRestCount', 0)} restliche (Body 3)"
                        )
                    self.addLog(f"• Dreiecke (Faces): {cadStats.get('triangles', 0):,}")
                    self.addLog(f"• Punkte (Vertices): {cadStats.get('points', 0):,}")
                    self.addLog(
                        f"• Abmessungen (BBox): {cadStats.get('sizeMm', [0, 0, 0])[0]:.1f} × "
                        f"{cadStats.get('sizeMm', [0, 0, 0])[1]:.1f} × {cadStats.get('sizeMm', [0, 0, 0])[2]:.1f} mm"
                    )
                    self.addLog(
                        f"• Offene Randkanten: {cadStats.get('boundaryEdges', 0)} | "
                        f"Non-Manifold: {cadStats.get('nonManifoldEdges', 0)}"
                    )
                    self.addLog(f"• Status: {cadStats.get('statusText', 'Bereit')}")
        finally:
            self.cadProcessButton.setEnabled(True)

    def onExportStlClicked(self):
        segNode = self.inputSegmentationSelector.currentNode()
        if not segNode:
            slicer.util.errorDisplay("Keine Segmentierung für den Export ausgewählt.")
            return
        exportDir = self.exportDirButton.directory
        exportFmt = self.comboExportFormat.currentData or "stl"
        exportIndividual = self.chkExportIndividualParts.isChecked()

        self.exportStlButton.setEnabled(False)
        try:
            with slicer.util.tryWithErrorDisplay("Fehler beim STL/OBJ-Export:", waitCursor=True):
                exportedFiles = self.logic.exportCadMeshes(
                    segmentationNode=segNode,
                    exportDir=exportDir,
                    exportFormat=exportFmt,
                    exportIndividualParts=exportIndividual,
                    smoothingIterations=int(self.spinSmoothingIterations.value),
                    decimationPercent=float(self.spinDecimationPercent.value),
                )
                self.addLog(f"\n💾 Export abgeschlossen ({len(exportedFiles)} Dateien in '{exportDir}'):")
                for fpath in exportedFiles:
                    self.addLog(f"  ✔ {os.path.basename(fpath)}")
        finally:
            self.exportStlButton.setEnabled(True)


class HeartCADProcessorLogic(ScriptedLoadableModuleLogic):
    """Logik-Klasse für den reinen VTK-Oberflächen-CAD- & Visual-Scripting-Workflow ('Design Sequence.1')."""

    PLANE_AUTO_VERSION = "3"

    STRUCTURE_CONFIG = {
        "lv_aorta_construct": {
            "displayName": "LV_Aorta_Konstrukt",
            "color": (0.85, 0.18, 0.22),
        },
        "coronary_arteries": {
            "displayName": "Koronararterien",
            "color": (0.95, 0.65, 0.10),
        },
        "coronary_lca": {
            "displayName": "Koronararterie_1_LCA",
            "color": (1.00, 0.62, 0.08),  # Disassemble.1 (Input.4)
        },
        "coronary_rca": {
            "displayName": "Koronararterie_2_RCA",
            "color": (0.92, 0.40, 0.10),  # Disassemble.2 (Input.5)
        },
        "valve_lcc": {
            "displayName": "Aortenklappe_LCC",
            "color": (0.20, 0.82, 0.48),
        },
        "valve_rcc": {
            "displayName": "Aortenklappe_RCC",
            "color": (0.18, 0.62, 0.96),
        },
        "valve_ncc": {
            "displayName": "Aortenklappe_NCC",
            "color": (0.78, 0.36, 0.92),
        },
        "calcifications": {
            "displayName": "Verkalkungen_Aorta_LV",
            "color": (0.96, 0.96, 0.82),
        },
        "cad_combined": {
            "displayName": "CAD_Herzmodell_Gesamt",
            "color": (0.82, 0.22, 0.26),  # Publish.1 / Split_4_1
        },
    }

    def __init__(self):
        ScriptedLoadableModuleLogic.__init__(self)
        self.logCallback = None

    def log(self, message):
        logging.info(message)
        if self.logCallback:
            self.logCallback(message)

    def _resolveReferenceVolume(self, segmentationNode, referenceVolumeNode=None):
        """Ermittelt das zugehörige Referenz-CT-Volume einer Segmentierung."""
        if referenceVolumeNode is not None:
            return referenceVolumeNode
        if segmentationNode is not None:
            refVol = segmentationNode.GetNodeReference(
                slicer.vtkMRMLSegmentationNode.GetReferenceImageGeometryReferenceRole()
            )
            if refVol is not None:
                return refVol
        volNodes = slicer.util.getNodesByClass("vtkMRMLScalarVolumeNode")
        for v in volNodes:
            if not v.IsA("vtkMRMLLabelMapVolumeNode"):
                return v
        return volNodes[0] if volNodes else None

    def _ijkToRasCoords(self, kjiCoords, referenceVolumeNode):
        """Wandelt (N, 3) Voxel-Indizes (k, j, i) in physische 3D-Slicer RAS-Koordinaten (mm) um."""
        import numpy as np

        ijk = kjiCoords[:, ::-1].astype(np.float64)
        mat = vtk.vtkMatrix4x4()
        referenceVolumeNode.GetIJKToRASMatrix(mat)
        M = np.array([[mat.GetElement(r, c) for c in range(4)] for r in range(4)], dtype=np.float64)
        return ijk @ M[:3, :3].T + M[:3, 3]

    def _rasToIjkCoords(self, rasCoords, referenceVolumeNode):
        """Wandelt (N, 3) RAS-Koordinaten (mm) in gerundete Voxel-Indizes (k, j, i) um."""
        import numpy as np

        ras = np.atleast_2d(np.asarray(rasCoords, dtype=np.float64))
        mat = vtk.vtkMatrix4x4()
        referenceVolumeNode.GetRASToIJKMatrix(mat)
        M = np.array([[mat.GetElement(r, c) for c in range(4)] for r in range(4)], dtype=np.float64)
        ijk = np.rint(ras @ M[:3, :3].T + M[:3, 3]).astype(np.int64)
        return ijk[:, ::-1]

    def _getConstructArray(self, segmentationNode, refVol):
        """Liest das LV_Aorta_Konstrukt (bzw. Aorta + LV) als bereinigtes Binär-Array (größte Komponente) aus."""
        import SimpleITK as sitk
        import numpy as np

        segObj = segmentationNode.GetSegmentation()
        constructId = segObj.GetSegmentIdBySegmentName("LV_Aorta_Konstrukt")
        if constructId:
            rawArr = (
                slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, constructId, refVol) > 0
            ).astype(np.uint8)
        else:
            aoId = segObj.GetSegmentIdBySegmentName("Aorta_8cm") or segObj.GetSegmentIdBySegmentName("Aorta")
            lvId = segObj.GetSegmentIdBySegmentName("Linker_Ventrikel")
            if not aoId and not lvId:
                if segObj.GetNumberOfSegments() > 0:
                    firstId = segObj.GetNthSegmentID(0)
                    rawArr = (
                        slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, firstId, refVol) > 0
                    ).astype(np.uint8)
                else:
                    raise RuntimeError("Kein LV_Aorta_Konstrukt in der gewählten Segmentierung gefunden.")
            else:
                rawArr = np.zeros(slicer.util.arrayFromVolume(refVol).shape, dtype=np.uint8)
                if aoId:
                    rawArr |= (
                        slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, aoId, refVol) > 0
                    ).astype(np.uint8)
                if lvId:
                    rawArr |= (
                        slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, lvId, refVol) > 0
                    ).astype(np.uint8)
                if aoId and lvId and np.count_nonzero(rawArr) > 20:
                    mergedImg = sitk.GetImageFromArray(rawArr)
                    mergedImg.SetSpacing(refVol.GetSpacing())
                    closedImg = sitk.BinaryMorphologicalClosing(mergedImg, [3, 3, 3])
                    rawArr = sitk.GetArrayFromImage(closedImg)

        return rawArr

    def disassembleCoronariesStandalone(self, segmentationNode, referenceVolumeNode=None):
        """Führt das Auftrennen (Disassemble.1 / .2) der Koronararterien einzeln aus."""
        refVol = self._resolveReferenceVolume(segmentationNode, referenceVolumeNode)
        if not refVol:
            raise RuntimeError("Kein Referenz-CT-Volume gefunden.")
        constructArr = self._getConstructArray(segmentationNode, refVol)
        self._disassembleAndBridgeCoronariesInScene(
            segmentationNode=segmentationNode,
            referenceVolumeNode=refVol,
            constructArr=constructArr,
            disassemble=True,
            bridgeToAorta=False,
        )

    def _estimateVersuch2PlaneGeometry(self, planeIndex, constructArr, segmentationNode, refVol):
        """Berechnet die exakte Position und Normale von Plane.1 (oberes Aortenende -> Split.1)
        und Plane.2 (Taille unterhalb Sinus Valsalvae / am LVOT -> Split.2) wie in 'Versuch 2'.
        """
        import numpy as np

        kji = np.argwhere(constructArr > 0)
        if kji.shape[0] < 30:
            return [0.0, 0.0, 0.0], ([0.0, 0.0, 1.0] if planeIndex == 1 else [0.0, 0.0, -1.0])

        ras = self._ijkToRasCoords(kji, refVol)
        zTop = float(np.max(ras[:, 2]))
        zBot = float(np.min(ras[:, 2]))
        totalH = max(20.0, zTop - zBot)

        if planeIndex == 1:
            # Plane.1 (Split.1): Schneidet die obersten ca. 9–11 mm der Aorta ascendens sauber rechtwinklig ab,
            # sodass der gesamte obere Aortenumfang als glatter kreisrunder Ring geöffnet wird (wie in 'Versuch 2').
            cutOffsetTop = max(8.5, min(12.5, 0.105 * totalH))
            zPlane1 = zTop - cutOffsetTop

            slice1Mask = (ras[:, 2] >= zPlane1 - 3.5) & (ras[:, 2] <= zPlane1 + 3.5)
            sliceLowerMask = (ras[:, 2] >= zPlane1 - 16.0) & (ras[:, 2] <= zPlane1 - 6.0)
            if np.count_nonzero(slice1Mask) > 10:
                pUpper = np.median(ras[slice1Mask], axis=0)
            else:
                pUpper = np.median(ras[ras[:, 2] >= zTop - 15.0], axis=0)

            if np.count_nonzero(sliceLowerMask) > 10:
                pLower = np.median(ras[sliceLowerMask], axis=0)
                axisVec = pUpper - pLower
                normA = float(np.linalg.norm(axisVec))
                if normA > 1e-3:
                    axisVec = axisVec / normA
                    if axisVec[2] < 0:
                        axisVec = -axisVec
                    # Begrenze Neigung auf max. ~18 Grad zur Z-Achse für sauberen horizontalen Ring
                    normalVec = 0.65 * axisVec + 0.35 * np.array([0.0, 0.0, 1.0])
                    normalVec = normalVec / np.linalg.norm(normalVec)
                else:
                    normalVec = np.array([0.0, 0.0, 1.0], dtype=np.float64)
            else:
                normalVec = np.array([0.0, 0.0, 1.0], dtype=np.float64)

            originRas = [float(pUpper[0]), float(pUpper[1]), float(zPlane1)]
            normalRas = [float(normalVec[0]), float(normalVec[1]), float(normalVec[2])]
            return originRas, normalRas

        # Plane.2 (Split.2): Liegt exakt an der anatomischen Taille (Aortenklappenebene / LVOT)
        # unmittelbar unterhalb des Sinus Valsalvae (~14–16 mm unterhalb der Koronar-Ostien)
        # und trennt den gesamten darunterliegenden linken Ventrikel ab (Normale zeigt nach kaudal -Z).
        zCandidateOstium = None
        if segmentationNode is not None:
            segObj = segmentationNode.GetSegmentation()
            corId = (
                segObj.GetSegmentIdBySegmentName("Koronararterien")
                or segObj.GetSegmentIdBySegmentName("Koronararterie_1_LCA")
                or segObj.GetSegmentIdBySegmentName("Koronararterie_2_RCA")
            )
            if corId:
                corArr = slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, corId, refVol) > 0
                if np.count_nonzero(corArr) > 15:
                    corKji = np.argwhere(corArr)
                    corRas = self._ijkToRasCoords(corKji, refVol)
                    # Betrachte Koronarvoxel im mittleren/oberen Drittel nahe der Aortenwurzel
                    midBand = (corRas[:, 2] >= zBot + 0.35 * totalH) & (corRas[:, 2] <= zTop - 12.0)
                    if np.count_nonzero(midBand) > 10:
                        corMidRas = corRas[midBand]
                        aoMidMask = (ras[:, 2] >= zBot + 0.35 * totalH) & (ras[:, 2] <= zTop - 12.0)
                        aoMidRas = ras[aoMidMask]
                        if aoMidRas.shape[0] > 20:
                            # Subsample für schnelle Distanzberechnung
                            step = max(1, aoMidRas.shape[0] // 800)
                            aoSub = aoMidRas[::step]
                            dists = np.min(
                                np.linalg.norm(corMidRas[:, None, :] - aoSub[None, :, :], axis=2),
                                axis=1,
                            )
                            nearAo = corMidRas[dists <= 8.5]
                            if nearAo.shape[0] >= 5:
                                zOstiumLow = float(np.percentile(nearAo[:, 2], 25))
                                # In 'Versuch 2' liegt Plane.2 ca. 14.5 mm unterhalb des Koronar-Ostiums (direkt unter dem Sinus Valsalvae)
                                zCandidateOstium = zOstiumLow - 14.5

        # Zusätzlich geometrische Taillen-Suche (LVOT-Einschnürung zwischen Aortenwurzel und breitem LV-Bauch)
        zSearchMin = zBot + 0.34 * totalH
        zSearchMax = zBot + 0.58 * totalH
        zSteps = np.linspace(zSearchMin, zSearchMax, 25)
        sliceWidths = []
        for zVal in zSteps:
            m = (ras[:, 2] >= zVal - 2.0) & (ras[:, 2] <= zVal + 2.0)
            if np.count_nonzero(m) > 15:
                ptsXY = ras[m, :2]
                spanX = float(np.percentile(ptsXY[:, 0], 95) - np.percentile(ptsXY[:, 0], 5))
                spanY = float(np.percentile(ptsXY[:, 1], 95) - np.percentile(ptsXY[:, 1], 5))
                sliceWidths.append((zVal, spanX + spanY))

        if sliceWidths:
            zNeckGeom = min(sliceWidths, key=lambda item: item[1])[0]
        else:
            zNeckGeom = zBot + 0.42 * totalH

        if zCandidateOstium is not None:
            zLvot = float(np.clip(0.75 * zCandidateOstium + 0.25 * zNeckGeom, zBot + 0.33 * totalH, zBot + 0.58 * totalH))
        else:
            zLvot = float(np.clip(zNeckGeom, zBot + 0.35 * totalH, zBot + 0.55 * totalH))

        lvotMask = (ras[:, 2] >= zLvot - 3.5) & (ras[:, 2] <= zLvot + 3.5)
        upperRootMask = (ras[:, 2] >= zLvot + 10.0) & (ras[:, 2] <= zLvot + 22.0)
        if np.count_nonzero(lvotMask) > 10:
            pLvot = np.median(ras[lvotMask], axis=0)
        else:
            pLvot = np.median(ras, axis=0)

        if np.count_nonzero(upperRootMask) > 10:
            pRootUpper = np.median(ras[upperRootMask], axis=0)
            # Vektor von der Sinus-Valsalvae-Mitte nach unten durch den LVOT (zeigt in Richtung linker Ventrikel)
            downVec = pLvot - pRootUpper
            normD = float(np.linalg.norm(downVec))
            if normD > 1e-3:
                downVec = downVec / normD
                if downVec[2] > 0:
                    downVec = -downVec
                normalVec = 0.55 * downVec + 0.45 * np.array([0.0, 0.0, -1.0])
                normalVec = normalVec / np.linalg.norm(normalVec)
            else:
                normalVec = np.array([0.0, 0.0, -1.0], dtype=np.float64)
        else:
            normalVec = np.array([0.0, 0.0, -1.0], dtype=np.float64)

        originRas = [float(pLvot[0]), float(pLvot[1]), float(zLvot)]
        normalRas = [float(normalVec[0]), float(normalVec[1]), float(normalVec[2])]
        return originRas, normalRas

    def createOrFocusCutPlane(
        self,
        planeIndex=1,
        segmentationNode=None,
        referenceVolumeNode=None,
        forceVisible=False,
    ):
        """Erstellt oder aktualisiert die Schnittebene ('CAD_Plane_1' / 'CAD_Plane_2') wie in 'Versuch 2'."""
        planeName = f"CAD_Plane_{planeIndex}"
        planeNode = slicer.mrmlScene.GetFirstNodeByName(planeName)
        if planeNode and planeNode.GetAttribute("HeartCAD.AutoVersion") != self.PLANE_AUTO_VERSION:
            slicer.mrmlScene.RemoveNode(planeNode)
            planeNode = None

        isNew = False
        if not planeNode or not planeNode.IsA("vtkMRMLMarkupsPlaneNode"):
            planeNode = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLMarkupsPlaneNode", planeName)
            planeNode.CreateDefaultDisplayNodes()
            isNew = True

        planeNode.SetPlaneType(slicer.vtkMRMLMarkupsPlaneNode.PlaneTypePointNormal)
        planeNode.SetSizeMode(slicer.vtkMRMLMarkupsPlaneNode.SizeModeAbsolute)

        dispNode = planeNode.GetDisplayNode()
        if dispNode:
            if isNew or forceVisible:
                dispNode.SetVisibility(True)
                dispNode.SetVisibility3D(True)
                dispNode.SetVisibility2D(True)
            dispNode.SetHandlesInteractive(True)
            dispNode.SetOpacity(0.30)
            if planeIndex == 1:
                dispNode.SetSelectedColor(0.10, 0.85, 0.95)
                dispNode.SetColor(0.10, 0.85, 0.95)
            else:
                dispNode.SetSelectedColor(0.95, 0.30, 0.85)
                dispNode.SetColor(0.95, 0.30, 0.85)

        if isNew:
            planeNode.SetSize(130.0, 130.0)
            originRas = [0.0, 0.0, 0.0]
            normalRas = [0.0, 0.0, 1.0] if planeIndex == 1 else [0.0, 0.0, -1.0]

            refVol = self._resolveReferenceVolume(segmentationNode, referenceVolumeNode)
            if segmentationNode and refVol:
                try:
                    constructArr = self._getConstructArray(segmentationNode, refVol)
                    originRas, normalRas = self._estimateVersuch2PlaneGeometry(
                        planeIndex=planeIndex,
                        constructArr=constructArr,
                        segmentationNode=segmentationNode,
                        refVol=refVol,
                    )
                except Exception as e:
                    logging.debug(f"Hinweis bei Ebenen-Positionierung: {e}")

            planeNode.SetOriginWorld(originRas)
            planeNode.SetNormalWorld(normalRas)
            planeNode.SetAttribute("HeartCAD.AutoVersion", self.PLANE_AUTO_VERSION)

        return planeNode

    def startPlane3PointPlacement(self, planeIndex=1):
        """Aktiviert den interaktiven 3-Punkte-Platzierungsmodus für 'CAD_Plane_1' / 'CAD_Plane_2'."""
        planeName = f"CAD_Plane_{planeIndex}"
        planeNode = slicer.mrmlScene.GetFirstNodeByName(planeName)
        if not planeNode or not planeNode.IsA("vtkMRMLMarkupsPlaneNode"):
            planeNode = self.createOrFocusCutPlane(planeIndex=planeIndex, forceVisible=True)

        dispNode = planeNode.GetDisplayNode()
        if dispNode:
            dispNode.SetVisibility(True)
            dispNode.SetVisibility3D(True)

        planeNode.RemoveAllControlPoints()
        planeNode.SetPlaneType(slicer.vtkMRMLMarkupsPlaneNode.PlaneType3Points)
        planeNode.SetSizeMode(slicer.vtkMRMLMarkupsPlaneNode.SizeModeAbsolute)
        planeNode.SetSize(130.0, 130.0)
        planeNode.SetAttribute("HeartCAD.AutoVersion", self.PLANE_AUTO_VERSION)

        selectionNode = slicer.mrmlScene.GetNodeByID("vtkMRMLSelectionNodeSingleton")
        interactionNode = slicer.mrmlScene.GetNodeByID("vtkMRMLInteractionNodeSingleton")
        if selectionNode and interactionNode:
            selectionNode.SetReferenceActivePlaceNodeClassName("vtkMRMLMarkupsPlaneNode")
            selectionNode.SetActivePlaceNodeID(planeNode.GetID())
            interactionNode.SetPlaceModePersistence(0)
            interactionNode.SetCurrentInteractionMode(interactionNode.Place)

        return planeNode

    def flipCutPlaneNormal(self, planeIndex=1):
        """Kehrt den Normalenvektor (Schnittrichtung) von 'CAD_Plane_1' bzw. 'CAD_Plane_2' um."""
        planeName = f"CAD_Plane_{planeIndex}"
        planeNode = slicer.mrmlScene.GetFirstNodeByName(planeName)
        if not planeNode or not planeNode.IsA("vtkMRMLMarkupsPlaneNode"):
            return False
        normalRas = [0.0, 0.0, 1.0]
        planeNode.GetNormalWorld(normalRas)
        planeNode.SetNormalWorld([-normalRas[0], -normalRas[1], -normalRas[2]])
        return True

    def _getActiveCutPlanesData(self):
        """Liest die Schnittebenen ('CAD_Plane_1', 'CAD_Plane_2') in RAS-Koordinaten aus."""
        import numpy as np

        activePlanes = []
        for idx in (1, 2):
            planeName = f"CAD_Plane_{idx}"
            planeNode = slicer.mrmlScene.GetFirstNodeByName(planeName)
            if not planeNode or not planeNode.IsA("vtkMRMLMarkupsPlaneNode"):
                continue

            origin = [0.0, 0.0, 0.0]
            normal = [0.0, 0.0, 1.0]
            planeNode.GetOriginWorld(origin)
            planeNode.GetNormalWorld(normal)

            nVec = np.array(normal, dtype=np.float64)
            nNorm = float(np.linalg.norm(nVec))
            if nNorm < 1e-6:
                continue
            nVec = nVec / nNorm

            helper = np.array([1.0, 0.0, 0.0]) if abs(nVec[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
            axX = np.cross(nVec, helper)
            axX = axX / np.linalg.norm(axX)
            axY = np.cross(nVec, axX)

            sizeMm = planeNode.GetSize()
            halfW = max(65.0, 0.5 * float(sizeMm[0]) if sizeMm[0] > 0 else 80.0)
            halfH = max(65.0, 0.5 * float(sizeMm[1]) if sizeMm[1] > 0 else 80.0)

            activePlanes.append({
                "index": idx,
                "name": planeName,
                "origin": np.array(origin, dtype=np.float64),
                "normal": nVec,
                "axisX": axX,
                "axisY": axY,
                "halfWidth": halfW,
                "halfHeight": halfH,
            })
        return activePlanes

    def _updateOrAddSegmentFromArray(self, arr, structureKey, segmentationNode, referenceVolumeNode):
        """Schreibt ein 3D-NumPy-Binärarray als benanntes, farbiges Segment in die SegmentationNode."""
        import numpy as np

        cfg = self.STRUCTURE_CONFIG.get(
            structureKey,
            {"displayName": structureKey, "color": (0.2, 0.7, 0.9)},
        )
        displayName = cfg["displayName"]
        color = cfg["color"]

        segObj = segmentationNode.GetSegmentation()
        segId = segObj.GetSegmentIdBySegmentName(displayName)
        if not segId:
            segId = segObj.AddEmptySegment(displayName, displayName, color)
        else:
            seg = segObj.GetSegment(segId)
            if seg:
                seg.SetColor(*color)

        slicer.util.updateSegmentBinaryLabelmapFromArray(
            (arr > 0).astype(np.uint8),
            segmentationNode,
            segId,
            referenceVolumeNode,
        )
        return segId

    def _disassembleAndBridgeCoronariesInScene(
        self,
        segmentationNode,
        referenceVolumeNode,
        constructArr,
        disassemble=True,
        bridgeToAorta=False,
    ):
        """Trennt die Koronararterien analog zu 'Disassemble.1 / .2' in 3DEXPERIENCE ('Versuch2 A.1')
        in ihre anatomischen Hauptbäume (LCA = links, RCA = rechts) anhand ihrer Ostium-Abgänge an der Aortenwurzel.
        """
        import SimpleITK as sitk
        import numpy as np

        segObj = segmentationNode.GetSegmentation()
        corId = segObj.GetSegmentIdBySegmentName("Koronararterien")
        emptyArr = np.zeros_like(constructArr, dtype=np.uint8)
        if not corId:
            lcaId = segObj.GetSegmentIdBySegmentName("Koronararterie_1_LCA")
            rcaId = segObj.GetSegmentIdBySegmentName("Koronararterie_2_RCA")
            if lcaId or rcaId:
                lcaArr = (
                    slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, lcaId, referenceVolumeNode) > 0
                ).astype(np.uint8) if lcaId else emptyArr.copy()
                rcaArr = (
                    slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, rcaId, referenceVolumeNode) > 0
                ).astype(np.uint8) if rcaId else emptyArr.copy()
                return ((lcaArr > 0) | (rcaArr > 0)).astype(np.uint8), lcaArr, rcaArr
            return emptyArr, emptyArr, emptyArr

        corArr = (
            slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, corId, referenceVolumeNode) > 0
        ).astype(np.uint8)
        if np.count_nonzero(corArr) < 10:
            return emptyArr, emptyArr, emptyArr

        spacing = referenceVolumeNode.GetSpacing()
        corImg = sitk.GetImageFromArray(corArr)
        corImg.SetSpacing(spacing)

        hasConstruct = np.count_nonzero(constructArr) > 20
        if hasConstruct:
            constImg = sitk.GetImageFromArray((constructArr > 0).astype(np.uint8))
            constImg.SetSpacing(spacing)
            distToConstructMap = sitk.SignedMaurerDistanceMap(
                constImg,
                insideIsPositive=False,
                squaredDistance=False,
                useImageSpacing=True,
            )
            distToConstructArr = sitk.GetArrayFromImage(distToConstructMap)
            constructKji = np.argwhere(constructArr > 0)
            constructRas = self._ijkToRasCoords(constructKji, referenceVolumeNode)
            aoMedianX = float(np.median(constructRas[:, 0]))
        else:
            distToConstructArr = np.zeros_like(corArr, dtype=np.float32)
            constructRas = None
            aoMedianX = 0.0

        cc = sitk.ConnectedComponent(corImg)
        ccArr = sitk.GetArrayFromImage(cc)
        labels, counts = np.unique(ccArr[ccArr > 0], return_counts=True)

        keptComponents = []
        for lbl, count in zip(labels, counts):
            if count < 12:
                continue
            compKji = np.argwhere(ccArr == lbl)
            compDists = distToConstructArr[compKji[:, 0], compKji[:, 1], compKji[:, 2]]
            minIdx = int(np.argmin(compDists))
            minDistMm = float(compDists[minIdx])
            if hasConstruct and minDistMm > 24.0 and count < 250:
                continue
            compRas = self._ijkToRasCoords(compKji, referenceVolumeNode)
            meanRas = np.mean(compRas, axis=0)
            ostiumRas = compRas[minIdx]
            keptComponents.append({
                "label": int(lbl),
                "count": int(count),
                "minDistMm": minDistMm,
                "kji": compKji,
                "ras": compRas,
                "meanRas": meanRas,
                "ostiumRas": ostiumRas,
            })

        if not keptComponents:
            return corArr, emptyArr, emptyArr

        keptComponents.sort(key=lambda c: c["count"], reverse=True)

        lcaArr = np.zeros_like(corArr, dtype=np.uint8)
        rcaArr = np.zeros_like(corArr, dtype=np.uint8)

        if len(keptComponents) == 1:
            comp = keptComponents[0]
            if comp["ostiumRas"][0] <= aoMedianX:
                lcaArr[ccArr == comp["label"]] = 1
            else:
                rcaArr[ccArr == comp["label"]] = 1
        else:
            # Wähle die beiden Hauptbäume so, dass ihre Ostien auf gegenüberliegenden Seiten der Aortenwurzel liegen (>= 14 mm Abstand)
            firstSeed = keptComponents[0]
            secondSeed = keptComponents[1]
            for cand in keptComponents[1:]:
                if np.linalg.norm(cand["ostiumRas"] - firstSeed["ostiumRas"]) >= 14.0:
                    secondSeed = cand
                    break

            if firstSeed["ostiumRas"][0] <= secondSeed["ostiumRas"][0]:
                lcaSeed, rcaSeed = firstSeed, secondSeed
            else:
                lcaSeed, rcaSeed = secondSeed, firstSeed

            lcaArr[ccArr == lcaSeed["label"]] = 1
            rcaArr[ccArr == rcaSeed["label"]] = 1

            for extraComp in keptComponents:
                if extraComp["label"] in (lcaSeed["label"], rcaSeed["label"]):
                    continue
                if extraComp["count"] >= 25 and extraComp["minDistMm"] <= 18.0:
                    dLca = np.linalg.norm(extraComp["ostiumRas"] - lcaSeed["ostiumRas"])
                    dRca = np.linalg.norm(extraComp["ostiumRas"] - rcaSeed["ostiumRas"])
                    if dLca <= dRca:
                        lcaArr[ccArr == extraComp["label"]] = 1
                    else:
                        rcaArr[ccArr == extraComp["label"]] = 1

        if bridgeToAorta and hasConstruct:
            for branchArr in (lcaArr, rcaArr):
                if np.count_nonzero(branchArr) == 0:
                    continue
                bKji = np.argwhere(branchArr > 0)
                bDists = distToConstructArr[bKji[:, 0], bKji[:, 1], bKji[:, 2]]
                minIdx = int(np.argmin(bDists))
                minDist = float(bDists[minIdx])
                if 0.0 <= minDist <= 8.0:
                    bRas = self._ijkToRasCoords(bKji, referenceVolumeNode)
                    pOstiumRas = bRas[minIdx]
                    distsToAo = np.linalg.norm(constructRas - pOstiumRas, axis=1)
                    pAortaRas = constructRas[int(np.argmin(distsToAo))]
                    nSteps = max(6, int(np.ceil(minDist / 0.4)) + 4)
                    for t in np.linspace(-0.15, 1.25, nSteps):
                        ptRas = (1.0 - t) * pOstiumRas + t * pAortaRas
                        ptKji = self._rasToIjkCoords(ptRas, referenceVolumeNode)[0]
                        rVox = [max(1, int(round(2.2 / s))) for s in spacing[::-1]]
                        k0, k1 = max(0, ptKji[0] - rVox[0]), min(branchArr.shape[0], ptKji[0] + rVox[0] + 1)
                        j0, j1 = max(0, ptKji[1] - rVox[1]), min(branchArr.shape[1], ptKji[1] + rVox[1] + 1)
                        i0, i1 = max(0, ptKji[2] - rVox[2]), min(branchArr.shape[2], ptKji[2] + rVox[2] + 1)
                        branchArr[k0:k1, j0:j1, i0:i1] = 1

        cleanCombinedCor = ((lcaArr > 0) | (rcaArr > 0)).astype(np.uint8)

        if disassemble:
            if np.count_nonzero(lcaArr) > 0:
                self._updateOrAddSegmentFromArray(lcaArr, "coronary_lca", segmentationNode, referenceVolumeNode)
            if np.count_nonzero(rcaArr) > 0:
                self._updateOrAddSegmentFromArray(rcaArr, "coronary_rca", segmentationNode, referenceVolumeNode)
            self.log(
                f"✔ Koronararterien getrennt (Disassemble): "
                f"Koronararterie_1_LCA ({np.count_nonzero(lcaArr)} Voxel) & "
                f"Koronararterie_2_RCA ({np.count_nonzero(rcaArr)} Voxel)."
            )

        self._updateOrAddSegmentFromArray(cleanCombinedCor, "coronary_arteries", segmentationNode, referenceVolumeNode)
        return cleanCombinedCor, lcaArr, rcaArr

    def _extractSmoothClosedBaseSurface(self, maskArr, refVol, smoothingIterations=40):
        """Erzeugt aus einer 3D-Binärmaske das geglättete, geschlossene Basis-Oberflächenmesh
        ('Input.1' / 'Automatic Surface.1' in 3DEXPERIENCE) mit Padding am Volumenrand.
        """
        import numpy as np

        padded = np.pad((maskArr > 0).astype(np.uint8), pad_width=4, mode="constant", constant_values=0)

        vtkImg = vtk.vtkImageData()
        # In VTK ist die Reihenfolge (I, J, K) = (shape[2], shape[1], shape[0])
        vtkImg.SetDimensions(padded.shape[2], padded.shape[1], padded.shape[0])
        vtkImg.SetSpacing(1.0, 1.0, 1.0)
        vtkImg.SetOrigin(-4.0, -4.0, -4.0)

        from vtk.util import numpy_support
        flatArr = np.ascontiguousarray(padded, dtype=np.uint8).ravel()
        vtkArr = numpy_support.numpy_to_vtk(flatArr, deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
        vtkImg.GetPointData().SetScalars(vtkArr)

        if hasattr(vtk, "vtkFlyingEdges3D"):
            mc = vtk.vtkFlyingEdges3D()
        else:
            mc = vtk.vtkMarchingCubes()
        mc.SetInputData(vtkImg)
        mc.SetValue(0, 0.5)
        mc.Update()

        ijkToRasMat = vtk.vtkMatrix4x4()
        refVol.GetIJKToRASMatrix(ijkToRasMat)
        tf = vtk.vtkTransform()
        tf.SetMatrix(ijkToRasMat)

        tfFilter = vtk.vtkTransformPolyDataFilter()
        tfFilter.SetInputConnection(mc.GetOutputPort())
        tfFilter.SetTransform(tf)
        tfFilter.Update()
        polyData = tfFilter.GetOutput()

        if polyData is None or polyData.GetNumberOfPoints() < 20:
            return None

        # Falls die Matrix eine negative Determinante hat, kehre die Dreiecksorientierung um
        if ijkToRasMat.Determinant() < 0:
            rev = vtk.vtkReverseSense()
            rev.SetInputData(polyData)
            rev.ReverseCellsOn()
            rev.ReverseNormalsOff()
            rev.Update()
            polyData = rev.GetOutput()

        tri = vtk.vtkTriangleFilter()
        tri.SetInputData(polyData)
        tri.Update()

        clean = vtk.vtkCleanPolyData()
        clean.SetInputConnection(tri.GetOutputPort())
        clean.Update()
        polyData = clean.GetOutput()

        if smoothingIterations and int(smoothingIterations) > 0:
            smoother = vtk.vtkWindowedSincPolyDataFilter()
            smoother.SetInputData(polyData)
            smoother.SetNumberOfIterations(int(smoothingIterations))
            smoother.BoundarySmoothingOff()
            smoother.FeatureEdgeSmoothingOff()
            smoother.SetFeatureAngle(120.0)
            smoother.SetPassBand(0.06)
            smoother.NonManifoldSmoothingOn()
            smoother.NormalizeCoordinatesOn()
            smoother.Update()
            polyData = smoother.GetOutput()

        return polyData

    def _clipSurfaceOpenWithPlanes(self, polyData, activePlanes):
        """Schneidet eine Oberfläche exakt entlang der aktiven Schnittebenen ('Split.1' & 'Split.2') ab,
        OHNE die Gefäßöffnung mit einem Deckel zu verschließen (nutzt vtkClipPolyData statt vtkClipClosedSurface).
        """
        if not activePlanes or polyData is None or polyData.GetNumberOfPoints() == 0:
            return polyData

        currentPoly = polyData

        for pl in activePlanes:
            vtkPl = vtk.vtkPlane()
            vtkPl.SetOrigin(*pl["origin"].tolist())
            # vtkClipPolyData behält mit InsideOutOff die Seite, auf der die implizite Funktion >= 0 ist.
            # Da pl["normal"] in Richtung des wegzuschneidenden Teils zeigt, setzen wir die vtkPlane-Normale auf -pl["normal"]:
            vtkPl.SetNormal(*(-pl["normal"]).tolist())

            clipper = vtk.vtkClipPolyData()
            clipper.SetInputData(currentPoly)
            clipper.SetClipFunction(vtkPl)
            clipper.SetValue(0.0)
            clipper.InsideOutOff()
            clipper.Update()

            clipped = clipper.GetOutput()
            if clipped and clipped.GetNumberOfPoints() > 50:
                currentPoly = clipped

        # Extrahiere die Hauptkomponente (Aorta + Sinus Valsalvae zwischen Plane.1 und Plane.2)
        conn = vtk.vtkPolyDataConnectivityFilter()
        conn.SetInputData(currentPoly)
        conn.SetExtractionModeToLargestRegion()
        conn.Update()

        clean = vtk.vtkCleanPolyData()
        clean.SetInputConnection(conn.GetOutputPort())
        clean.Update()
        return clean.GetOutput()

    def _punchOstiumHolesInSurface(
        self,
        openAortaPolyData,
        lcaArr,
        rcaArr,
        referenceVolumeNode,
        manualDiameterMm=0.0,
    ):
        """Bildet den exakten Visual-Scripting-Teilbaum aus 'Design Sequence.1' (Versuch 2) auf dem Oberflächenmesh nach:
        Input.4 (LCA) & Input.5 (RCA) -> Intersect.1/.2 -> Barycenter.1/.2 -> Line.2/.3 -> Extrude.1/.2 -> Split.3/.4.
        Schneidet zwei kreisrunde Ostium-Öffnungen exakt durch die Sinus-Valsalvae-Wand.
        """
        import numpy as np
        from vtk.util import numpy_support

        ostiumInfos = []
        if openAortaPolyData is None or openAortaPolyData.GetNumberOfPoints() < 50:
            return openAortaPolyData, ostiumInfos

        # Verfeinere das Dreiecksnetz um 1 Subdivisions-Stufe (~0.4 mm Kantenlänge),
        # damit die ausgestanzten Ostium-Kreise ('Split.3' & 'Split.4') perfekt rund werden
        subdiv = vtk.vtkLinearSubdivisionFilter()
        subdiv.SetInputData(openAortaPolyData)
        subdiv.SetNumberOfSubdivisions(1)
        subdiv.Update()
        workPoly = subdiv.GetOutput()

        normFilter = vtk.vtkPolyDataNormals()
        normFilter.SetInputData(workPoly)
        normFilter.ConsistencyOn()
        normFilter.SplittingOff()
        normFilter.ComputePointNormalsOn()
        normFilter.Update()
        workPoly = normFilter.GetOutput()

        surfPts = numpy_support.vtk_to_numpy(workPoly.GetPoints().GetData()).astype(np.float64)
        surfNormals = numpy_support.vtk_to_numpy(workPoly.GetPointData().GetNormals()).astype(np.float64)

        # Stelle sicher, dass surfNormals nach außen zeigen
        centerXY = np.median(surfPts, axis=0)
        radialVec = surfPts - centerXY
        radialVec[:, 2] = 0.0
        if np.mean(np.sum(radialVec * surfNormals, axis=1)) < 0.0:
            surfNormals = -surfNormals

        zMinSurf = float(np.min(surfPts[:, 2]))
        zMaxSurf = float(np.max(surfPts[:, 2]))

        for branchName, branchArr in (("LCA (Split.3)", lcaArr), ("RCA (Split.4)", rcaArr)):
            if branchArr is None or np.count_nonzero(branchArr) < 8:
                continue

            bKji = np.argwhere(branchArr > 0)
            bRas = self._ijkToRasCoords(bKji, referenceVolumeNode)

            # Betrachte nur Koronar-Voxel im Höhenbereich der Aortenwurzel (oberhalb von Plane.2 + 3 mm)
            inHeightBand = (bRas[:, 2] >= zMinSurf + 3.0) & (bRas[:, 2] <= zMaxSurf - 4.0)
            if np.count_nonzero(inHeightBand) >= 5:
                bRas = bRas[inHeightBand]

            # Berechne Abstand jedes Koronar-Punkts zur Aortenoberfläche ('Split.2')
            step = max(1, surfPts.shape[0] // 2500)
            surfSub = surfPts[::step]
            distMat = np.linalg.norm(bRas[:, None, :] - surfSub[None, :, :], axis=2)
            minDistsToSurf = np.min(distMat, axis=1)
            minDist = float(np.min(minDistsToSurf))
            if minDist > 15.0:
                continue

            # 1) Intersect.1 / Intersect.2: Proximale Kontaktzone des Koronarastes an der Aortenwand
            intersectMask = minDistsToSurf <= (minDist + 3.5)
            if np.count_nonzero(intersectMask) < 3:
                intersectMask = minDistsToSurf <= (minDist + 6.0)
            intersectRas = bRas[intersectMask]

            # 2) Barycenter.1 / Barycenter.2: Schwerpunkt der Schnittkontur, projiziert auf die Aortenoberfläche
            barycenterRaw = np.mean(intersectRas, axis=0)
            distsToAllSurf = np.linalg.norm(surfPts - barycenterRaw, axis=1)
            closestSurfIdx = int(np.argmin(distsToAllSurf))
            barycenterRas = surfPts[closestSurfIdx].copy()

            # Sicherheitsabstand zu den oberen/unteren Schnittebenen (mindestens 4.5 mm vom Rand entfernt)
            if barycenterRas[2] < zMinSurf + 4.0 or barycenterRas[2] > zMaxSurf - 4.0:
                midMask = (surfPts[:, 2] >= zMinSurf + 5.0) & (surfPts[:, 2] <= zMaxSurf - 5.0)
                if np.any(midMask):
                    validIndices = np.where(midMask)[0]
                    bestLocal = validIndices[int(np.argmin(np.linalg.norm(surfPts[midMask] - barycenterRaw, axis=1)))]
                    closestSurfIdx = int(bestLocal)
                    barycenterRas = surfPts[closestSurfIdx].copy()

            # 3) Line.2 / Line.3: Extrusionsachse senkrecht durch die Aortenwand am Barycenter
            localMask = np.linalg.norm(surfPts - barycenterRas, axis=1) <= 4.5
            if np.any(localMask):
                lineDir = np.mean(surfNormals[localMask], axis=0)
            else:
                lineDir = surfNormals[closestSurfIdx].copy()
            lineNorm = float(np.linalg.norm(lineDir))
            lineDir = lineDir / lineNorm if lineNorm > 1e-6 else np.array([1.0, 0.0, 0.0])

            # Bestimme Ostium-Radius (Standard ~2.2 mm -> Ø 4.4 mm wie in 'Versuch 2')
            if manualDiameterMm and float(manualDiameterMm) > 0.4:
                radiusMm = 0.5 * float(manualDiameterMm)
            else:
                relIntersect = intersectRas - barycenterRaw
                projAlong = np.outer(relIntersect @ lineDir, lineDir)
                perpDists = np.linalg.norm(relIntersect - projAlong, axis=1)
                estRad = float(np.percentile(perpDists, 80)) if perpDists.size > 0 else 2.2
                radiusMm = float(np.clip(estRad, 1.9, 2.7))

            # 4) Extrude.1/.2 -> Split.3/.4: Berechne vorzeichenbehaftete Zylinder-Distanz s(p) = r_perp - R
            #    nur auf der vorderen Wandseite (|t| <= 8 mm und Normale in gleicher Halbsphäre),
            #    damit niemals die gegenüberliegende Aortenwand durchstoßen wird!
            relPts = surfPts - barycenterRas
            tAlong = relPts @ lineDir
            perpVecs = relPts - np.outer(tAlong, lineDir)
            rPerp = np.linalg.norm(perpVecs, axis=1)
            sameWallSide = (np.abs(tAlong) <= 8.5) & ((surfNormals @ lineDir) > -0.15)

            scalars = np.where(sameWallSide, rPerp - radiusMm, 50.0).astype(np.float64)
            vtkScalars = numpy_support.numpy_to_vtk(scalars, deep=True, array_type=vtk.VTK_DOUBLE)
            vtkScalars.SetName("OstiumClipScalars")
            workPoly.GetPointData().SetScalars(vtkScalars)

            clipper = vtk.vtkClipPolyData()
            clipper.SetInputData(workPoly)
            clipper.GenerateClipScalarsOff()
            clipper.SetValue(0.0)
            clipper.InsideOutOff()
            clipper.Update()

            if clipper.GetOutput() and clipper.GetOutput().GetNumberOfPoints() > 100:
                workPoly = clipper.GetOutput()
                # Aktualisiere Punkte und Normalen für den zweiten Koronarast
                normFilter2 = vtk.vtkPolyDataNormals()
                normFilter2.SetInputData(workPoly)
                normFilter2.ConsistencyOn()
                normFilter2.SplittingOff()
                normFilter2.ComputePointNormalsOn()
                normFilter2.Update()
                workPoly = normFilter2.GetOutput()
                surfPts = numpy_support.vtk_to_numpy(workPoly.GetPoints().GetData()).astype(np.float64)
                surfNormals = numpy_support.vtk_to_numpy(workPoly.GetPointData().GetNormals()).astype(np.float64)
                centerXY = np.median(surfPts, axis=0)
                radialVec = surfPts - centerXY
                radialVec[:, 2] = 0.0
                if np.mean(np.sum(radialVec * surfNormals, axis=1)) < 0.0:
                    surfNormals = -surfNormals

                ostiumInfos.append({
                    "branch": branchName,
                    "barycenterRas": barycenterRas.tolist(),
                    "lineDirRas": lineDir.tolist(),
                    "radiusMm": radiusMm,
                })
                self.log(
                    f"  ✔ {branchName}: Barycenter=({barycenterRas[0]:.1f}, {barycenterRas[1]:.1f}, {barycenterRas[2]:.1f}) mm, "
                    f"Ostium-Ø={2.0 * radiusMm:.1f} mm ausgestanzt."
                )

        workPoly.GetPointData().SetScalars(None)
        return workPoly, ostiumInfos

    def _thickenOpenSurfaceToClosedSolid(
        self,
        openPolyData,
        wallThicknessMm=1.8,
        shellDirection="outward",
        activePlanes=None,
    ):
        """Wandelt eine offene Oberfläche ('Split.4', mit Öffnungen an Plane.1, Plane.2 sowie den
        beiden Koronar-Ostien Split.3 & Split.4) durch exakten Normalen-Offset und Randkanten-Vernähung
        ('Offset.1/.2 -> Trim.1..3 -> Close.1') in einen 100% wasserdichten, fehlerfreien CAD-Volumenkörper um.
        """
        import numpy as np
        from vtk.util import numpy_support

        tri = vtk.vtkTriangleFilter()
        tri.SetInputData(openPolyData)
        tri.Update()

        clean = vtk.vtkCleanPolyData()
        clean.SetInputConnection(tri.GetOutputPort())
        clean.SetTolerance(1e-5)
        clean.Update()
        surf = clean.GetOutput()

        # Glätte auch die neu geschnittenen Ostium-Randkurven leicht (BoundarySmoothingOn),
        # damit die kreisrunden Löcher frei von Treppenstufen sind
        edgeSmoother = vtk.vtkWindowedSincPolyDataFilter()
        edgeSmoother.SetInputData(surf)
        edgeSmoother.SetNumberOfIterations(12)
        edgeSmoother.BoundarySmoothingOn()
        edgeSmoother.FeatureEdgeSmoothingOff()
        edgeSmoother.SetPassBand(0.12)
        edgeSmoother.NonManifoldSmoothingOn()
        edgeSmoother.NormalizeCoordinatesOn()
        edgeSmoother.Update()
        surf = edgeSmoother.GetOutput()

        normFilter = vtk.vtkPolyDataNormals()
        normFilter.SetInputData(surf)
        normFilter.ConsistencyOn()
        normFilter.SplittingOff()
        normFilter.AutoOrientNormalsOff()
        normFilter.ComputePointNormalsOn()
        normFilter.Update()
        surf = normFilter.GetOutput()

        pts = numpy_support.vtk_to_numpy(surf.GetPoints().GetData()).astype(np.float64).copy()
        normals = numpy_support.vtk_to_numpy(surf.GetPointData().GetNormals()).astype(np.float64).copy()

        polysVtk = surf.GetPolys()
        connArr = numpy_support.vtk_to_numpy(polysVtk.GetData())
        tris = connArr.reshape(-1, 4)[:, 1:4].astype(np.int64).copy()

        # Prüfe, ob die Normalen radial nach außen zeigen; falls nicht, kehre Normalen und Dreieckssinn um
        center = np.median(pts, axis=0)
        radial = pts - center
        radial[:, 2] = 0.0
        if np.mean(np.sum(radial * normals, axis=1)) < 0.0:
            normals = -normals
            tris = tris[:, [0, 2, 1]]

        # Glätte das Normalenfeld über 4 Nachbarschafts-Iterationen, damit es in engen Buchten
        # des Sinus Valsalvae beim Offset um wallThicknessMm zu keinen Selbstüberschneidungen kommt
        nPts = pts.shape[0]
        for _ in range(4):
            accum = normals.copy()
            for c0, c1 in ((0, 1), (1, 2), (2, 0)):
                u = tris[:, c0]
                v = tris[:, c1]
                np.add.at(accum, u, normals[v])
                np.add.at(accum, v, normals[u])
            normsLen = np.linalg.norm(accum, axis=1, keepdims=True)
            normals = accum / np.maximum(normsLen, 1e-6)

        # Projektion auf Schnittebenen Plane.1 & Plane.2:
        # Punkte direkt auf einer Schnittebene werden exakt in der Ebene gehalten, sodass die
        # Stirnflächen an Plane.1 und Plane.2 spiegelglatte, 100% planare Ringe bilden
        if activePlanes:
            for pl in activePlanes:
                rel = pts - pl["origin"]
                distPl = rel @ pl["normal"]
                onPlaneMask = np.abs(distPl) <= 0.75
                if np.any(onPlaneMask):
                    # Snappe Randpunkte exakt auf die Ebene (korrigiert minimalen Drift durch Randglättung)
                    pts[onPlaneMask] -= np.outer(distPl[onPlaneMask], pl["normal"])
                    nOnPl = normals[onPlaneMask]
                    nProj = nOnPl - np.outer(nOnPl @ pl["normal"], pl["normal"])
                    nProjLen = np.linalg.norm(nProj, axis=1, keepdims=True)
                    valid = nProjLen[:, 0] > 1e-4
                    normals[onPlaneMask] = np.where(
                        valid[:, None],
                        nProj / np.maximum(nProjLen, 1e-6),
                        nOnPl,
                    )

        tMm = float(wallThicknessMm)
        if shellDirection == "inward":
            ptsIn = pts - tMm * normals
            ptsOut = pts.copy()
        else:
            ptsIn = pts.copy()
            ptsOut = pts + tMm * normals

        allPts = np.vstack([ptsIn, ptsOut])

        # Äußere Dreiecke (originaler Umlaufsinn -> Normale nach außen)
        outerTris = tris + nPts
        # Innere Dreiecke (umgekehrter Umlaufsinn -> Normale zeigt in das Gefäßlumen)
        innerTris = tris[:, [0, 2, 1]]

        # Bestimme alle offenen Randkanten (Boundary Half-Edges) der Oberfläche:
        # Jede gerichtete Kante (u -> v), deren Gegenkante (v -> u) nicht existiert, liegt auf einem offenen Rand
        # (Plane.1 oben, Plane.2 unten, LCA-Ostium Split.3, RCA-Ostium Split.4).
        from collections import Counter
        halfEdges = []
        for a, b, c in tris:
            halfEdges.append((int(a), int(b)))
            halfEdges.append((int(b), int(c)))
            halfEdges.append((int(c), int(a)))
        edgeCounts = Counter(halfEdges)

        rimTrisList = []
        for (u, v), cnt in edgeCounts.items():
            oppCnt = edgeCounts.get((v, u), 0)
            if cnt > oppCnt:
                for _ in range(cnt - oppCnt):
                    rimTrisList.append([u, v, nPts + v])
                    rimTrisList.append([u, nPts + v, nPts + u])

        if rimTrisList:
            rimTris = np.array(rimTrisList, dtype=np.int64)
            allTris = np.vstack([outerTris, innerTris, rimTris])
        else:
            allTris = np.vstack([outerTris, innerTris])

        # Baue das geschlossene VTK-PolyData-Mesh ('Split_4_1' / 'Close.1')
        outPoly = vtk.vtkPolyData()
        vtkPts = vtk.vtkPoints()
        vtkPts.SetData(numpy_support.numpy_to_vtk(allPts, deep=True, array_type=vtk.VTK_DOUBLE))
        outPoly.SetPoints(vtkPts)

        nCells = allTris.shape[0]
        cellConn = np.empty((nCells, 4), dtype=np.int64)
        cellConn[:, 0] = 3
        cellConn[:, 1:4] = allTris
        vtkCells = vtk.vtkCellArray()
        vtkCells.SetCells(
            nCells,
            numpy_support.numpy_to_vtkIdTypeArray(cellConn.ravel(), deep=True),
        )
        outPoly.SetPolys(vtkCells)

        # Berechne glatte Shading-Normalen mit scharfen Kanten (FeatureAngle=55°) an den Schnittebenen & Ostium-Rändern
        finalNormals = vtk.vtkPolyDataNormals()
        finalNormals.SetInputData(outPoly)
        finalNormals.ConsistencyOn()
        finalNormals.AutoOrientNormalsOff()
        finalNormals.SplittingOn()
        finalNormals.SetFeatureAngle(55.0)
        finalNormals.ComputePointNormalsOn()
        finalNormals.Update()

        return finalNormals.GetOutput()

    def _inspectMeshQuality(self, polyData):
        """Prüft das fertige 3D-Mesh auf Wasserdichtigkeit (Manifold), Randkanten und Bounding-Box."""
        featEdges = vtk.vtkFeatureEdges()
        featEdges.SetInputData(polyData)
        featEdges.BoundaryEdgesOn()
        featEdges.FeatureEdgesOff()
        featEdges.ManifoldEdgesOff()
        featEdges.NonManifoldEdgesOff()
        featEdges.Update()
        boundaryEdges = featEdges.GetOutput().GetNumberOfLines()

        nonManifoldFilter = vtk.vtkFeatureEdges()
        nonManifoldFilter.SetInputData(polyData)
        nonManifoldFilter.BoundaryEdgesOff()
        nonManifoldFilter.FeatureEdgesOff()
        nonManifoldFilter.ManifoldEdgesOff()
        nonManifoldFilter.NonManifoldEdgesOn()
        nonManifoldFilter.Update()
        nonManifoldEdges = nonManifoldFilter.GetOutput().GetNumberOfLines()

        bounds = [0.0] * 6
        polyData.GetBounds(bounds)
        sizeMm = [
            max(0.0, bounds[1] - bounds[0]),
            max(0.0, bounds[3] - bounds[2]),
            max(0.0, bounds[5] - bounds[4]),
        ]

        if boundaryEdges == 0 and nonManifoldEdges == 0:
            statusText = "✅ Wasserdicht (100% Manifold, 0 offene Kanten) & sofort 3D-Druck-bereit"
        elif nonManifoldEdges == 0:
            statusText = f"✅ Sauberes Mesh ({boundaryEdges} Randkanten)"
        else:
            statusText = f"ℹ️ Mesh erzeugt ({nonManifoldEdges} Non-Manifold-Kanten)"

        return {
            "triangles": int(polyData.GetNumberOfPolys()),
            "points": int(polyData.GetNumberOfPoints()),
            "boundaryEdges": int(boundaryEdges),
            "nonManifoldEdges": int(nonManifoldEdges),
            "sizeMm": sizeMm,
            "statusText": statusText,
        }

    def _upsertModelNode(self, modelName, polyData, color=(0.84, 0.22, 0.25), opacity=1.0):
        """Erstellt oder aktualisiert einen vtkMRMLModelNode in der 3D-Szene."""
        modelNode = slicer.mrmlScene.GetFirstNodeByName(modelName)
        if not modelNode or not modelNode.IsA("vtkMRMLModelNode"):
            modelNode = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLModelNode", modelName)
            modelNode.CreateDefaultDisplayNodes()

        modelNode.SetAndObservePolyData(polyData)
        modelDisp = modelNode.GetDisplayNode()
        if modelDisp:
            modelDisp.SetColor(*color)
            modelDisp.SetOpacity(opacity)
            modelDisp.SetAmbient(0.18)
            modelDisp.SetDiffuse(0.75)
            modelDisp.SetSpecular(0.30)
            modelDisp.SetPower(30)
            modelDisp.SetBackfaceCulling(False)
            modelDisp.SetVisibility(True)
            modelDisp.SetVisibility3D(True)
        return modelNode

    def _buildWatertightLeafletCadModels(
        self,
        segmentationNode,
        refVol,
        valveSmoothingIterations=25,
        combineValveMesh=True,
        decimationPercent=0.0,
    ):
        """Erzeugt aus den 3 Aortenklappen-Segeln (LCC, RCC, NCC) formtreue, Taubin-geglättete,
        100% wasserdichte CAD-Modelle (analog 'Wandstärke_der_Klappen' in Modell_Stratasys/Alphacam)."""
        import numpy as np

        segObj = segmentationNode.GetSegmentation()
        leafletDefs = [
            ("Aortenklappe_LCC", "CAD_Aortenklappe_LCC", (0.98, 0.78, 0.16)),
            ("Aortenklappe_RCC", "CAD_Aortenklappe_RCC", (0.20, 0.72, 0.96)),
            ("Aortenklappe_NCC", "CAD_Aortenklappe_NCC", (0.34, 0.85, 0.45)),
        ]
        builtInfos = []
        appendAll = vtk.vtkAppendPolyData()
        allCenterPts = []

        for segName, cadModelName, color in leafletDefs:
            segId = segObj.GetSegmentIdBySegmentName(segName)
            if not segId:
                continue
            arr = (slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, segId, refVol) > 0).astype(np.uint8)
            if int(arr.sum()) < 15:
                continue

            poly = self._extractSmoothClosedBaseSurface(
                maskArr=arr,
                refVol=refVol,
                smoothingIterations=max(5, int(valveSmoothingIterations)),
            )
            if poly is None or poly.GetNumberOfPoints() < 15:
                continue

            if decimationPercent and float(decimationPercent) > 1.0:
                decimator = vtk.vtkDecimatePro()
                decimator.SetInputData(poly)
                decimator.SetTargetReduction(min(0.75, float(decimationPercent) / 100.0))
                decimator.PreserveTopologyOn()
                decimator.BoundaryVertexDeletionOff()
                decimator.Update()
                poly = decimator.GetOutput()

            self._upsertModelNode(cadModelName, poly, color=color, opacity=1.0)
            qStats = self._inspectMeshQuality(poly)
            builtInfos.append({"name": cadModelName, "stats": qStats})
            appendAll.AddInputData(poly)

            bounds = poly.GetBounds()
            allCenterPts.append([
                0.5 * (bounds[0] + bounds[1]),
                0.5 * (bounds[2] + bounds[3]),
                0.5 * (bounds[4] + bounds[5]),
            ])
            self.log(f"  ✔ {cadModelName}: {qStats['statusText']}")

        if combineValveMesh and len(builtInfos) > 0:
            appendAll.Update()
            cleaner = vtk.vtkCleanPolyData()
            cleaner.SetInputConnection(appendAll.GetOutputPort())
            cleaner.Update()
            combinedPoly = cleaner.GetOutput()
            self._upsertModelNode(
                "CAD_Aortenklappe_Gesamt",
                combinedPoly,
                color=(0.96, 0.76, 0.22),
                opacity=1.0,
            )
            # Blende das kombinierte Mesh standardmäßig aus, damit die 3 farbcodierten Einzelsegel sichtbar bleiben
            combNode = slicer.mrmlScene.GetFirstNodeByName("CAD_Aortenklappe_Gesamt")
            if combNode and combNode.GetDisplayNode():
                combNode.GetDisplayNode().SetVisibility3D(False)

        valveCenterRas = np.mean(np.array(allCenterPts, dtype=np.float64), axis=0) if allCenterPts else None
        return builtInfos, valveCenterRas

    def _buildCalcificationCadModels(
        self,
        segmentationNode,
        refVol,
        valveCenterRas=None,
        rootRadiusMm=20.0,
        minVoxels=15,
        smoothingIterations=20,
    ):
        """Trennt Verkalkungen per Disassemble (Connected Components) in Einzelinseln, filtert Rauschen
        und erzeugt zwei wasserdichte Multimaterial-CAD-Modelle analog zu Modell_Stratasys/Alphacam:
        - CAD_Verkalkungen_Aortenwurzel (Body 2: Verkalkungen_Bereich_Aortenwurzel)
        - CAD_Verkalkungen_Rest (Body 3: restliche_Verkalkungen)
        """
        import SimpleITK as sitk
        import numpy as np

        segObj = segmentationNode.GetSegmentation()
        calcId = segObj.GetSegmentIdBySegmentName("Verkalkungen_Aorta_LV")
        if not calcId:
            return 0, 0

        calcArr = (slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, calcId, refVol) > 0).astype(np.uint8)
        if int(calcArr.sum()) < max(1, int(minVoxels)):
            return 0, 0

        # Falls kein Klappenzentrum vorliegt, prüfe 'Aortenklappe_Referenzpunkte' (Zentrum_Arantius)
        if valveCenterRas is None:
            lmNode = slicer.mrmlScene.GetFirstNodeByName("Aortenklappe_Referenzpunkte")
            if lmNode and lmNode.IsA("vtkMRMLMarkupsFiducialNode") and lmNode.GetNumberOfControlPoints() > 0:
                ras = [0.0, 0.0, 0.0]
                lmNode.GetNthControlPointPositionWorld(0, ras)
                valveCenterRas = np.array(ras, dtype=np.float64)

        calcImg = sitk.GetImageFromArray(calcArr)
        ccImg = sitk.ConnectedComponent(calcImg)
        ccArr = sitk.GetArrayFromImage(ccImg)
        labels, counts = np.unique(ccArr[ccArr > 0], return_counts=True)

        rootAppend = vtk.vtkAppendPolyData()
        restAppend = vtk.vtkAppendPolyData()
        rootCount = 0
        restCount = 0

        for lbl, cnt in zip(labels, counts):
            if int(cnt) < max(1, int(minVoxels)):
                continue
            compMask = (ccArr == lbl).astype(np.uint8)
            compPoly = self._extractSmoothClosedBaseSurface(
                maskArr=compMask,
                refVol=refVol,
                smoothingIterations=max(10, int(smoothingIterations)),
            )
            if compPoly is None or compPoly.GetNumberOfPoints() < 12:
                continue

            isRoot = True
            if valveCenterRas is not None:
                b = compPoly.GetBounds()
                cRas = np.array([0.5 * (b[0] + b[1]), 0.5 * (b[2] + b[3]), 0.5 * (b[4] + b[5])], dtype=np.float64)
                distMm = float(np.linalg.norm(cRas - valveCenterRas))
                isRoot = distMm <= float(rootRadiusMm)

            if isRoot:
                rootAppend.AddInputData(compPoly)
                rootCount += 1
            else:
                restAppend.AddInputData(compPoly)
                restCount += 1

        if rootCount > 0:
            rootAppend.Update()
            cleanerRoot = vtk.vtkCleanPolyData()
            cleanerRoot.SetInputConnection(rootAppend.GetOutputPort())
            cleanerRoot.Update()
            self._upsertModelNode(
                "CAD_Verkalkungen_Aortenwurzel",
                cleanerRoot.GetOutput(),
                color=(0.98, 0.96, 0.86),
                opacity=1.0,
            )
            self.log(f"  ✔ CAD_Verkalkungen_Aortenwurzel (Body 2): {rootCount} geschlossene Kalk-Volumina")

        if restCount > 0:
            restAppend.Update()
            cleanerRest = vtk.vtkCleanPolyData()
            cleanerRest.SetInputConnection(restAppend.GetOutputPort())
            cleanerRest.Update()
            self._upsertModelNode(
                "CAD_Verkalkungen_Rest",
                cleanerRest.GetOutput(),
                color=(0.76, 0.76, 0.78),
                opacity=0.95,
            )
            self.log(f"  ✔ CAD_Verkalkungen_Rest (Body 3): {restCount} geschlossene Kalk-Volumina")

        return rootCount, restCount

    def runCadPostProcessing(
        self,
        segmentationNode,
        referenceVolumeNode=None,
        disassembleCoronaries=True,
        coronaryCadMode="ostium_holes",
        ostiumDiameterMm=0.0,
        autoPlaceVersuch2Planes=True,
        applyCutPlanes=True,
        hidePlanesAfterRun=True,
        createHollowShell=True,
        wallThicknessMm=1.9,
        shellDirection="outward",
        openCutEnds=True,
        smoothingIterations=40,
        decimationPercent=0.0,
        processValveLeaflets=True,
        valveSmoothingIterations=25,
        combineValveMesh=True,
        aortaPreviewOpacity=0.60,
        processCalcifications=True,
        calcRootRadiusMm=20.0,
        calcMinVoxels=15,
    ):
        """Führt den gesamten CAD- & Visual-Scripting-Workflow ('Design Sequence.1' aus 'Versuch 2')
        als hochpräzise VTK-Oberflächen-Pipeline aus:
        1. Disassemble.1/.2 -> Trennung der Koronararterien in LCA (Input.4) & RCA (Input.5)
        2. Input.1 -> Erzeugung der geglätteten Basis-Oberfläche ('Automatic Surface.1')
        3. Fill.1/.2 -> Split.1 (Aorta oben) & Split.2 (LVOT unten, trennt linken Ventrikel ab) als offene Oberflächenschnitte
        4. Intersect.1/.2 -> Barycenter.1/.2 -> Line.2/.3 -> Extrude.1/.2 -> Split.3 & Split.4 (kreisrunde Ostium-Löcher)
        5. Offset.1/.2 -> Trim.1..3 -> Close.1 -> Publish.1 ('Split_4_1'): Verdickung zur 100% wasserdichten Hohlwand
        """
        import numpy as np

        refVol = self._resolveReferenceVolume(segmentationNode, referenceVolumeNode)
        if not refVol:
            raise RuntimeError("Kein Referenz-CT-Volume in der Szene gefunden.")

        constructArr = self._getConstructArray(segmentationNode, refVol)

        # 1) Koronararterien in LCA (Disassemble.1) & RCA (Disassemble.2) auftrennen
        bridgeToAo = coronaryCadMode == "boolean_union"
        self.log("🔧 Schritt 1 (Disassemble.1/.2): Trenne Koronararterien in LCA (Input.4) & RCA (Input.5)...")
        corArr, lcaArr, rcaArr = self._disassembleAndBridgeCoronariesInScene(
            segmentationNode=segmentationNode,
            referenceVolumeNode=refVol,
            constructArr=constructArr,
            disassemble=disassembleCoronaries,
            bridgeToAorta=bridgeToAo,
        )

        # 2) Schnittebenen Plane.1 & Plane.2 prüfen bzw. automatisch wie in 'Versuch 2' positionieren
        if applyCutPlanes and autoPlaceVersuch2Planes:
            for pIdx in (1, 2):
                self.createOrFocusCutPlane(
                    planeIndex=pIdx,
                    segmentationNode=segmentationNode,
                    referenceVolumeNode=refVol,
                    forceVisible=False,
                )

        activePlanes = self._getActiveCutPlanesData() if applyCutPlanes else []
        if activePlanes:
            planeNames = ", ".join(p["name"] for p in activePlanes)
            self.log(f"✂️ Schritt 2 (Plane.1 & Plane.2 → Split.1 & Split.2): Schneide Oberfläche an {planeNames}...")

        # 3) Basis-Oberfläche ('Input.1' / 'Automatic Surface.1') erzeugen
        baseMaskArr = ((constructArr > 0) | (corArr > 0)).astype(np.uint8) if coronaryCadMode == "boolean_union" else constructArr
        self.log("✨ Erzeuge geglättete Basis-Oberfläche (Automatic Surface.1 / Input.1)...")
        baseSurface = self._extractSmoothClosedBaseSurface(
            maskArr=baseMaskArr,
            refVol=refVol,
            smoothingIterations=smoothingIterations,
        )
        if baseSurface is None:
            raise RuntimeError("Basis-Oberfläche konnte nicht aus dem Segment erzeugt werden.")

        # 4) Offener Ebenenschnitt an Plane.1 & Plane.2 (Split.1 & Split.2)
        if activePlanes and (createHollowShell and openCutEnds):
            clippedSurface = self._clipSurfaceOpenWithPlanes(baseSurface, activePlanes)
        elif activePlanes:
            clippedSurface = self._clipSurfaceOpenWithPlanes(baseSurface, activePlanes)
        else:
            clippedSurface = baseSurface

        # 5) Ostium-Lochstanzung (Intersect.1/.2 -> Barycenter.1/.2 -> Line.2/.3 -> Extrude.1/.2 -> Split.3/.4)
        ostiumInfos = []
        if coronaryCadMode == "ostium_holes":
            self.log(
                "🕳️ Schritt 3 (Intersect → Barycenter → Extrude → Split.3/.4): "
                "Stanze kreisrunde Koronar-Ostien durch die Sinus-Valsalvae-Wand..."
            )
            clippedSurface, ostiumInfos = self._punchOstiumHolesInSurface(
                openAortaPolyData=clippedSurface,
                lcaArr=lcaArr,
                rcaArr=rcaArr,
                referenceVolumeNode=refVol,
                manualDiameterMm=ostiumDiameterMm,
            )

        # 6) Offset-Gefäßwand & Wasserdichtes Schließen (Offset.1/.2 -> Trim.1..3 -> Close.1 -> Publish.1 / Split_4_1)
        if createHollowShell:
            self.log(
                f"🧱 Schritt 4 (Offset.1/.2 → Trim.1..3 → Close.1): Erzeuge {wallThicknessMm:.1f} mm "
                f"Gefäßwand ({'nach außen' if shellDirection == 'outward' else 'nach innen'}) mit offenen Gefäßenden..."
            )
            cadPolyData = self._thickenOpenSurfaceToClosedSolid(
                openPolyData=clippedSurface,
                wallThicknessMm=wallThicknessMm,
                shellDirection=shellDirection,
                activePlanes=activePlanes,
            )
        else:
            # Falls massiver Körper gewünscht, schließe die offenen Schnittflächen planar
            capFilter = vtk.vtkFillHolesFilter()
            capFilter.SetInputData(clippedSurface)
            capFilter.SetHoleSize(1000.0)
            capFilter.Update()
            normF = vtk.vtkPolyDataNormals()
            normF.SetInputConnection(capFilter.GetOutputPort())
            normF.ConsistencyOn()
            normF.AutoOrientNormalsOn()
            normF.Update()
            cadPolyData = normF.GetOutput()

        if decimationPercent and float(decimationPercent) > 1.0:
            targetReduction = min(0.80, max(0.0, float(decimationPercent) / 100.0))
            decimator = vtk.vtkDecimatePro()
            decimator.SetInputData(cadPolyData)
            decimator.SetTargetReduction(targetReduction)
            decimator.PreserveTopologyOn()
            decimator.BoundaryVertexDeletionOff()
            decimator.Update()
            cadPolyData = decimator.GetOutput()

        # 7) Optionale Aufbereitung der 3 Aortenklappen-Segel (LCC, RCC, NCC) & Verkalkungen (Stratasys PolyJet)
        valveLeafletInfos = []
        valveCenterRas = None
        if processValveLeaflets:
            self.log("瓣 Schritt 5 (Stratasys Klappen-CAD): Bereite 3 Aortenklappen-Segel als wasserdichte CAD-Meshes auf...")
            valveLeafletInfos, valveCenterRas = self._buildWatertightLeafletCadModels(
                segmentationNode=segmentationNode,
                refVol=refVol,
                valveSmoothingIterations=valveSmoothingIterations,
                combineValveMesh=combineValveMesh,
                decimationPercent=decimationPercent,
            )

        calcRootCount, calcRestCount = 0, 0
        if processCalcifications:
            self.log("🦴 Schritt 6 (Body 2 & Body 3 – Disassemble → CloseSurface): Trenne Verkalkungen (Aortenwurzel vs. Rest)...")
            calcRootCount, calcRestCount = self._buildCalcificationCadModels(
                segmentationNode=segmentationNode,
                refVol=refVol,
                valveCenterRas=valveCenterRas,
                rootRadiusMm=calcRootRadiusMm,
                minVoxels=calcMinVoxels,
                smoothingIterations=max(15, int(smoothingIterations // 2)),
            )

        # Erstelle / aktualisiere den dedizierten ModelNode ('CAD_Herzmodell_Druckfertig') in der 3D-Szene
        modelName = "CAD_Herzmodell_Druckfertig"
        wallOpacity = float(aortaPreviewOpacity) if (len(valveLeafletInfos) > 0 or calcRootCount > 0) else 1.0
        self._upsertModelNode(modelName, cadPolyData, color=(0.84, 0.22, 0.25), opacity=wallOpacity)

        # WICHTIG: Blende alle Roh-Segmente im 3D-Viewer aus, damit es KEIN Z-Fighting (schwarze Flecken)
        # durch überlappende Voxel-Segmente gibt und das offene Aortenlumen + die 2 Ostium-Löcher frei sichtbar sind!
        segDisp = segmentationNode.GetDisplayNode()
        if segDisp:
            segDisp.SetVisibility3D(False)

        # Optional Schnittebenen-Rahmen im 3D-Fenster ausblenden, damit das fertige Modell frei sichtbar ist
        if hidePlanesAfterRun:
            for pIdx in (1, 2):
                pNode = slicer.mrmlScene.GetFirstNodeByName(f"CAD_Plane_{pIdx}")
                if pNode and pNode.GetDisplayNode():
                    pNode.GetDisplayNode().SetVisibility3D(False)

        # Zentriere die 3D-Kamera auf das fertige CAD-Modell
        try:
            layoutManager = slicer.app.layoutManager()
            if layoutManager and layoutManager.threeDWidgetCount > 0:
                threeDView = layoutManager.threeDWidget(0).threeDView()
                threeDView.resetFocalPoint()
        except Exception:
            pass

        stats = self._inspectMeshQuality(cadPolyData)
        stats["modelName"] = modelName
        stats["ostiumHolesCount"] = len(ostiumInfos)
        stats["ostiumInfos"] = ostiumInfos
        stats["valveLeafletCount"] = len(valveLeafletInfos)
        stats["calcRootCount"] = calcRootCount
        stats["calcRestCount"] = calcRestCount
        self.log(f"✔ CAD-Modell '{modelName}' (Publish.1 / Split_4_1) erstellt: {stats['statusText']}")
        return stats

    def _writePolyDataToFile(self, polyDataRas, filePath):
        """Schreibt ein VTK-PolyData-Mesh im Standard-LPS-Koordinatensystem (mm) als Binär-STL oder OBJ."""
        os.makedirs(os.path.dirname(filePath), exist_ok=True)

        rasToLps = vtk.vtkTransform()
        rasToLps.Scale(-1.0, -1.0, 1.0)
        tfFilter = vtk.vtkTransformPolyDataFilter()
        tfFilter.SetInputData(polyDataRas)
        tfFilter.SetTransform(rasToLps)
        tfFilter.Update()
        lpsPolyData = tfFilter.GetOutput()

        ext = os.path.splitext(filePath)[1].lower()
        if ext == ".stl":
            writer = vtk.vtkSTLWriter()
            writer.SetInputData(lpsPolyData)
            writer.SetFileName(filePath)
            writer.SetFileTypeToBinary()
            writer.Write()
        elif ext == ".obj":
            writer = vtk.vtkOBJWriter()
            writer.SetInputData(lpsPolyData)
            writer.SetFileName(filePath)
            writer.Write()

    def exportCadMeshes(
        self,
        segmentationNode,
        exportDir,
        exportFormat="stl",
        exportIndividualParts=True,
        smoothingIterations=40,
        decimationPercent=0.0,
    ):
        """Exportiert das fertig aufbereitete CAD-Herzmodell ('Split_4_1') sowie optional alle Einzelkomponenten."""
        if not exportDir:
            exportDir = os.path.join(os.path.expanduser("~"), "Documents", "HeartCT_STL_Export")
        os.makedirs(exportDir, exist_ok=True)

        formats = ["stl", "obj"] if exportFormat == "both" else [exportFormat]
        exportedFiles = []

        modelNode = slicer.mrmlScene.GetFirstNodeByName("CAD_Herzmodell_Druckfertig")
        if not modelNode or not modelNode.GetPolyData() or modelNode.GetPolyData().GetNumberOfPoints() == 0:
            self.log("ℹ️ CAD-Modell wird vor dem Export automatisch generiert...")
            self.runCadPostProcessing(
                segmentationNode=segmentationNode,
                smoothingIterations=smoothingIterations,
                decimationPercent=decimationPercent,
            )
            modelNode = slicer.mrmlScene.GetFirstNodeByName("CAD_Herzmodell_Druckfertig")

        if modelNode and modelNode.GetPolyData() and modelNode.GetPolyData().GetNumberOfPoints() > 0:
            for fmt in formats:
                outPath = os.path.join(exportDir, f"CAD_Herzmodell_Druckfertig.{fmt}")
                self._writePolyDataToFile(modelNode.GetPolyData(), outPath)
                exportedFiles.append(outPath)

        # Exportiere auch alle erzeugten Stratasys-Multimaterial-CAD-Modelle (Klappensegel & getrennte Verkalkungen)
        cadSubModels = [
            "CAD_Aortenklappe_LCC",
            "CAD_Aortenklappe_RCC",
            "CAD_Aortenklappe_NCC",
            "CAD_Aortenklappe_Gesamt",
            "CAD_Verkalkungen_Aortenwurzel",
            "CAD_Verkalkungen_Rest",
        ]
        for cadSubName in cadSubModels:
            subNode = slicer.mrmlScene.GetFirstNodeByName(cadSubName)
            if subNode and subNode.IsA("vtkMRMLModelNode") and subNode.GetPolyData() and subNode.GetPolyData().GetNumberOfPoints() > 10:
                for fmt in formats:
                    subPath = os.path.join(exportDir, f"{cadSubName}.{fmt}")
                    self._writePolyDataToFile(subNode.GetPolyData(), subPath)
                    exportedFiles.append(subPath)

        if exportIndividualParts and segmentationNode:
            refVol = self._resolveReferenceVolume(segmentationNode)
            segObj = segmentationNode.GetSegmentation()
            partNames = [
                "LV_Aorta_Konstrukt",
                "Aorta_8cm",
                "Linker_Ventrikel",
                "Aortenklappe_LCC",
                "Aortenklappe_RCC",
                "Aortenklappe_NCC",
                "Koronararterie_1_LCA",
                "Koronararterie_2_RCA",
                "Koronararterien",
                "Verkalkungen_Aorta_LV",
            ]
            for pName in partNames:
                sId = segObj.GetSegmentIdBySegmentName(pName)
                if not sId or not refVol:
                    continue
                arr = (slicer.util.arrayFromSegmentBinaryLabelmap(segmentationNode, sId, refVol) > 0).astype(np.uint8)
                if arr.sum() < 20:
                    continue
                partPoly = self._extractSmoothClosedBaseSurface(
                    maskArr=arr,
                    refVol=refVol,
                    smoothingIterations=max(20, int(smoothingIterations)),
                )
                if partPoly and partPoly.GetNumberOfPoints() > 20:
                    for fmt in formats:
                        pPath = os.path.join(exportDir, f"{pName}.{fmt}")
                        self._writePolyDataToFile(partPoly, pPath)
                        exportedFiles.append(pPath)

        return exportedFiles


class HeartCADProcessorTest(ScriptedLoadableModuleTest):
    def setUp(self):
        slicer.mrmlScene.Clear()

    def runTest(self):
        self.setUp()
        self.test_HeartCADProcessorLoaded()

    def test_HeartCADProcessorLoaded(self):
        self.delayDisplay("Prüfe HeartCADProcessor-Initialisierung...")
        logic = HeartCADProcessorLogic()
        self.assertIsNotNone(logic)
        self.delayDisplay("Test erfolgreich!")
