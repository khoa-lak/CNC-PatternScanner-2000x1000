# -*- coding: utf-8 -*-
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "   TRO LY CAI DAT BO ROCKCHIP LUCKFOX RV1106 (CHO NGUOI MOI)     " -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

# Tu dong phat hien card mang USB Remote NDIS cua Luckfox va dat IP tinh 172.32.0.70
$rndis = Get-NetAdapter | Where-Object { $_.InterfaceDescription -match "Remote NDIS" -and $_.Status -eq "Up" } | Select-Object -First 1
if ($rndis) {
    $curIps = (Get-NetIPAddress -InterfaceIndex $rndis.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress
    if ($curIps -notcontains "172.32.0.70") {
        Write-Host "`n[TU DONG] Phat hien bo Luckfox tren card '$($rndis.Name)' ($($rndis.InterfaceDescription))!" -ForegroundColor Yellow
        Write-Host "-> Dang tu dong dat IP tinh 172.32.0.70 (Subnet 255.255.0.0) cho Windows..." -ForegroundColor Cyan
        try {
            & netsh interface ipv4 set address name="$($rndis.Name)" static 172.32.0.70 255.255.0.0 | Out-Null
            Start-Sleep -Seconds 2
            Write-Host "[OK] Da dat xong IP 172.32.0.70 cho '$($rndis.Name)'!" -ForegroundColor Green
        } catch {
            Write-Host "[CHU Y] Khong tu dat duoc IP: $_" -ForegroundColor Red
        }
    } else {
        Write-Host "`n[OK] Card '$($rndis.Name)' da co san IP 172.32.0.70!" -ForegroundColor Green
    }
}

Write-Host ""
$defaultIp = "172.32.0.93"
$ipInput = Read-Host "Nhap dia chi IP cua bo Luckfox (Nhan Enter luon de dung IP USB [$defaultIp], hoac nhap IP WiFi/LAN)"
$BoardIp = if ([string]::IsNullOrWhiteSpace($ipInput)) { $defaultIp } else { $ipInput.Trim() }

while ($true) {
    Write-Host ""
    Write-Host "----------------- MENU THAO TAC (IP: $BoardIp) -----------------" -ForegroundColor Yellow
    Write-Host " [1] Kiem tra ket noi mang & Camera RTSP (rtsp://$BoardIp/live/0)"
    Write-Host " [2] Mo 'luckfox-config' tren bo (Tat PWM/SPI & Xem/Dat IP LAN)"
    Write-Host " [3] Cai dat tu dong phan mem dieu khien CNC len bo Luckfox (1 click)"
    Write-Host " [4] Test bat/tat thu Relay Den Vong LED (GPIO 59) tren bo"
    Write-Host " [5] Doi dia chi IP khac"
    Write-Host " [0] Thoat"
    Write-Host "-----------------------------------------------------------------" -ForegroundColor Yellow
    $choice = Read-Host "Chon so [0-5]"

    switch ($choice) {
        "1" {
            Write-Host "`n-> Dang kiem tra ket noi Ping toi $BoardIp ..." -ForegroundColor Cyan
            if (Test-Connection -ComputerName $BoardIp -Count 2 -Quiet) {
                Write-Host "[OK] Ket noi mang toi bo Luckfox ($BoardIp) THANH CONG 100%!" -ForegroundColor Green
                $tcp = New-Object System.Net.Sockets.TcpClient
                try {
                    $ar = $tcp.BeginConnect($BoardIp, 554, $null, $null)
                    if ($ar.AsyncWaitHandle.WaitOne(1000, $false)) {
                        Write-Host "[OK] Camera RTSP (Cong 554) DANG PHAT HINH! Mo LAK Studio -> Bam 'Xem Cam' la thay hinh ngay!" -ForegroundColor Green
                    } else {
                        Write-Host "[CHU Y] Chua thay cong Camera 554 mo (kiem tra da cam camera SC3336 20-pin truoc khi bat nguon chua)." -ForegroundColor Yellow
                    }
                } finally {
                    $tcp.Close()
                }
            } else {
                Write-Host "[LOI] Chua Ping duoc $BoardIp! Hay rut cap USB-C ra cam lai hoac tat tam Firewall." -ForegroundColor Red
            }
        }
        "2" {
            Write-Host "`n-> Dang mo 'luckfox-config' qua SSH..." -ForegroundColor Cyan
            Write-Host "   * Neu hoi (yes/no)? -> go: yes  roi Enter" -ForegroundColor Yellow
            Write-Host "   * Khi hoi password: -> go: luckfox  roi Enter (go mat khau se khong hien chu, cu go xong nhan Enter!)" -ForegroundColor Yellow
            ssh -o StrictHostKeyChecking=accept-new -t "root@$BoardIp" "luckfox-config"
        }
        "3" {
            Write-Host "`n-> Dang day phan mem dieu khien CNC len bo Luckfox ($BoardIp)..." -ForegroundColor Cyan
            Write-Host "   (Moi lan hoi password, ban cu go: luckfox  roi nhan Enter)" -ForegroundColor Yellow
            & "$ScriptDir\deploy_to_board.ps1" -Board luckfox_rv1106 -HostIp $BoardIp -User root
        }
        "4" {
            Write-Host "`n-> Dang bat thu Relay Den Vong LED (GPIO 59) trong 2 giay roi tat (password: luckfox)..." -ForegroundColor Cyan
            ssh -o StrictHostKeyChecking=accept-new "root@$BoardIp" "echo 59 > /sys/class/gpio/export 2>/dev/null; echo out > /sys/class/gpio/gpio59/direction; echo 1 > /sys/class/gpio/gpio59/value; sleep 2; echo 0 > /sys/class/gpio/gpio59/value"
            Write-Host "[XONG] Da gui lenh bat/tat thu GPIO 59!" -ForegroundColor Green
        }
        "5" {
            $newIp = Read-Host "Nhap IP moi cua bo Luckfox"
            if (-not [string]::IsNullOrWhiteSpace($newIp)) { $BoardIp = $newIp.Trim() }
        }
        "0" { exit 0 }
    }
}
