// WebSocket connection
//let ws = new WebSocket("ws://localhost:8000/ws");
// Use correct ws:// or wss:// based on current page
const wsProto = location.protocol === 'https:' ? 'wss' : 'ws';
let ws = new WebSocket(`${wsProto}://${location.host}/ws`);

let isListening = false;
let isMuted = false;
let isRecording = false;
let mediaStream;

const micButton = document.getElementById('micButton');
const muteButton = document.getElementById('muteButton');
const micIcon = document.getElementById('micIcon');
const muteIcon = document.getElementById('muteIcon');
const micStatus = document.getElementById('micStatus');
const chatContainer = document.getElementById('chatContainer');

$('#chatContainer').hide();
$('#loader-gif').hide();

console.log("Marked loaded:", typeof marked); // Should output "function"

function formatAssistantMessage(content) {
    // Check if the content is a valid string
    if (typeof content !== 'string') {
        console.warn("Invalid content type. Expected a string.");
        return content; // If it's not a string, return the content as is
    }

    // Convert markdown to HTML using the 'marked' function
    try {
        return marked(content); // Use marked to convert markdown to HTML
    } catch (error) {
        console.error("Error converting markdown:", error);
        return content; // Fallback to raw content if conversion fails
    }
}

function createSentimentDisplay(sentimentLabel, displayScore, sentimentColor) {
    return `<span class="sentiment-display ${sentimentColor}" title="Sentiment Score: ${displayScore.toFixed(3)}">
                ${sentimentLabel}
                <span class="sentiment-score">(${displayScore >= 0 ? '+' : ''}${displayScore.toFixed(2)})</span>
            </span>`;
}

ws.onmessage = function (event) {
    const data = JSON.parse(event.data);

    if (data.content) {
        // Create message container
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${data.role}-message`;

        // Create message header with sender and sentiment (for assistant)
        const headerDiv = document.createElement('div');
        headerDiv.className = 'message-header';

        const senderSpan = document.createElement('span');
        senderSpan.className = 'message-sender';
        senderSpan.textContent = data.role === 'user' ? 'You' : 'Assistant';
        headerDiv.appendChild(senderSpan);

        // Add sentiment display for both user and assistant messages
        if (data.sentiment_label && data.display_score !== undefined) {
            const sentimentSpan = document.createElement('span');
            sentimentSpan.innerHTML = createSentimentDisplay(
                data.sentiment_label,
                data.display_score,
                data.sentiment_color
            );
            headerDiv.appendChild(sentimentSpan);
        }

        // Create content div
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        // Format the content if it's from the assistant
        if (data.role === 'assistant') {
            contentDiv.innerHTML = formatAssistantMessage(data.content);
        } else {
            contentDiv.textContent = data.content;
        }

        // Assemble the message
        messageDiv.appendChild(headerDiv);
        messageDiv.appendChild(contentDiv);

        chatContainer.appendChild(messageDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    // Handle status messages
    if (data.status) {
        $('#loader-gif').toggle(
            data.status === 'Listening...' ||
            data.status === 'Processing...' ||
            data.status === 'Speaking...'
        );
    }
};

// Main microphone button click handler
micButton.onclick = function () {
    if (!isRecording) {
        // Start recording
        startRecording();
    } else {
        // Stop recording
        stopRecording();
    }
};

// Mute/unmute button click handler
muteButton.onclick = function () {
    toggleMute();
};

function startRecording() {
    $('#no-chat').hide();
    $('#chatContainer').show();

    isRecording = true;
    isListening = true;
    isMuted = false;

    // Update mic button appearance
    micButton.classList.remove('mic-inactive');
    micButton.classList.add('mic-active');
    micStatus.textContent = 'Stop';
    micButton.title = 'Click to stop recording';

    // Show mute button
    muteButton.style.display = 'flex';
    muteButton.classList.remove('muted');

    // Update mute icon to unmuted state
    muteIcon.innerHTML = `
        <path d="M12 14c1.66 0 2.99-1.34 2.99-3L15 5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" fill="currentColor"/>
        <path d="M17.3 11c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.49 6-3.31 6-6.72h-1.7z" fill="currentColor"/>
    `;

    // Start audio recording
    startAudioRecording();

    // Send start message to WebSocket
    if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ action: 'start', message: 'start' }));
    }
}
function stopRecording() {
    isRecording = false;
    isListening = false;
    isMuted = false;

    micButton.classList.remove('mic-active');
    micButton.classList.add('mic-inactive');
    micStatus.textContent = 'Start';
    micButton.title = 'Click to start recording';

    muteButton.style.display = 'none';

    stopAudioRecording();

    if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ action: 'stop', message: 'stop' }));
    }

    // Hit the summary endpoint (empty for now)
    fetch('/chat_summary', { method: 'POST' }).catch(() => {});


}


function toggleMute() {
    if (!isRecording) return; // Can't mute if not recording

    isMuted = !isMuted;

    if (isMuted) {
        // Mute the microphone
        muteButton.classList.add('muted');
        muteButton.title = 'Unmute microphone';

        // Update mute icon to muted state (with X)
        muteIcon.innerHTML = `
            <path d="M12 14c1.66 0 2.99-1.34 2.99-3L15 5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" fill="currentColor"/>
            <path d="M17.3 11c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.49 6-3.31 6-6.72h-1.7z" fill="currentColor"/>
            <line x1="1" y1="1" x2="23" y2="23" stroke="currentColor" stroke-width="2"/>
        `;

        // Temporarily stop audio processing (but keep stream active)
        // The audio processing will check isMuted flag
    } else {
        // Unmute the microphone
        muteButton.classList.remove('muted');
        muteButton.title = 'Mute microphone';

        // Update mute icon to unmuted state
        muteIcon.innerHTML = `
            <path d="M12 14c1.66 0 2.99-1.34 2.99-3L15 5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" fill="currentColor"/>
            <path d="M17.3 11c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.49 6-3.31 6-6.72h-1.7z" fill="currentColor"/>
        `;
    }

    // Send mute/unmute message to WebSocket
    if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
            action: isMuted ? 'mute' : 'unmute',
            message: isMuted ? 'Microphone is muted.' : 'Microphone is unmuted.'
        }));
    }
}

function startAudioRecording() {
    if (isMuted || !isRecording) return; // Don't start if muted or not recording

    navigator.mediaDevices.getUserMedia({ audio: true })
        .then(function (stream) {
            mediaStream = stream;
            const audioContext = new AudioContext();
            const source = audioContext.createMediaStreamSource(stream);
            const processor = audioContext.createScriptProcessor(1024, 1, 1);

            source.connect(processor);
            processor.connect(audioContext.destination);

            processor.onaudioprocess = function (e) {
                // Only process audio if recording is active and not muted
                if (isRecording && !isMuted) {
                    const audioData = e.inputBuffer.getChannelData(0);
                    const audioBlob = new Blob([new Float32Array(audioData).buffer], { type: 'audio/wav' });
                    const reader = new FileReader();

                    reader.onloadend = function () {
                        const base64Audio = reader.result.split(',')[1];
                        if (ws.readyState === WebSocket.OPEN && isRecording && !isMuted) {
                            ws.send(JSON.stringify({ action: 'audio', audio: base64Audio }));
                        }
                    };
                    reader.readAsDataURL(audioBlob);
                }
            };
        })
        .catch(err => console.error('Microphone error:', err));
}

function stopAudioRecording() {
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop()); // Stop all tracks
        mediaStream = null; // Nullify the mediaStream reference
    }
}