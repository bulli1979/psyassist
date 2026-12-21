import { FormEvent, useState } from 'react';
import { apiFetch } from '../api/client';
import { appConfig } from '../config';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';
import { MarkdownReply } from './MarkdownReply';

interface Citation {
  title?: string;
  source?: string;
  snippet?: string;
  patient_id?: string;
  document?: string;
  href?: string;
}

interface ChatResponse {
  reply: string;
  citations?: Citation[];
}

interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  citations?: Citation[];
}

export function ChatPage() {
  const { getAccessToken } = useAuth();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openCitation = async (citation: Citation) => {
    const name = citation.document?.split('/').pop();
    if (!citation.patient_id || !name) {
      return;
    }
    const token = await getAccessToken();
    const headers = new Headers();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    const base = appConfig.apiBaseUrl.replace(/\/$/, '');
    const res = await fetch(
      `${base}/graph/patients/${encodeURIComponent(citation.patient_id)}/documents/${encodeURIComponent(name)}`,
      { headers },
    );
    if (!res.ok) {
      setError('Quelle konnte nicht geöffnet werden.');
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank', 'noopener');
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || loading) {
      return;
    }
    setError(null);
    setLoading(true);
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');

    try {
      const data = await apiFetch<ChatResponse>(
        '/chat',
        {
          method: 'POST',
          body: JSON.stringify({ message: trimmed }),
        },
        getAccessToken,
      );
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: data.reply, citations: data.citations },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Anfrage fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="chat-layout">
      <div className="chat-messages" aria-live="polite">
        {messages.length === 0 && (
          <p className="muted chat-empty">Stellen Sie eine Frage zu PROM-Daten.</p>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-bubble-${msg.role}`}>
            {msg.role === 'assistant' ? (
              <MarkdownReply text={msg.text} />
            ) : (
              <p className="chat-plain">{msg.text}</p>
            )}
            {msg.citations && msg.citations.length > 0 && (
              <ul className="citations">
                {msg.citations.map((c, j) => (
                  <li key={j}>
                    {c.href && c.patient_id && c.document ? (
                      <button
                        type="button"
                        className="citation-link"
                        onClick={() => void openCitation(c)}
                      >
                        {c.title ?? 'Quelle'}
                      </button>
                    ) : (
                      <strong>{c.title ?? 'Quelle'}</strong>
                    )}
                    {c.snippet && <span> — {c.snippet}</span>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
        {loading && <LoadingStatus>Antwort wird geladen…</LoadingStatus>}
        {error && <p className="error-text">{error}</p>}
      </div>
      <form className="chat-input-row" onSubmit={(e) => void onSubmit(e)}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Nachricht eingeben…"
          disabled={loading}
          aria-label="Nachricht"
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={loading || !input.trim()}
          aria-busy={loading || undefined}
        >
          {loading && <Spinner />}
          Senden
        </button>
      </form>
    </div>
  );
}
