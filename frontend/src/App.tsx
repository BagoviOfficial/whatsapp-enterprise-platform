import { useCallback, useState } from "react";
import type { FormEvent } from "react";

type Integration = {
  id: string;
  provider: string;
  slug: string;
  display_name: string;
  description: string;
  status: "draft" | "active" | "disabled" | "error";
  config: Record<string, unknown>;
  credential_configured: boolean;
  scope: string;
};

const API = "/api";

export default function App() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState("");
  const [organisationId, setOrganisationId] = useState("");
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [provider, setProvider] = useState("meta_whatsapp");
  const [slug, setSlug] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [configText, setConfigText] = useState('{"api_version":"v26.0"}');
  const [credentialText, setCredentialText] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const api = useCallback(async (path: string, options: RequestInit = {}) => {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    const body = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      const detail = body?.detail || body?.credentials || body?.non_field_errors;
      throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
    }
    return body;
  }, [token]);

  const login = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const data = await fetch(`${API}/auth/token/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const result = await data.json();
      if (!data.ok) throw new Error(result.detail || "Sign-in failed. Check the account and password.");
      setToken(result.access);
      setPassword("");
      setMessage("Signed in. Access token is held in memory for this browser session.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  const loadIntegrations = async () => {
    setBusy(true);
    setMessage("");
    try {
      const query = organisationId.trim()
        ? `?organisation_id=${encodeURIComponent(organisationId.trim())}`
        : "?scope=platform";
      const data = await api(`/integrations/${query}`);
      setIntegrations(data);
      setMessage(`${data.length} integration(s) loaded.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not load integrations.");
    } finally {
      setBusy(false);
    }
  };

  const createIntegration = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const payload = {
        scope: organisationId.trim() ? "organisation" : "platform",
        ...(organisationId.trim() ? { organisation_id: organisationId.trim() } : {}),
        provider,
        slug,
        display_name: displayName,
        config: JSON.parse(configText),
      };
      const created = await api("/integrations/", { method: "POST", body: JSON.stringify(payload) });
      setSelectedId(created.id);
      setIntegrations((current) => [created, ...current]);
      setMessage("Integration created. Add its credentials through the encrypted vault form.");
      setSlug("");
      setDisplayName("");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not create integration. Check the JSON configuration.");
    } finally {
      setBusy(false);
    }
  };

  const saveCredentials = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedId) {
      setMessage("Select or create an integration before storing credentials.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const credentials = JSON.parse(credentialText);
      await api(`/integrations/${selectedId}/credentials/`, {
        method: "PUT",
        body: JSON.stringify({ credentials }),
      });
      setCredentialText("");
      setMessage("Credentials encrypted and stored. The secret values are not returned by the API.");
      await loadIntegrations();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not store credentials. Check the JSON.");
    } finally {
      setBusy(false);
    }
  };

  const updateStatus = async (item: Integration, status: Integration["status"]) => {
    setBusy(true);
    try {
      await api(`/integrations/${item.id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
      setIntegrations((current) => current.map((row) => row.id === item.id ? { ...row, status } : row));
      setMessage(`Integration status changed to ${status}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Status update failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="BAGOVI platform home">
          <span className="brand-mark">B</span>
          <span><strong>BAGOVI</strong><small>ENTERPRISE PLATFORM</small></span>
        </a>
        <span className={`status status--${token ? "online" : "checking"}`}>
          <span className="status-dot" /> {token ? "Authenticated" : "Sign-in required"}
        </span>
      </header>

      <section className="welcome">
        <p className="eyebrow">PLATFORM CONTROL • INTEGRATION GOVERNANCE</p>
        <h1>Integration<br /><em>Control Centre.</em></h1>
        <p className="intro">Manage organisation and platform integrations through a single registry. Credentials are submitted directly to the encrypted vault and are never displayed again.</p>
      </section>

      {!token ? (
        <section className="panel auth-panel">
          <div><p className="eyebrow">SECURE ACCESS</p><h2>Administrator sign-in</h2><p className="muted">Use an active platform Super Administrator or organisation owner/admin account.</p></div>
          <form onSubmit={login} className="form-grid">
            <label>Email address<input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            <label>Password<input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            <button disabled={busy} type="submit">{busy ? "Signing in…" : "Sign in securely"}</button>
          </form>
        </section>
      ) : (
        <>
          <section className="panel">
            <div className="section-heading"><div><p className="eyebrow">REGISTRY SCOPE</p><h2>Choose workspace</h2></div><button className="button-secondary" onClick={() => { setToken(""); setIntegrations([]); setMessage("Signed out."); }}>Sign out</button></div>
            <label>Organisation UUID <span className="muted">(leave blank for platform scope; Super Administrator only)</span><input value={organisationId} onChange={(e) => setOrganisationId(e.target.value)} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" /></label>
            <button onClick={loadIntegrations} disabled={busy}>Load integrations</button>
          </section>

          <section className="panel">
            <p className="eyebrow">INTEGRATION REGISTRY</p><h2>Create integration</h2>
            <form onSubmit={createIntegration} className="form-grid two-col">
              <label>Provider<select value={provider} onChange={(e) => { setProvider(e.target.value); setConfigText(e.target.value === "meta_whatsapp" ? '{"api_version":"v26.0"}' : '{"base_url":"https://api.openai.com/v1","model":"gpt-4.1-mini"}'); }}>
                <option value="meta_whatsapp">Meta WhatsApp Cloud API</option>
                <option value="openai_compatible">OpenAI-compatible AI provider</option>
              </select></label>
              <label>Unique slug<input required value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="primary-whatsapp" /></label>
              <label className="full">Display name<input required value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="Primary WhatsApp Business Account" /></label>
              <label className="full">Non-secret configuration (JSON)<textarea rows={4} value={configText} onChange={(e) => setConfigText(e.target.value)} spellCheck={false} /></label>
              <button disabled={busy} type="submit">Create integration</button>
            </form>
          </section>

          <section className="panel">
            <div className="section-heading"><div><p className="eyebrow">REGISTERED CONNECTIONS</p><h2>Integrations</h2></div><span className="count">{integrations.length}</span></div>
            {integrations.length === 0 ? <p className="muted">No integrations loaded. Select a scope and load the registry.</p> : (
              <div className="integration-list">{integrations.map((item) => (
                <article className="integration-row" key={item.id}>
                  <div><span className="provider-tag">{item.provider}</span><h3>{item.display_name}</h3><p>{item.slug} · {item.scope} · {item.credential_configured ? "Credentials configured" : "Credentials missing"}</p><code>{item.id}</code></div>
                  <div className="row-actions"><span className={`state state--${item.status}`}>{item.status}</span><button className="button-secondary" onClick={() => setSelectedId(item.id)}>Select</button><select aria-label={`Status for ${item.display_name}`} value={item.status} onChange={(e) => updateStatus(item, e.target.value as Integration["status"])}><option value="draft">Draft</option><option value="active">Active</option><option value="disabled">Disabled</option><option value="error">Error</option></select></div>
                </article>
              ))}</div>
            )}
          </section>

          <section className="panel">
            <p className="eyebrow">ENCRYPTED CREDENTIAL VAULT</p><h2>Store or replace credentials</h2>
            <p className="muted">Credentials are encrypted server-side using AES-256-GCM. They are not saved in browser storage, returned in API responses or shown after submission.</p>
            <form onSubmit={saveCredentials} className="form-grid">
              <label>Selected integration UUID<input value={selectedId} onChange={(e) => setSelectedId(e.target.value)} required /></label>
              <label>Credentials JSON<textarea rows={5} value={credentialText} onChange={(e) => setCredentialText(e.target.value)} required placeholder={provider === "meta_whatsapp" ? '{"access_token":"…","phone_number_id":"…"}' : '{"api_key":"…"}'} spellCheck={false} /></label>
              <button disabled={busy} type="submit">Encrypt and store credentials</button>
            </form>
          </section>
        </>
      )}

      {message && <p className="feedback" role="status">{message}</p>}
      <footer>BAGOVI TECHNOLOGIES <span>•</span> Technically Speaking, Tactical Technology</footer>
    </main>
  );
}
