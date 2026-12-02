param(
    [Parameter(Mandatory=$true)][string]$Build,
    [Parameter(Mandatory=$true)][string]$Compiler,
    [Parameter(Mandatory=$true)][string]$Package,
    [string]$AppDir='1.2'
)
$ErrorActionPreference='Stop'
$buildPath=(Resolve-Path -LiteralPath $Build).Path
$packagePath=[IO.Path]::GetFullPath($Package)
if (!(Test-Path -LiteralPath (Join-Path $buildPath 'King校正.exe'))) {throw "应用路径无效"}
$python=(Get-Command python -ErrorAction SilentlyContinue)
if (!$python) {throw '找不到 python，可先激活虚拟环境'}
& $python.Source "$PSScriptRoot/notices.py" $buildPath
if ($LASTEXITCODE -ne 0) {throw '许可清单生成失败'}
$manifest=[IO.Path]::GetTempFileName()
try {
    $lines=@(foreach ($file in (Get-ChildItem -LiteralPath $buildPath -Recurse -File)) {
        $rel=$file.FullName.Substring($buildPath.Length+1).Replace('$','$$')
        'Delete "$INSTDIR\'+$AppDir+'\'+$rel+'"'
    })
    $lines+=@(foreach ($subdir in (Get-ChildItem -LiteralPath $buildPath -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending)) {
        $rel=$subdir.FullName.Substring($buildPath.Length+1).Replace('$','$$')
        'RMDir "$INSTDIR\'+$AppDir+'\'+$rel+'"'
    })
    $lines+='RMDir "$INSTDIR\'+$AppDir+'"'
    [IO.File]::WriteAllLines($manifest,$lines,[Text.UTF8Encoding]::new($true))
    & $Compiler /V2 "/DBUILD=$buildPath" "/DPACKAGE=$packagePath" "/DMANIFEST=$manifest" "/DAPPDIR=$AppDir" "$PSScriptRoot/KingSetup.nsi"
    if ($LASTEXITCODE -ne 0) {throw '安装包编译失败'}
} finally {Remove-Item -LiteralPath $manifest}
