# CAN OS'a geç: takılı CAN OS USB'sini YALNIZ bir sonraki açılış için seçer ve bilgisayarı yeniden başlatır.
# Kalıcı açılış sırası (displayorder) değişmez; sonraki açılışlar yine Windows'tur.
#   -Dene : hiçbir şeyi değiştirmez, ne yapacağını yazar.
param([switch]$Dene)
$ErrorActionPreference = 'Stop'
$Baslik = "CAN OS'a geç"

function Mesaj($m, $tur = 64) {   # 64 bilgi, 48 uyarı, +1: Tamam/İptal
    if ($Dene) { Write-Host $m; return 1 }
    (New-Object -ComObject WScript.Shell).Popup($m, 0, $Baslik, $tur)
}

# ISO'nun adı diskin 32768. baytındaki bölümde yazar; sürücü harfi gerekmez
function CanosMu([byte[]]$b) {
    $b.Length -ge 72 -and [Text.Encoding]::ASCII.GetString($b, 1, 5) -eq 'CD001' -and
        [Text.Encoding]::ASCII.GetString($b, 40, 32).Trim() -eq 'CANOS'
}
function DiskBasi($no) {
    # Windows PowerShell'in FileStream'i aygıt yolunu kendisi açmaz; tutamak CreateFile ile alınır (yalnız okuma)
    if (-not ('CanOs.Disk' -as [type])) {
        Add-Type -Namespace CanOs -Name Disk -MemberDefinition '[DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)] public static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string ad, uint erisim, uint paylasim, IntPtr guvenlik, uint acilis, uint bayrak, IntPtr sablon);'
    }
    $h = [CanOs.Disk]::CreateFile("\\.\PhysicalDrive$no", 2147483648, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    if ($h.IsInvalid) { throw "Disk $no okunamadı" }
    $f = New-Object IO.FileStream($h, [IO.FileAccess]::Read, 4096)
    try { $b = New-Object byte[] 4096; [void]$f.Seek(32768, 'Begin'); [void]$f.Read($b, 0, 4096); , $b } finally { $f.Close() }
}

# "bcdedit /enum firmware" çıktısından kimlik + ad. Etiketler Windows'un diline göre değiştiği için yalnız değerlere bakılır
function Girdiler([string[]]$satirlar) {
    $id = $null; $metin = @()
    foreach ($s in @($satirlar) + '') {
        if ($s.Trim()) { if (-not $id -and $s -match '\{[0-9a-fA-F-]{36}\}') { $id = $Matches[0] } elseif (-not $id -and $s -match '\{(fwbootmgr|bootmgr)\}') { $id = 'atla' } else { $metin += $s.Trim() } }
        else { if ($id -and $id -ne 'atla') { [pscustomobject]@{ Id = $id; Metin = $metin -join "`n" } }; $id = $null; $metin = @() }
    }
}
# Tek ve kesin bir USB girdisi yoksa boş döner; tahmin edilmez
function UsbGirdisi($girdiler, [string]$diskAdi) {
    $u = @($girdiler | Where-Object { $_.Metin -notmatch '\\EFI\\Microsoft' })
    $ad = @($diskAdi -split '\s+' | Where-Object { $_.Length -ge 4 -and $_ -notmatch '^(USB|Disk|Device|Flash|Drive)$' })
    $a = @($u | Where-Object { $m = $_.Metin; @($ad | Where-Object { $m -match [regex]::Escape($_) }).Count })
    if ($a.Count -eq 1) { return $a[0] }
    $a = @($u | Where-Object { $_.Metin -match '\bUSB\b' -and $_.Metin -notmatch 'CD|DVD|Floppy|Network|LAN|PXE' })
    if ($a.Count -eq 1) { return $a[0] }
}
# BitLocker anahtarı hangi ölçümlere bağlı: "7, 11" beklenir
function Olcumler([string[]]$satirlar) {
    foreach ($s in $satirlar) { if ($s -match '^\s*(\d{1,2}(\s*,\s*\d{1,2})+)\s*$') { return ($Matches[1] -replace '\s') } }
}

function Calis {
    $disk = $null
    foreach ($d in @(Get-Disk | Where-Object BusType -eq 'USB')) { try { if (CanosMu (DiskBasi $d.Number)) { $disk = $d; break } } catch {} }
    if (-not $disk) { [void](Mesaj "CAN OS USB'si takılı değil. Tak, birkaç saniye bekle ve yeniden dene.`nHiçbir şey değiştirilmedi." 48); return }

    $pcr = try { $ErrorActionPreference = 'Continue'; Olcumler (& manage-bde.exe -protectors -get $env:SystemDrive 2>$null) } catch {} finally { $ErrorActionPreference = 'Stop' }
    $once = & bcdedit.exe /enum firmware
    $g = UsbGirdisi @(Girdiler $once) $disk.FriendlyName
    if ($Dene) {
        "USB: $($disk.FriendlyName)"; "BitLocker ölçümleri: $(if ($pcr) { $pcr } else { 'yok ya da okunamadı' })"
        "Seçilecek girdi: $(if ($g) { $g.Id + ' ' + ($g.Metin -replace "`n", ' | ') } else { 'bulunamadı, mavi menü açılır' })"; return
    }
    if (-not $g -or ($pcr -and $pcr -ne '7,11')) {
        if ((Mesaj "USB tek tıkla seçilemedi. Mavi menü açılsın mı? Orada ""Bir aygıt kullan"" deyip USB'yi seçersin." 49) -eq 1) { & shutdown.exe /r /o /t 0 }
        return
    }
    if ((Mesaj "Bilgisayar yeniden başlayacak ve CAN OS açılacak. Açık işlerini kaydet, sonra Tamam'a bas." 65) -ne 1) { return }
    & bcdedit.exe /set '{fwbootmgr}' bootsequence $g.Id | Out-Null
    if ($LASTEXITCODE) { [void](Mesaj "USB seçilemedi, hiçbir şey değiştirilmedi." 48); return }
    & shutdown.exe /r /t 0
    if ($LASTEXITCODE) { & bcdedit.exe /deletevalue '{fwbootmgr}' bootsequence | Out-Null; [void](Mesaj "Yeniden başlatılamadı, seçim geri alındı." 48) }
}

if ($MyInvocation.InvocationName -eq '.') { return }   # sınama için yüklendi
$ben = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $ben.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    if ($Dene) { 'Deneme için PowerShell yönetici olarak açılmalı.'; return }
    try { Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`"" } catch {}
    return
}
try { Calis } catch { [void](Mesaj "Olmadı: $($_.Exception.Message)" 48) }
