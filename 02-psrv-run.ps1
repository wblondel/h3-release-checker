$date = "20250102_131817"
#$date = (Get-Date -format "yyyyMMdd_HHmmss")
$jdkPath = (Get-ChildItem -Path psrv\jdk -Directory | Select-Object -First 1).FullName

."$jdkPath\bin\java.exe" -DredirectOutput=false `
-jar .\psrv\psrv.jar `
-home "$pwd\psrv\Server-$date" `
-toolsHome "$pwd\psrv\Tools-$date" `
-httpPort 39085 `
-agentPort 39086 `
-websocketPort 39087 `
-env DEV `
-sshPrivateKey "C:\Users\wblondel\.ssh\id_rsa_gitlab_for_psrv" `
-setup "DEVELOPMENT" `
-artifactoryHost "artifactory.hsoftware.com" `
-remoteRepository "https://gitlab.hsoftware.com/h3-packaging/hmm-packaging.git"