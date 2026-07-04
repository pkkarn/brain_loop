import { useCallback, useEffect, useState } from 'react';
import Login from './Login';
import GraphCanvas from './GraphCanvas';
import ChatPanel from './ChatPanel';
import { fetchGraph } from './api';

export default function App() {
  const [authed, setAuthed] = useState(!!localStorage.getItem('token'));
  const [graph, setGraph] = useState(null);

  const loadGraph = useCallback(async () => {
    try {
      const { data } = await fetchGraph();
      setGraph(data);
    } catch (e) {
      if (e.response?.status === 401) {
        localStorage.removeItem('token');
        setAuthed(false);
      }
    }
  }, []);

  useEffect(() => {
    if (authed) loadGraph();
  }, [authed, loadGraph]);

  if (!authed) return <Login onAuthed={() => setAuthed(true)} />;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="dot" />
          Brain <em>Loop</em>
        </div>
        <button
          className="btn-ghost"
          onClick={() => {
            localStorage.removeItem('token');
            setAuthed(false);
            setGraph(null);
          }}
        >
          Logout
        </button>
      </header>
      <div className="workspace">
        {graph ? <GraphCanvas graph={graph} /> : <div className="canvas-area" />}
        <ChatPanel onGraphChanged={loadGraph} />
      </div>
    </div>
  );
}
