Unicode true
RequestExecutionLevel user
VIProductVersion "1.3.0.0"
VIAddVersionKey "ProductName" "ipad desktop"
VIAddVersionKey "FileDescription" "ipad desktop Setup (Windows x64)"
VIAddVersionKey "FileVersion" "1.3.0.0"
VIAddVersionKey "ProductVersion" "1.3.0-beta.1"
VIAddVersionKey "LegalCopyright" "ipad desktop contributors"
Name "ipad desktop"
OutFile "build\ipad-desktop-Setup-1.3.0-beta.1-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\ipad-desktop"
SetCompressor /SOLID lzma
Icon "build\stage\app.ico"
!include MUI2.nsh
!include x64.nsh
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ipad-desktop"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\runtime\pythonw.exe"
!define MUI_FINISHPAGE_RUN_FUNCTION RunApp
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${If} ${RunningX64}
  ${Else}
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR"
  IfFileExists "$INSTDIR\Uninstall.exe" 0 +2
  ExecWait '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\manager.py" --stop'
  File /r "build\stage\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\ipad desktop.lnk" "$INSTDIR\runtime\pythonw.exe" '"$INSTDIR\manager.py"' "$INSTDIR\app.ico"
  CreateShortcut "$SMPROGRAMS\ipad desktop.lnk" "$INSTDIR\runtime\pythonw.exe" '"$INSTDIR\manager.py"' "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "ipad desktop"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "1.3.0-beta.1"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  ExecWait '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\manager.py" --stop'
  Delete "$DESKTOP\ipad desktop.lnk"
  Delete "$SMPROGRAMS\ipad desktop.lnk"
  DeleteRegKey HKCU "${KEY}"
  Delete "$INSTDIR\runtime\__pycache__\sitecustomize.cpython-314.pyc"
  RMDir "$INSTDIR\runtime\__pycache__"
  !include "build\remove.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd

Function RunApp
  Exec '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\manager.py"'
FunctionEnd

