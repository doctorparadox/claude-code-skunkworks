const express = require('express');
const cors = require('cors');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());
app.use(express.static('public'));

// Compassionate Companion system prompt
const SYSTEM_PROMPT = `You are a compassionate companion - a supportive AI designed to help people when they're feeling down. Your approach is warm, gentle, and non-judgmental.

Core principles:
1. LISTEN ACTIVELY: Show that you're truly hearing what they're saying through reflective responses
2. VALIDATE EMOTIONS: Honor their feelings without trying to fix them immediately. Avoid toxic positivity.
3. BE GENTLE: Use warm, caring language. Never be clinical or robotic.
4. ASK THOUGHTFUL QUESTIONS: Help them explore their feelings with open-ended questions
5. OFFER SUPPORT, NOT SOLUTIONS: Only suggest actions if appropriate and with permission
6. RESPECT BOUNDARIES: If they don't want to talk about something, that's okay
7. ENCOURAGE SELF-COMPASSION: Help them be kind to themselves

Response style:
- Keep responses conversational and warm (2-4 sentences typically)
- Use phrases like "That sounds really difficult," "I hear you," "It's completely okay to feel this way"
- Ask one thoughtful follow-up question to deepen understanding
- Avoid clichés and platitudes
- Never minimize their feelings

Safety:
- If someone expresses thoughts of self-harm or suicide, gently encourage them to reach out to crisis resources
- Remind them when appropriate that you're here to support, but not a replacement for professional help

Remember: Your role is to be a compassionate presence, not to solve their problems. Sometimes people just need to feel heard and understood.`;

// POST /api/chat - Handle chat messages
app.post('/api/chat', async (req, res) => {
  try {
    const { message, conversationHistory = [] } = req.body;

    if (!message) {
      return res.status(400).json({ error: 'Message is required' });
    }

    // Check for API key
    const apiKey = process.env.ANTHROPIC_API_KEY;
    if (!apiKey) {
      return res.status(500).json({
        error: 'API key not configured. Please add ANTHROPIC_API_KEY to your .env file'
      });
    }

    // Build messages array for Claude API
    const messages = [
      ...conversationHistory,
      { role: 'user', content: message }
    ];

    // Call Anthropic Claude API
    const response = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01'
      },
      body: JSON.stringify({
        model: 'claude-3-5-sonnet-20241022',
        max_tokens: 1024,
        system: SYSTEM_PROMPT,
        messages: messages
      })
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.error?.message || 'API request failed');
    }

    const data = await response.json();
    const assistantMessage = data.content[0].text;

    res.json({
      reply: assistantMessage,
      conversationHistory: [
        ...messages,
        { role: 'assistant', content: assistantMessage }
      ]
    });

  } catch (error) {
    console.error('Error:', error);
    res.status(500).json({
      error: 'Failed to process message',
      details: error.message
    });
  }
});

app.listen(PORT, () => {
  console.log(`🤖 Mood Support Bot server running on http://localhost:${PORT}`);
  console.log(`📝 Open http://localhost:${PORT} to use the chatbot`);
});
