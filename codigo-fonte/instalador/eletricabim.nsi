; SPDX-License-Identifier: GPL-3.0-or-later
; Instalador por usuário (sem senha de administrador). Gerado por construir.py.
Unicode true
!include "MUI2.nsh"

!define NOME "EletricaBIM"
!define PROGID "EletricaBIM.Projeto"
!define CHAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\EletricaBIM"

Name "${NOME} ${VERSAO} (prévia)"
OutFile "${SAIDA}"
; pasta fixa, sem página de escolha: o desinstalador nunca apaga pastas do usuário
InstallDir "$LOCALAPPDATA\Programs\EletricaBIM"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!define MUI_ICON "${ORIGEM}\eletricabim.ico"
!define MUI_UNICON "${ORIGEM}\eletricabim.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\EletricaBIM.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o EletricaBIM"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${ORIGEM}\licencas\GPL-3.0.txt"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

Section "Programa"
  ; reinstalação: apaga só as pastas que pertencem ao programa
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\licencas"
  SetOutPath "$INSTDIR"
  File /r "${ORIGEM}\*.*"
  WriteUninstaller "$INSTDIR\desinstalar.exe"

  CreateShortCut "$SMPROGRAMS\${NOME}.lnk" "$INSTDIR\EletricaBIM.exe"
  CreateShortCut "$DESKTOP\${NOME}.lnk" "$INSTDIR\EletricaBIM.exe"

  WriteRegStr HKCU "Software\Classes\.ebim" "" "${PROGID}"
  WriteRegStr HKCU "Software\Classes\${PROGID}" "" "Projeto do EletricaBIM"
  WriteRegStr HKCU "Software\Classes\${PROGID}\DefaultIcon" "" "$INSTDIR\eletricabim.ico"
  WriteRegStr HKCU "Software\Classes\${PROGID}\shell\open\command" "" '"$INSTDIR\EletricaBIM.exe" "%1"'

  WriteRegStr HKCU "${CHAVE}" "DisplayName" "${NOME}"
  WriteRegStr HKCU "${CHAVE}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE}" "DisplayIcon" "$INSTDIR\eletricabim.ico"
  WriteRegStr HKCU "${CHAVE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CHAVE}" "UninstallString" '"$INSTDIR\desinstalar.exe"'
  WriteRegStr HKCU "${CHAVE}" "QuietUninstallString" '"$INSTDIR\desinstalar.exe" /S'
  WriteRegDWORD HKCU "${CHAVE}" "EstimatedSize" ${TAMANHO}
  WriteRegDWORD HKCU "${CHAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE}" "NoRepair" 1
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section "Uninstall"
  ; só arquivos do programa. Projetos e dados em %APPDATA%\EletricaBIM não são tocados.
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\licencas"
  Delete "$INSTDIR\EletricaBIM.exe"
  Delete "$INSTDIR\eletricabim.ico"
  Delete "$INSTDIR\codigo-fonte.zip"
  Delete "$INSTDIR\desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NOME}.lnk"
  Delete "$DESKTOP\${NOME}.lnk"
  ReadRegStr $0 HKCU "Software\Classes\.ebim" ""
  StrCmp $0 "${PROGID}" 0 +2
  DeleteRegKey HKCU "Software\Classes\.ebim"
  DeleteRegKey HKCU "Software\Classes\${PROGID}"
  DeleteRegKey HKCU "${CHAVE}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd
