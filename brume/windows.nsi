Unicode true
!include "MUI2.nsh"
!include "WinVer.nsh"
!include "x64.nsh"

Name "Brume ${VERSION}"
OutFile "${OUTPUT}"
InstallDir "$PROFILE\Brume"
RequestExecutionLevel user
ManifestDPIAware true
CRCCheck force
SetCompressor /SOLID lzma
SetCompressorDictSize 32
BrandingText "Brume  ${VERSION}  ·  ${ARCH}"
VIProductVersion "${NUMERIC_VERSION}"
VIAddVersionKey "ProductName" "Brume"
VIAddVersionKey "FileDescription" "Brume Portable Installer"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Brume contributors and upstream authors"

!define MUI_ICON "brume.ico"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "header.bmp"
!define MUI_ABORTWARNING
!define MUI_DIRECTORYPAGE_TEXT_TOP "Choose a new, empty folder for Brume and its private profile. Keep the folder outside cloud storage. Updates are manual."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckFolder
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "Brume is ready"
!define MUI_FINISHPAGE_TEXT "Open Brume.exe in the folder you selected. Allow time for Tor to connect, then choose Check Tor on the start page."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Brume.exe"
!define MUI_FINISHPAGE_SHOWREADME
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Add Brume to my Start menu"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION AddShortcut
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP|MB_OK "Brume requires Windows 10 or later." /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
!ifdef X64
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP|MB_OK "Use the 32-bit Brume package on this PC." /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
!endif
FunctionEnd

Function CheckFolder
  FindFirst $0 $1 "$INSTDIR\*"
  ${While} $1 != ""
    ${If} $1 != "."
    ${AndIf} $1 != ".."
      FindClose $0
      MessageBox MB_ICONSTOP|MB_OK "This folder already contains files. Choose an empty folder to protect your existing data." /SD IDOK
      SetErrorLevel 2
      Abort
    ${EndIf}
    FindNext $0 $1
  ${EndWhile}
  FindClose $0
  SetErrorLevel 0
FunctionEnd

Function AddShortcut
  CreateShortCut "$SMPROGRAMS\Brume.lnk" "$INSTDIR\Brume.exe"
FunctionEnd

Section "Brume"
  Call CheckFolder
  SetOutPath "$INSTDIR"
  SetOverwrite off
  File /r "Brume\*"
  CreateDirectory "$INSTDIR\Browser\TorBrowser\Data\Tor"
SectionEnd
