param(
  [Parameter(Mandatory = $true)][string]$ProjectRoot,
  [Parameter(Mandatory = $true)][string]$ConfigPath,
  [int]$DurationSeconds = 60,
  [string]$Reason = "manual",
  [string]$MediaSource = ""
)

$ErrorActionPreference = "Stop"
$script:ManualClose = $false
$script:QuitApp = $false
$script:Paused = $false

Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName WindowsBase
Add-Type -AssemblyName System.Windows.Forms

function Join-ProjectPath {
  param([string]$Root, [string]$RelativePath)
  if ([System.IO.Path]::IsPathRooted($RelativePath)) {
    return $RelativePath
  }
  $clean = $RelativePath -replace '/', '\'
  return [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($Root, $clean))
}

function Load-Bitmap {
  param([string]$Path)
  $bitmap = New-Object System.Windows.Media.Imaging.BitmapImage
  $bitmap.BeginInit()
  $bitmap.CacheOption = [System.Windows.Media.Imaging.BitmapCacheOption]::OnLoad
  $bitmap.CreateOptions = [System.Windows.Media.Imaging.BitmapCreateOptions]::IgnoreImageCache
  $bitmap.UriSource = New-Object System.Uri($Path, [System.UriKind]::Absolute)
  $bitmap.EndInit()
  $bitmap.Freeze()
  return $bitmap
}

function Get-FrameCacheSize {
  param($Config)
  $size = 12
  try {
    if ($Config.media -and $Config.media.frame_cache_size) {
      $size = [int]$Config.media.frame_cache_size
    }
  } catch {
    $size = 12
  }
  if ($size -lt 2) { return 2 }
  if ($size -gt 96) { return 96 }
  return $size
}

function Resolve-Screen {
  param([int]$MonitorIndex)
  $screens = [System.Windows.Forms.Screen]::AllScreens
  if ($screens.Count -eq 0) {
    return [System.Windows.Forms.Screen]::PrimaryScreen
  }
  if ($MonitorIndex -lt 0 -or $MonitorIndex -ge $screens.Count) {
    return $screens[0]
  }
  return $screens[$MonitorIndex]
}

function Apply-Position {
  param($Window, $Config, [double]$Width, [double]$Height)

  $overlay = $Config.overlay
  $screen = Resolve-Screen ([int]$overlay.monitor_index)
  $bounds = $screen.WorkingArea
  $anchor = [string]$overlay.anchor
  $marginX = [double]$overlay.margin_x
  $marginY = [double]$overlay.margin_y

  switch ($anchor) {
    "bottom_left" {
      $Window.Left = $bounds.Left + $marginX
      $Window.Top = $bounds.Top + $bounds.Height - $Height - $marginY
    }
    "top_right" {
      $Window.Left = $bounds.Left + $bounds.Width - $Width - $marginX
      $Window.Top = $bounds.Top + $marginY
    }
    "top_left" {
      $Window.Left = $bounds.Left + $marginX
      $Window.Top = $bounds.Top + $marginY
    }
    "center" {
      $Window.Left = $bounds.Left + (($bounds.Width - $Width) / 2)
      $Window.Top = $bounds.Top + (($bounds.Height - $Height) / 2)
    }
    default {
      $Window.Left = $bounds.Left + $bounds.Width - $Width - $marginX
      $Window.Top = $bounds.Top + $bounds.Height - $Height - $marginY
    }
  }
}

function Ensure-OverlayConfig {
  if (-not $script:config.overlay) {
    $script:config | Add-Member -MemberType NoteProperty -Name overlay -Value ([pscustomobject]@{})
  }
  if (-not $script:config.overlay.PSObject.Properties["width"]) { Set-JsonProperty $script:config.overlay "width" 960 }
  if (-not $script:config.overlay.PSObject.Properties["size_scale"]) { Set-JsonProperty $script:config.overlay "size_scale" 1.0 }
}

function Ensure-MediaConfig {
  if (-not $script:config.media) {
    $script:config | Add-Member -MemberType NoteProperty -Name media -Value ([pscustomobject]@{})
  }
  if (-not $script:config.media.PSObject.Properties["quality"]) { Set-JsonProperty $script:config.media "quality" "1080" }
  if (-not $script:config.media.PSObject.Properties["frame_cache_size"]) { Set-JsonProperty $script:config.media "frame_cache_size" 12 }
}

function Ensure-IntervalSequence {
  if (-not $script:config.app) {
    $script:config | Add-Member -MemberType NoteProperty -Name app -Value ([pscustomobject]@{})
  }
  if ($script:config.app.startup_sequence -and -not $script:config.app.interval_sequence) {
    $script:config.app | Add-Member -MemberType NoteProperty -Name interval_sequence -Value $script:config.app.startup_sequence
  }
  if (-not $script:config.app.interval_sequence) {
    $script:config.app | Add-Member -MemberType NoteProperty -Name interval_sequence -Value ([pscustomobject]@{})
  }
  if ($script:config.app.startup_sequence) {
    $script:config.app.PSObject.Properties.Remove("startup_sequence")
  }
  $interval = $script:config.app.interval_sequence
  if (-not $interval.PSObject.Properties["enabled"]) { Set-JsonProperty $interval "enabled" $true }
  if (-not $interval.PSObject.Properties["repeat_forever"]) { Set-JsonProperty $interval "repeat_forever" $true }
  if (-not $interval.PSObject.Properties["cancel_on_manual_close"]) { Set-JsonProperty $interval "cancel_on_manual_close" $false }
  if (-not $interval.PSObject.Properties["repeat_count"]) { Set-JsonProperty $interval "repeat_count" 3 }
  if (-not $interval.PSObject.Properties["burst_count"]) { Set-JsonProperty $interval "burst_count" 3 }
  if (-not $interval.PSObject.Properties["randomize_burst"]) { Set-JsonProperty $interval "randomize_burst" $true }
  if (-not $interval.PSObject.Properties["visible_seconds"]) { Set-JsonProperty $interval "visible_seconds" 60 }
  if (-not $interval.PSObject.Properties["interval_seconds"]) { Set-JsonProperty $interval "interval_seconds" 180 }
  if (-not $interval.PSObject.Properties["repeat_gap_seconds"]) { Set-JsonProperty $interval "repeat_gap_seconds" 120 }
}

function Set-JsonProperty {
  param($Object, [string]$Name, $Value)
  if ($Object.PSObject.Properties[$Name]) {
    $Object.$Name = $Value
  } else {
    $Object | Add-Member -MemberType NoteProperty -Name $Name -Value $Value
  }
}

function Save-OverlayConfig {
  Ensure-IntervalSequence
  Ensure-OverlayConfig
  Ensure-MediaConfig
  $json = $script:config | ConvertTo-Json -Depth 16
  $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
  [System.IO.File]::WriteAllText($ConfigPath, $json + [Environment]::NewLine, $utf8NoBom)
}

function Get-OverlayScale {
  Ensure-OverlayConfig
  $scale = 1.0
  try {
    $scale = [double]$script:config.overlay.size_scale
  } catch {
    $scale = 1.0
  }
  if ($scale -notin @(1.0, 1.5, 2.0, 2.5, 3.0)) {
    $scale = 1.0
  }
  return $scale
}

function Set-OverlayScale {
  param([double]$Scale)
  Ensure-OverlayConfig
  $allowed = @(1.0, 1.5, 2.0, 2.5, 3.0)
  if ($Scale -notin $allowed) {
    $Scale = 1.0
  }
  Set-JsonProperty $script:config.overlay "size_scale" $Scale
  Save-OverlayConfig

  $baseWidth = [double]$script:config.overlay.width
  if ($baseWidth -lt 120) { $baseWidth = 960 }
  $newWidth = [Math]::Round($baseWidth * $Scale)
  $newHeight = [Math]::Round($newWidth * ([double]$manifest.height / [double]$manifest.width))
  $window.Width = $newWidth
  $window.Height = $newHeight
  Apply-Position $window $config $window.Width $window.Height
}

function Normalize-MediaQuality {
  param([string]$Quality)
  $value = $Quality.Trim().ToLowerInvariant().Replace("p", "")
  switch ($value) {
    "720" { return "720" }
    "1k" { return "1080" }
    "1" { return "1080" }
    "1000" { return "1080" }
    "1024" { return "1080" }
    "1080" { return "1080" }
    "2k" { return "2k" }
    default { return "1080" }
  }
}

function Set-MediaQuality {
  param([string]$Quality)
  Ensure-MediaConfig
  $normalized = Normalize-MediaQuality $Quality
  Set-JsonProperty $script:config.media "quality" $normalized
  Save-OverlayConfig
  $label = $normalized.ToUpperInvariant()
  [System.Windows.MessageBox]::Show("Kualitas video diset ke $label. Berlaku mulai kemunculan berikutnya.", "Overlay Cat") | Out-Null
}

function Set-IntervalMinutes {
  param([int]$Minutes)
  Ensure-IntervalSequence
  $seconds = [Math]::Max(60, $Minutes * 60)
  $visible = 60
  if ($script:config.app.interval_sequence.visible_seconds) {
    $visible = [int]$script:config.app.interval_sequence.visible_seconds
  }
  Set-JsonProperty $script:config.app.interval_sequence "enabled" $true
  Set-JsonProperty $script:config.app.interval_sequence "repeat_forever" $true
  Set-JsonProperty $script:config.app.interval_sequence "cancel_on_manual_close" $false
  Set-JsonProperty $script:config.app.interval_sequence "interval_seconds" $seconds
  Set-JsonProperty $script:config.app.interval_sequence "repeat_gap_seconds" ([Math]::Max(0, $seconds - $visible))
  Save-OverlayConfig
  [System.Windows.MessageBox]::Show("Interval muncul diset ke $Minutes menit sekali.", "Overlay Cat") | Out-Null
}

function Set-IntervalCount {
  param([int]$Count)
  Ensure-IntervalSequence
  $safeCount = [Math]::Max(1, [Math]::Min(20, $Count))
  Set-JsonProperty $script:config.app.interval_sequence "enabled" $true
  Set-JsonProperty $script:config.app.interval_sequence "repeat_forever" $true
  Set-JsonProperty $script:config.app.interval_sequence "cancel_on_manual_close" $false
  Set-JsonProperty $script:config.app.interval_sequence "repeat_count" $safeCount
  Set-JsonProperty $script:config.app.interval_sequence "burst_count" $safeCount
  Set-JsonProperty $script:config.app.interval_sequence "randomize_burst" $true
  Save-OverlayConfig
  [System.Windows.MessageBox]::Show("Satu sesi akan menampilkan $safeCount variasi random. Interval tetap berjalan selamanya sampai Quit App.", "Overlay Cat") | Out-Null
}

function Prompt-IntervalCount {
  try {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $current = "3"
    if ($script:config.app.interval_sequence.repeat_count) {
      $current = [string]$script:config.app.interval_sequence.repeat_count
    }
    $value = [Microsoft.VisualBasic.Interaction]::InputBox("Jumlah muncul 1-20:", "Overlay Cat", $current)
    if ([string]::IsNullOrWhiteSpace($value)) { return }
    $parsed = 0
    if (-not [int]::TryParse($value, [ref]$parsed)) {
      [System.Windows.MessageBox]::Show("Jumlah muncul harus berupa angka.", "Overlay Cat") | Out-Null
      return
    }
    Set-IntervalCount $parsed
  } catch {
    [System.Windows.MessageBox]::Show("Gagal membuka input custom. Gunakan opsi angka cepat.", "Overlay Cat") | Out-Null
  }
}

function Get-MediaSourceCandidates {
  param($Config)
  $items = New-Object System.Collections.Generic.List[string]

  if ($Config.media -and $Config.media.sources_by_quality) {
    $quality = "1080"
    if ($Config.media.quality) {
      $quality = Normalize-MediaQuality ([string]$Config.media.quality)
    }
    $qualityProperty = $Config.media.sources_by_quality.PSObject.Properties[$quality]
    if (-not $qualityProperty) {
      $qualityProperty = $Config.media.sources_by_quality.PSObject.Properties["1080"]
    }
    if ($qualityProperty) {
      foreach ($source in @($qualityProperty.Value)) {
        $value = ([string]$source).Trim()
        if ($value -and -not $items.Contains($value)) {
          $items.Add($value)
        }
      }
    }
  }

  if ($items.Count -eq 0 -and $Config.media -and $Config.media.sources) {
    foreach ($source in @($Config.media.sources)) {
      $value = ([string]$source).Trim()
      if ($value -and -not $items.Contains($value)) {
        $items.Add($value)
      }
    }
  }

  if ($items.Count -gt 0) {
    return $items.ToArray()
  }
  if ($Config.media -and $Config.media.source) {
    $value = ([string]$Config.media.source).Trim()
    if ($value -and -not $items.Contains($value)) {
      $items.Add($value)
    }
  }
  return $items.ToArray()
}

function Resolve-MediaManifestPath {
  param($Config)
  if (-not [string]::IsNullOrWhiteSpace($MediaSource)) {
    $path = Join-ProjectPath $ProjectRoot $MediaSource
    if (-not (Test-Path $path)) {
      throw "Selected media source not found: $path"
    }
    if ([System.IO.Path]::GetExtension($path).ToLowerInvariant() -ne ".json") {
      throw "Native overlay requires a processed frame manifest: $path"
    }
    return $path
  }

  $existing = New-Object System.Collections.Generic.List[string]
  foreach ($candidate in (Get-MediaSourceCandidates $Config)) {
    $path = Join-ProjectPath $ProjectRoot $candidate
    if ((Test-Path $path) -and ([System.IO.Path]::GetExtension($path).ToLowerInvariant() -eq ".json")) {
      $existing.Add($path)
    }
  }
  if ($existing.Count -eq 0 -and $Config.media -and $Config.media.source) {
    $fallbackPath = Join-ProjectPath $ProjectRoot ([string]$Config.media.source)
    if ((Test-Path $fallbackPath) -and ([System.IO.Path]::GetExtension($fallbackPath).ToLowerInvariant() -eq ".json")) {
      $existing.Add($fallbackPath)
    }
  }
  if ($existing.Count -eq 0) {
    throw "No processed media manifests found in config.media.sources or config.media.source."
  }
  return $existing[(Get-Random -Minimum 0 -Maximum $existing.Count)]
}

$script:config = Get-Content -Raw -Path $ConfigPath | ConvertFrom-Json
$config = $script:config
$manifestPath = Resolve-MediaManifestPath $config

$manifest = Get-Content -Raw -Path $manifestPath | ConvertFrom-Json
$manifestDir = Split-Path -Parent $manifestPath
$framePaths = New-Object System.Collections.Generic.List[string]
foreach ($frame in $manifest.frames) {
  $framePath = Join-ProjectPath $manifestDir ([string]$frame)
  if (Test-Path $framePath) {
    $framePaths.Add($framePath)
  }
}
if ($framePaths.Count -eq 0) {
  throw "No frames loaded from $manifestPath"
}
$script:frameCache = @{}
$script:frameCacheOrder = New-Object System.Collections.Generic.Queue[string]
$script:frameCacheLimit = Get-FrameCacheSize $config

function Get-FrameBitmap {
  param([int]$Index)
  $key = [string]$Index
  if ($script:frameCache.ContainsKey($key)) {
    return $script:frameCache[$key]
  }

  $bitmap = Load-Bitmap $framePaths[$Index]
  $script:frameCache[$key] = $bitmap
  $script:frameCacheOrder.Enqueue($key)
  while ($script:frameCache.Count -gt $script:frameCacheLimit -and $script:frameCacheOrder.Count -gt 0) {
    $oldKey = $script:frameCacheOrder.Dequeue()
    if ($script:frameCache.ContainsKey($oldKey)) {
      $script:frameCache.Remove($oldKey)
    }
  }
  return $bitmap
}

for ($preloadIndex = 0; $preloadIndex -lt [Math]::Min($script:frameCacheLimit, $framePaths.Count); $preloadIndex++) {
  $null = Get-FrameBitmap $preloadIndex
}

$fps = [double]$manifest.fps
if ($fps -lt 1) { $fps = [double]$config.media.target_fps }
if ($fps -lt 1) { $fps = 24 }

$baseWidth = [double]$config.overlay.width
if ($baseWidth -lt 120) { $baseWidth = 960 }
$width = [Math]::Round($baseWidth * (Get-OverlayScale))
$height = [Math]::Round($width * ([double]$manifest.height / [double]$manifest.width))

$window = New-Object System.Windows.Window
$window.Title = "Overlay Cat"
$window.WindowStyle = [System.Windows.WindowStyle]::None
$window.ResizeMode = [System.Windows.ResizeMode]::NoResize
$window.AllowsTransparency = $true
$window.Background = [System.Windows.Media.Brushes]::Transparent
$window.Topmost = [bool]$config.overlay.always_on_top
$window.ShowInTaskbar = $false
$window.Width = $width
$window.Height = $height
$window.WindowStartupLocation = [System.Windows.WindowStartupLocation]::Manual

$image = New-Object System.Windows.Controls.Image
$image.Stretch = [System.Windows.Media.Stretch]::Fill
$image.SnapsToDevicePixels = $true
$image.Source = Get-FrameBitmap 0

$grid = New-Object System.Windows.Controls.Grid
$grid.Background = [System.Windows.Media.Brushes]::Transparent
$grid.Children.Add($image) | Out-Null
$window.Content = $grid

$menu = New-Object System.Windows.Controls.ContextMenu
$pauseItem = New-Object System.Windows.Controls.MenuItem
$pauseItem.Header = "Pause"
$pauseItem.Add_Click({
  $script:Paused = -not $script:Paused
  if ($script:Paused) { $pauseItem.Header = "Resume" } else { $pauseItem.Header = "Pause" }
})
$closeItem = New-Object System.Windows.Controls.MenuItem
$closeItem.Header = "Close Overlay"
$closeItem.Add_Click({
  $script:ManualClose = $true
  $window.Close()
})
$settingsItem = New-Object System.Windows.Controls.MenuItem
$settingsItem.Header = "Open Settings"
$settingsItem.Add_Click({
  Start-Process notepad.exe -ArgumentList "`"$ConfigPath`""
})
$editScheduleItem = New-Object System.Windows.Controls.MenuItem
$editScheduleItem.Header = "Edit Schedule"
$editScheduleItem.Add_Click({
  Start-Process notepad.exe -ArgumentList "`"$ConfigPath`""
})
$intervalMenu = New-Object System.Windows.Controls.MenuItem
$intervalMenu.Header = "Interval Muncul"
$interval3Item = New-Object System.Windows.Controls.MenuItem
$interval3Item.Header = "3 menit sekali"
$interval3Item.Add_Click({ Set-IntervalMinutes 3 })
$interval5Item = New-Object System.Windows.Controls.MenuItem
$interval5Item.Header = "5 menit sekali"
$interval5Item.Add_Click({ Set-IntervalMinutes 5 })
$intervalMenu.Items.Add($interval3Item) | Out-Null
$intervalMenu.Items.Add($interval5Item) | Out-Null

$countMenu = New-Object System.Windows.Controls.MenuItem
$countMenu.Header = "Jumlah Muncul"
foreach ($count in @(1, 2, 3, 5, 10)) {
  $countItem = New-Object System.Windows.Controls.MenuItem
  $countItem.Header = "$count kali"
  $localCount = $count
  $countItem.Add_Click({ Set-IntervalCount $localCount }.GetNewClosure())
  $countMenu.Items.Add($countItem) | Out-Null
}
$customCountItem = New-Object System.Windows.Controls.MenuItem
$customCountItem.Header = "Custom..."
$customCountItem.Add_Click({ Prompt-IntervalCount })
$countMenu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$countMenu.Items.Add($customCountItem) | Out-Null

$sizeMenu = New-Object System.Windows.Controls.MenuItem
$sizeMenu.Header = "Ukuran Video"
$scaleOptions = @(
  @{ Label = "Default"; Value = 1.0 },
  @{ Label = "1.5x"; Value = 1.5 },
  @{ Label = "2x"; Value = 2.0 },
  @{ Label = "2.5x"; Value = 2.5 },
  @{ Label = "3x"; Value = 3.0 }
)
foreach ($option in $scaleOptions) {
  $scaleItem = New-Object System.Windows.Controls.MenuItem
  $scaleItem.Header = $option.Label
  $localScale = [double]$option.Value
  $scaleItem.Add_Click({ Set-OverlayScale $localScale }.GetNewClosure())
  $sizeMenu.Items.Add($scaleItem) | Out-Null
}

$qualityMenu = New-Object System.Windows.Controls.MenuItem
$qualityMenu.Header = "Kualitas Video"
$qualityOptions = @(
  @{ Label = "720"; Value = "720" },
  @{ Label = "1080"; Value = "1080" },
  @{ Label = "2K"; Value = "2k" }
)
foreach ($option in $qualityOptions) {
  $qualityItem = New-Object System.Windows.Controls.MenuItem
  $qualityItem.Header = $option.Label
  $localQuality = [string]$option.Value
  $qualityItem.Add_Click({ Set-MediaQuality $localQuality }.GetNewClosure())
  $qualityMenu.Items.Add($qualityItem) | Out-Null
}

$quitItem = New-Object System.Windows.Controls.MenuItem
$quitItem.Header = "Quit App"
$quitItem.Add_Click({
  $script:QuitApp = $true
  $window.Close()
})

$menu.Items.Add($pauseItem) | Out-Null
$menu.Items.Add($closeItem) | Out-Null
$menu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$menu.Items.Add($settingsItem) | Out-Null
$menu.Items.Add($editScheduleItem) | Out-Null
$menu.Items.Add($intervalMenu) | Out-Null
$menu.Items.Add($countMenu) | Out-Null
$menu.Items.Add($qualityMenu) | Out-Null
$menu.Items.Add($sizeMenu) | Out-Null
$menu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$menu.Items.Add($quitItem) | Out-Null
$window.ContextMenu = $menu
$image.ContextMenu = $menu

$window.Add_MouseLeftButtonDown({
  try { $window.DragMove() } catch {}
})
$window.Add_KeyDown({
  param($sender, $event)
  if ($event.Key -eq [System.Windows.Input.Key]::Escape) {
    $script:ManualClose = $true
    $window.Close()
  }
})

$script:frameIndex = 0
$frameTimer = New-Object System.Windows.Threading.DispatcherTimer
$frameTimer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max(1, [Math]::Round(1000 / $fps)))
$frameTimer.Add_Tick({
  if ($script:Paused) { return }
  $script:frameIndex = ($script:frameIndex + 1) % $framePaths.Count
  $image.Source = Get-FrameBitmap $script:frameIndex
})

$closeTimer = New-Object System.Windows.Threading.DispatcherTimer
$closeTimer.Interval = [TimeSpan]::FromSeconds([Math]::Max(1, $DurationSeconds))
$closeTimer.Add_Tick({
  $closeTimer.Stop()
  $window.Close()
})

$window.Add_Loaded({
  Apply-Position $window $config $window.Width $window.Height
  $frameTimer.Start()
  $closeTimer.Start()
  $window.Activate() | Out-Null
})
$window.Add_Closed({
  $frameTimer.Stop()
  $closeTimer.Stop()
})

$null = $window.ShowDialog()
if ($script:QuitApp) {
  exit 11
}
if ($script:ManualClose) {
  exit 10
}
exit 0
