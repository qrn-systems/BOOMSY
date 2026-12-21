; =====================================================================
;  Installateur Boomsy - QRN Systems (français / anglais)
;  Compilation :  makensis -INPUTCHARSET UTF8 -DSRC=<dossier Boomsy compilé> -DSIGN=<sign.sh> Boomsy.nsi
; =====================================================================
Unicode true
ManifestDPIAware true
ManifestSupportedOS Win10

!define APPNAME   "Boomsy"
!define COMPANY   "QRN Systems"
!define VERSION   "4.5.1"
!define EXENAME   "Boomsy.exe"
!define OLDKEY    "Software\Microsoft\Windows\CurrentVersion\Uninstall\SoundDeck"
!define UNINAME   "Uninstall.exe"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPNAME}"
!define APPKEY    "Software\${COMPANY}\${APPNAME}"
!define RUNKEY    "Software\Microsoft\Windows\CurrentVersion\Run"
!ifndef SRC
  !define SRC "Boomsy"
!endif

Name "${APPNAME}"
OutFile "Boomsy-Setup-${VERSION}.exe"
InstallDir "$PROGRAMFILES64\${COMPANY}\${APPNAME}"
InstallDirRegKey HKLM "${APPKEY}" "InstallDir"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
SetCompressorDictSize 64
BrandingText "${COMPANY}  •  ${APPNAME} ${VERSION}"
ShowInstDetails nevershow
ShowUninstDetails nevershow

!ifdef SIGN
  !finalize   '"${SIGN}" "%1"' = 0
  !uninstfinalize '"${SIGN}" "%1"' = 0
!endif

!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"
!include "dark.nsh"
!addplugindir /x86-unicode "plugins\x86-unicode"

!define MUI_ICON   "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP   "sidebar.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "sidebar.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP   "header.bmp"
!define MUI_HEADERIMAGE_UNBITMAP "header.bmp"
; images jamais étirées par Windows (flou) : SetupGuiInit met celles qui correspondent à l'échelle de l'écran
!define MUI_HEADERIMAGE_BITMAP_NOSTRETCH
!define MUI_HEADERIMAGE_UNBITMAP_NOSTRETCH
!define MUI_WELCOMEFINISHPAGE_BITMAP_STRETCH   NoStretchNoCrop
!define MUI_UNWELCOMEFINISHPAGE_BITMAP_STRETCH NoStretchNoCrop
; style sobre : en-tête, accueil et fin sur fond sombre uni, comme l'app
!define MUI_BGCOLOR   "111318"
!define MUI_TEXTCOLOR "F2F4F8"
!define MUI_HEADER_TRANSPARENT_TEXT
!define MUI_INSTFILESPAGE_COLORS "F2F4F8 111318"
!define MUI_INSTFILESPAGE_PROGRESSBAR "smooth"
!define MUI_ABORTWARNING
!define MUI_ABORTWARNING_TEXT "$(T_AbortWarn)"
!define MUI_UNABORTWARNING
!define MUI_UNABORTWARNING_TEXT "$(T_UnAbortWarn)"
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_COMPONENTSPAGE_TEXT_DESCRIPTION_INFO "$(T_CompDescInfo)"
!define MUI_COMPONENTSPAGE_CHECKBITMAP "checks-dark.bmp"  ; cases à cocher sombres (bleu de l'app)
!define MUI_CUSTOMFUNCTION_GUIINIT   SetupGuiInit
!define MUI_CUSTOMFUNCTION_UNGUIINIT un.SetupGuiInit

; ---- pages
; Les textes standard de Windows (« Cliquez sur… », « Veuillez… ») sont remplacés par les nôtres :
; tutoiement comme dans l'app, phrases plus courtes.
!define MUI_WELCOMEPAGE_TITLE "$(T_WelcomeTitle)"
!define MUI_WELCOMEPAGE_TEXT  "$(T_WelcomeText)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW WelcomeShow
!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_HEADER_TEXT    "$(T_LicHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_LicSub)"
!define MUI_LICENSEPAGE_TEXT_TOP    "$(T_LicTop)"
!define MUI_LICENSEPAGE_TEXT_BOTTOM "$(T_LicBottom)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW DarkPage
!insertmacro MUI_PAGE_LICENSE "$(T_License)"
!define MUI_PAGE_HEADER_TEXT    "$(T_CompHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_CompSub)"
!define MUI_COMPONENTSPAGE_TEXT_TOP      "$(T_CompTop)"
!define MUI_COMPONENTSPAGE_TEXT_COMPLIST "$(T_CompList)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW DarkPage
!insertmacro MUI_PAGE_COMPONENTS
!define MUI_PAGE_HEADER_TEXT    "$(T_DirHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_DirSub)"
!define MUI_DIRECTORYPAGE_TEXT_TOP         "$(T_DirTop)"
!define MUI_DIRECTORYPAGE_TEXT_DESTINATION "$(T_DirDest)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW DarkPage
!insertmacro MUI_PAGE_DIRECTORY
!define MUI_PAGE_HEADER_TEXT    "$(T_InstHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_InstSub)"
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT    "$(T_InstDone)"
!define MUI_INSTFILESPAGE_FINISHHEADER_SUBTEXT "$(T_InstDoneSub)"
!define MUI_INSTFILESPAGE_ABORTHEADER_TEXT     "$(T_InstAbort)"
!define MUI_INSTFILESPAGE_ABORTHEADER_SUBTEXT  "$(T_InstAbortSub)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW DarkPage
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_SHOW FinishShow
!define MUI_FINISHPAGE_TITLE "$(T_FinishTitle)"
!define MUI_FINISHPAGE_TEXT  "$(T_FinishNoVB)"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "$(T_Launch)"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_LINK "$(T_VBLink)"
!define MUI_FINISHPAGE_LINK_LOCATION "https://vb-audio.com/Cable/"
!insertmacro MUI_PAGE_FINISH

!define MUI_WELCOMEPAGE_TITLE "$(T_UnTitle)"
!define MUI_WELCOMEPAGE_TEXT  "$(T_UnText)"
!insertmacro MUI_UNPAGE_WELCOME
!define MUI_PAGE_HEADER_TEXT    "$(T_UnConfHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_UnConfSub)"
!define MUI_UNCONFIRMPAGE_TEXT_TOP      "$(T_UnConfTop)"
!define MUI_UNCONFIRMPAGE_TEXT_LOCATION "$(T_UnConfLoc)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW  un.ConfirmShow
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE un.ConfirmLeave
!insertmacro MUI_UNPAGE_CONFIRM
!define MUI_PAGE_HEADER_TEXT    "$(T_UnInstHead)"
!define MUI_PAGE_HEADER_SUBTEXT "$(T_UnInstSub)"
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT    "$(T_UnInstDone)"
!define MUI_INSTFILESPAGE_FINISHHEADER_SUBTEXT "$(T_UnInstDoneSub)"
; /redef : MUI n'efface pas ces deux-là après la page d'installation (oubli de NSIS)
!define /redef MUI_INSTFILESPAGE_ABORTHEADER_TEXT     "$(T_UnInstAbort)"
!define /redef MUI_INSTFILESPAGE_ABORTHEADER_SUBTEXT  "$(T_UnInstAbortSub)"
!define MUI_PAGE_CUSTOMFUNCTION_SHOW un.DarkPage
!insertmacro MUI_UNPAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_SHOW un.FinishShow
!define MUI_FINISHPAGE_TITLE "$(T_UnFinishTitle)"
!define MUI_FINISHPAGE_TEXT  "$(T_UnFinishKept)"
!insertmacro MUI_UNPAGE_FINISH

; ---- langues : choisies au lancement du setup (anglais par défaut, sinon le dernier choix)
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "French"

; plugin de l'interface sombre (placé en tête de l'archive)
ReserveFile /plugin boomsymusic.dll

LicenseLangString T_License ${LANG_FRENCH}  "licence.txt"
LicenseLangString T_License ${LANG_ENGLISH} "licence_en.txt"

LangString T_WelcomeTitle   ${LANG_FRENCH}  "Bienvenue dans l'installation de ${APPNAME}"
LangString T_WelcomeTitle   ${LANG_ENGLISH} "Welcome to ${APPNAME} Setup"
LangString T_WelcomeText    ${LANG_FRENCH}  "Cet assistant va installer ${APPNAME} ${VERSION} par ${COMPANY}.$\r$\n$\r$\nSoundboard, studio d'effets voix en temps réel, auto-tune, anti-bruit intelligent et envoi direct dans ton chat vocal (Fluxer, TeamSpeak, jeux…).$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_WelcomeText    ${LANG_ENGLISH} "This wizard will install ${APPNAME} ${VERSION} by ${COMPANY}.$\r$\n$\r$\nSoundboard, real-time voice effects studio, auto-tune, smart noise removal, sent straight into your voice chat (Fluxer, TeamSpeak, games…).$\r$\n$\r$\nClick Next to continue."
LangString T_UpdTitle       ${LANG_FRENCH}  "Mise à jour de ${APPNAME}"
LangString T_UpdTitle       ${LANG_ENGLISH} "Update ${APPNAME}"
LangString T_UpdText        ${LANG_FRENCH}  "${APPNAME} $OldVer est déjà installé. Cet assistant va le mettre à jour vers la version ${VERSION}.$\r$\n$\r$\nTes sons, ton board et tes réglages sont gardés.$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_UpdText        ${LANG_ENGLISH} "${APPNAME} $OldVer is already installed. This wizard will update it to version ${VERSION}.$\r$\n$\r$\nYour sounds, board and settings are kept.$\r$\n$\r$\nClick Next to continue."
LangString T_ReinstTitle    ${LANG_FRENCH}  "Réinstaller ${APPNAME}"
LangString T_ReinstTitle    ${LANG_ENGLISH} "Reinstall ${APPNAME}"
LangString T_ReinstText     ${LANG_FRENCH}  "${APPNAME} ${VERSION} est déjà installé. Cet assistant va le réinstaller, ce qui peut régler un souci de fichiers abîmés.$\r$\n$\r$\nTes sons, ton board et tes réglages sont gardés.$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_ReinstText     ${LANG_ENGLISH} "${APPNAME} ${VERSION} is already installed. This wizard will reinstall it, which can fix damaged files.$\r$\n$\r$\nYour sounds, board and settings are kept.$\r$\n$\r$\nClick Next to continue."
LangString T_LicHead        ${LANG_FRENCH}  "Licence"
LangString T_LicHead        ${LANG_ENGLISH} "License"
LangString T_LicSub         ${LANG_FRENCH}  "Lis la licence avant d'installer ${APPNAME}."
LangString T_LicSub         ${LANG_ENGLISH} "Read the license before installing ${APPNAME}."
LangString T_LicTop         ${LANG_FRENCH}  "Fais défiler le texte pour lire la licence en entier."
LangString T_LicTop         ${LANG_ENGLISH} "Scroll down to read the whole license."
LangString T_LicBottom      ${LANG_FRENCH}  "Si tu acceptes la licence, clique sur J'accepte pour continuer."
LangString T_LicBottom      ${LANG_ENGLISH} "If you accept the license, click I Agree to continue."
LangString T_CompHead       ${LANG_FRENCH}  "Composants"
LangString T_CompHead       ${LANG_ENGLISH} "Components"
LangString T_CompSub        ${LANG_FRENCH}  "Choisis ce qui s'installe avec ${APPNAME}."
LangString T_CompSub        ${LANG_ENGLISH} "Choose what gets installed with ${APPNAME}."
LangString T_CompTop        ${LANG_FRENCH}  "Coche ce que tu veux installer, puis clique sur Suivant."
LangString T_CompTop        ${LANG_ENGLISH} "Tick what you want to install, then click Next."
LangString T_CompList       ${LANG_FRENCH}  "À installer :"
LangString T_CompList       ${LANG_ENGLISH} "Install:"
LangString T_CompDescInfo   ${LANG_FRENCH}  "Passe la souris sur un élément pour voir à quoi il sert."
LangString T_CompDescInfo   ${LANG_ENGLISH} "Hover over an item to see what it does."
LangString T_DirHead        ${LANG_FRENCH}  "Dossier d'installation"
LangString T_DirHead        ${LANG_ENGLISH} "Install folder"
LangString T_DirSub         ${LANG_FRENCH}  "Choisis où installer ${APPNAME}."
LangString T_DirSub         ${LANG_ENGLISH} "Choose where to install ${APPNAME}."
LangString T_DirTop         ${LANG_FRENCH}  "${APPNAME} va s'installer dans ce dossier. Pour en choisir un autre, clique sur Parcourir. Clique sur Installer pour démarrer."
LangString T_DirTop         ${LANG_ENGLISH} "${APPNAME} will be installed in this folder. To pick another one, click Browse. Click Install to start."
LangString T_DirDest        ${LANG_FRENCH}  "Dossier"
LangString T_DirDest        ${LANG_ENGLISH} "Folder"
LangString T_InstHead       ${LANG_FRENCH}  "Installation en cours"
LangString T_InstHead       ${LANG_ENGLISH} "Installing"
LangString T_InstSub        ${LANG_FRENCH}  "Patiente pendant l'installation de ${APPNAME}."
LangString T_InstSub        ${LANG_ENGLISH} "Please wait while ${APPNAME} is being installed."
LangString T_InstDone       ${LANG_FRENCH}  "Installation terminée"
LangString T_InstDone       ${LANG_ENGLISH} "Installation complete"
LangString T_InstDoneSub    ${LANG_FRENCH}  "${APPNAME} est installé."
LangString T_InstDoneSub    ${LANG_ENGLISH} "${APPNAME} is installed."
LangString T_InstAbort      ${LANG_FRENCH}  "Installation interrompue"
LangString T_InstAbort      ${LANG_ENGLISH} "Installation aborted"
LangString T_InstAbortSub   ${LANG_FRENCH}  "${APPNAME} n'a pas été installé."
LangString T_InstAbortSub   ${LANG_ENGLISH} "${APPNAME} was not installed."
LangString T_AbortWarn      ${LANG_FRENCH}  "Quitter l'installation de ${APPNAME} ?"
LangString T_AbortWarn      ${LANG_ENGLISH} "Quit ${APPNAME} Setup?"
LangString T_FinishTitle    ${LANG_FRENCH}  "${APPNAME} est installé"
LangString T_FinishTitle    ${LANG_ENGLISH} "${APPNAME} is installed"
LangString T_UpdFinishTitle ${LANG_FRENCH}  "${APPNAME} est à jour"
LangString T_UpdFinishTitle ${LANG_ENGLISH} "${APPNAME} is up to date"
LangString T_FinishOK       ${LANG_FRENCH}  "${APPNAME} est prêt.$\r$\n$\r$\nVB-Cable est détecté : tout est en place pour le chat vocal."
LangString T_FinishOK       ${LANG_ENGLISH} "${APPNAME} is ready.$\r$\n$\r$\nVB-Cable was detected: everything is set for voice chat."
LangString T_FinishNoVB     ${LANG_FRENCH}  "${APPNAME} est prêt.$\r$\n$\r$\nIl manque juste VB-Cable, le câble audio qui permet à tes amis de t'entendre dans le chat vocal. ${APPNAME} te proposera de l'installer au premier lancement."
LangString T_FinishNoVB     ${LANG_ENGLISH} "${APPNAME} is ready.$\r$\n$\r$\nOnly VB-Cable is missing: it's the audio cable that lets your friends hear you in voice chat. ${APPNAME} will offer to install it on first launch."
LangString T_Launch         ${LANG_FRENCH}  "Lancer ${APPNAME}"
LangString T_Launch         ${LANG_ENGLISH} "Launch ${APPNAME}"
LangString T_VBLink         ${LANG_FRENCH}  "Site de VB-Cable (nécessaire pour le chat vocal)"
LangString T_VBLink         ${LANG_ENGLISH} "VB-Cable website (needed for voice chat)"
LangString T_UnTitle        ${LANG_FRENCH}  "Désinstaller ${APPNAME}"
LangString T_UnTitle        ${LANG_ENGLISH} "Uninstall ${APPNAME}"
LangString T_UnText         ${LANG_FRENCH}  "Cet assistant va supprimer ${APPNAME} de ton ordinateur.$\r$\n$\r$\nTes sons, ton board et tes réglages sont gardés, sauf si tu demandes à les supprimer à l'étape suivante.$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_UnText         ${LANG_ENGLISH} "This wizard will remove ${APPNAME} from your computer.$\r$\n$\r$\nYour sounds, board and settings are kept, unless you choose to delete them in the next step.$\r$\n$\r$\nClick Next to continue."
LangString T_UnConfHead     ${LANG_FRENCH}  "Désinstaller ${APPNAME}"
LangString T_UnConfHead     ${LANG_ENGLISH} "Uninstall ${APPNAME}"
LangString T_UnConfSub      ${LANG_FRENCH}  "Supprimer ${APPNAME} de ton ordinateur."
LangString T_UnConfSub      ${LANG_ENGLISH} "Remove ${APPNAME} from your computer."
LangString T_UnConfTop      ${LANG_FRENCH}  "${APPNAME} va être supprimé de ce dossier. Clique sur Désinstaller pour continuer."
LangString T_UnConfTop      ${LANG_ENGLISH} "${APPNAME} will be removed from this folder. Click Uninstall to continue."
LangString T_UnConfLoc      ${LANG_FRENCH}  "Dossier :"
LangString T_UnConfLoc      ${LANG_ENGLISH} "Folder:"
LangString T_UnInstHead     ${LANG_FRENCH}  "Désinstallation en cours"
LangString T_UnInstHead     ${LANG_ENGLISH} "Uninstalling"
LangString T_UnInstSub      ${LANG_FRENCH}  "Patiente pendant la suppression de ${APPNAME}."
LangString T_UnInstSub      ${LANG_ENGLISH} "Please wait while ${APPNAME} is being removed."
LangString T_UnInstDone     ${LANG_FRENCH}  "Désinstallation terminée"
LangString T_UnInstDone     ${LANG_ENGLISH} "Uninstall complete"
LangString T_UnInstDoneSub  ${LANG_FRENCH}  "${APPNAME} a été supprimé."
LangString T_UnInstDoneSub  ${LANG_ENGLISH} "${APPNAME} has been removed."
LangString T_UnInstAbort    ${LANG_FRENCH}  "Désinstallation interrompue"
LangString T_UnInstAbort    ${LANG_ENGLISH} "Uninstall aborted"
LangString T_UnInstAbortSub ${LANG_FRENCH}  "${APPNAME} n'a pas été entièrement supprimé."
LangString T_UnInstAbortSub ${LANG_ENGLISH} "${APPNAME} was not completely removed."
LangString T_UnAbortWarn    ${LANG_FRENCH}  "Quitter la désinstallation de ${APPNAME} ?"
LangString T_UnAbortWarn    ${LANG_ENGLISH} "Quit ${APPNAME} Uninstall?"
LangString T_UnFinishTitle  ${LANG_FRENCH}  "${APPNAME} est désinstallé"
LangString T_UnFinishTitle  ${LANG_ENGLISH} "${APPNAME} is uninstalled"
LangString T_UnFinishKept   ${LANG_FRENCH}  "${APPNAME} a été supprimé de ton ordinateur.$\r$\n$\r$\nTes sons, ton board et tes réglages sont toujours là : tu les retrouveras si tu réinstalles ${APPNAME}."
LangString T_UnFinishKept   ${LANG_ENGLISH} "${APPNAME} has been removed from your computer.$\r$\n$\r$\nYour sounds, board and settings are still there: you'll get them back if you reinstall ${APPNAME}."
LangString T_UnFinishAll    ${LANG_FRENCH}  "${APPNAME} a été supprimé de ton ordinateur, avec tes sons, ton board et tes réglages."
LangString T_UnFinishAll    ${LANG_ENGLISH} "${APPNAME} has been removed from your computer, along with your sounds, board and settings."
LangString T_Need64         ${LANG_FRENCH}  "${APPNAME} nécessite Windows 10 ou 11 en 64 bits."
LangString T_Need64         ${LANG_ENGLISH} "${APPNAME} requires 64-bit Windows 10 or 11."
LangString T_DelData        ${LANG_FRENCH}  "Supprimer aussi mes sons, mon board et mes réglages"
LangString T_DelData        ${LANG_ENGLISH} "Also delete my sounds, board and settings"
LangString T_UninstLnk      ${LANG_FRENCH}  "Désinstaller ${APPNAME}"
LangString T_UninstLnk      ${LANG_ENGLISH} "Uninstall ${APPNAME}"
LangString T_ShortDesc      ${LANG_FRENCH}  "Soundboard et studio voix pour le chat vocal"
LangString T_ShortDesc      ${LANG_ENGLISH} "Soundboard and voice studio for voice chat"
LangString T_FileType       ${LANG_FRENCH}  "Board Boomsy"
LangString T_FileType       ${LANG_ENGLISH} "Boomsy board"
LangString T_OldRemove      ${LANG_FRENCH}  "Suppression de l'ancienne version SoundDeck…"
LangString T_OldRemove      ${LANG_ENGLISH} "Removing the old SoundDeck version…"
LangString T_SecMain        ${LANG_FRENCH}  "${APPNAME} (requis)"
LangString T_SecMain        ${LANG_ENGLISH} "${APPNAME} (required)"
LangString T_SecDesk        ${LANG_FRENCH}  "Raccourci sur le Bureau"
LangString T_SecDesk        ${LANG_ENGLISH} "Desktop shortcut"
LangString T_BackupType     ${LANG_FRENCH}  "Sauvegarde Boomsy"
LangString T_BackupType     ${LANG_ENGLISH} "Boomsy backup"
LangString T_SecAssoc       ${LANG_FRENCH}  "Ouvrir les boards et sauvegardes ${APPNAME}"
LangString T_SecAssoc       ${LANG_ENGLISH} "Open ${APPNAME} boards and backups"
LangString T_SecStart       ${LANG_FRENCH}  "Lancer ${APPNAME} au démarrage de Windows"
LangString T_SecStart       ${LANG_ENGLISH} "Launch ${APPNAME} when Windows starts"
LangString D_SecMain        ${LANG_FRENCH}  "L'application ${APPNAME} (environ 140 Mo) et son icône près de l'horloge."
LangString D_SecMain        ${LANG_ENGLISH} "The ${APPNAME} app (about 140 MB) and its icon next to the clock."
LangString D_SecDesk        ${LANG_FRENCH}  "Ajoute une icône ${APPNAME} sur le Bureau."
LangString D_SecDesk        ${LANG_ENGLISH} "Adds a ${APPNAME} icon to the desktop."
LangString D_SecAssoc       ${LANG_FRENCH}  "Double-clique sur un board .boomsy reçu d'un ami pour l'importer, ou sur une sauvegarde .boomsybackup pour la restaurer."
LangString D_SecAssoc       ${LANG_ENGLISH} "Double-click a .boomsy board from a friend to import it, or a .boomsybackup file to restore it."
LangString D_SecStart       ${LANG_FRENCH}  "Démarre ${APPNAME} discrètement près de l'horloge quand tu allumes le PC."
LangString D_SecStart       ${LANG_ENGLISH} "Starts ${APPNAME} quietly next to the clock when you turn on your PC."

; ---- propriétés du fichier Setup
VIProductVersion "${VERSION}.0"
VIFileVersion "${VERSION}.0"
VIAddVersionKey /LANG=${LANG_FRENCH} "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=${LANG_FRENCH} "CompanyName" "${COMPANY}"
VIAddVersionKey /LANG=${LANG_FRENCH} "LegalCopyright" "© 2026 ${COMPANY}. Tous droits réservés."
VIAddVersionKey /LANG=${LANG_FRENCH} "FileDescription" "Installation de ${APPNAME}"
VIAddVersionKey /LANG=${LANG_FRENCH} "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_FRENCH} "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "CompanyName" "${COMPANY}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "LegalCopyright" "© 2026 ${COMPANY}. All rights reserved."
VIAddVersionKey /LANG=${LANG_ENGLISH} "FileDescription" "${APPNAME} Setup"
VIAddVersionKey /LANG=${LANG_ENGLISH} "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "ProductVersion" "${VERSION}"

; =====================================================================
Var IsUpdate
Var HasVB
Var DelChk
Var DelData
Var OldVer   ; version déjà installée ("" si première installation)

!insertmacro DARK_FUNCS ""
!insertmacro DARK_FUNCS "un."

;------------------------------------------------------------------------
; Ferme Boomsy proprement s'il tourne (réglages et board enregistrés), puis force en dernier recours.
; Boomsy écoute sur le tube nommé de son instance unique : on lui envoie « quit ».
!macro CLOSE_BOOMSY
  ; CreateFileW(tube, GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL)
  System::Call 'kernel32::CreateFileW(w "\\.\pipe\QRNSystems-Boomsy-instance", i 0x40000000, i 0, p 0, i 3, i 0, p 0)p.r9'
  ${If} $9 P<> -1
    System::Call 'kernel32::WriteFile(p r9, m "quit", i 4, *i .r8, p 0)'
    System::Call 'kernel32::CloseHandle(p r9)'
    StrCpy $8 0
    ${Do}
      Sleep 300
      IntOp $8 $8 + 1
      nsExec::ExecToStack 'tasklist /FI "IMAGENAME eq ${EXENAME}" /NH'
      Pop $7   ; code de retour
      Pop $7   ; texte affiché
      ${If} $7 == ""
        ${Break}
      ${EndIf}
      Push $7
      Push "${EXENAME}"
      Call ${UNPFX}StrContains
      Pop $7
      ${If} $7 == ""
        ${Break}
      ${EndIf}
    ${LoopUntil} $8 >= 12
  ${EndIf}
  nsExec::Exec 'taskkill /F /IM "${EXENAME}"'
!macroend

!macro STRCONTAINS_FN UN
; Pile : chaîne, motif -> motif si trouvé, sinon ""
Function ${UN}StrContains
  Exch $R1 ; motif
  Exch
  Exch $R2 ; chaîne
  Push $R3
  Push $R4
  Push $R5
  StrLen $R3 $R1
  StrCpy $R4 0
  StrCpy $R5 ""
  ${Do}
    StrCpy $R0 $R2 $R3 $R4
    ${If} $R0 == ""
      ${Break}
    ${EndIf}
    ${If} $R0 == $R1
      StrCpy $R5 $R1
      ${Break}
    ${EndIf}
    IntOp $R4 $R4 + 1
  ${Loop}
  StrCpy $R1 $R5
  Pop $R5
  Pop $R4
  Pop $R3
  Pop $R2
  Exch $R1
FunctionEnd
!macroend
!insertmacro STRCONTAINS_FN ""
!insertmacro STRCONTAINS_FN "un."

; Fenêtre du setup : thème sombre, et images nettes à l'échelle de l'écran (100 à 200 %) et dans la
; langue choisie. MUI vient d'extraire les images 200 % en français dans $PLUGINSDIR : on les remplace
; par celles de la bonne taille, affichées sans étirement (sinon Windows les réduit et elles sont floues).
!macro SETUP_IMAGES SCALE
  ${If} $LANGUAGE == ${LANG_ENGLISH}
    File "/oname=$PLUGINSDIR\modern-wizard.bmp" "sidebar_en${SCALE}.bmp"
  ${Else}
    File "/oname=$PLUGINSDIR\modern-wizard.bmp" "sidebar${SCALE}.bmp"
  ${EndIf}
  File "/oname=$PLUGINSDIR\modern-header.bmp" "header${SCALE}.bmp"
!macroend
!macro SETUP_GUIINIT UN
Function ${UN}SetupGuiInit
  System::Call 'user32::GetDpiForWindow(p $HWNDPARENT) i .r0'
  ${If} $0 < 96
    StrCpy $0 96
  ${EndIf}
  ${If} $0 <= 108
    !insertmacro SETUP_IMAGES "_100"
  ${ElseIf} $0 <= 132
    !insertmacro SETUP_IMAGES "_125"
  ${ElseIf} $0 <= 156
    !insertmacro SETUP_IMAGES "_150"
  ${ElseIf} $0 <= 180
    !insertmacro SETUP_IMAGES "_175"
  ${Else}
    !insertmacro SETUP_IMAGES ""
  ${EndIf}
  SetBrandingImage /IMGID=1046 "$PLUGINSDIR\modern-header.bmp"
  Call ${UN}DarkGuiInit
FunctionEnd
!macroend
!insertmacro SETUP_GUIINIT ""
!insertmacro SETUP_GUIINIT "un."

Function LaunchApp
  Exec '"$WINDIR\explorer.exe" "$INSTDIR\${EXENAME}"'
FunctionEnd

; VB-Cable installé ? (pilote vbaudio_cable*.sys)
Function DetectVBCable
  StrCpy $HasVB "0"
  ${DisableX64FSRedirection}
  FindFirst $0 $1 "$WINDIR\System32\drivers\vbaudio_cable*.sys"
  ${If} $1 != ""
    StrCpy $HasVB "1"
  ${EndIf}
  FindClose $0
  ${EnableX64FSRedirection}
FunctionEnd

; Accueil : si Boomsy est déjà là, on parle de mise à jour (et on rassure sur les sons gardés)
Function WelcomeShow
  ${If} $OldVer == "${VERSION}"
    ; même version : réinstallation (réparation)
    SendMessage $mui.WelcomePage.Title ${WM_SETTEXT} 0 "STR:$(T_ReinstTitle)"
    SendMessage $mui.WelcomePage.Text  ${WM_SETTEXT} 0 "STR:$(T_ReinstText)"
  ${ElseIf} $OldVer != ""
    SendMessage $mui.WelcomePage.Title ${WM_SETTEXT} 0 "STR:$(T_UpdTitle)"
    SendMessage $mui.WelcomePage.Text  ${WM_SETTEXT} 0 "STR:$(T_UpdText)"
  ${EndIf}
FunctionEnd

Function FinishShow
  ${If} $OldVer != ""
  ${AndIf} $OldVer != "${VERSION}"
    SendMessage $mui.FinishPage.Title ${WM_SETTEXT} 0 "STR:$(T_UpdFinishTitle)"
  ${EndIf}
  ${If} $HasVB == "1"
    SendMessage $mui.FinishPage.Text ${WM_SETTEXT} 0 "STR:$(T_FinishOK)"
  ${EndIf}
  ; Sur fond sombre, Windows dessine le texte de la case à cocher en noir : on retire son thème
  ; pour qu'elle prenne la couleur claire de la page.
  SetCtlColors $mui.FinishPage.Link "A3D63A" "111318"
  ; case « Lancer Boomsy » dessinée comme les autres cases du setup (texte blanc)
  boomsymusic::SkinPage $mui.FinishPage
FunctionEnd

; Désinstallation : page sombre + case « supprimer aussi mes sons… » (au lieu d'une fenêtre Windows blanche)
Function un.ConfirmShow
  Call un.DarkPage
  FindWindow $0 "#32770" "" $HWNDPARENT
  boomsymusic::AddCheck $0 "$(T_DelData)" 0
  Pop $DelChk
FunctionEnd

Function un.FinishShow
  ; dit clairement ce qui reste (ou non) sur le PC
  ${If} $DelData == "1"
    SendMessage $mui.FinishPage.Text ${WM_SETTEXT} 0 "STR:$(T_UnFinishAll)"
  ${EndIf}
  boomsymusic::SkinPage $mui.FinishPage
FunctionEnd

Function un.ConfirmLeave
  StrCpy $DelData "0"
  ${If} $DelChk != "0"
  ${AndIf} $DelChk != ""
    SendMessage $DelChk 0x00F0 0 0 $DelData  ; BM_GETCHECK
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  ${If} $IsUpdate == "1"
    Sleep 800
    Call LaunchApp
  ${EndIf}
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "$(T_Need64)"
    Abort
  ${EndIf}
  SetRegView 64
  StrCpy $IsUpdate "0"
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RELAUNCH" $R1
  ${IfNot} ${Errors}
    StrCpy $IsUpdate "1"
  ${EndIf}
  ; choix de la langue (pas pour une mise à jour automatique ni en silencieux)
  ; anglais par défaut (setup international) ; présélection : langue du dernier setup
  StrCpy $LANGUAGE ${LANG_ENGLISH}
  ReadRegStr $0 HKLM "${APPKEY}" "InstallerLanguage"
  ${If} $0 == ${LANG_ENGLISH}
  ${OrIf} $0 == ${LANG_FRENCH}
    StrCpy $LANGUAGE $0
  ${EndIf}
  ${If} $IsUpdate != "1"
  ${AndIfNot} ${Silent}
    ; fenêtre sombre aux couleurs de Boomsy (plugin boomsymusic)
    boomsymusic::Lang $LANGUAGE
    Pop $0
    ${If} $0 == "cancel"
      Quit
    ${EndIf}
    StrCpy $LANGUAGE $0
  ${EndIf}
  ReadRegStr $0 HKLM "${APPKEY}" "InstallDir"
  ${If} $0 != ""
    StrCpy $INSTDIR $0
  ${EndIf}
  ; mise à jour : version installée lue dans le registre (et Boomsy.exe toujours présent)
  ReadRegStr $OldVer HKLM "${APPKEY}" "Version"
  ${IfNot} ${FileExists} "$INSTDIR\${EXENAME}"
    StrCpy $OldVer ""
  ${EndIf}
  Call DetectVBCable
FunctionEnd

Section "$(T_SecMain)" SecMain
  SectionIn RO
  SetRegView 64
  !define /redef UNPFX ""
  !insertmacro CLOSE_BOOMSY
  nsExec::Exec 'taskkill /F /IM "SoundDeck.exe"'
  Sleep 400
  ReadRegStr $1 HKLM "${OLDKEY}" "InstallLocation"
  ${If} $1 != ""
    DetailPrint "$(T_OldRemove)"
    ${If} ${FileExists} "$1\Uninstall.exe"
      ExecWait '"$1\Uninstall.exe" /S _?=$1'
      Delete "$1\Uninstall.exe"
    ${EndIf}
    RMDir /r "$1\_internal"
    Delete "$1\SoundDeck.exe"
    RMDir "$1"
    DeleteRegKey HKLM "${OLDKEY}"
    DeleteRegKey HKLM "Software\${COMPANY}\SoundDeck"
    SetShellVarContext all
    Delete "$SMPROGRAMS\${COMPANY}\SoundDeck.lnk"
    Delete "$SMPROGRAMS\${COMPANY}\Désinstaller SoundDeck.lnk"
    Delete "$DESKTOP\SoundDeck.lnk"
    SetShellVarContext current
    Delete "$SMSTARTUP\SoundDeck.lnk"
  ${EndIf}

  SetOutPath "$INSTDIR"
  RMDir /r "$INSTDIR\_internal"
  File "${SRC}\${EXENAME}"
  File /r "${SRC}\_internal"
  WriteUninstaller "$INSTDIR\${UNINAME}"

  SetShellVarContext all
  CreateDirectory "$SMPROGRAMS\${COMPANY}"
  Delete "$SMPROGRAMS\${COMPANY}\Désinstaller ${APPNAME}.lnk"
  Delete "$SMPROGRAMS\${COMPANY}\Uninstall ${APPNAME}.lnk"
  CreateShortcut "$SMPROGRAMS\${COMPANY}\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0 SW_SHOWNORMAL "" "$(T_ShortDesc)"
  CreateShortcut "$SMPROGRAMS\${COMPANY}\$(T_UninstLnk).lnk" "$INSTDIR\${UNINAME}"

  WriteRegStr   HKLM "${APPKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr   HKLM "${APPKEY}" "Version" "${VERSION}"
  ; langue choisie dans le setup : Boomsy démarre directement dans cette langue
  WriteRegStr HKLM "${APPKEY}" "InstallerLanguage" "$LANGUAGE"
  ${If} $LANGUAGE == ${LANG_ENGLISH}
    WriteRegStr HKLM "${APPKEY}" "Language" "en"
  ${Else}
    WriteRegStr HKLM "${APPKEY}" "Language" "fr"
  ${EndIf}
  WriteRegStr   HKLM "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr   HKLM "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr   HKLM "${UNINSTKEY}" "Publisher" "${COMPANY}"
  WriteRegStr   HKLM "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\${EXENAME},0"
  WriteRegStr   HKLM "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr   HKLM "${UNINSTKEY}" "UninstallString" '"$INSTDIR\${UNINAME}"'
  WriteRegStr   HKLM "${UNINSTKEY}" "QuietUninstallString" '"$INSTDIR\${UNINAME}" /S'
  WriteRegStr   HKLM "${UNINSTKEY}" "Comments" "$(T_ShortDesc)"
  WriteRegStr   HKLM "${UNINSTKEY}" "URLInfoAbout" "https://github.com/qrn-systems/Boomsy"
  WriteRegStr   HKLM "${UNINSTKEY}" "HelpLink" "https://github.com/qrn-systems/Boomsy/issues"
  WriteRegStr   HKLM "${UNINSTKEY}" "URLUpdateInfo" "https://github.com/qrn-systems/Boomsy/releases"
  WriteRegDWORD HKLM "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINSTKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKLM "${UNINSTKEY}" "EstimatedSize" "$0"

  ; pas de VB-Cable : Boomsy ouvrira son assistant au premier lancement
  ${If} $HasVB == "0"
    WriteRegDWORD HKCU "${APPKEY}" "OpenVBCable" 1
  ${EndIf}
SectionEnd

Section "$(T_SecDesk)" SecDesktop
  SetShellVarContext all
  ${If} $IsUpdate == "1"
  ${AndIfNot} ${FileExists} "$DESKTOP\${APPNAME}.lnk"
    Return
  ${EndIf}
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0
SectionEnd

Section "$(T_SecAssoc)" SecAssoc
  ; boards (.boomsy) et sauvegardes (.boomsybackup) Boomsy
  WriteRegStr HKLM "Software\Classes\.boomsy" "" "QRNSystems.Boomsy.Board"
  WriteRegStr HKLM "Software\Classes\.boomsy" "Content Type" "application/x-boomsy-board"
  WriteRegStr HKLM "Software\Classes\.boomsybackup" "" "QRNSystems.Boomsy.Backup"
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Board" "" "$(T_FileType)"
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Board\DefaultIcon" "" "$INSTDIR\${EXENAME},0"
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Board\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  ; sauvegarde complète (.boomsybackup) : double-clic = restaurer dans Boomsy
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Backup" "" "$(T_BackupType)"
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Backup\DefaultIcon" "" "$INSTDIR\${EXENAME},0"
  WriteRegStr HKLM "Software\Classes\QRNSystems.Boomsy.Backup\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section /o "$(T_SecStart)" SecStartup
  WriteRegStr HKCU "${RUNKEY}" "${APPNAME}" '"$INSTDIR\${EXENAME}" --minimized'
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain}    "$(D_SecMain)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "$(D_SecDesk)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecAssoc}   "$(D_SecAssoc)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecStartup} "$(D_SecStart)"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; =====================================================================
Function un.onInit
  SetRegView 64
  StrCpy $LANGUAGE ${LANG_ENGLISH}
  ReadRegStr $0 HKLM "${APPKEY}" "InstallerLanguage"
  ${If} $0 == ${LANG_ENGLISH}
  ${OrIf} $0 == ${LANG_FRENCH}
    StrCpy $LANGUAGE $0
  ${EndIf}
FunctionEnd

Section "Uninstall"
  SetRegView 64
  !define /redef UNPFX "un."
  !insertmacro CLOSE_BOOMSY
  Sleep 400
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\${EXENAME}"
  Delete "$INSTDIR\${UNINAME}"
  RMDir "$INSTDIR"
  RMDir "$INSTDIR\.."

  SetShellVarContext all
  Delete "$SMPROGRAMS\${COMPANY}\${APPNAME}.lnk"
  Delete "$SMPROGRAMS\${COMPANY}\Désinstaller ${APPNAME}.lnk"
  Delete "$SMPROGRAMS\${COMPANY}\Uninstall ${APPNAME}.lnk"
  RMDir  "$SMPROGRAMS\${COMPANY}"
  Delete "$DESKTOP\${APPNAME}.lnk"
  DeleteRegValue HKCU "${RUNKEY}" "${APPNAME}"

  ReadRegStr $0 HKLM "Software\Classes\.boomsy" ""
  ${If} $0 == "QRNSystems.Boomsy.Board"
    DeleteRegKey HKLM "Software\Classes\.boomsy"
  ${EndIf}
  ReadRegStr $0 HKLM "Software\Classes\.boomsybackup" ""
  ${If} $0 == "QRNSystems.Boomsy.Backup"
    DeleteRegKey HKLM "Software\Classes\.boomsybackup"
  ${EndIf}
  DeleteRegKey HKLM "Software\Classes\QRNSystems.Boomsy.Board"
  DeleteRegKey HKLM "Software\Classes\QRNSystems.Boomsy.Backup"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'

  DeleteRegKey HKLM "${UNINSTKEY}"
  DeleteRegKey HKLM "${APPKEY}"
  DeleteRegKey /ifempty HKLM "Software\${COMPANY}"
  DeleteRegKey HKCU "${APPKEY}"
  DeleteRegKey /ifempty HKCU "Software\${COMPANY}"

  ; les données sont dans %APPDATA% de l'utilisateur (et non dans ProgramData, d'où le retour à "current")
  SetShellVarContext current
  ; fichiers temporaires de Boomsy (mises à jour téléchargées, installateur VB-Cable, voix TTS, Discord)
  ; et journal de l'app : ce ne sont pas des données de l'utilisateur, on ne les laisse pas traîner
  RMDir /r "$TEMP\Boomsy-update"
  RMDir /r "$TEMP\Boomsy-vbcable"
  RMDir /r "$TEMP\Boomsy-tts"
  RMDir /r "$TEMP\Boomsy"
  RMDir /r "$APPDATA\${APPNAME}\logs"
  RMDir "$APPDATA\${APPNAME}"
  ; cochée sur la page de confirmation (jamais en désinstallation silencieuse)
  ${If} $DelData == "1"
    RMDir /r "$APPDATA\${APPNAME}"
  ${EndIf}
SectionEnd
