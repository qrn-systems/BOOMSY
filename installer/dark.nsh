; =====================================================================
;  Setup Boomsy tout en sombre : barre de titre, boutons et pages du milieu
;  prennent les couleurs de l'app (fond #111318, texte #F2F4F8).
;  Windows 10 1809+ / 11 : thèmes sombres « DarkMode_Explorer » de Windows.
;  Sur un Windows plus ancien, les appels sans effet sont simplement ignorés.
; =====================================================================
!define DK_BG    "111318"
!define DK_FG    "F2F4F8"
!define DK_FIELD "181B21"
!define DK_MUTED "6B7180"
; mêmes couleurs au format BGR (messages Win32)
!define DK_BG_BGR    0x181311
!define DK_FIELD_BGR 0x211B18
!define DK_FG_BGR    0xF8F4F2
!define DK_BAR_BGR   0xF6823B

!macro DARK_FUNCS UN
; Mode sombre pour toute la fenêtre : barre de titre, boutons du bas, bande du bas.
Function ${UN}DarkGuiInit
  ; mode sombre de l'appli (uxtheme ordinal 135 : SetPreferredAppMode / AllowDarkModeForApp)
  System::Call 'kernel32::LoadLibraryW(w "uxtheme.dll")p.r0'
  ${If} $0 P<> 0
    System::Call 'kernel32::GetProcAddress(p r0, p 135)p.r1'
    ${If} $1 P<> 0
      System::Call '::$1(i 2)'
    ${EndIf}
    System::Call 'kernel32::GetProcAddress(p r0, p 133)p.r1'
    ${If} $1 P<> 0
      System::Call '::$1(p $HWNDPARENT, i 1)'
    ${EndIf}
  ${EndIf}
  ; barre de titre sombre (attribut 20 sur Windows récents, 19 sur Windows 10 plus ancien)
  System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 20, *i 1, i 4)i.r2'
  ${If} $2 <> 0
    System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 19, *i 1, i 4)'
  ${EndIf}
  SetCtlColors $HWNDPARENT ${DK_FG} ${DK_BG}
  ; boutons Précédent (3), Suivant (1), Annuler (2) : fond sombre, texte blanc
  ${ForEach} $3 1 3 + 1
    GetDlgItem $4 $HWNDPARENT $3
    System::Call 'uxtheme::SetWindowTheme(p r4, w "DarkMode_Explorer", p 0)'
  ${Next}
  ; boutons redessinés au style de l'app (coins arrondis, contour bleu sur le bouton principal)
  boomsymusic::SkinWindow
  ; texte « QRN Systems • Boomsy » et trait du bas
  GetDlgItem $4 $HWNDPARENT 1028
  SetCtlColors $4 ${DK_MUTED} ${DK_BG}
  ; (le texte lui-même est remplacé par une copie nette dans boomsymusic::SkinWindow)
FunctionEnd

; Passe en sombre tous les éléments de la page affichée (licence, composants, dossier, installation…).
Function ${UN}DarkPage
  FindWindow $0 "#32770" "" $HWNDPARENT
  SetCtlColors $0 ${DK_FG} ${DK_BG}
  StrCpy $1 0
  loop:
    FindWindow $1 "" "" $0 $1
    StrCmp $1 0 done
    System::Call 'user32::GetClassNameW(p r1, w .r2, i 64)'
    ${If} $2 == "Static"
      SetCtlColors $1 ${DK_FG} ${DK_BG}
    ${ElseIf} $2 == "Button"
      System::Call 'user32::GetWindowLongW(p r1, i -16)i.r3'
      IntOp $3 $3 & 0xF
      ${If} $3 <= 1
        ; bouton classique (Parcourir…)
        System::Call 'uxtheme::SetWindowTheme(p r1, w "DarkMode_Explorer", p 0)'
      ${Else}
        ; case à cocher, bouton radio, cadre : sans thème, ils prennent nos couleurs
        System::Call 'uxtheme::SetWindowTheme(p r1, w " ", w " ")'
        SetCtlColors $1 ${DK_FG} ${DK_BG}
      ${EndIf}
    ${ElseIf} $2 == "Edit"
      System::Call 'uxtheme::SetWindowTheme(p r1, w "DarkMode_CFD", p 0)'
      SetCtlColors $1 ${DK_FG} ${DK_FIELD}
    ${ElseIf} $2 == "SysTreeView32"
      System::Call 'uxtheme::SetWindowTheme(p r1, w "DarkMode_Explorer", p 0)'
      SendMessage $1 0x111D 0 ${DK_FIELD_BGR}  ; TVM_SETBKCOLOR
      SendMessage $1 0x111E 0 ${DK_FG_BGR}     ; TVM_SETTEXTCOLOR
    ${ElseIf} $2 == "msctls_progress32"
      System::Call 'uxtheme::SetWindowTheme(p r1, w " ", w " ")'
      SendMessage $1 0x0409 0 ${DK_BAR_BGR}    ; PBM_SETBARCOLOR
      SendMessage $1 0x2001 0 ${DK_FIELD_BGR}  ; PBM_SETBKCOLOR
    ${ElseIf} $2 == "SysListView32"
      System::Call 'uxtheme::SetWindowTheme(p r1, w "DarkMode_Explorer", p 0)'
      SendMessage $1 0x1001 0 ${DK_FIELD_BGR}  ; LVM_SETBKCOLOR
      SendMessage $1 0x1026 0 ${DK_FIELD_BGR}  ; LVM_SETTEXTBKCOLOR
      SendMessage $1 0x1024 0 ${DK_FG_BGR}     ; LVM_SETTEXTCOLOR
    ${Else}
      StrCpy $3 $2 8
      ${If} $3 == "RichEdit"
        ; texte de la licence : fond sombre, texte clair
        System::Call 'uxtheme::SetWindowTheme(p r1, w "DarkMode_Explorer", p 0)'
        SendMessage $1 0x0443 0 ${DK_FIELD_BGR}  ; EM_SETBKGNDCOLOR
        ; CHARFORMATW (92 octets) : dwMask = CFM_COLOR, crTextColor = clair
        System::Call '*(i 92, i 0x40000000, i 0, i 0, i 0, i ${DK_FG_BGR}, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0, i 0)p.r3'
        SendMessage $1 0x0444 4 $3               ; EM_SETCHARFORMAT, SCF_ALL
        System::Free $3
      ${EndIf}
    ${EndIf}
    Goto loop
  done:
  ; cadres (« Dossier d'installation », « Description ») redessinés aux couleurs de l'app
  boomsymusic::SkinPage $0
FunctionEnd
!macroend
