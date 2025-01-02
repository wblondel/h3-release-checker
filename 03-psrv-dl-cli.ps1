Write-Output "Waiting for PSRV to be up..."

while ($true) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:39085" -Method GET -ErrorAction Stop
        if ($response.StatusCode -eq 200) {
            Write-Output "PSRV is up."
            Write-Output "Downloading PSRV CLI..."
            Invoke-WebRequest -Uri http://localhost:39085/api/download/psrv-cli.jar -OutFile psrv\psrv-cli.jar
            Write-Output "PSRV CLI downloaded."
            break
        }
    }
    catch {
        Write-Output "PSRV is down. Waiting for 5 seconds..."
        Start-Sleep -Seconds 5
    }
}
