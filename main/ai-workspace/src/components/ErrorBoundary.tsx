import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { error: Error | null };

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("App error:", error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div
          style={{
            minHeight: "100vh",
            background: "#f4f4f5",
            color: "#18181b",
            padding: "2rem",
            fontFamily: "system-ui, sans-serif",
          }}
        >
          <h1 style={{ fontSize: "1.25rem", fontWeight: 600, marginBottom: "0.5rem" }}>
            Something went wrong
          </h1>
          <pre
            style={{
              background: "#e4e4e7",
              padding: "1rem",
              borderRadius: "8px",
              overflow: "auto",
              fontSize: "0.875rem",
            }}
          >
            {this.state.error.message}
          </pre>
          <p style={{ marginTop: "1rem", fontSize: "0.875rem", color: "#71717a" }}>
            Check the browser console for details.
          </p>
        </div>
      );
    }
    return this.props.children;
  }
}
