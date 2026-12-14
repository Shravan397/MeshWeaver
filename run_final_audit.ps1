
$ErrorActionPreference = "Continue"

$root = "C:\D Drive\MeshWeaver"
Set-Location $root

$report = Join-Path $root "MESHWEAVER_FINAL_AUDIT.txt"
$archive = Join-Path $root "MESHWEAVER_FINAL_AUDIT.zip"

Start-Transcript -Path $report -Force

Write-Output "========== MESHWEAVER FINAL PROJECT AUDIT =========="
Write-Output "Date: $(Get-Date -Format o)"
Write-Output "Project: $root"

Write-Output "`n========== 1. ENVIRONMENT =========="
python --version
python -m pip --version
git --version

Write-Output "`n========== 2. GIT STATUS =========="
git status --short --branch
git branch -vv
git remote -v

Write-Output "`n========== 3. RECENT COMMITS =========="
git log --all --graph --decorate --oneline -40

Write-Output "`n========== 4. BRANCH REFERENCES =========="
git show-ref --heads --tags
git branch -r

Write-Output "`n========== 5. OPEN PULL REQUESTS =========="
if (Get-Command gh -ErrorAction SilentlyContinue) {
    gh pr list --state open --limit 50
    gh pr status
} else {
    Write-Output "GitHub CLI unavailable."
}

Write-Output "`n========== 6. PROJECT ROOT FILES =========="
Get-ChildItem -Force |
    Select-Object Mode, Length, Name |
    Format-Table -AutoSize

$exclude = '\\(\.git|\.venv|__pycache__|\.pytest_cache|\.ruff_cache|node_modules|dist|build)\\'

$files = Get-ChildItem -Recurse -File -Force |
    Where-Object {
        $_.FullName -notmatch $exclude -and
        $_.Extension -notin @(".pyc", ".pyo")
    }

Write-Output "`n========== 7. COMPLETE PROJECT INVENTORY =========="
$files | ForEach-Object {
    $_.FullName.Substring($root.Length + 1)
}

Write-Output "`n========== 8. PROJECT CONFIGURATION =========="

$rootFiles = @(
    "pyproject.toml",
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "requirements.txt",
    "requirements-dev.txt",
    "setup.cfg",
    "tox.ini",
    "pytest.ini",
    ".gitignore",
    ".github/workflows/ci.yml"
)

foreach ($f in $rootFiles) {
    $p = Join-Path $root $f

    if (Test-Path $p -PathType Leaf) {
        Write-Output "`n----- $f -----"
        Get-Content $p
    }
}

Write-Output "`n========== 9. GIT CHANGE SUMMARY =========="
git diff --stat
git diff --cached --stat

Write-Output "`n========== 10. UNCOMMITTED SOURCE CHANGES =========="
git diff -- src tests pyproject.toml README.md

Write-Output "`n========== 11. SOURCE, TESTS AND DOCUMENTATION =========="

$sourceFiles = $files | Where-Object {
    (
        $_.FullName -match '\\(src|tests|scripts|docs)\\' -or
        $_.Name -match '^(pyproject\.toml|README\.md|requirements.*\.txt|pytest\.ini|tox\.ini|setup\.cfg)$'
    ) -and
    $_.Extension -in @(
        ".py", ".toml", ".md", ".txt",
        ".yml", ".yaml", ".json"
    )
}

foreach ($f in $sourceFiles) {
    Write-Output "`n----- FILE: $($f.FullName.Substring($root.Length + 1)) -----"
    Get-Content $f.FullName
}

Write-Output "`n========== 12. INSTALLED DEPENDENCIES =========="
python -m pip list

Write-Output "`n========== 13. COMPLETE TEST SUITE =========="
python -m pytest -q
Write-Output "PYTEST EXIT CODE: $LASTEXITCODE"

Write-Output "`n========== 14. RUFF CHECK =========="
python -m ruff check .
Write-Output "RUFF EXIT CODE: $LASTEXITCODE"

Write-Output "`n========== 15. PATCH WHITESPACE CHECK =========="
git diff --check
Write-Output "DIFF CHECK EXIT CODE: $LASTEXITCODE"

Write-Output "`n========== AUDIT COLLECTION COMPLETE =========="

Stop-Transcript

Write-Output "`n========== CREATING AUDIT ARCHIVE =========="

if (Test-Path $archive) {
    Remove-Item $archive -Force
}

Add-Type -AssemblyName System.IO.Compression

$zip = [System.IO.Compression.ZipFile]::Open(
    $archive,
    [System.IO.Compression.ZipArchiveMode]::Create
)

try {
    $packageFiles = Get-ChildItem -Recurse -File -Force |
        Where-Object {
            $_.FullName -notmatch $exclude -and
            $_.FullName -ne $report -and
            $_.FullName -ne $archive -and
            $_.Extension -notin @(
                ".pyc", ".pyo", ".pem", ".key",
                ".p12", ".pfx"
            ) -and
            $_.Name -notmatch '^\.env($|\.)'
        }

    foreach ($f in $packageFiles) {
        $relative = $f.FullName.Substring(
            $root.Length + 1
        ).Replace('\', '/')

        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
            $zip,
            $f.FullName,
            $relative,
            [System.IO.Compression.CompressionLevel]::Optimal
        ) | Out-Null
    }

    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
        $zip,
        $report,
        "MESHWEAVER_FINAL_AUDIT.txt",
        [System.IO.Compression.CompressionLevel]::Optimal
    ) | Out-Null
}
finally {
    $zip.Dispose()
}

Write-Output "`n========== FINAL AUDIT FILES =========="
Get-Item $report, $archive |
    Format-Table Name, Length, LastWriteTime -AutoSize
