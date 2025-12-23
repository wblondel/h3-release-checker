document.addEventListener('DOMContentLoaded', function () {
    const INTERVAL_NORMAL = 1000;
    const INTERVAL_SLOW = 5000;
    const INTERVAL_NONE = 0;

    const releaseNameInput = document.getElementById('release_name');
    const checkNextReleaseCheckbox = document.getElementById('check_next_release');
    const originalPlaceholder = releaseNameInput.placeholder;
    const progressBar = document.getElementById('progress-bar');
    const progressText = document.getElementById('progress-text');
    const submitButtons = document.querySelectorAll(
        'button[type="submit"]:not(#panel-danger-zone button)'
    );
    const allButtons = document.querySelectorAll('button[type="submit"]');
    const taskOutputText = document.getElementById('task-output-text');
    const replyToMessageIdInput = document.getElementById('reply_to_message_id');

    // Forms
    const releaseCheckForm = document.getElementById('form-release-check');
    const updateToolsForm = document.getElementById('form-update-tools');
    const dangerZoneForm = document.getElementById('form-danger-zone');

    let currentTaskStatusPollingInterval = INTERVAL_NORMAL;
    let taskStatusInterval;
    let taskRunning = true;

    // Function: Toggle releaseNameInput based on checkbox state
    function updateReleaseNameInputState() {
        const isCheckboxChecked = checkNextReleaseCheckbox.checked;
        releaseNameInput.disabled = isCheckboxChecked;
        releaseNameInput.value = isCheckboxChecked ? '' : releaseNameInput.value;
        releaseNameInput.placeholder = isCheckboxChecked ? '' : originalPlaceholder;

        if (isCheckboxChecked) {
            releaseNameInput.removeAttribute('required');
        } else {
            releaseNameInput.setAttribute('required', '');
        }
    }

    // Helper function: Update progress bar and text
    function updateProgressBar(progress, message) {
        progressText.innerText = message;
        progressBar.value = progress;
    }

    function disableButtons(buttons) {
        buttons.forEach((button) => {
            button.disabled = true;
            button.classList.add('disabled');
            button.setAttribute('title', 'A task is running. You cannot start a new one for now.');
            button.setAttribute('aria-disabled', 'true');
            button.setAttribute('tabindex', '-1');
        });
    }

    function enableButtons(buttons) {
        buttons.forEach((button) => {
            button.disabled = false;
            button.classList.remove('disabled');
            button.removeAttribute('title');
            button.removeAttribute('aria-disabled');
            button.removeAttribute('tabindex');
        });
    }

    function switchButtonsState(taskRunning, buttons) {
        if (taskRunning) {
            disableButtons(buttons)
        } else {
            enableButtons(buttons)
        }
    }

    // Function: Track status (progress, output) of the task
    async function trackTask() {
        let json;
        let response;

        try {
            response = await fetch('/v1/tasks/latest');
            json = await response.json();
        } catch (error) {
            switchTaskStatusPollingInterval(INTERVAL_SLOW);

            if (error instanceof SyntaxError) {
                // Unexpected token < in JSON
                console.log("There was a SyntaxError", error);
            } else {
                console.log("There was an error", error);
            }
        }

        if (response?.ok && json) {
            const taskOutputData = json.output;
            const taskErrorData = json.error;
            const taskStatusData = json.status;
            const taskProgressData = json.progress;

            let outputText = "";
            if (taskOutputData) {
                outputText += taskOutputData;
            }
            // For backward compatibility or if we decide to use error field again
            if (taskErrorData) {
                outputText += taskErrorData;
            }

            taskOutputText.innerText = outputText;
            taskOutputText.hidden = false;
            taskOutputText.ariaHidden = "false";
            taskOutputText.scrollTop = taskOutputText.scrollHeight;

            if (taskStatusData === "completed") {
                updateProgressBar(taskProgressData, "Task complete!")
                taskRunning = false;
                switchTaskStatusPollingInterval(INTERVAL_SLOW);
            } else if (taskStatusData === "cancelled") {
                updateProgressBar(taskProgressData, "Task cancelled.")
                taskRunning = false;
                switchTaskStatusPollingInterval(INTERVAL_SLOW);
            } else {
                updateProgressBar(taskProgressData, `Task is in progress: ${taskProgressData}%`)
                taskRunning = true;
                switchTaskStatusPollingInterval(INTERVAL_NORMAL);
            }
        } else {
            // Handle the "task not found" logic
            // we purposely do not clear the log of the latest task
            updateProgressBar(0, 'No task in progress.');
            taskRunning = false;
            switchTaskStatusPollingInterval(INTERVAL_SLOW);
        }

        if (taskRunning) {
            switchButtonsState(taskRunning, submitButtons);
        } else {
            switchButtonsState(taskRunning, allButtons);
        }
    }

    // Function: Change the task status polling interval if needed
    function switchTaskStatusPollingInterval(newTaskStatusPollingInterval) {
        if (currentTaskStatusPollingInterval !== newTaskStatusPollingInterval) {
            clearInterval(taskStatusInterval);
            currentTaskStatusPollingInterval = newTaskStatusPollingInterval;
            taskStatusInterval = setInterval(trackTask, currentTaskStatusPollingInterval);
        }
    }

    // Initialize
    checkNextReleaseCheckbox.addEventListener('change', updateReleaseNameInputState);
    updateReleaseNameInputState();

    taskStatusInterval = setInterval(trackTask, currentTaskStatusPollingInterval);

    function setLoadingStatusButton(btn, loading, label, disabled) {
        if (loading) {
            btn.ariaBusy = "true";
        } else {
            btn.ariaBusy = "false";
        }

        btn.disabled = disabled;
        btn.ariaLabel = label;
        btn.innerText = label;
    }

    async function handleUpdateToolsSubmit() {
        const submitButton = updateToolsForm.querySelector('button[type="submit"]');
        setLoadingStatusButton(submitButton, true, "Creating task...", true);

        const formData = new FormData(updateToolsForm);

        let jsonData = {
            group: "tools",
            command: "update",
            args: []
        };

        for (const p of formData.entries()) {
            const field = p[0]
            const value = p[1]

            if (field === 'update_psrv' && value === "on") {
                jsonData.args.push('psrv');
            }

            if (field === 'update_java_jre' && value === "on") {
                jsonData.args.push('java');
            }
        }

        await new Promise(r => setTimeout(r, 100));

        fetch('/v1/tasks/', {
            method: 'POST',
            headers: {
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(jsonData),
        })
            .then(resp => {
                if (resp.ok) {
                    setLoadingStatusButton(submitButton, false, "Task created!", true);
                    window.scrollTo({
                        top: 0,
                        behavior: 'smooth'
                    });
                    switchButtonsState(true, submitButtons);
                    switchTaskStatusPollingInterval(INTERVAL_NORMAL);
                } else {
                    setLoadingStatusButton(submitButton, false, "A task is already running.", true);
                }

                setTimeout(() => {
                    submitButton.innerText = "Submit";
                }, 3000);

                return resp.json();
            })
            .then(data => {
                console.log(data)
            })
            .catch(error => {
                setLoadingStatusButton(submitButton, false, "An error occurred.", true);

                setTimeout(() => {
                    submitButton.disabled = false;
                    submitButton.innerText = "Submit";
                }, 5000);
            })
    }

    async function handleReleaseCheckSubmit() {
        const submitButton = releaseCheckForm.querySelector('button[type="submit"]');
        setLoadingStatusButton(submitButton, true, "Creating task...", true);

        const formData = new FormData(releaseCheckForm);

        let jsonDataToSend = {
            group: "releases",
            command: "check",
            args: []
        };

        let formDataObject = {};
        formData.forEach((value, key) => formDataObject[key] = value);

        if (formDataObject.hasOwnProperty('project_key')) {
            jsonDataToSend.args.push('--project-key');
            jsonDataToSend.args.push(formDataObject.project_key);
        }

        if (formDataObject.hasOwnProperty('release_prefix')) {
            jsonDataToSend.args.push('--release-prefix');
            jsonDataToSend.args.push(formDataObject.release_prefix);
        }

        if (formDataObject.hasOwnProperty('release_name')) {
            jsonDataToSend.args.push('--release');
            jsonDataToSend.args.push(formDataObject.release_name);
        }

        if (formDataObject.hasOwnProperty('update_tools')) {
            jsonDataToSend.args.push('--update-tools');
        } else {
            jsonDataToSend.args.push('--no-update-tools');
        }

        if (formDataObject.hasOwnProperty('hard_reset_repo')) {
            jsonDataToSend.args.push('--hard-reset-repo');
        } else {
            jsonDataToSend.args.push('--no-hard-reset-repo');
        }

        if (formDataObject.hasOwnProperty('resync_tickets')) {
            jsonDataToSend.args.push('--resync-tickets');
        } else {
            jsonDataToSend.args.push('--no-resync-tickets');
        }

        if (formDataObject.hasOwnProperty('push_commit')) {
            jsonDataToSend.args.push('--push-commit');
        } else {
            jsonDataToSend.args.push('--no-push-commit');
        }

        if (formDataObject.hasOwnProperty('reply_to_message_id')) {
            jsonDataToSend.args.push('--reply-to-message-id');
            jsonDataToSend.args.push(formDataObject.reply_to_message_id);
        }

        await new Promise(r => setTimeout(r, 100));

        fetch('/v1/tasks/', {
            method: 'POST',
            headers: {
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(jsonDataToSend),
        })
            .then(resp => {
                if (resp.ok) {
                    setLoadingStatusButton(submitButton, false, "Task created!", true);
                    window.scrollTo({
                        top: 0,
                        behavior: 'smooth'
                    });
                    switchButtonsState(true, submitButtons);
                    switchTaskStatusPollingInterval(INTERVAL_NORMAL);
                } else {
                    setLoadingStatusButton(submitButton, false, "A task is already running.", true);
                }

                setTimeout(() => {
                    submitButton.innerText = "Submit";
                }, 3000);

                return resp.json();
            })
            .then(data => {
                console.log(data)
            })
            .catch(error => {
                setLoadingStatusButton(submitButton, false, "An error occurred.", true);

                setTimeout(() => {
                    submitButton.disabled = false;
                    submitButton.innerText = "Submit";
                }, 5000);
            })
    }

    async function handleStopPsrvSubmit(submitButton) {
        setLoadingStatusButton(submitButton, true, "Stopping PSRV...", true);

        let jsonData = {
            group: "tools",
            command: "stop",
            args: ["psrv"]
        };

        await new Promise(r => setTimeout(r, 100));

        fetch('v1/tasks/', {
            method: 'POST',
            headers: {
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(jsonData),
        })
            .then(resp => {
                if (resp.ok) {
                    setLoadingStatusButton(submitButton, false, "Task created!", true);
                    window.scrollTo({
                        top: 0,
                        behavior: 'smooth'
                    });

                    switchButtonsState(true, allButtons);
                    switchTaskStatusPollingInterval(INTERVAL_NORMAL);
                } else {
                    setLoadingStatusButton(submitButton, false, "A task is already running.", true);
                }

                setTimeout(() => {
                    submitButton.innerText = "Stop PSRV";
                }, 3000);

                return resp.json();
            })
            .then(data => {
                console.log(data)
            })
            .catch(error => {
                setLoadingStatusButton(submitButton, false, "An error occurred.", true);

                setTimeout(() => {
                    submitButton.disabled = false;
                    submitButton.innerText = "Stop PSRV";
                }, 5000);
            })
    }

    async function handleRestartServerSubmit(submitButton) {
        setLoadingStatusButton(submitButton, true, "Restarting server...", true);

        fetch('/v1/server/restart', {
            method: 'POST',
            headers: {
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
        })
            .then(async resp => {
                if (resp.ok) {
                    await new Promise(r => setTimeout(r, 500));
                    clearInterval(taskStatusInterval);
                    currentTaskStatusPollingInterval = 0;
                    checkServerStatus(submitButton);
                } else {
                    setLoadingStatusButton(submitButton, false, "Failed to restart server.", false);

                    setTimeout(() => {
                        submitButton.innerText = "Restart Server";
                    }, 5000);
                }
            })
            .catch(error => {
                // this is expected as the server goes down
                clearInterval(taskStatusInterval);
                currentTaskStatusPollingInterval = 0;
                setLoadingStatusButton(submitButton, true, "Waiting for the server to come back online...", true);
                checkServerStatus(submitButton);
            });
    }

    function checkServerStatus(submitButton) {
        let attempts = 0;
        const maxAttempts = 60;

        const interval = setInterval(() => {
            attempts++;

            fetch('/v1/server/health', { method: 'GET' })
                .then(response => {
                    if (response.ok) {
                        clearInterval(interval);
                        currentTaskStatusPollingInterval = 0;
                        setLoadingStatusButton(submitButton, false, "Server is back online!", false);
                        switchTaskStatusPollingInterval(INTERVAL_SLOW);

                        setTimeout(() => {
                            submitButton.innerText = "Restart Server";
                        }, 3000);
                    }
                })
                .catch(() => {
                    if (attempts >= maxAttempts) {
                        clearInterval(interval);
                        currentTaskStatusPollingInterval = 0;
                        setLoadingStatusButton(submitButton, false, "Server did not come back online.", false);

                        setTimeout(() => {
                            submitButton.innerText = "Restart Server";
                        }, 5000);
                    } else {
                        setLoadingStatusButton(submitButton, true, "Waiting for the server to come back online...", true);
                    }
                });
        }, 2000);
    }

    updateToolsForm.addEventListener('submit', (event) => {
        event.preventDefault();
        handleUpdateToolsSubmit();
    });

    releaseCheckForm.addEventListener('submit', (event) => {
        event.preventDefault();
        handleReleaseCheckSubmit();
    });

    dangerZoneForm.addEventListener('submit', (event) => {
        event.preventDefault();

        if (event.submitter.name === "stop_psrv") {
            handleStopPsrvSubmit(event.submitter);
        } else if (event.submitter.name === "restart_server") {
            handleRestartServerSubmit(event.submitter);
        }
    });

    replyToMessageIdInput.addEventListener("paste", (event) => {
        event.preventDefault();

        let paste = (event.clipboardData || window.clipboardData).getData("text");
        let processedValue = paste;

        try {
            const url = new URL(paste);

            if (url.hostname === 'teams.microsoft.com') {
                const params = new URLSearchParams(url.search);
                const parentMessageId = params.get('parentMessageId');

                if (parentMessageId) {
                    processedValue = parentMessageId;
                }
            }
        } catch (e) {
            processedValue = paste;
        }

        const input = event.target;
        const start = input.selectionStart;
        const end = input.selectionEnd;

        input.value = input.value.substring(0, start) +
            processedValue +
            input.value.substring(end);

        // Move the cursor to the end of pasted text
        input.selectionStart = input.selectionEnd = start + processedValue.length;
    });
});