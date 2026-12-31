param(
    [string]$KeycloakHome = 'D:\DevTools\keycloak-26.8.2',
    [int]$Port = 8081
)

$ErrorActionPreference = 'Stop'
$kc = Join-Path $KeycloakHome 'bin\kc.bat'
if (-not (Test-Path -LiteralPath $kc -PathType Leaf)) {
    throw "Keycloak executable not found at '$kc'. Pass -KeycloakHome with the directory that contains bin\kc.bat."
}

$envFile = Join-Path (Split-Path -Parent $PSScriptRoot) '.env'
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw "Repository .env file not found at '$envFile'."
}
$issuerLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^INVOICETRUTH_OIDC_ISSUER=' } | Select-Object -First 1
$issuer = if ($issuerLine) { ($issuerLine -replace '^INVOICETRUTH_OIDC_ISSUER=', '').Trim() } else { '' }
if (-not $issuer.StartsWith("http://127.0.0.1:$Port/realms/")) {
    throw "Expected a local Keycloak realm issuer at http://127.0.0.1:$Port/realms/<realm>; check INVOICETRUTH_OIDC_ISSUER in .env."
}

$logDir = Join-Path (Split-Path -Parent $PSScriptRoot) '.local-data\logs\keycloak'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$dataDir = Join-Path (Split-Path -Parent $PSScriptRoot) '.local-data\keycloak-data'
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
$stdout = Join-Path $logDir 'keycloak.stdout.log'
$stderr = Join-Path $logDir 'keycloak.stderr.log'
$mailboxStdout = Join-Path $logDir 'mailbox.stdout.log'
$mailboxStderr = Join-Path $logDir 'mailbox.stderr.log'
$adminPasswordPath = Join-Path (Split-Path -Parent $PSScriptRoot) '.local-data\keycloak-admin.secret'

if (-not (Test-Path -LiteralPath $adminPasswordPath -PathType Leaf)) {
    $randomBytes = New-Object byte[] 32
    $randomGenerator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $randomGenerator.GetBytes($randomBytes) } finally { $randomGenerator.Dispose() }
    $adminPassword = [Convert]::ToBase64String($randomBytes).TrimEnd('=').Replace('+', 'A').Replace('/', 'B')
    [IO.File]::WriteAllText($adminPasswordPath, $adminPassword, [Text.UTF8Encoding]::new($false))
} else {
    $adminPassword = [IO.File]::ReadAllText($adminPasswordPath).Trim()
}
$adminUsername = 'invoicetruth-local-admin'

function Test-LocalPort([int] $LocalPort) {
    $client = [Net.Sockets.TcpClient]::new()
    try {
        $client.Connect('127.0.0.1', $LocalPort)
        return $client.Connected
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

if (-not (Test-LocalPort 1025) -or -not (Test-LocalPort 8025)) {
    $python = Join-Path (Split-Path -Parent $PSScriptRoot) 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        $pythonCommand = Get-Command python.exe -ErrorAction Stop | Select-Object -First 1
        $python = $pythonCommand.Source
    }
    $mailboxScript = Join-Path $PSScriptRoot 'local-mailbox.py'
    $mailboxProcess = Start-Process -FilePath $python `
        -ArgumentList @('"' + $mailboxScript + '"') `
        -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
        -WindowStyle Hidden `
        -RedirectStandardOutput $mailboxStdout `
        -RedirectStandardError $mailboxStderr `
        -PassThru
    Write-Host "Started local email mailbox process $($mailboxProcess.Id) at http://127.0.0.1:8025."
}

# Keycloak's bundled H2 database is read-only under the installation directory
# on some Windows setups. Keep the local database in the writable repository
# data directory instead. The connection URL uses a relative path because H2
# URLs do not reliably preserve spaces in Windows paths.
if ($env:JAVA_HOME -and (Test-Path -LiteralPath (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
    $javaHome = $env:JAVA_HOME
} else {
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $javaSettings = & java.exe -XshowSettings:properties -version 2>&1
    $ErrorActionPreference = $previousErrorActionPreference
    $javaHomeLine = $javaSettings |
        Select-String -Pattern '^\s*java\.home\s*=\s*(.+)$' |
        Select-Object -First 1
    if (-not $javaHomeLine -or -not (Test-Path -LiteralPath (Join-Path $javaHomeLine.Matches[0].Groups[1].Value.Trim() 'bin\java.exe'))) {
        throw 'A working Java installation with bin\java.exe is required to run local Keycloak.'
    }
    $javaHome = $javaHomeLine.Matches[0].Groups[1].Value.Trim()
}
$env:JAVA_HOME = $javaHome
$env:PATH = (Join-Path $javaHome 'bin') + [IO.Path]::PathSeparator + $env:PATH
$dbUrl = 'jdbc:h2:file:./.local-data/keycloak-data/keycloakdb;AUTO_SERVER=TRUE;NON_KEYWORDS=VALUE'

$existing = Test-LocalPort $Port
if (-not $existing) {
    $env:KC_BOOTSTRAP_ADMIN_USERNAME = $adminUsername
    $env:KC_BOOTSTRAP_ADMIN_PASSWORD = $adminPassword
    $bootstrapCommand = '/d /s /c ""{0}" bootstrap-admin user --optimized --username:env KC_BOOTSTRAP_ADMIN_USERNAME --password:env KC_BOOTSTRAP_ADMIN_PASSWORD --no-prompt --db-url="{1}""' -f $kc, $dbUrl
    $bootstrapProcess = Start-Process -FilePath $env:ComSpec `
        -ArgumentList $bootstrapCommand `
        -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'keycloak-admin-bootstrap.stdout.log') `
        -RedirectStandardError (Join-Path $logDir 'keycloak-admin-bootstrap.stderr.log') `
        -Wait `
        -PassThru
    Remove-Item Env:KC_BOOTSTRAP_ADMIN_USERNAME -ErrorAction SilentlyContinue
    Remove-Item Env:KC_BOOTSTRAP_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    if ($bootstrapProcess.ExitCode -ne 0) {
        Write-Host 'Temporary admin bootstrap returned non-zero; the script will verify existing local admin access after startup.'
    }
    $commandLine = '/d /s /c ""{0}" start-dev --http-port={1} --http-host=127.0.0.1 --db-url="{2}""' -f $kc, $Port, $dbUrl
    $process = Start-Process -FilePath $env:ComSpec `
        -ArgumentList $commandLine `
        -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -PassThru
    Write-Host "Started local Keycloak process $($process.Id); logs: $logDir"
} else {
    Write-Host "A local listener already owns port $Port; checking the configured realm."
}

$discoveryUri = $issuer.TrimEnd('/') + '/.well-known/openid-configuration'
$discoveryVerified = $false
$deadline = (Get-Date).AddSeconds(60)
do {
    try {
        $discovery = Invoke-RestMethod -Uri $discoveryUri -TimeoutSec 3
        if ($discovery.issuer -ne $issuer) {
            throw "Discovery issuer mismatch. Expected '$issuer'."
        }
        if (-not $discovery.authorization_endpoint -or -not $discovery.token_endpoint -or -not $discovery.jwks_uri) {
            throw 'Keycloak discovery is missing a required OIDC endpoint.'
        }
        Write-Host "OIDC discovery verified: $discoveryUri"
        $discoveryVerified = $true
        break
    } catch {
        Start-Sleep -Seconds 2
    }
} while ((Get-Date) -lt $deadline)

if (-not $discoveryVerified) {
    throw "Keycloak did not publish the configured realm within 60 seconds. Check logs under '$logDir' and confirm the realm exists."
}

$tokenResponse = Invoke-RestMethod `
    -Method Post `
    -Uri ($issuer.Substring(0, $issuer.IndexOf('/realms/')) + '/realms/master/protocol/openid-connect/token') `
    -ContentType 'application/x-www-form-urlencoded' `
    -Body @{
        grant_type = 'password'
        client_id = 'admin-cli'
        username = $adminUsername
        password = $adminPassword
    } `
    -TimeoutSec 10
$headers = @{ Authorization = 'Bearer ' + $tokenResponse.access_token }
$realmName = $issuer.Substring($issuer.LastIndexOf('/') + 1)
$realmUrl = $issuer.Substring(0, $issuer.IndexOf('/realms/')) + '/admin/realms/' + $realmName
$realm = Invoke-RestMethod -Uri $realmUrl -Headers $headers -TimeoutSec 10
$realm.resetPasswordAllowed = $true
$realm.otpPolicyType = 'totp'
$realm.otpPolicyAlgorithm = 'HmacSHA1'
$realm.otpPolicyDigits = 6
$realm.otpPolicyPeriod = 30
$realm.smtpServer = @{
    host = '127.0.0.1'
    port = '1025'
    from = 'no-reply@local.invoicetruth'
    auth = 'false'
    ssl = 'false'
    starttls = 'false'
}
Invoke-RestMethod -Method Put -Uri $realmUrl -Headers $headers -ContentType 'application/json' -Body ($realm | ConvertTo-Json -Depth 100) -TimeoutSec 10 | Out-Null

$totpActionUrl = $realmUrl + '/authentication/required-actions/CONFIGURE_TOTP'
$totpAction = Invoke-RestMethod -Uri $totpActionUrl -Headers $headers -TimeoutSec 10
$totpAction.enabled = $true
Invoke-RestMethod -Method Put -Uri $totpActionUrl -Headers $headers -ContentType 'application/json' -Body ($totpAction | ConvertTo-Json -Depth 20) -TimeoutSec 10 | Out-Null

Write-Host 'Local recovery is enabled and delivers reset links to http://127.0.0.1:8025.'
$accountUrl = $issuer.TrimEnd('/') + '/account/'
Write-Host "The Keycloak account console supports TOTP setup at: $accountUrl"
