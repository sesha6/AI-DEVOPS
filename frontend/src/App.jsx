import { useEffect, useMemo, useState } from 'react';
import { api } from './api';

const initialForm = { title: '', requester: '', description: '' };

function Pill({ children, tone = 'slate' }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

function priorityTone(priority) {
  return ({ Critical: 'red', High: 'orange', Medium: 'blue', Low: 'green' })[priority] || 'slate';
}

function App() {
  const [tickets, setTickets] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [selected, setSelected] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [filter, setFilter] = useState('All');

  async function refresh() {
    const rows = await api.listTickets();
    setTickets(rows);
    if (selected) setSelected(rows.find((row) => row.id === selected.id) || null);
  }

  useEffect(() => {
    refresh().catch((err) => setError(`Could not load tickets: ${err.message}`));
    // Initial page load only. Actions call refresh after mutations.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const counts = useMemo(() => ({
    total: tickets.length,
    open: tickets.filter((ticket) => ticket.status === 'Open').length,
    progress: tickets.filter((ticket) => ticket.status === 'In Progress').length,
    resolved: tickets.filter((ticket) => ticket.status === 'Resolved').length,
  }), [tickets]);

  const visibleTickets = tickets.filter((ticket) => filter === 'All' || ticket.status === filter);

  async function submitTicket(event) {
    event.preventDefault();
    setBusy(true); setError(''); setNotice('');
    try {
      const created = await api.createTicket(form);
      setForm(initialForm);
      setSelected(created);
      setAnalysis(null);
      setNotice(`Ticket #${created.id} created successfully.`);
      await refresh();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function runAnalysis(ticket) {
    setBusy(true); setError(''); setNotice(''); setSelected(ticket);
    try {
      const result = await api.analyzeTicket(ticket.id);
      setAnalysis(result);
      setNotice(`AI triage completed for ticket #${ticket.id}.`);
      await refresh();
    } catch (err) { setError(err.message); setAnalysis(null); }
    finally { setBusy(false); }
  }

  async function changeStatus(ticket, status) {
    setBusy(true); setError('');
    try {
      await api.updateStatus(ticket.id, status);
      await refresh();
      setNotice(`Ticket #${ticket.id} moved to ${status}.`);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  function selectTicket(ticket) {
    setSelected(ticket);
    setAnalysis(ticket.ai_summary ? {
      summary: ticket.ai_summary,
      category: ticket.ai_category,
      priority: ticket.ai_priority,
      suggested_steps: ticket.ai_steps || [],
      provider: ticket.ai_provider,
    } : null);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">O</div><div><strong>OrbitDesk</strong><span>IT SERVICE CENTER</span></div></div>
        <div className="nav-label">WORKSPACE</div>
        <div className="nav-item active"><span>▦</span> Ticket overview</div>
        <div className="nav-item"><span>✦</span> AI triage assistant <Pill tone="purple">BETA</Pill></div>
        <div className="sidebar-bottom"><div className="avatar">IT</div><div><strong>IT Support Team</strong><span>Demo workspace</span></div></div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div><div className="eyebrow">SERVICE OPERATIONS / OVERVIEW</div><h1>Helpdesk command center</h1><p>Track incidents, manage requests and use AI to speed up first-line triage.</p></div><div className="topbar-right"><Pill tone="green">● API workspace</Pill><div className="profile">ST</div></div></header>

        <section className="stat-grid">
          <div className="stat-card"><span>Total tickets</span><strong>{counts.total}</strong><small>All requests received</small></div>
          <div className="stat-card"><span>Open</span><strong>{counts.open}</strong><small>Awaiting triage</small></div>
          <div className="stat-card"><span>In progress</span><strong>{counts.progress}</strong><small>Being investigated</small></div>
          <div className="stat-card"><span>Resolved</span><strong>{counts.resolved}</strong><small>Closed by support</small></div>
        </section>

        {error && <div className="alert error">{error}</div>}
        {notice && <div className="alert success">{notice}</div>}

        <div className="content-grid">
          <section className="panel tickets-panel">
            <div className="panel-heading"><div><h2>Support tickets</h2><p>Incoming employee incidents and service requests</p></div><select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter tickets"><option>All</option><option>Open</option><option>In Progress</option><option>Resolved</option></select></div>
            {visibleTickets.length === 0 ? <div className="empty-state"><div className="empty-icon">▤</div><strong>No tickets yet</strong><span>Create the first ticket using the form.</span></div> : <div className="ticket-list">{visibleTickets.map((ticket) => <button className={`ticket-row ${selected?.id === ticket.id ? 'selected' : ''}`} key={ticket.id} onClick={() => selectTicket(ticket)}><div className="ticket-icon">{ticket.category === 'Unclassified' ? '◈' : '⌘'}</div><div className="ticket-main"><strong>#{ticket.id} · {ticket.title}</strong><span>{ticket.requester} · {ticket.category}</span></div><div className="ticket-meta"><Pill tone={priorityTone(ticket.ai_priority || ticket.priority)}>{ticket.ai_priority || ticket.priority}</Pill><span className="status-text">{ticket.status}</span></div></button>)}</div>}
            <div className="section-divider" />
            <div className="form-heading"><div><h2>Raise a ticket</h2><p>Submit an employee issue for support</p></div><Pill tone="slate">NEW REQUEST</Pill></div>
            <form className="ticket-form" onSubmit={submitTicket}>
              <label>Issue title<input required minLength="5" maxLength="160" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. VPN authentication failing" /></label>
              <label>Requester name<input required minLength="2" maxLength="120" value={form.requester} onChange={(e) => setForm({ ...form, requester: e.target.value })} placeholder="e.g. Sesha Kumar" /></label>
              <label>Describe the problem<textarea required minLength="10" maxLength="5000" rows="4" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What happened? Include the error message and what you tried..." /></label>
              <button className="primary-button" disabled={busy} type="submit">{busy ? 'Working…' : '＋ Create support ticket'}</button>
            </form>
          </section>

          <section className="panel assistant-panel">
            <div className="assistant-banner"><div className="sparkle">✦</div><div><span>ORBIT AI</span><h2>Ticket intelligence</h2><p>AI-assisted first-line analysis for support teams.</p></div></div>
            {!selected ? <div className="assistant-empty"><div className="orbit">✧</div><strong>Select a ticket to begin</strong><p>Choose a ticket from the list, then run AI triage to get a summary, priority recommendation and troubleshooting steps.</p></div> : <div className="analysis-content"><div className="selected-ticket"><span>SELECTED TICKET</span><strong>#{selected.id} · {selected.title}</strong><p>{selected.description}</p></div>{analysis ? <><div className="analysis-title"><h3>AI triage result</h3><Pill tone="purple">✦ ANALYSED</Pill></div><div className="recommendation-grid"><div><span>AI category</span><strong>{analysis.category}</strong></div><div><span>Suggested priority</span><strong><Pill tone={priorityTone(analysis.priority)}>{analysis.priority}</Pill></strong></div></div><div className="summary-block"><span>TECHNICAL SUMMARY</span><p>{analysis.summary}</p></div><div className="steps-block"><span>RECOMMENDED FIRST CHECKS</span><ol>{analysis.suggested_steps.map((step, index) => <li key={index}>{step}</li>)}</ol></div><div className="provider-note">Analysis source: {analysis.provider}</div><p className="human-note">AI output is advisory. A support engineer must validate recommendations and follow company procedures.</p></> : <div className="run-ai-card"><div className="run-ai-icon">✦</div><strong>Ready to analyse this ticket</strong><p>AI will classify the issue, suggest a priority and prepare a practical troubleshooting checklist.</p><button className="primary-button" disabled={busy} onClick={() => runAnalysis(selected)}>✦ Run AI triage</button></div>}
              <div className="status-control"><label>Ticket workflow status<select value={selected.status} disabled={busy} onChange={(e) => changeStatus(selected, e.target.value)}><option>Open</option><option>In Progress</option><option>Resolved</option></select></label></div>
            </div>}
          </section>
        </div>
        <footer>OrbitDesk demo · Three-tier application · AI recommendations require human validation</footer>
      </main>
    </div>
  );
}

export default App;
