import { Component } from "react";

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unexpected UI error." };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: 32 }}>
          <div className="card" style={{ maxWidth: 520, margin: "40px auto", borderColor: "var(--critical)" }}>
            <h2 style={{ marginTop: 0 }}>Something went wrong</h2>
            <p style={{ color: "var(--text-secondary)", fontSize: "0.9rem" }}>{this.state.message}</p>
            <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
              Reload Application
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
