$ErrorActionPreference = "Stop"

$OpenSCAD = "C:\Program Files\OpenSCAD\openscad.exe"
if (-not (Test-Path $OpenSCAD)) {
    throw "OpenSCAD not found at $OpenSCAD"
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$StlDir = Join-Path $ScriptDir "stl"
New-Item -ItemType Directory -Force -Path $StlDir | Out-Null

$jobs = @(
    @{ Input = "main_shell.scad";     Output = "01_main_shell.stl";      Args = @() },
    @{ Input = "accent_ring.scad";    Output = "02_accent_ring.stl";     Args = @() },
    @{ Input = "pixel_grid.scad";     Output = "03_pixel_grid.stl";      Args = @() },
    @{ Input = "diffuser_panel.scad"; Output = "04_diffuser_0.6mm.stl";  Args = @("-D", "diffuser_t=0.60") },
    @{ Input = "diffuser_panel.scad"; Output = "04_diffuser_0.4mm.stl";  Args = @("-D", "diffuser_t=0.40") },
    @{ Input = "diffuser_panel.scad"; Output = "04_diffuser_0.8mm.stl";  Args = @("-D", "diffuser_t=0.80") },
    @{ Input = "rear_cover.scad";     Output = "05_rear_cover.stl";      Args = @() },
    @{ Input = "button_caps.scad";    Output = "06_button_caps_kit.stl"; Args = @() },
    @{ Input = "mic_carrier.scad";    Output = "07_mic_carrier.stl";     Args = @() },
    @{ Input = "usb_support.scad";    Output = "08_usb_support_kit.stl"; Args = @() }
)

foreach ($job in $jobs) {
    $inPath  = Join-Path $ScriptDir $job.Input
    $outPath = Join-Path $StlDir $job.Output
    Write-Host "Exporting $($job.Output)..."
    $cliArgs = @("-o", "`"$outPath`"") + $job.Args + @("`"$inPath`"")
    $proc = Start-Process -FilePath $OpenSCAD -ArgumentList $cliArgs -Wait -PassThru -NoNewWindow
    if ($proc.ExitCode -ne 0 -or -not (Test-Path $outPath)) {
        throw "OpenSCAD failed on $($job.Input) -> $($job.Output) (ExitCode=$($proc.ExitCode))"
    }
}

Write-Host "`nAll STL exports complete in $StlDir"
