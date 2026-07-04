import { useRef, useState } from 'react';
import { sendChat } from './api';

export default function ChatPanel({ onGraphChanged }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! Ask me to add or remove nodes and edges, or ask questions about your graph.',
    },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);

  const scrollDown = () =>
    setTimeout(() => scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' }), 50);

  const send = async (e) => {
    e?.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    setInput('');
    setMessages((m) => [...m, { role: 'user', text }]);
    setBusy(true);
    scrollDown();
    try {
      const { data } = await sendChat(text);
      setMessages((m) => [...m, { role: 'assistant', text: data.reply, intent: data.intent }]);
      if (data.graph_changed) onGraphChanged();
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: 'assistant', text: err.response?.data?.detail || 'Sorry, something went wrong.' },
      ]);
    } finally {
      setBusy(false);
      scrollDown();
    }
  };

  return (
    <aside className="chat">
      <div className="chat-head">Assistant</div>
      <div className="chat-scroll" ref={scrollRef}>
        {messages.map((m, i) => (
          <div key={i} className={`msg-row ${m.role}`}>
            <div className="bubble">
              {m.intent && <div><span className={`intent-tag ${m.intent}`}>{m.intent}</span></div>}
              {m.text}
            </div>
          </div>
        ))}
        {busy && <div className="thinking">thinking…</div>}
      </div>
      <form className="chat-input" onSubmit={send}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder='"Add a node called Physics" · "What connects to it?"'
          disabled={busy}
        />
        <button type="submit" disabled={busy || !input.trim()}>
          ↑
        </button>
      </form>
    </aside>
  );
}
