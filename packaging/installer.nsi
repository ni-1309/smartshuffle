; Bộ cài Windows cho SmartShuffle (NSIS 3, Unicode).
;   makensis /DVERSION=1.3.1 packaging/installer.nsi
; Đầu vào: dist/SmartShuffle (kết quả PyInstaller). Đầu ra: dist/SmartShuffle-Setup-<VERSION>.exe
Unicode true
!ifndef VERSION
  !define VERSION "1.3.1"
!endif
!define APPNAME "SmartShuffle"
!define DESC "Xáo đề thông minh & chấm trắc nghiệm"
!ifndef SRC
  !define SRC "..\dist\SmartShuffle"
!endif
!ifndef OUTDIR
  !define OUTDIR "..\dist"
!endif
!define UNINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}"

Name "${APPNAME}"
Caption "${APPNAME} ${VERSION} – ${DESC}"
OutFile "${OUTDIR}\SmartShuffle-Setup-${VERSION}.exe"
InstallDir "$PROGRAMFILES64\${APPNAME}"
InstallDirRegKey HKLM "Software\${APPNAME}" "InstallDir"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
BrandingText "${APPNAME} ${VERSION}"

!include "MUI2.nsh"
!define MUI_ICON "smartshuffle.ico"
!define MUI_UNICON "smartshuffle.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\SmartShuffle.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Mở SmartShuffle ngay"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Vietnamese"

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=${LANG_VIETNAMESE} "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=${LANG_VIETNAMESE} "FileDescription" "Bộ cài ${APPNAME}"
VIAddVersionKey /LANG=${LANG_VIETNAMESE} "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_VIETNAMESE} "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_VIETNAMESE} "LegalCopyright" "${APPNAME}"

Section "SmartShuffle" SecMain
  SectionIn RO
  ; đóng bản đang chạy (nếu có) trước khi ghi đè
  nsExec::Exec 'taskkill /F /IM SmartShuffle.exe'
  SetOutPath "$INSTDIR"
  File /r "${SRC}\*.*"
  File "smartshuffle.ico"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\SmartShuffle.exe" "" "$INSTDIR\smartshuffle.ico"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\Gỡ cài đặt ${APPNAME}.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\SmartShuffle.exe" "" "$INSTDIR\smartshuffle.ico"

  ; cho phép điện thoại trong mạng Wi-Fi (Private/Domain) kết nối để gửi kết quả chấm
  nsExec::Exec 'netsh advfirewall firewall delete rule name="${APPNAME}"'
  nsExec::Exec 'netsh advfirewall firewall add rule name="${APPNAME}" dir=in action=allow program="$INSTDIR\SmartShuffle.exe" enable=yes profile=private,domain'

  WriteRegStr HKLM "Software\${APPNAME}" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "${UNINST}" "DisplayName" "${APPNAME} – ${DESC}"
  WriteRegStr HKLM "${UNINST}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${UNINST}" "Publisher" "${APPNAME}"
  WriteRegStr HKLM "${UNINST}" "DisplayIcon" "$INSTDIR\smartshuffle.ico"
  WriteRegStr HKLM "${UNINST}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKLM "${UNINST}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINST}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM SmartShuffle.exe'
  nsExec::Exec 'netsh advfirewall firewall delete rule name="${APPNAME}"'
  Delete "$DESKTOP\${APPNAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APPNAME}"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "${UNINST}"
  DeleteRegKey HKLM "Software\${APPNAME}"
  ; Dữ liệu (đề đã tạo, kết quả chấm) trong %LOCALAPPDATA%\SmartShuffle được giữ lại.
SectionEnd
