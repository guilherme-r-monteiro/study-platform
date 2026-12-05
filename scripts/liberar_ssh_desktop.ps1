# Libera o SSH deste computador SÓ para o notebook da plataforma PSCPP, e só pela rede Tailscale.
# Rodar uma vez, no PowerShell como Administrador:  irm http://pscpp/remoto/ssh.ps1 | iex
# Desfazer: Stop-Service sshd; Set-Service sshd -StartupType Disabled
$ErrorActionPreference = 'Stop'
$chave = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGg2W4DonXOTSyONAGmShC5NTvQSR+mjejZ4HN+JfVhk pscpp-notebook'
Write-Host 'Instalando o servidor OpenSSH do Windows…'
if ((Get-WindowsCapability -Online -Name 'OpenSSH.Server*').State -ne 'Installed') {
    Add-WindowsCapability -Online -Name 'OpenSSH.Server~~~~0.0.1.0' | Out-Null
}
Set-Service sshd -StartupType Automatic
Start-Service sshd
# PowerShell como shell padrão do SSH
New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -Value "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -PropertyType String -Force | Out-Null
# chave autorizada (conta de administrador usa o arquivo global)
$f = "$env:ProgramData\ssh\administrators_authorized_keys"
if (-not (Test-Path $f) -or -not (Select-String -Path $f -SimpleMatch $chave -Quiet)) { Add-Content -Path $f -Value $chave -Encoding ascii }
icacls $f /inheritance:r /grant '*S-1-5-32-544:F' /grant '*S-1-5-18:F' | Out-Null
# só senha não: login apenas por chave
$cfg = "$env:ProgramData\ssh\sshd_config"
if (-not (Select-String -Path $cfg -Pattern '^PasswordAuthentication no' -Quiet)) { Add-Content -Path $cfg -Value 'PasswordAuthentication no' -Encoding ascii }
Restart-Service sshd
# firewall: porta 22 só para a faixa do Tailscale (100.64.0.0/10)
Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue | Disable-NetFirewallRule
if (-not (Get-NetFirewallRule -Name 'sshd-tailscale' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name 'sshd-tailscale' -DisplayName 'OpenSSH (só Tailscale)' -Direction Inbound -Protocol TCP -LocalPort 22 -RemoteAddress 100.64.0.0/10 -Action Allow | Out-Null
}
Write-Host "Pronto. Usuário: $env:USERNAME" -ForegroundColor Green
