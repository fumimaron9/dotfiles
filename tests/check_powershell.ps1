param([Parameter(Mandatory = $true)][string]$Path)

$tokens = $null
$parseErrors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile(
    $Path, [ref]$tokens, [ref]$parseErrors
)
if ($parseErrors.Count -gt 0) {
    foreach ($parseError in $parseErrors) {
        Write-Error "PowerShell syntax error at line $($parseError.Extent.StartLineNumber): $($parseError.ErrorId)"
    }
    exit 1
}
