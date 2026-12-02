param(
    [Parameter(Mandatory=$true)][string]$Build,
    [Parameter(Mandatory=$true)][string]$Compiler,
    [Parameter(Mandatory=$true)][string]$Package
)
$ErrorActionPreference='Stop'
$buildPath=(Resolve-Path -LiteralPath $Build).Path
$packagePath=[IO.Path]::GetFullPath($Package)
if (!(Test-Path -LiteralPath (Join-Path $buildPath 'King校正.exe'))) {throw "应用路径无效"}
python "$PSScriptRoot/notices.py" $buildPath
if ($LASTEXITCODE -ne 0) {throw '许可清单生成失败'}
$manifest=[IO.Path]::GetTempFileName()
try {
    $lines=@(foreach ($file in (Get-ChildItem -LiteralPath $buildPath -Recurse -File)) {
        $rel=$file.FullName.Substring($buildPath.Length+1).Replace('$','$$')
        'Delete "$INSTDIR\1.1\'+$rel+'"'
    })
    $lines+=@(foreach ($subdir in (Get-ChildItem -LiteralPath $buildPath -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending)) {
        $rel=$subdir.FullName.Substring($buildPath.Length+1).Replace('$','$$')
        'RMDir "$INSTDIR\1.1\'+$rel+'"'
    })
    $lines+='RMDir "$INSTDIR\1.1"'
    [IO.File]::WriteAllLines($manifest,$lines,[Text.UTF8Encoding]::new($true))
    & $Compiler /V2 "/DBUILD=$buildPath" "/DPACKAGE=$packagePath" "/DMANIFEST=$manifest" "$PSScriptRoot/KingSetup.nsi"
    if ($LASTEXITCODE -ne 0) {throw '安装包编译失败'}
} finally {Remove-Item -LiteralPath $manifest}
