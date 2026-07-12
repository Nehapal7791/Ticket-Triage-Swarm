import { Component, type ReactNode } from "react";

interface State {
  hasError: boolean;
}

// Catches render-time crashes so the page never goes blank.
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-panel">
          <div className="error-title">⚠ Something went wrong rendering the page.</div>
          <button className="btn-secondary" onClick={() => this.setState({ hasError: false })}>
            Reset
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
