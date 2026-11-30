import { Badge, Icon } from "./ui";

const mcpUrl = "http://127.0.0.1:8000/mcp";
const guides = [
  {
    client: "Claude",
    url: "https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp",
    prerequisite:
      "Firm-scoped OAuth and individual staff authorization must be implemented and verified first.",
    steps: [
      "Open Claude → Customize → Connectors → Add → Add custom connector. In a managed workspace, ask an owner to add it first.",
      "Name it Counsel Standard and enter the MCP server URL below.",
      "Choose Sign in now. Use automatic client registration, or the OAuth client details supplied by your administrator. Sign in with your individual staff account and review the consent screen.",
      "Add the connector, then enable Counsel Standard from the chat’s + menu → Connectors.",
    ],
  },
  {
    client: "ChatGPT",
    url: "https://developers.openai.com/plugins/deploy/connect-chatgpt",
    prerequisite:
      "Firm-scoped OAuth, client approval and individual staff authorization must be implemented and verified first.",
    steps: [
      "Open ChatGPT Plugins → + → Add custom MCP server. Your workspace must allow custom servers.",
      "Name it Counsel Standard, add a short description, and enter the MCP server URL below.",
      "Configure OAuth, review the requested access, and complete sign-in with your authorised account.",
      "Create it as a plugin, review the discovered tools, then install it. In a new chat, type @ and select Counsel Standard.",
    ],
  },
];

export function ConnectionGuides() {
  return (
    <div className="connector-grid">
      {guides.map(({ client, url, prerequisite, steps }) => (
        <section className="counsel-panel connector-card" key={client}>
          <Icon name="link" />
          <h3>{client}</h3>
          <Badge tone="warning">Awaiting client verification</Badge>
          <p className="connector-prerequisite">{prerequisite}</p>
          <h4>How to connect</h4>
          <ol className="connector-steps">
            {steps.map((step) => <li key={step}>{step}</li>)}
          </ol>
          <div className="connector-endpoint">
            <span>MCP server URL</span>
            <code>{mcpUrl}</code>
          </div>
          <p className="cell-meta">
            Enter credentials only in the client’s secure connection settings.
            Your maintainer supplies access privately.
          </p>
          <a className="connector-guide-link" href={url} target="_blank" rel="noreferrer">
            Open official {client} connection guide ↗
          </a>
          <details className="connector-verification">
            <summary>Verify the connection</summary>
            <p>Start with: “Use Counsel Standard CRM to retrieve enquiry DEMO-ENQ-0001.”</p>
            <p>
              Then: “Create a fictional enquiry for Connection Test, requesting
              an initial consultation. Return its record ID.” Approve the test
              write when prompted.
            </p>
            <p>
              In the other assistant, retrieve that ID and set its next action
              to “Review fictional documents.” Check the record and activity
              history in Enquiries, then repeat in reverse order.
            </p>
            <p>
              Saving a connector or seeing a healthy backend does not verify
              assistant access. Keep verification pending until the read, write
              and shared record checks succeed.
            </p>
          </details>
          <details className="connector-verification">
            <summary>If setup fails</summary>
            <p>
              Missing Add option: ask your workspace owner about access.
              Authentication error: ask the maintainer to check credentials.
              Discovery or connection error: ask them to check the MCP transport
              and public endpoint. The production identity provider, staff grants and client scopes must be configured. An OAuth discovery error means those hosted settings need checking.
            </p>
          </details>
        </section>
      ))}
    </div>
  );
}
