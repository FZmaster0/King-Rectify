Unicode true
!ifndef APPDIR
  !define APPDIR "1.2"
!endif

Name "King校正 ${APPDIR}"
OutFile "${PACKAGE}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\KingRectify"
SetCompressor zlib

VIProductVersion "1.2.0.0"
VIAddVersionKey "ProductName" "King校正"
VIAddVersionKey "CompanyName" "FZmaster0"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 FZmaster0"
VIAddVersionKey "FileDescription" "King校正 安装程序"
VIAddVersionKey "FileVersion" "1.2.0"

Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
 SetOutPath "$INSTDIR\${APPDIR}"
 ClearErrors
 File /r "${BUILD}\*"
 IfErrors 0 +2
 Abort "复制程序失败，请关闭运行中的 King校正 后重试。"
 WriteUninstaller "$INSTDIR\卸载.exe"
 CreateShortcut "$DESKTOP\King校正.lnk" "$INSTDIR\${APPDIR}\King校正.exe"
 CreateShortcut "$SMPROGRAMS\King校正.lnk" "$INSTDIR\${APPDIR}\King校正.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify" "DisplayName" "King校正"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify" "DisplayVersion" "1.2.0"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify" "Publisher" "FZmaster0"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify" "DisplayIcon" "$INSTDIR\${APPDIR}\King校正.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify" "UninstallString" '"$INSTDIR\卸载.exe"'
SectionEnd
Section "Uninstall"
 !include "${MANIFEST}"
 Delete "$DESKTOP\King校正.lnk"
 Delete "$SMPROGRAMS\King校正.lnk"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KingRectify"
 Delete "$INSTDIR\卸载.exe"
 RMDir "$INSTDIR"
SectionEnd
