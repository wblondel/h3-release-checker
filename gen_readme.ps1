# PowerShell script to replace placeholders in the format {{{command_to_execute}}}
# with the output of the executed command

# Input file path
$inputFile = "README.md.template"  # Change this to your input file name
$outputFile = "README.md"          # Output file name

# Check if input file exists
if (-not (Test-Path $inputFile)) {
    Write-Error "Input file not found: $inputFile"
    exit 1
}

try {
    # Read the input file content
    $content = Get-Content -Path $inputFile -Raw

    # Regex to match placeholders {{{command_to_execute}}}
    $placeholderPattern = "{{{(.+?)}}}"
    $matchesList = [regex]::Matches($content, $placeholderPattern)

    # Count total placeholders for progress tracking
    $totalPlaceholders = $matchesList.Count
    $currentProgress = 0

    if ($totalPlaceholders -eq 0) {
        Write-Host "No placeholders found in the file."
        exit 0
    }

    # Progress bar
    Write-Host "Processing $totalPlaceholders placeholders..."

    # Replace the placeholders with command output
    $processedContent = $content -replace $placeholderPattern, {
        # Update progress bar
        $currentProgress++
        Write-Progress -Activity "Replacing placeholders" `
            -Status "Processing placeholder $currentProgress of $totalPlaceholders" `
            -PercentComplete ($currentProgress / $totalPlaceholders * 100)

        try {
            # Capture the command inside the placeholder
            $command = $_.Groups[1].Value

            # Execute the command and capture the output
            $output = Invoke-Expression $command

            # If the output is not a string, convert it to a string
            if ($output -isnot [string]) {
                $output = $output | Out-String
            }

            # Return the multi-line output (preserves CRLF/line endings)
            return $output.TrimEnd()  # Remove any trailing blank lines
        } catch {
            # Handle errors during command execution
            Write-Warning "Failed to execute command: $command"
            return "ERROR: Command failed"
        }
    }

    # Write the processed content to the output file with CRLF intact
    Set-Content -Path $outputFile -Value $processedContent  -NoNewline

    Write-Host "Processed file saved to: $outputFile"
} catch {
    Write-Error "An error occurred: $_"
}
