import { useEffect, useState } from "react";

type HealthState = "checking" | "online" | "offline";

export default function App() {
  const [health, setHealth] = useState<HealthState>("checking");

  useEffect(() => {
    const controller = new AbortController();

    fetch("/api/health/", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("API health check failed");
        return response.json();
      })
      .then(() => setHealth("online"))
      .catch((error: unknown) => {
        if (error instanceof Error && error.name === "AbortError") return;
        setHealth("offline");
      });

    return () => controller.abort();
  }, []);

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="BAGOVI platform home">
          <span className="brand-mark">B</span>
          <span>
            <strong>BAGOVI</strong>
            <small>ENTERPRISE PLATFORM</small>
          </span>
        </a>
        <span className={`status status--${health}`}>
          <span className="status-dot" />
          API {health}
        </span>
      </header>

      <section className="welcome">
        <p className="eyebrow">COMMUNICATIONS • AUTOMATION • INTELLIGENCE</p>
        <h1>One workspace.<br /><em>Connected conversations.</em></h1>
        <p className="intro">
          A secure, organisation-aware workspace for WhatsApp communications,
          customer engagement and intelligent automation.
        </p>
        <div className="notice">
          <strong>Platform foundation</strong>
          <span>
            The application shell is in place. Authentication, organisation
            management and WhatsApp integration are being introduced as
            independently tested modules.
          </span>
        </div>
      </section>

      <section className="modules" aria-label="Planned platform modules">
        {[
          ["01", "Inbox", "Conversations and message delivery"],
          ["02", "Contacts", "Profiles, consent and preferences"],
          ["03", "Automation", "Rules, workflows and AI assistance"],
          ["04", "Campaigns", "Approved, policy-controlled messaging"],
          ["05", "Integrations", "WhatsApp and AI provider settings"],
          ["06", "Governance", "Roles, audit history and organisation policy"],
        ].map(([number, title, description]) => (
          <article className="module-card" key={number}>
            <span className="module-number">{number}</span>
            <h2>{title}</h2>
            <p>{description}</p>
            <span className="module-state">PLANNED</span>
          </article>
        ))}
      </section>

      <footer>
        BAGOVI TECHNOLOGIES <span>•</span> Technically Speaking, Tactical Technology
      </footer>
    </main>
  );
}
