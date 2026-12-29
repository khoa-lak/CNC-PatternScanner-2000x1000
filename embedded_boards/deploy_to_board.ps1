param(
    [ValidateSet("luckfox_rv1106", "raspberry_pi_3")]
    [string]$Board = "luckfox_rv1106",
    [string]$HostIp = "172.32.0.93",
    [string]$User = "root"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== Trien khai LAK Embedded Agent len [$Board] ($User@$HostIp) ===" -ForegroundColor Cyan

if ($Board -eq "luckfox_rv1106") {
    scp -o StrictHostKeyChecking=accept-new "$ScriptDir\lak_board_agent.py" "$ScriptDir\lak_rv1106_daemon.c" "${User}@${HostIp}:/oem/usr/bin/"
    scp -o StrictHostKeyChecking=accept-new "$ScriptDir\S99lak_agent" "${User}@${HostIp}:/etc/init.d/S99lak_agent"
    ssh -o StrictHostKeyChecking=accept-new "${User}@${HostIp}" "chmod +x /etc/init.d/S99lak_agent /oem/usr/bin/lak_board_agent.py && (command -v gcc >/dev/null 2>&1 && gcc -O2 -pthread /oem/usr/bin/lak_rv1106_daemon.c -lm -o /oem/usr/bin/lak_rv1106_daemon || true) && /etc/init.d/S99lak_agent restart"
    Write-Host "Hoan tat! RTSP Cam: rtsp://${HostIp}/live/0 | CNC API: http://${HostIp}:8090/api/status" -ForegroundColor Green
} else {
    ssh "${User}@${HostIp}" "sudo mkdir -p /opt/lak"
    scp "$ScriptDir\lak_board_agent.py" "$ScriptDir\lak-agent.service" "${User}@${HostIp}:/tmp/"
    ssh "${User}@${HostIp}" "sudo mv /tmp/lak_board_agent.py /opt/lak/ && sudo chmod +x /opt/lak/lak_board_agent.py && sudo mv /tmp/lak-agent.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now lak-agent.service"
    Write-Host "Hoan tat! Cam Snapshot: http://${HostIp}:8090/snapshot.jpg | CNC API: http://${HostIp}:8090/api/status" -ForegroundColor Green
}
