$ErrorActionPreference = "Continue"

$app = $null
try {
    $app = [Runtime.InteropServices.Marshal]::GetActiveObject("CATIA.Application")
    Write-Output "Connected via GetActiveObject('CATIA.Application')"
} catch {
    Write-Output "GetActiveObject('CATIA.Application') failed: $_"
}
if (-not $app) {
    Write-Output "Checking 3DEXPERIENCE processes:"
    Get-Process | Where-Object { $_.ProcessName -match '3D|CATIA|CNEXT|Experience' } | Select-Object Id, ProcessName, MainWindowTitle | Format-Table -AutoSize
    exit 1
}

Write-Output "=== Verbunden mit App: $($app.Name) ==="
try {
    $wins = $app.Windows
    Write-Output "Offene Fenster ($($wins.Count)):"
    for ($i = 1; $i -le $wins.Count; $i++) {
        $w = $wins.Item($i)
        Write-Output "  Fenster $($i): '$($w.Name)'"
    }
} catch {
    Write-Output "Windows error: $_"
}

function Dump-HybridBody($hb, $indent = "    ", $depth = 0) {
    if ($depth -gt 8) { return }
    Write-Output "$indent Geometrical Set / HybridBody: '$($hb.Name)'"
    try {
        $shapes = $hb.HybridShapes
        for ($i = 1; $i -le $shapes.Count; $i++) {
            $sh = $shapes.Item($i)
            Write-Output "$indent   HybridShape $($i): '$($sh.Name)'"
        }
    } catch {}
    try {
        $sks = $hb.HybridSketches
        for ($i = 1; $i -le $sks.Count; $i++) {
            $sk = $sks.Item($i)
            Write-Output "$indent   HybridSketch $($i): '$($sk.Name)'"
        }
    } catch {}
    try {
        $sub = $hb.HybridBodies
        for ($i = 1; $i -le $sub.Count; $i++) {
            Dump-HybridBody $sub.Item($i) ($indent + "  ") ($depth + 1)
        }
    } catch {}
}

function Dump-Part($part, $indent = "  ") {
    Write-Output "$indent Part Name='$($part.Name)'"
    try {
        $bodies = $part.Bodies
        Write-Output "$indent Bodies ($($bodies.Count)):"
        for ($bi = 1; $bi -le $bodies.Count; $bi++) {
            $b = $bodies.Item($bi)
            Write-Output "$indent   Body $($bi): '$($b.Name)'"
            try {
                $shapes = $b.Shapes
                for ($si = 1; $si -le $shapes.Count; $si++) {
                    $s = $shapes.Item($si)
                    Write-Output "$indent     Shape $($si): '$($s.Name)'"
                }
            } catch {}
            try {
                $hshapes = $b.HybridShapes
                for ($si = 1; $si -le $hshapes.Count; $si++) {
                    $s = $hshapes.Item($si)
                    Write-Output "$indent     HybridShape $($si): '$($s.Name)'"
                }
            } catch {}
            try {
                $sks = $b.Sketches
                for ($si = 1; $si -le $sks.Count; $si++) {
                    $sk = $sks.Item($si)
                    Write-Output "$indent     Sketch $($si): '$($sk.Name)'"
                }
            } catch {}
            try {
                $sub = $b.HybridBodies
                for ($hi = 1; $hi -le $sub.Count; $hi++) {
                    Dump-HybridBody $sub.Item($hi) ($indent + "    ") 0
                }
            } catch {}
        }
    } catch {}
    try {
        $hbs = $part.HybridBodies
        Write-Output "$indent HybridBodies ($($hbs.Count)):"
        for ($hi = 1; $hi -le $hbs.Count; $hi++) {
            Dump-HybridBody $hbs.Item($hi) ($indent + "  ") 0
        }
    } catch {}
    try {
        $rels = $part.Relations
        Write-Output "$indent Relations ($($rels.Count)):"
        for ($ri = 1; $ri -le [Math]::Min($rels.Count, 50); $ri++) {
            $r = $rels.Item($ri)
            Write-Output "$indent   Rel $($ri): '$($r.Name)'"
        }
    } catch {}
    try {
        $params = $part.Parameters
        Write-Output "$indent Parameters ($($params.Count))"
    } catch {}
}

try {
    $editors = $app.Editors
    Write-Output "`nOffene Editoren ($($editors.Count)):"
    for ($i = 1; $i -le $editors.Count; $i++) {
        $ed = $editors.Item($i)
        Write-Output "`n--- Editor $i ---"
        try {
            $ao = $ed.ActiveObject
            Write-Output "  ActiveObject Name='$($ao.Name)'"
            $hasBodies = $false
            try { $null = $ao.Bodies; $hasBodies = $true } catch {}
            if ($hasBodies) {
                Dump-Part $ao "  "
            } else {
                try {
                    $ro = $ao.RootOccurrence
                    Write-Output "  RootOccurrence: '$($ro.Name)'"
                } catch {}
            }
        } catch {
            Write-Output "  Kein ActiveObject: $_"
        }
    }
} catch {
    Write-Output "Editors error: $_"
}
