$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $python) {
    Write-Host '没有找到 Python。请先安装 Python 3.10 或更新版本。' -ForegroundColor Red
    Read-Host '按回车退出'
    exit 1
}

$securePassword = $null
$passwordPointer = [IntPtr]::Zero
$setPasswordHere = [string]::IsNullOrWhiteSpace($env:SPEEDTEST_PASSWORD)
try {
    if ($setPasswordHere) {
        do {
            $securePassword = Read-Host '请设置测速服务密码（输入内容不会显示）' -AsSecureString
            if ($securePassword.Length -lt 1) {
                Write-Host '密码不能为空。' -ForegroundColor Yellow
            }
        } while ($securePassword.Length -lt 1)

        $passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
        $env:SPEEDTEST_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    }

    if ($python.Name -eq 'py.exe' -or $python.Name -eq 'py') {
        & $python.Source -3 server.py
    } else {
        & $python.Source server.py
    }
    $pythonExitCode = $LASTEXITCODE
} finally {
    if ($passwordPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    }
    if ($securePassword) {
        $securePassword.Dispose()
    }
    if ($setPasswordHere) {
        Remove-Item Env:SPEEDTEST_PASSWORD -ErrorAction SilentlyContinue
    }
}

if ($null -ne $pythonExitCode) {
    exit $pythonExitCode
}
