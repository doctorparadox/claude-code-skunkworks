# Compassionate Companion - Mood Support Bot

A web-based AI chatbot designed to provide emotional support and companionship when you're feeling down. Built with empathy and compassion at its core.

## 🌟 Features

- **Empathetic Conversations**: Powered by Claude AI with a carefully crafted compassionate companion persona
- **Active Listening**: Validates emotions and provides thoughtful, non-judgmental responses
- **Conversation Memory**: Remembers past conversations using localStorage for continuity
- **Beautiful UI**: Clean, calming interface optimized for emotional comfort
- **Easy to Embed**: Can be embedded in blog posts or any website
- **Privacy-Focused**: Conversations stored locally in your browser

## 🚀 Quick Start

### Prerequisites

- Node.js (v14 or higher)
- An Anthropic API key ([get one here](https://console.anthropic.com/))

### Installation

1. **Clone the repository** (or navigate to the project directory)

2. **Install dependencies**
   ```bash
   npm install
   ```

3. **Set up your API key**
   ```bash
   cp .env.example .env
   ```

   Then edit `.env` and add your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your_actual_api_key_here
   ```

4. **Start the server**
   ```bash
   npm start
   ```

5. **Open your browser**

   Navigate to: `http://localhost:3000`

## 📖 How It Works

### Architecture

- **Frontend**: Vanilla HTML/CSS/JS for maximum portability and easy embedding
- **Backend**: Node.js/Express server that proxies requests to Anthropic's Claude API
- **Memory**: localStorage for client-side conversation persistence
- **AI**: Claude 3.5 Sonnet with a specialized system prompt focused on compassionate support

### The Compassionate Companion Approach

The bot is designed around these principles:

1. **Active Listening** - Reflects back what the user shares to show understanding
2. **Emotional Validation** - Honors feelings without trying to immediately fix them
3. **Gentle Guidance** - Only offers suggestions when appropriate and with permission
4. **Open-Ended Questions** - Helps users explore their feelings more deeply
5. **Non-Judgmental Space** - Creates a safe environment for emotional expression

## 🎨 Embedding in a Blog Post

### Option 1: Iframe Embed

```html
<iframe
  src="http://your-server.com"
  width="100%"
  height="750px"
  style="border: none; border-radius: 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.1);"
></iframe>
```

### Option 2: Direct Integration

Copy the contents of `public/index.html` and `public/chat.js` directly into your blog post, adjusting the API endpoint as needed.

## 🔧 Customization

### Changing the Bot's Personality

Edit the `SYSTEM_PROMPT` in `server.js` (lines 11-38) to adjust the bot's approach, tone, and guidelines.

### Styling

Modify the CSS in `public/index.html` (lines 8-218) to match your website's design.

### API Configuration

The bot uses Claude 3.5 Sonnet by default. To change the model, edit line 71 in `server.js`:

```javascript
model: 'claude-3-5-sonnet-20241022', // Change this to another Claude model
```

## 🛡️ Privacy & Safety

- **Local Storage**: Conversations are stored in the user's browser, not on your server
- **Crisis Detection**: The system prompt includes guidance for handling crisis situations
- **Not a Replacement**: The bot clearly communicates it's not a replacement for professional help
- **API Security**: API keys are kept server-side and never exposed to the client

## 📝 API Endpoints

### POST `/api/chat`

Send a message and receive a response.

**Request Body:**
```json
{
  "message": "I'm feeling really overwhelmed today",
  "conversationHistory": [
    { "role": "user", "content": "previous message" },
    { "role": "assistant", "content": "previous response" }
  ]
}
```

**Response:**
```json
{
  "reply": "I hear you. Feeling overwhelmed is really difficult...",
  "conversationHistory": [
    // Updated history with new exchange
  ]
}
```

## 🚀 Deployment

### Deploy to Production

1. Choose a hosting platform (Heroku, Railway, DigitalOcean, etc.)
2. Set the `ANTHROPIC_API_KEY` environment variable
3. Deploy the app
4. Update the API endpoint in `chat.js` if hosting frontend separately

### Environment Variables

- `ANTHROPIC_API_KEY` - Required. Your Anthropic API key
- `PORT` - Optional. Server port (defaults to 3000)

## 🤝 Contributing

This is a simple prototype. Potential improvements:

- [ ] Add user authentication for server-side conversation storage
- [ ] Implement conversation export (PDF, text)
- [ ] Add mood tracking over time
- [ ] Multi-language support
- [ ] Voice input/output
- [ ] Integration with crisis helpline resources
- [ ] Customizable themes

## 📄 License

This project is released into the public domain under CC0 1.0 Universal. See the LICENSE file for details.

## ⚠️ Disclaimer

This chatbot is designed to provide emotional support and companionship, but it is **not a substitute for professional mental health care**. If you're experiencing a mental health crisis, please contact:

- **National Suicide Prevention Lifeline**: 988 (US)
- **Crisis Text Line**: Text HOME to 741741 (US)
- **International Association for Suicide Prevention**: https://www.iasp.info/resources/Crisis_Centres/

## 💬 Usage Tips

**For Users:**
- Be open and honest about your feelings
- Take your time - there's no rush
- Remember you can clear the conversation anytime
- This bot remembers your conversation until you clear it

**For Blog Owners:**
- Consider adding crisis resources near the chatbot
- Make it clear this is AI-powered support, not professional therapy
- Test the embedded version on different devices
- Monitor your API usage to manage costs

---

Built with compassion 💜
