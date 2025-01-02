Invoke-WebRequest -Uri https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-dev-latest.jar -OutFile psrv\psrv.jar
Invoke-WebRequest -Uri https://cdn.azul.com/zulu/bin/zulu17.54.21-ca-jdk17.0.13-win_x64.zip -OutFile psrv\zulu17.zip

Expand-Archive -Path psrv\zulu17.zip -DestinationPath psrv\jdk -Force
$jdkPath = (Get-ChildItem -Path psrv\jdk -Directory | Select-Object -First 1).FullName
