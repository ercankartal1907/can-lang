. "$PSScriptRoot/../windows/CAN-OSa-gec.ps1"
function T($a,$k){ if($k){"ok  $a"}else{"HATA $a"} }
$en=@'

Firmware Boot Manager
---------------------
identifier              {fwbootmgr}
displayorder            {bootmgr}
                        {11111111-1111-1111-1111-111111111111}
                        {22222222-2222-2222-2222-222222222222}
timeout                 1

Windows Boot Manager
--------------------
identifier              {bootmgr}
device                  partition=\Device\HarddiskVolume1
path                    \EFI\MICROSOFT\BOOT\BOOTMGFW.EFI
description             Windows Boot Manager

Firmware Application (101fffff)
-------------------------------
identifier              {11111111-1111-1111-1111-111111111111}
description             UEFI: SanDisk Ultra 1.00, Partition 2

Firmware Application (101fffff)
-------------------------------
identifier              {22222222-2222-2222-2222-222222222222}
description             UEFI: PXE IPv4 Realtek USB LAN
'@ -split "`n"
$tr=(($en -join "`n") -replace 'identifier ','tanımlayıcı' -replace 'description ','açıklama ' -replace 'UEFI: SanDisk Ultra 1.00, Partition 2','EFI USB Device') -split "`n"
$g=@(Girdiler $en); T 'iki girdi' ($g.Count -eq 2)
T 'ada göre' ((UsbGirdisi $g 'SanDisk Ultra USB Device').Id -like '{1111*')
T 'yabancı ad, USB yazmıyor -> boş' (-not (UsbGirdisi $g 'Kingston DataTraveler'))
$h=@(Girdiler $tr); T 'Türkçe, genel USB adı' ((UsbGirdisi $h 'Kingston DataTraveler').Id -like '{1111*')
$iki=$h+[pscustomobject]@{Id='{3}';Metin='UEFI: USB Hard Drive'}; T 'iki USB -> boş' (-not (UsbGirdisi $iki 'Kingston DataTraveler'))
T 'bitlocker' ((Olcumler @('  TPM:','    PCR Doğrulama Profili:','      7, 11','   (Güvenli Önyükleme)')) -eq '7,11')
T 'bitlocker yok' (-not (Olcumler @('ERROR: 1','  Numerical')))
$b=New-Object byte[] 4096; [Text.Encoding]::ASCII.GetBytes('.CD001').CopyTo($b,0); [Text.Encoding]::ASCII.GetBytes('CANOS'.PadRight(32)).CopyTo($b,40); T 'CAN OS tanındı' (CanosMu $b); T 'boş disk tanınmadı' (-not (CanosMu (New-Object byte[] 4096)))
