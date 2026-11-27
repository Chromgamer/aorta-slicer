$ErrorActionPreference = "Continue"

$app = [Runtime.InteropServices.Marshal]::GetActiveObject("CATIA.Application")
$targetPart = $null
for ($i = 1; $i -le $app.Editors.Count; $i++) {
    $ed = $app.Editors.Item($i)
    try {
        $ao = $ed.ActiveObject
        if ($ao.Name -match "Stratasys|Alphacam") {
            $targetPart = $ao
            Write-Output "=== Gefunden in Editor $($i): '$($ao.Name)' ==="
            break
        }
    } catch {}
}

if (-not $targetPart) {
    Write-Output "Modell_Stratasys/Alphacam nicht gefunden!"
    exit 1
}

function Dump-OGS($ogs, $indent = "  ", $depth = 0) {
    if ($depth -gt 8) { return }
    Write-Output "$indent OGS: '$($ogs.Name)'"
    try {
        $hs = $ogs.HybridShapes
        for ($i = 1; $i -le $hs.Count; $i++) {
            $s = $hs.Item($i)
            Write-Output "$indent   HybridShape $($i): '$($s.Name)'"
        }
    } catch {}
    try {
        $sks = $ogs.HybridSketches
        for ($i = 1; $i -le $sks.Count; $i++) {
            $sk = $sks.Item($i)
            Write-Output "$indent   HybridSketch $($i): '$($sk.Name)'"
        }
    } catch {}
    try {
        $sub = $ogs.OrderedGeometricalSets
        for ($i = 1; $i -le $sub.Count; $i++) {
            Dump-OGS $sub.Item($i) ($indent + "  ") ($depth + 1)
        }
    } catch {}
}

Write-Output "`n--- OrderedGeometricalSets ---"
try {
    $ogss = $targetPart.OrderedGeometricalSets
    Write-Output "Count: $($ogss.Count)"
    for ($i = 1; $i -le $ogss.Count; $i++) {
        Dump-OGS $ogss.Item($i) "  " 0
    }
} catch { Write-Output "OGS err: $_" }

Write-Output "`n--- Bodies Detail (inkl. Sub-Bodies/OGS/Shapes) ---"
for ($bi = 1; $bi -le $targetPart.Bodies.Count; $bi++) {
    $b = $targetPart.Bodies.Item($bi)
    Write-Output "Body $($bi): '$($b.Name)'"
    try {
        Write-Output "  Shapes ($($b.Shapes.Count)):"
        for ($si = 1; $si -le $b.Shapes.Count; $si++) {
            $s = $b.Shapes.Item($si)
            Write-Output "    Shape $($si): '$($s.Name)'"
        }
    } catch {}
    try {
        Write-Output "  OrderedGeometricalSets ($($b.OrderedGeometricalSets.Count)):"
        for ($oi = 1; $oi -le $b.OrderedGeometricalSets.Count; $oi++) {
            Dump-OGS $b.OrderedGeometricalSets.Item($oi) "    " 0
        }
    } catch {}
}

Write-Output "`n--- Alle Parameters ($($targetPart.Parameters.Count)) ---"
$params = $targetPart.Parameters
for ($pi = 1; $pi -le $params.Count; $pi++) {
    $p = $params.Item($pi)
    $val = ""
    try { $val = $p.ValueAsString() } catch {
        try { $val = $p.Value } catch { $val = "?" }
    }
    Write-Output "P$($pi): $($p.Name) = $val"
}
