# Live test (Windows PowerShell): asks the toolbox for trains; the job runs in THIS laptop's Chrome extension.
# Needs an AGENT token (web app -> Agents -> Create agent token). Typed at the prompt, never saved.
$Url = if ($env:TOOLBOX_URL) { $env:TOOLBOX_URL } else { "https://toolbox.rolandvan.com" }
$Secure = Read-Host "Agent token" -AsSecureString
$At = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure))
$Body = @{ from = "Wien Hbf"; to = "Salzburg Hbf"; datetime = (Get-Date).AddDays(1).ToString("yyyy-MM-dd") + "T09:00" } | ConvertTo-Json
$R = Invoke-RestMethod -Method Post -Uri "$Url/agent/tools/oebb_search_connections" -TimeoutSec 60 `
  -Headers @{ Authorization = "Bearer $At" } -ContentType "application/json" -Body $Body
"$($R.status) | $($R.say)"
