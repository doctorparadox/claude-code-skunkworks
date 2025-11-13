// Configuration
const API_ENDPOINT = '/api/chat';
const STORAGE_KEY = 'mood_support_conversation';

// State
let conversationHistory = [];
let isProcessing = false;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadConversationHistory();
    displayStoredMessages();

    // Enter key to send message
    document.getElementById('chatInput').addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
});

// Load conversation from localStorage
function loadConversationHistory() {
    try {
        const stored = localStorage.getItem(STORAGE_KEY);
        if (stored) {
            conversationHistory = JSON.parse(stored);
        }
    } catch (error) {
        console.error('Error loading conversation history:', error);
        conversationHistory = [];
    }
}

// Save conversation to localStorage
function saveConversationHistory() {
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(conversationHistory));
    } catch (error) {
        console.error('Error saving conversation history:', error);
    }
}

// Display stored messages on load
function displayStoredMessages() {
    const messagesContainer = document.getElementById('chatMessages');

    // If there's conversation history, clear the welcome message and display it
    if (conversationHistory.length > 0) {
        messagesContainer.innerHTML = '';

        conversationHistory.forEach(msg => {
            const messageDiv = createMessageElement(
                msg.role === 'user' ? 'user' : 'assistant',
                msg.content
            );
            messagesContainer.appendChild(messageDiv);
        });

        scrollToBottom();
    }
}

// Create a message element
function createMessageElement(type, content) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}`;

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;

    messageDiv.appendChild(contentDiv);
    return messageDiv;
}

// Create a system message element
function createSystemMessage(content) {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message system';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;

    messageDiv.appendChild(contentDiv);
    return messageDiv;
}

// Add message to chat
function addMessage(type, content) {
    const messagesContainer = document.getElementById('chatMessages');

    // Remove welcome message if it exists
    const welcomeMsg = messagesContainer.querySelector('.welcome-message');
    if (welcomeMsg) {
        welcomeMsg.remove();
    }

    const messageDiv = createMessageElement(type, content);
    messagesContainer.appendChild(messageDiv);
    scrollToBottom();
}

// Add system message
function addSystemMessage(content) {
    const messagesContainer = document.getElementById('chatMessages');
    const messageDiv = createSystemMessage(content);
    messagesContainer.appendChild(messageDiv);
    scrollToBottom();
}

// Show typing indicator
function showTypingIndicator() {
    const messagesContainer = document.getElementById('chatMessages');

    const typingDiv = document.createElement('div');
    typingDiv.className = 'message assistant';
    typingDiv.id = 'typing-indicator';

    const indicator = document.createElement('div');
    indicator.className = 'typing-indicator active';
    indicator.innerHTML = '<span></span><span></span><span></span>';

    typingDiv.appendChild(indicator);
    messagesContainer.appendChild(typingDiv);
    scrollToBottom();
}

// Hide typing indicator
function hideTypingIndicator() {
    const indicator = document.getElementById('typing-indicator');
    if (indicator) {
        indicator.remove();
    }
}

// Scroll to bottom of messages
function scrollToBottom() {
    const messagesContainer = document.getElementById('chatMessages');
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Send message
async function sendMessage() {
    if (isProcessing) return;

    const input = document.getElementById('chatInput');
    const message = input.value.trim();

    if (!message) return;

    // Clear input and disable
    input.value = '';
    input.disabled = true;
    document.getElementById('sendButton').disabled = true;
    isProcessing = true;

    // Add user message to UI
    addMessage('user', message);

    // Show typing indicator
    showTypingIndicator();

    try {
        // Send to API
        const response = await fetch(API_ENDPOINT, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: message,
                conversationHistory: conversationHistory
            })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Failed to get response');
        }

        const data = await response.json();

        // Hide typing indicator
        hideTypingIndicator();

        // Add assistant response to UI
        addMessage('assistant', data.reply);

        // Update conversation history
        conversationHistory = data.conversationHistory;
        saveConversationHistory();

    } catch (error) {
        console.error('Error:', error);
        hideTypingIndicator();
        addSystemMessage(`Error: ${error.message}. Please try again.`);
    } finally {
        // Re-enable input
        input.disabled = false;
        document.getElementById('sendButton').disabled = false;
        isProcessing = false;
        input.focus();
    }
}

// Clear conversation
function clearConversation() {
    if (confirm('Are you sure you want to clear this conversation? This cannot be undone.')) {
        conversationHistory = [];
        localStorage.removeItem(STORAGE_KEY);

        const messagesContainer = document.getElementById('chatMessages');
        messagesContainer.innerHTML = `
            <div class="welcome-message">
                <h2>Welcome</h2>
                <p>I'm here to listen and support you. Whether you're having a tough day or just need someone to talk to, this is a safe, judgment-free space.</p>
                <p style="margin-top: 12px;">How are you feeling today?</p>
            </div>
        `;
    }
}
