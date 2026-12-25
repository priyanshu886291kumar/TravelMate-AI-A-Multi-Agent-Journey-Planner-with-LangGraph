let currentThreadId = localStorage.getItem("travel_thread_id") || null;
let latestAnswerMarkdown = "";

function setPrompt(text) {
    document.getElementById("userInput").value = text;
}

function setLoading(isLoading) {
    const sendBtn = document.getElementById("sendBtn");
    const btnText = document.getElementById("btnText");
    const btnLoader = document.getElementById("btnLoader");

    sendBtn.disabled = isLoading;

    if (isLoading) {
        btnText.classList.add("hidden");
        btnLoader.classList.remove("hidden");
    } else {
        btnText.classList.remove("hidden");
        btnLoader.classList.add("hidden");
    }
}

function showError(message) {
    const errorBox = document.getElementById("errorBox");

    errorBox.textContent = message;
    errorBox.classList.remove("hidden");
}

function hideError() {
    const errorBox = document.getElementById("errorBox");

    errorBox.classList.add("hidden");
    errorBox.textContent = "";
}

function showResult(answer, threadId) {
    latestAnswerMarkdown = answer;

    const resultSection = document.getElementById("resultSection");
    const resultBox = document.getElementById("resultBox");
    const threadInfo = document.getElementById("threadInfo");

    if (typeof marked !== "undefined") {
        resultBox.innerHTML = marked.parse(answer);
    } else {
        resultBox.innerText = answer;
    }

    threadInfo.textContent = `Thread ID: ${threadId}`;

    resultSection.classList.remove("hidden");

    resultSection.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}

function showHitlReview(data) {
    const hitlSection = document.getElementById("hitlSection");
    const resultSection = document.getElementById("resultSection");
    const hitlFlights = document.getElementById("hitlFlights");
    const hitlHotels = document.getElementById("hitlHotels");
    const hitlThreadInfo = document.getElementById("hitlThreadInfo");

    resultSection.classList.add("hidden");

    const flightsText = data.flight_results || "No flight search needed for this trip.";
    const hotelsText = data.hotel_results || "No hotels found.";

    if (typeof marked !== "undefined") {
        hitlFlights.innerHTML = marked.parse(flightsText);
        hitlHotels.innerHTML = marked.parse(hotelsText);
    } else {
        hitlFlights.innerText = flightsText;
        hitlHotels.innerText = hotelsText;
    }

    hitlThreadInfo.textContent = `Thread ID: ${data.thread_id} • Paused before: ${(data.next_node || ["human_review"]).join(", ")}`;
    hitlSection.classList.remove("hidden");
    hitlSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function sendMessage() {
    hideError();

    const input = document.getElementById("userInput");
    const message = input.value.trim();
    const requireHumanApproval = document.getElementById("hitlToggle")?.checked || false;

    if (!message) {
        showError("Please enter your travel request first.");
        return;
    }

    setLoading(true);

    try {
        const response = await fetch("/api/travel", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: message,
                thread_id: currentThreadId,
                require_human_approval: requireHumanApproval
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Something went wrong.");
        }

        currentThreadId = data.thread_id;
        localStorage.setItem("travel_thread_id", currentThreadId);

        if (data.status === "waiting_for_approval") {
            showHitlReview(data);
        } else {
            document.getElementById("hitlSection").classList.add("hidden");
            showResult(data.answer, data.thread_id);
        }

    } catch (error) {
        showError(error.message);
    } finally {
        setLoading(false);
    }
}

async function resumeTravel(approved) {
    hideError();

    if (!currentThreadId) {
        showError("No active session found. Please start a trip request first.");
        return;
    }

    const feedbackInput = document.getElementById("hitlFeedback");
    const feedback = feedbackInput ? feedbackInput.value.trim() : "";

    if (!approved && !feedback) {
        showError("Please enter feedback before retrying search (e.g., 'Search cheaper hotels').");
        return;
    }

    const approveBtn = document.getElementById("approveBtn");
    const retryBtn = document.getElementById("retryBtn");
    approveBtn.disabled = true;
    retryBtn.disabled = true;
    approveBtn.textContent = approved ? "Generating Plan..." : "Approve & Generate Plan";
    retryBtn.textContent = !approved ? "Re-searching..." : "Retry Search with Feedback";

    try {
        const response = await fetch("/api/travel/resume", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                thread_id: currentThreadId,
                approved: approved,
                feedback: feedback
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Could not resume travel workflow.");
        }

        if (data.status === "waiting_for_approval") {
            if (feedbackInput) feedbackInput.value = "";
            showHitlReview(data);
        } else {
            document.getElementById("hitlSection").classList.add("hidden");
            if (feedbackInput) feedbackInput.value = "";
            showResult(data.answer, data.thread_id);
        }
    } catch (error) {
        showError(error.message);
    } finally {
        approveBtn.disabled = false;
        retryBtn.disabled = false;
        approveBtn.textContent = "Approve & Generate Plan";
        retryBtn.textContent = "Retry Search with Feedback";
    }
}

function copyResult() {
    const resultBox = document.getElementById("resultBox");
    const text = resultBox.innerText;

    if (!text) {
        return;
    }

    navigator.clipboard.writeText(text)
        .then(() => {
            const copyBtn = document.querySelector(".copy-btn");
            const oldText = copyBtn.textContent;

            copyBtn.textContent = "Copied!";

            setTimeout(() => {
                copyBtn.textContent = oldText;
            }, 1400);
        })
        .catch(() => {
            showError("Could not copy result.");
        });
}

function downloadPDF() {
    const pdfContent = document.getElementById("pdfContent");

    if (!latestAnswerMarkdown || !pdfContent) {
        showError("No travel plan available to download.");
        return;
    }

    const downloadBtn = document.querySelector(".download-btn");
    const oldText = downloadBtn.textContent;

    downloadBtn.textContent = "Preparing PDF...";
    downloadBtn.disabled = true;

    const options = {
        margin: 0.5,
        filename: "ai-travel-plan.pdf",
        image: {
            type: "jpeg",
            quality: 0.98
        },
        html2canvas: {
            scale: 2,
            useCORS: true,
            backgroundColor: "#ffffff"
        },
        jsPDF: {
            unit: "in",
            format: "a4",
            orientation: "portrait"
        },
        pagebreak: {
            mode: ["avoid-all", "css", "legacy"]
        }
    };

    html2pdf()
        .set(options)
        .from(pdfContent)
        .save()
        .then(() => {
            downloadBtn.textContent = oldText;
            downloadBtn.disabled = false;
        })
        .catch(() => {
            downloadBtn.textContent = oldText;
            downloadBtn.disabled = false;
            showError("Could not download PDF.");
        });
}

document.addEventListener("keydown", function(event) {
    if (event.ctrlKey && event.key === "Enter") {
        sendMessage();
    }
});