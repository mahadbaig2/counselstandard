import Link from "next/link";
import { Badge, Button, Icon } from "../components/ui";

export default function DesignSystem() {
  return (
    <main className="counsel-app main-content">
      <span className="eyebrow">Internal design reference</span>
      <h1 className="counsel-page-title">Counsel Standard components</h1>
      <p>
        Brand tokens and component states from DESIGN.md. These examples do not
        create or change CRM records.
      </p>
      <Link href="/">Return to the workspace</Link>
      <section className="counsel-panel showcase-section">
        <h2>Typography</h2>
        <h3>Inter for everyday work</h3>
        <p>
          Newsreader gives page headings their Counsel Standard identity. Inter keeps tables,
          forms and controls readable.
        </p>
      </section>
      <section className="counsel-panel showcase-section">
        <h2>Actions</h2>
        <div className="showcase-row">
          <Button variant="primary">
            <Icon name="plus" />
            Primary example
          </Button>
          <Button>Secondary example</Button>
          <Button variant="quiet">Quiet example</Button>
          <Button disabled>Unavailable</Button>
        </div>
      </section>
      <section className="counsel-panel showcase-section">
        <h2>Status vocabulary</h2>
        <div className="showcase-row">
          <Badge>Neutral</Badge>
          <Badge tone="brand">Selected</Badge>
          <Badge tone="success">Saved</Badge>
          <Badge tone="warning">Needs attention</Badge>
          <Badge tone="error">Failed</Badge>
          <Badge tone="info">Information</Badge>
        </div>
      </section>
      <section className="counsel-panel showcase-section">
        <h2>Fields</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="example-text">Example field</label>
            <input
              id="example-text"
              placeholder="Visible label and focus indicator"
            />
          </div>
          <div className="field">
            <label htmlFor="example-select">Example selection</label>
            <select id="example-select">
              <option>First option</option>
              <option>Second option</option>
            </select>
          </div>
        </div>
        <label htmlFor="example-disabled">Disabled example</label>
        <input
          id="example-disabled"
          disabled
          value="Unavailable until a prerequisite is met"
          readOnly
        />
      </section>
    </main>
  );
}
