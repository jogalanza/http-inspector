; Uninstall: offer to remove the certificate this app asked Windows to trust.
; Skipped on silent uninstalls, and the user can keep it if they use mitmproxy separately.
!macro customUnInstall
  ${ifNot} ${Silent}
    MessageBox MB_YESNO|MB_ICONQUESTION "Also remove the certificate this app added to Windows?$\r$\n$\r$\nIt lets the app read HTTPS traffic. Choose No if you also use mitmproxy on its own." IDNO keepCert
    nsExec::Exec 'certutil -user -delstore Root "mitmproxy"'
    Pop $0
    keepCert:
  ${endIf}
!macroend
