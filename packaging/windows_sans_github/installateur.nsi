; Installateur Windows de TrailMaster Pro 109 (NSIS, fabriqué sous Linux).
; Installation dans le dossier de l'utilisateur : pas besoin d'être administrateur.
; Les données (base, photos) restent dans %APPDATA%\TrailMaster Pro et ne sont jamais touchées.
Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64
!include "MUI2.nsh"

!define NOM "TrailMaster Pro"
!define VERSION "109"
!define CLE "Software\Microsoft\Windows\CurrentVersion\Uninstall\TrailMasterPro"

Name "${NOM} ${VERSION}"
OutFile "dist\TrailMasterPro-${VERSION}-windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\${NOM}"
RequestExecutionLevel user
BrandingText "${NOM} ${VERSION}"
VIProductVersion "109.0.0.0"
VIAddVersionKey /LANG=1036 "ProductName" "${NOM}"
VIAddVersionKey /LANG=1036 "FileDescription" "Installateur de ${NOM} ${VERSION}"
VIAddVersionKey /LANG=1036 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1036 "LegalCopyright" "Logiciel libre (voir LICENSE)"

!define MUI_ICON "icone.ico"
!define MUI_UNICON "icone.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "Ce programme installe ${NOM} ${VERSION} (nouveau design, Survol 3D, Suivi trail…).$\r$\n$\r$\nTes données (base, photos) ne sont pas touchées : elles restent dans ton dossier utilisateur.$\r$\n$\r$\nFerme ${NOM} s'il est ouvert, puis clique sur Suivant."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${NOM}.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Lancer ${NOM}"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "French"

Section "${NOM} (obligatoire)" SecApp
  SectionIn RO
  ; Ancienne version installée par Inno Setup (GitHub) : on la retire d'abord, sans toucher aux données.
  IfFileExists "$INSTDIR\unins000.exe" 0 +3
    ExecWait '"$INSTDIR\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
    Sleep 1500
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  SetOutPath "$INSTDIR"
  File "stage\${NOM}.exe"
  File /r "stage\python"
  File /r "stage\app"
  WriteUninstaller "$INSTDIR\Desinstaller.exe"
  CreateShortcut "$SMPROGRAMS\${NOM}.lnk" "$INSTDIR\${NOM}.exe" "" "$INSTDIR\${NOM}.exe" 0
  WriteRegStr HKCU "${CLE}" "DisplayName" "${NOM}"
  WriteRegStr HKCU "${CLE}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${CLE}" "Publisher" "TrailMaster Pro (open source)"
  WriteRegStr HKCU "${CLE}" "DisplayIcon" "$INSTDIR\${NOM}.exe"
  WriteRegStr HKCU "${CLE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CLE}" "UninstallString" '"$INSTDIR\Desinstaller.exe"'
  WriteRegStr HKCU "${CLE}" "URLInfoAbout" "https://github.com/didail84/trailmaster-pro"
  WriteRegDWORD HKCU "${CLE}" "NoModify" 1
  WriteRegDWORD HKCU "${CLE}" "NoRepair" 1
SectionEnd

Section "Raccourci sur le Bureau" SecBureau
  CreateShortcut "$DESKTOP\${NOM}.lnk" "$INSTDIR\${NOM}.exe" "" "$INSTDIR\${NOM}.exe" 0
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecApp} "Le logiciel et tout ce qu'il lui faut (Python, Qt, moteur de carte)."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecBureau} "Une icône ${NOM} sur le Bureau."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$DESKTOP\${NOM}.lnk"
  Delete "$SMPROGRAMS\${NOM}.lnk"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\${NOM}.exe"
  Delete "$INSTDIR\Desinstaller.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CLE}"
SectionEnd
